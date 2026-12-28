"""Comments and docstrings must not influence the trained XGBoost model (they leaked the label in the training data)."""
import ast
import json

import pytest

from app.core.features import FEATURE_NAMES, model_features
from app.core.strip import strip_comments
from app.detectors.ai_detector import AIDetector
from ml.train_xgboost import train

CODE = '''import sys


def solve(n, xs):
    total = 0
    for x in xs:
        if x % 2 == 0:
            total += x
    return total * n


n = int(sys.stdin.readline())
xs = list(map(int, sys.stdin.readline().split()))
print(solve(n, xs), "#not a comment")
'''

COMMENTED = '''"""Module docstring: sums the even numbers."""
import sys  # read fast


# Helper
def solve(n, xs):
    """Return n times the sum of the even values.

    Args:
        n: multiplier
    """
    total = 0  # running sum
    for x in xs:
        # keep even values only
        if x % 2 == 0:
            total += x   # accumulate
    return total * n


n = int(sys.stdin.readline())
xs = list(map(int, sys.stdin.readline().split()))
# Print the answer
print(solve(n, xs), "#not a comment")  # done
'''


def test_strip_removes_only_comments_and_docstrings():
    assert strip_comments(COMMENTED, "python") == CODE
    assert strip_comments(CODE, "python") == CODE  # nothing else is touched
    assert '"#not a comment"' in strip_comments(COMMENTED, "python")  # '#' inside a string is code


def test_strip_keeps_code_valid_when_docstring_is_the_only_statement():
    src = 'class A:\n    """Doc."""\n\n\ndef f():\n    """Only a docstring."""\n'
    out = strip_comments(src, "python")
    assert out == "class A:\n    pass\n\n\ndef f():\n    pass\n"
    ast.parse(out)


def test_strip_leaves_other_languages_and_unparsable_code_unchanged():
    js = "function f(a) { return a; } // sum\n"
    assert strip_comments(js, "javascript") == js
    broken = "def f(:\n    # comment\n"
    assert strip_comments(broken, "python") == broken


def test_strip_keeps_crlf_line_endings():
    assert strip_comments("x = 1  # one\r\n# two\r\ny = 2\r\n", "python") == "x = 1\r\ny = 2\r\n"


def test_stripped_features_ignore_comments():
    assert model_features(COMMENTED, "python", strip=True) == model_features(CODE, "python", strip=True)
    assert model_features(COMMENTED, "python", strip=False) != model_features(CODE, "python", strip=False)


@pytest.fixture(scope="module")
def stripped_model(tmp_path_factory):
    from tests.conftest import synthetic_pair

    rows = []
    for i in range(60):
        h, a = synthetic_pair(i)
        rows.append({"id": f"h{i}", "group_id": f"p{i}", "label": 0, "language": "python", "code": h})
        rows.append({"id": f"a{i}", "group_id": f"p{i}", "label": 1, "language": "python", "code": a})
    out = tmp_path_factory.mktemp("xgb")
    metrics = train(rows, out, quiet=True)
    return out, metrics


def test_constant_features_are_dropped_and_recorded(stripped_model):
    out, metrics = stripped_model
    meta = json.loads((out / "xgb_ai_meta.json").read_text())
    assert meta["strip_comments"] is True
    for f in ("comment_line_ratio", "comment_char_ratio", "inline_comment_ratio", "docstring_ratio", "comments_per_function"):
        assert f not in meta["feature_names"] and f in metrics["dropped_constant_features"]
    assert set(meta["feature_names"]) < set(FEATURE_NAMES)


@pytest.mark.parametrize("variant", ["add comments and docstrings", "remove comments and docstrings"])
def test_comments_do_not_change_the_xgboost_score(stripped_model, variant):
    from tests.conftest import synthetic_pair

    det = AIDetector(stripped_model[0], enable_codebert=False, enable_heuristic=False)
    assert det.xgb.available and det.xgb.strip
    human, ai = synthetic_pair(123)
    pairs = [(CODE, COMMENTED), (human, "# solution\n" + human.replace("  x=0\n", "  x=0  # start\n  # loop\n")),
             (strip_comments(ai, "python"), ai)]
    for plain, commented in pairs:
        a, b = (plain, commented) if variant.startswith("add") else (commented, plain)
        assert det.predict(a, "python", explain=False)["probability"] == det.predict(b, "python", explain=False)["probability"]
