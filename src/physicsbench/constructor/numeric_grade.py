"""Score reported physical observables against frozen reference results."""
import argparse
import ast
import json
import math
import operator
from pathlib import Path


ARITHMETIC = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
              ast.Div: operator.truediv, ast.Pow: math.pow}
FUNCTIONS = {fn.__name__: fn for fn in (math.exp, math.log, math.log10, math.sqrt, math.sin, math.cos, abs)}


def finite_number(value):
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def matches(value, expected, atol, rtol):
    if isinstance(expected, list):
        return (isinstance(value, list) and len(value) == len(expected)
                and all(matches(a, b, atol, rtol) for a, b in zip(value, expected)))
    if isinstance(expected, str):
        return value == expected
    if not finite_number(expected):
        raise ValueError("Reference observables must be finite numbers, labels or arrays of them")
    return finite_number(value) and abs(value - expected) <= atol + rtol * abs(expected)


def parse_expression(expression):
    if not isinstance(expression, str) or len(expression) > 1024:
        raise ValueError("Expected an arithmetic expression of at most 1024 characters")
    return ast.parse(expression.strip(), mode="eval").body


def evaluate(node, inputs):
    if isinstance(node, ast.Constant) and finite_number(node.value):
        value = float(node.value)
    elif isinstance(node, ast.Name) and node.id in inputs:
        value = float(inputs[node.id])
    elif isinstance(node, ast.BinOp) and (apply := ARITHMETIC.get(type(node.op))) is not None:
        value = apply(evaluate(node.left, inputs), evaluate(node.right, inputs))
    elif isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        operand = evaluate(node.operand, inputs)
        value = -operand if isinstance(node.op, ast.USub) else operand
    elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
          and len(node.args) == 1 and not node.keywords and node.func.id in FUNCTIONS):
        value = FUNCTIONS[node.func.id](evaluate(node.args[0], inputs))
    else:
        raise ValueError("Unsupported expression syntax")
    if not math.isfinite(value):
        raise ValueError("Non-finite expression value")
    return value


def criterion_matches(value, expected, criterion):
    atol, rtol = criterion["atol"], criterion["rtol"]
    if any(not finite_number(x) or x < 0 for x in (atol, rtol)):
        raise ValueError("Invalid rubric tolerance")
    if "probes" not in criterion:
        return matches(value, expected, atol, rtol)

    probes = criterion["probes"]
    if (not isinstance(probes, list) or not probes
            or any(not isinstance(row, dict) or not row
                   or any(not finite_number(x) for x in row.values()) for row in probes)):
        raise ValueError("Expression probes must map variable names to finite numbers")
    reference = parse_expression(expected)
    targets = [evaluate(reference, inputs) for inputs in probes]
    try:
        candidate = parse_expression(value)
        return all(matches(evaluate(candidate, inputs), target, atol, rtol)
                   for inputs, target in zip(probes, targets, strict=True))
    except (ValueError, SyntaxError, ArithmeticError, RecursionError):
        return False


def grade(submission, task):
    criteria = json.loads((task / "grading/rubric.json").read_text())["criteria"]
    expected = json.loads((task / "solution/reference/results.json").read_text())
    try:
        path = submission / "results.json"
        values = {} if path.is_symlink() else json.loads(path.read_text())
    except (OSError, ValueError):
        values = {}
    results = []
    for c in criteria:
        key = c["id"]
        ok = isinstance(values, dict) and key in values and criterion_matches(values[key], expected[key], c)
        results.append({"id": key, "score": c["points"] if ok else 0})
    return {"score": sum(r["score"] for r in results), "max_score": 100, "criteria": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path)
    print(json.dumps(grade(parser.parse_args().submission, Path(__file__).resolve().parents[1])))
