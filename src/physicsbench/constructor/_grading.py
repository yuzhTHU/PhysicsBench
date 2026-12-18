"""Check test expectations and compare them with observed grader scores."""

import json
import math
import os
import subprocess
import sys
from pathlib import Path

from ..store import PKG, slug
from ..tasks import files_in
from ._review_prompts import CASE_KINDS


def _number(value) -> bool:
    return type(value) in (int, float) and 0 <= value <= 100 and math.isfinite(value)


def check_cases(submissions: Path, expectations: dict) -> list[str]:
    if submissions.is_symlink() or not submissions.is_dir():
        raise ValueError("Expected a validation submissions directory")
    cases = expectations["cases"]
    ids = []
    for case in cases:
        key = slug(case["id"])
        lo, hi = case["min_score"], case["max_score"]
        if (key in ids or case["kind"] not in CASE_KINDS or not _number(lo) or not _number(hi)
                or lo > hi or not case["rationale"].strip() or not files_in(submissions / key)):
            raise ValueError(f"Invalid or empty validation test case: {key}")
        ids.append(key)
    if {case["kind"] for case in cases} != set(CASE_KINDS):
        raise ValueError("Expected correct, partial and incorrect validation cases")
    if set(ids) != {path.name for path in submissions.iterdir()}:
        raise ValueError("The declared validation cases do not match the submission directories")
    comparisons = expectations["comparisons"]
    if not comparisons or any(
        pair["higher"] not in ids or pair["lower"] not in ids or pair["higher"] == pair["lower"]
        or not pair["rationale"].strip() for pair in comparisons
    ):
        raise ValueError("Expected strict score comparisons between distinct validation cases")
    return ids


def _capture(work: Path, name: str) -> str:
    path = work / name
    if path.is_symlink():
        raise ValueError(f"Expected a regular grader output file: {name}")
    if not path.exists():
        return ""
    if not path.is_file():
        raise ValueError(f"Expected a regular grader output file: {name}")
    return path.read_text(encoding="utf-8", errors="replace")


def replay_bundled_lean(work: Path, env: dict[str, str], timeout: int, *, submission: str = "submission") -> bool:
    """Replay the known Lean grader with its existing sandbox outside the Codex sandbox."""
    grader = work / "grading/grade.py"
    bundled = PKG / "constructor/lean_grade.py"
    if not grader.is_file() or grader.read_bytes() != bundled.read_bytes():
        return False
    with (work / "grade.stdout").open("wb") as stdout, (work / "grade.stderr").open("wb") as stderr:
        try:
            result = subprocess.run([sys.executable, "-I", str(grader), submission], cwd=work,
                                    env={**os.environ, **env}, stdout=stdout, stderr=stderr, timeout=timeout)
        except subprocess.TimeoutExpired:
            stderr.write(f"Lean grader exceeded {timeout}s.\n".encode())
        else:
            (work / "grade.exit").write_text(f"{result.returncode}\n", encoding="utf-8")
    return True


def score_record(work: Path, analysis: str = "") -> dict:
    """Take the score from the recorded grade.py output."""
    stdout, stderr = _capture(work, "grade.stdout"), _capture(work, "grade.stderr")
    exit_text = _capture(work, "grade.exit").strip()
    try:
        exit_code = int(exit_text)
    except ValueError:
        exit_code = None
    result = {"status": "unavailable", "exit_code": exit_code, "stdout": stdout, "stderr": stderr,
              "score_on_100": None, "grade": None, "analysis": analysis}
    if exit_code != 0:
        return result
    try:
        grade = json.loads(stdout)
        score, maximum = grade["score"], grade["max_score"]
        if not _number(score) or not _number(maximum) or not 0 < maximum or score > maximum:
            raise ValueError("invalid score or maximum")
    except (ValueError, KeyError, TypeError) as error:
        result["parse_error"] = str(error)
        return result
    result.update(status="scored", score_on_100=score * 100 / maximum, grade=grade)
    return result


def compare_scores(expectations: dict, scores: dict[str, dict]) -> dict:
    observed = {key: value["score_on_100"] for key, value in scores.items()}
    ranges = []
    for case in expectations["cases"]:
        score = observed[case["id"]]
        lo, hi = case["min_score"], case["max_score"]
        ranges.append({"case": case["id"], "expected": [lo, hi], "observed": score,
                       "passed": None if score is None else lo <= score <= hi})
    comparisons = []
    for pair in expectations["comparisons"]:
        high, low = observed[pair["higher"]], observed[pair["lower"]]
        comparisons.append({**pair, "higher_score": high, "lower_score": low,
                            "passed": None if high is None or low is None else high > low})
    return {"ranges": ranges, "comparisons": comparisons}
