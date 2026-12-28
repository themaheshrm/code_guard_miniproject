"""The AI-style score is experimental: it is reported with the verdict but never raises a file or batch verdict."""
from app.config import Settings
from app.detectors.plagiarism import PlagiarismConfig
from app.schemas import AnalyzeRequest, FileIn, Options
from app.services.analysis import _verdict, build_engine, run_analysis

CFG = PlagiarismConfig(5, 4, 3, 0.5, 0.5)
AI_HIGH = {"status": "ok", "probability": 0.99, "threshold": 0.6, "confidence": "high"}


def _sig(v, name):
    return next(s for s in v["signals"] if s["signal"] == name)


def test_ai_flag_alone_leaves_the_file_clear():
    v = _verdict(AI_HIGH, 0.1, 5.0, CFG)
    assert v["level"] == "clear"
    ai = _sig(v, "ai")
    assert ai["flagged"] is True and ai["experimental"] is True and "likely AI-generated" in ai["summary"]
    assert _sig(v, "similarity")["experimental"] is False and _sig(v, "security")["experimental"] is False


def test_ai_flag_does_not_turn_attention_into_review():
    assert _verdict(AI_HIGH, 0.9, 5.0, CFG)["level"] == "attention"   # similarity only
    assert _verdict(AI_HIGH, 0.1, 80.0, CFG)["level"] == "attention"  # security only
    assert _verdict(AI_HIGH, 0.9, 80.0, CFG)["level"] == "review"     # two real signals still give review
    assert _verdict(None, 0.9, 80.0, CFG)["level"] == "review"


def test_batch_verdict_ignores_ai(tmp_path):
    engine = build_engine(Settings(artifacts_dir=tmp_path, enable_codebert=False))
    real = engine.ai.predict
    engine.ai.predict = lambda code, lang, explain=True: {**real(code, lang, explain=False), "probability": 1.0, "label": "ai"}
    files = [FileIn(name="a.py", code="n = int(input())\nprint(n * 2)\n"),
             FileIn(name="b.py", code="def total(xs):\n    return sum(x for x in xs if x > 0)\n\nprint(total([1, -2, 3]))\n")]
    rep = run_analysis(engine, AnalyzeRequest(files=files, options=Options(run_ai=True, run_plagiarism=True,
                                                                               run_vulnerability=True, persist=False)))
    assert all(f["ai"]["probability"] == 1.0 and f["verdict"]["level"] == "clear" for f in rep["files"])
    assert rep["summary"]["level"] == "clear" and rep["summary"]["ai_flagged"] == 2
