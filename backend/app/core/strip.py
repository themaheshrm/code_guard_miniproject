"""Remove comments and docstrings from Python source before the trained AI model sees it.

Comments and docstrings were the strongest label leak in the training data (the generator comments almost every
block; contest submissions almost never do), so a model trained on them learns "has comments" rather than style.
Training (ml/train_xgboost.py) and prediction (app/detectors/ai_detector.py) call the same function, so the model
never sees a comment either way.

Only comments and docstrings are removed; nothing else is reformatted:
* a line that holds only a comment is deleted (so adding a comment line never adds a blank line),
* an inline comment is cut together with the spaces before it, the code before it is kept as written,
* a docstring statement is deleted; if it was the only statement of its body it becomes ``pass``,
  which is what the same function without the docstring needs anyway.
Code that does not tokenize/parse, and every language other than Python, is returned unchanged.
"""
from __future__ import annotations

import ast
import io
import tokenize


def _docstring_nodes(tree: ast.AST) -> list[tuple[ast.Expr, bool]]:
    """(docstring statement, is it the only statement of its body) for the module, every class and function."""
    out = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                out.append((first, len(node.body) == 1))
    return out


def strip_python(code: str) -> str:
    try:
        tree = ast.parse(code)
        tokens = list(tokenize.generate_tokens(io.StringIO(code).readline))
    except (SyntaxError, ValueError, tokenize.TokenError, IndentationError):
        return code
    lines = code.splitlines(keepends=True)
    drop: set[int] = set()  # 0-based line indexes to delete
    replace: dict[int, str] = {}

    for node, only in _docstring_nodes(tree):
        first, last = node.lineno - 1, node.end_lineno - 1
        # only whole-line docstrings: something else on the opening or closing line (`def f(): """x"""`) is left alone
        if lines[first][: node.col_offset].strip() or lines[last][node.end_col_offset:].strip():
            continue
        drop.update(range(first, last + 1))
        if only:
            nl = lines[first][len(lines[first].rstrip("\r\n")):]
            replace[first] = " " * node.col_offset + "pass" + (nl or "\n")
            drop.discard(first)

    for tok in tokens:
        if tok.type != tokenize.COMMENT:
            continue
        i = tok.start[0] - 1
        if i in drop or i in replace:
            continue
        line = lines[i]
        before = line[: tok.start[1]]
        if before.strip():
            nl = line[len(line.rstrip("\r\n")):]
            lines[i] = before.rstrip(" \t") + nl
        else:
            drop.add(i)

    out = [replace.get(i, ln) for i, ln in enumerate(lines) if i not in drop or i in replace]
    return "".join(out)


def strip_comments(code: str, lang: str) -> str:
    return strip_python(code) if lang == "python" else code
