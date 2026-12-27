"""Regression tests for the Phase-1 bug fixes: CSRF origin check, XGBoost language scope, starter-code exclusion."""
import json
import time

from app.detectors.ai_detector import AIDetector
from app.detectors.plagiarism import PlagiarismConfig, build_fingerprint, compare, exclude_starter
from app.main import _origin_allowed
from ml.train_xgboost import train

CFG = PlagiarismConfig()
SAFE_BODY = {"files": [{"name": "a.py", "code": "x = 1\n"}], "options": {"run_ai": False}}


# ------------------------------------------------------------------------------------------- 1. origin check
def test_foreign_origin_is_rejected_on_state_changing_calls(client, pair_rows):
    evil = {"Origin": "https://evil.example"}
    data = "\n".join(json.dumps(r) for r in pair_rows)
    assert client.post("/api/v1/train/xgboost", files={"dataset": ("d.jsonl", data)}, headers=evil).status_code == 403
    assert client.post("/api/v1/analyze", json=SAFE_BODY, headers=evil).status_code == 403
    assert client.post("/api/v1/models/reload", headers=evil).status_code == 403
    assert client.delete("/api/v1/analyses", headers=evil).status_code == 403
    assert client.post("/api/v1/analyze", json=SAFE_BODY, headers={"Origin": "null"}).status_code == 403
    # the rejected training request must not have started a model
    assert client.get("/api/v1/health").json()["models"]["xgboost"]["available"] is False


def test_allowed_same_and_missing_origins_still_work(client):
    assert client.post("/api/v1/analyze", json=SAFE_BODY).status_code == 200                       # curl / scripts
    assert client.post("/api/v1/analyze", json=SAFE_BODY, headers={"Origin": "http://localhost:5173"}).status_code == 200
    # reads are not blocked (CORS already stops other sites from reading the response)
    assert client.get("/api/v1/health", headers={"Origin": "https://evil.example"}).status_code == 200


def test_same_origin_on_custom_port_is_allowed_only_on_loopback():
    allowed = ["http://localhost:5173"]
    assert _origin_allowed("http://localhost:8080", "localhost:8080", "http", allowed)         # start.bat 8080
    assert _origin_allowed("http://127.0.0.1:5174", "127.0.0.1:5174", "http", allowed)         # Vite proxy, other port
    assert _origin_allowed("http://[::1]:9000", "[::1]:9000", "http", allowed)
    assert not _origin_allowed("http://evil.com:8000", "evil.com:8000", "http", allowed)       # DNS rebinding
    assert not _origin_allowed("http://localhost:8080", "localhost:9999", "http", allowed)     # port mismatch
    assert _origin_allowed(None, "localhost:8000", "http", allowed)


# ------------------------------------------------------------------------------------- 2. XGBoost languages
JAVA = "class A {\n  int f(int x) {\n    int y = x * 2;\n    return y;\n  }\n}\n"


def test_xgboost_is_used_only_for_its_training_languages(pair_rows, tmp_path):
    train(pair_rows, tmp_path, quiet=True)  # python-only rows
    det = AIDetector(tmp_path, enable_codebert=False)
    assert det.status()["xgboost"]["languages"] == ["python"]

    py = det.predict(pair_rows[1]["code"], "python")
    assert "xgboost" in py["engines_used"] and py["engines_skipped"] == {}

    java = det.predict(JAVA, "java")
    assert java["engine"] == "heuristic" and java["engines_used"] == ["heuristic"]
    assert "xgboost" in java["engines_skipped"] and "python" in java["message"]
    assert set(java["models"]) == {"heuristic"}


def test_xgboost_out_of_scope_language_without_other_engines(pair_rows, tmp_path):
    train(pair_rows, tmp_path, quiet=True)
    det = AIDetector(tmp_path, enable_codebert=False, enable_heuristic=False)
    r = det.predict(JAVA, "java")
    assert r["status"] == "model_unavailable" and "python" in r["message"]


# ------------------------------------------------------------------------------------- 3. single verdict engine
class _FakeBert:
    available, error, meta = True, None, {}
    threshold = 0.9

    def proba(self, code, lang=""):
        return 0.95


def test_xgboost_decides_alone_and_heuristic_is_reference_only(pair_rows, tmp_path):
    train(pair_rows, tmp_path, quiet=True)
    det = AIDetector(tmp_path, enable_codebert=False)
    code = pair_rows[0]["code"]  # human-style sample
    r = det.predict(code, "python")
    assert r["engine"] == "xgboost" and r["models"]["heuristic"]["role"] == "reference"
    assert r["probability"] == r["models"]["xgboost"]["probability"] and r["threshold"] == round(det.xgb.threshold, 4)
    # forcing the heuristic to scream "AI" must not change the verdict
    det.heur.proba = lambda c, l: 1.0
    r2 = det.predict(code, "python")
    assert (r2["probability"], r2["threshold"], r2["label"]) == (r["probability"], r["threshold"], r["label"])
    assert r2["models"]["heuristic"]["probability"] == 1.0


def test_xgboost_and_codebert_thresholds_are_not_averaged(pair_rows, tmp_path):
    train(pair_rows, tmp_path, quiet=True)
    det = AIDetector(tmp_path, enable_codebert=False)
    det.bert = _FakeBert()
    r = det.predict(pair_rows[1]["code"], "python")
    assert r["engine"] == "xgboost" and r["threshold"] == round(det.xgb.threshold, 4)
    assert r["models"]["codebert"]["role"] == "reference" and "reference" in r["message"]
    # CodeBERT decides when XGBoost does not cover the language
    j = det.predict(JAVA, "java")
    assert j["engine"] == "codebert" and j["threshold"] == 0.9 and j["probability"] == 0.95 and j["label"] == "ai"


def test_short_files_keep_low_confidence_with_a_trained_model(pair_rows, tmp_path):
    train(pair_rows, tmp_path, quiet=True)
    det = AIDetector(tmp_path, enable_codebert=False)
    r = det.predict(pair_rows[1]["code"].split("\n\n\n")[1][:200], "python")  # a few lines only
    assert r["engine"] == "xgboost" and r["confidence"] == "low"


# ------------------------------------------------------------------------------------------- 4. starter code
STARTER = '''import sys


def read_ints():
    """Read one line of space-separated integers from standard input."""
    return list(map(int, sys.stdin.readline().split()))


def print_answer(value):
    """Print the answer in the format the judge expects."""
    sys.stdout.write(str(value) + "\\n")
    sys.stdout.flush()


def solve(numbers):
    # TODO: write your solution here
    pass


if __name__ == "__main__":
    data = read_ints()
    print_answer(solve(data))
'''
OWN_A = '''

def solve(numbers):
    best = numbers[0]
    for value in numbers[1:]:
        if value > best:
            best = value
    return best
'''
OWN_B = '''

def solve(numbers):
    seen = set()
    count = 0
    while numbers:
        top = numbers.pop()
        if top not in seen:
            seen.add(top)
            count += 1
    return count
'''


def _student(own: str) -> str:
    return STARTER.replace("def solve(numbers):\n    # TODO: write your solution here\n    pass\n", own.strip() + "\n")


def _fp(name, code):
    return build_fingerprint(name, code, "python", CFG)


def test_starter_code_does_not_make_honest_students_look_similar():
    a, b, s = _fp("a.py", _student(OWN_A)), _fp("b.py", _student(OWN_B)), _fp("starter.py", STARTER)
    before = compare(a, b, CFG)["score"]
    after = compare(exclude_starter(a, [s]), exclude_starter(b, [s]), CFG)["score"]
    assert before >= CFG.threshold          # the shared template alone gets them flagged
    assert after < CFG.threshold and after < before - 0.3


def test_copied_solution_is_still_caught_with_starter_excluded():
    copied = _student(OWN_A.replace("best", "biggest").replace("value", "item"))  # renamed copy of A's own code
    a, c, s = _fp("a.py", _student(OWN_A)), _fp("c.py", copied), _fp("starter.py", STARTER)
    assert compare(exclude_starter(a, [s]), exclude_starter(c, [s]), CFG)["score"] >= CFG.threshold


def test_large_starter_does_not_hide_a_copied_short_solution():
    from tests.starter_fixtures import LARGE_STARTER, SOLUTION_A, SOLUTION_B_COPY, SOLUTION_C_OWN, student

    s = _fp("starter.py", LARGE_STARTER)
    a, b, c = _fp("a.py", student(SOLUTION_A)), _fp("b.py", student(SOLUTION_B_COPY)), _fp("c.py", student(SOLUTION_C_OWN))
    ea, eb, ec = (exclude_starter(x, [s]) for x in (a, b, c))
    # the starter dominates: without exclusion even the honest pair is flagged
    assert compare(a, c, CFG)["score"] >= CFG.threshold
    # with exclusion the renamed copy is still caught, the honest pair is not
    copied, honest = compare(ea, eb, CFG), compare(ea, ec, CFG)
    assert copied["flagged"] and copied["token_similarity"] >= 0.9 and copied["ast_similarity"] >= 0.9
    assert not honest["flagged"]
    # normalised loops in the solution partly coincide with starter helpers; most of the solution must survive
    code = student(SOLUTION_A)
    lo = code[:code.index(SOLUTION_A)].count("\n") + 1
    hi = lo + SOLUTION_A.count("\n") - 1
    in_solution = lambda fp: [h for h, p in fp.winnow if lo <= fp.token_lines[p] <= hi]  # noqa: E731
    assert len(in_solution(ea)) >= 0.5 * len(in_solution(a)) > 0


def test_starter_of_another_language_is_ignored():
    a = _fp("a.py", _student(OWN_A))
    js = build_fingerprint("starter.js", "function main(){ return 1 }\n", "javascript", CFG)
    assert exclude_starter(a, [js]) is a


def _wait(client, jid):
    for _ in range(200):
        j = client.get(f"/api/v1/jobs/{jid}").json()
        if j["status"] not in ("queued", "running"):
            return j
        time.sleep(0.05)
    return j


def test_starter_files_through_json_and_upload_api(client):
    files = [{"name": "a.py", "code": _student(OWN_A)}, {"name": "b.py", "code": _student(OWN_B)}]
    opts = {"run_ai": False, "run_vulnerability": False}
    plain = client.post("/api/v1/analyze", json={"files": files, "options": opts}).json()["result"]["plagiarism"]
    with_starter = client.post("/api/v1/analyze", json={"files": files, "options": opts,
                                                         "starter_files": [{"name": "starter.py", "code": STARTER}]}).json()["result"]
    assert plain["pairs"][0]["flagged"] and not with_starter["plagiarism"]["pairs"][0]["flagged"]
    assert with_starter["plagiarism"]["starter_files"] == ["starter.py"]
    assert [f["name"] for f in with_starter["files"]] == ["a.py", "b.py"]  # starter itself is not reported as a submission

    r = client.post("/api/v1/jobs/upload", files=[("files", ("a.py", files[0]["code"])), ("files", ("b.py", files[1]["code"])),
                                                   ("starter", ("starter.py", STARTER))], data={"options": json.dumps(opts)})
    j = _wait(client, r.json()["id"])
    assert j["status"] == "done" and not j["result"]["plagiarism"]["pairs"][0]["flagged"]
    assert j["result"]["plagiarism"]["starter_files"] == ["starter.py"]
