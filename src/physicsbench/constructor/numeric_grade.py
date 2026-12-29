"""Score reported physical observables against frozen reference results."""
import argparse
import json
import math
from pathlib import Path


def matches(value, expected, atol, rtol):
    if isinstance(expected, list):
        return (isinstance(value, list) and len(value) == len(expected)
                and all(matches(a, b, atol, rtol) for a, b in zip(value, expected)))
    if isinstance(expected, str):
        return value == expected
    if type(expected) not in (int, float) or not math.isfinite(expected):
        raise ValueError("Reference observables must be finite numbers, labels or arrays of them")
    return (type(value) in (int, float) and math.isfinite(value)
            and abs(value - expected) <= atol + rtol * abs(expected))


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
        atol, rtol = c["atol"], c["rtol"]
        if any(type(x) not in (int, float) or not math.isfinite(x) or x < 0 for x in (atol, rtol)):
            raise ValueError("Invalid rubric tolerance")
        ok = isinstance(values, dict) and c["id"] in values and matches(values[c["id"]], expected[c["id"]], atol, rtol)
        results.append({"id": c["id"], "score": c["points"] if ok else 0})
    return {"score": sum(r["score"] for r in results), "max_score": 100, "criteria": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path)
    print(json.dumps(grade(parser.parse_args().submission, Path(__file__).resolve().parents[1])))
