"""Stage 1 of the AI-code detector: stylometric features + XGBoost baseline.

    python -m ml.train_xgboost --data data/datasets/ai_dataset.jsonl [--languages python] [--no-strip] [--stdlib 300]

By default comments and docstrings are stripped from Python code before feature extraction (app/core/strip.py), and
features that are constant on the training split afterwards are dropped. --no-strip trains on the raw code, for
comparison only. The group split depends only on the seed, so both variants are tested on the same problems.
"""
from __future__ import annotations

import argparse
import ast
import json
import time
from collections import Counter

import numpy as np
import xgboost as xgb

from app.core.features import FEATURE_NAMES, model_features

from .common import ARTIFACTS, assign_splits, breakdowns, pick_threshold, read_jsonl, report


def _structure(code: str) -> str:
    """'function-based' if the file defines any function, else 'flat' (a top-level script)."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return "unparsed"
    return "function-based" if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) for n in ast.walk(tree)) else "flat"


def train(rows: list[dict], out_dir, seed: int = 42, max_fpr: float = 0.05, quiet: bool = False, strip: bool = True,
          stdlib_n: int = 0) -> dict:
    rows = assign_splits(rows, seed)
    X_all = np.array([model_features(r["code"], r.get("language", "python"), strip) for r in rows])
    y = np.array([r["label"] for r in rows])
    split = np.array([r["split"] for r in rows])
    tr, va, te = (split == "train"), (split == "val"), (split == "test")
    if tr.sum() < 4 or len(set(y[tr].tolist())) < 2:
        raise SystemExit("Not enough labelled training data in both classes.")
    # drop features that never vary on the training split (after stripping: the comment and docstring features)
    keep = [i for i in range(len(FEATURE_NAMES)) if np.ptp(X_all[tr, i]) > 0]
    names = [FEATURE_NAMES[i] for i in keep]
    dropped = [n for n in FEATURE_NAMES if n not in names]
    X = X_all[:, keep]
    pos, neg = (y[tr] == 1).sum(), (y[tr] == 0).sum()
    params = dict(objective="binary:logistic", eval_metric="logloss", max_depth=5, eta=0.05, subsample=0.8,
                  colsample_bytree=0.8, min_child_weight=2, scale_pos_weight=float(neg / max(1, pos)), seed=seed)
    dtr = xgb.DMatrix(X[tr], y[tr], feature_names=names)
    evals = [(dtr, "train")]
    use_val = va.sum() >= 4 and len(set(y[va].tolist())) == 2
    if use_val:
        dva = xgb.DMatrix(X[va], y[va], feature_names=names)
        evals.append((dva, "val"))
    booster = xgb.train(params, dtr, num_boost_round=800, evals=evals, verbose_eval=False,
                        early_stopping_rounds=40 if use_val else None)

    def prob(mask):
        return booster.predict(xgb.DMatrix(X[mask], feature_names=names))

    thr = pick_threshold(y[va], prob(va), max_fpr) if use_val else 0.5
    metrics = {"split_sizes": {k: int(v.sum()) for k, v in (("train", tr), ("val", va), ("test", te))},
               "class_balance": dict(Counter(map(int, y))), "threshold_policy": f"max recall with val FPR <= {max_fpr}",
               "strip_comments": strip, "n_features": len(names), "dropped_constant_features": dropped}
    if te.sum():
        p_te = prob(te)
        metrics["test"] = report(y[te], p_te, thr)
        metrics["test_at_0.5"] = report(y[te], p_te, 0.5)
        te_rows = [r for r, m in zip(rows, te) if m]
        metrics.update(breakdowns(te_rows, p_te, thr, [r["code"].count("\n") + 1 for r in te_rows]))
        metrics["test_groups"] = sorted({str(r.get("group_id", r["id"])) for r in te_rows})
        structs = [_structure(r["code"]) for r in te_rows]
        metrics["by_structure"] = {}
        for sname in ("flat", "function-based"):
            m = np.array([x == sname for x in structs])
            if m.sum():
                metrics["by_structure"][sname] = {**report(y[te][m], p_te[m], thr), "n_human": int((y[te][m] == 0).sum()),
                                                  "n_ai": int((y[te][m] == 1).sum())}
        # the always-on heuristic on exactly the same test files, at its own threshold (raw code: it is comment-based by design)
        from app.detectors.ai_detector import HeuristicDetector

        heur = HeuristicDetector()
        p_h = np.array([heur.proba(r["code"], r.get("language", "python")) for r in te_rows])
        metrics["heuristic_test"] = report(y[te], p_h, heur.threshold)
        metrics["heuristic_by_structure"] = {
            sname: report(y[te][np.array([x == sname for x in structs])], p_h[np.array([x == sname for x in structs])], heur.threshold)
            for sname in ("flat", "function-based") if any(x == sname for x in structs)}
    if use_val:
        metrics["val"] = report(y[va], prob(va), thr)
    if stdlib_n:
        # human-written (pre-LLM) Python standard-library functions: every flag here is a false positive
        from app.detectors.ai_detector import HeuristicDetector

        from .eval_plagiarism import stdlib_functions

        funcs = stdlib_functions(stdlib_n)
        Xs = np.array([model_features(c, "python", strip, names) for c in funcs])
        ps = booster.predict(xgb.DMatrix(Xs, feature_names=names))
        heur = HeuristicDetector()
        ph = np.array([heur.proba(c, "python") for c in funcs])
        metrics["stdlib_false_positive_rate"] = {
            "n": len(funcs), "xgboost": round(float((ps >= thr).mean()), 4), "xgboost_mean_score": round(float(ps.mean()), 4),
            "heuristic": round(float((ph >= heur.threshold).mean()), 4), "heuristic_threshold": heur.threshold}
    gain = booster.get_score(importance_type="gain")
    metrics["feature_importance"] = sorted(({"feature": k, "gain": round(v, 4)} for k, v in gain.items()), key=lambda x: -x["gain"])

    out_dir.mkdir(parents=True, exist_ok=True)
    booster.save_model(str(out_dir / "xgb_ai.json"))
    meta = {"feature_names": names, "strip_comments": strip, "threshold": thr, "trained_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "languages": sorted({r.get("language", "python") for r in rows}), "seed": seed, "best_iteration": getattr(booster, "best_iteration", None)}
    (out_dir / "xgb_ai_meta.json").write_text(json.dumps(meta, indent=2))
    (out_dir / "xgb_ai_metrics.json").write_text(json.dumps(metrics, indent=2))
    if not quiet and "test" in metrics:
        t = metrics["test"]
        print(f"test  acc={t['accuracy']} P={t['precision']} R={t['recall']} F1={t['f1']} AUC={t['roc_auc']} FPR={t['false_positive_rate']}")
    return metrics


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", required=True)
    ap.add_argument("--languages", nargs="*", help="restrict training to these languages")
    ap.add_argument("--max-fpr", type=float, default=0.05)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(ARTIFACTS))
    ap.add_argument("--no-strip", action="store_true", help="train on raw code (comments/docstrings kept), for comparison")
    ap.add_argument("--stdlib", type=int, default=300, help="score this many stdlib functions for a false-positive check (0 = skip)")
    a = ap.parse_args()
    from pathlib import Path

    rows = read_jsonl(a.data)
    if a.languages:
        rows = [r for r in rows if r.get("language", "python") in a.languages]
    train(rows, Path(a.out), a.seed, a.max_fpr, strip=not a.no_strip, stdlib_n=a.stdlib)


if __name__ == "__main__":
    main()
