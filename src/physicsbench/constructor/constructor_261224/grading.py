"""One grading path for calibration cases and formal submissions."""

from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json

from ...store import read_json, sha, write_file, write_json
from ...tasks import finite
from . import prompts
from .artifacts import indexed, rubric
from .sessions import ask, fields, require

KINDS = ("full", "alternative", "partial", "wrong", "guess")
RANK = [(good, weak) for good in KINDS[:2] for weak in KINDS[2:]] + [("partial", "wrong")]


def validate_cases(cases):
    require(set(cases) == set(KINDS), "Expected all five calibration cases")
    texts = set()
    for row in cases.values():
        fields(row, "submission", "reason")
        texts.add(" ".join(row["submission"].split()))
        lo, hi = row["minimum"], row["maximum"]
        require(finite(lo) and finite(hi) and 0 <= lo <= hi <= 100 and hi - lo < 100,
                "Invalid expected score interval")
    require(len(texts) == 5, "Calibration submissions must be distinct")
    return texts


def judge(agent, inputs, submission, output):
    # The judge sees one anonymous report. No expected scores, prior grades or author metadata.
    reply = ask(agent, {**inputs, "submission.md": submission}, prompts.JUDGE, output)
    rows = indexed(reply["criteria"], "reason")
    require(rows.keys() == prompts.WEIGHTS.keys(), "Grade each dimension exactly once")
    for key, row in rows.items():
        require(finite(row["score"]) and 0 <= row["score"] <= prompts.WEIGHTS[key], f"Bad score for {key}")
    total = sum(row["score"] for row in rows.values())
    report = dict(criteria=reply["criteria"], score=total, max_score=100, model=agent.model,
                  reasoning_effort=agent.reasoning_effort, rubric_sha256=sha(inputs["rubric.json"]))
    write_json(output, report)
    return total


def calibrate(agent, inputs, sources, directory, banks):
    failures = []

    def trial(cases, folder):
        write_json(folder / "expectations.json", {"cases": cases, "strict_order": RANK})
        scores = {}
        for key in KINDS:
            submission = folder / key / "submission.md"
            case = cases[key]
            write_file(submission, case["submission"])
            score = judge(agent, inputs, submission, folder / key / "score.json")
            scores[key] = score
            if not case["minimum"] <= score <= case["maximum"]:
                failures.append(f"{folder.name}/{key} earned {score} outside "
                                f"[{case['minimum']}, {case['maximum']}]")
        for high, low in RANK:
            if scores[high] <= scores[low]:
                failures.append(f"{folder.name}: {high} must outrank {low} ({scores[high]}, {scores[low]})")
        write_json(folder / "scores.json", scores)

    for i, previous in enumerate(banks):
        trial(previous, directory / f"replay_{i+1}")
    cases = ask(agent, {**sources, "problem": inputs["problem"]}, prompts.CASES,
                directory / "fresh.json")
    new = validate_cases(cases)
    for previous in banks:
        require(new.isdisjoint(validate_cases(previous)), "Reused calibration submission")
    trial(cases, directory / "fresh")
    banks.append(cases)
    return failures


def main(task):
    from .pipeline import Constructor

    parser = argparse.ArgumentParser(description="Grade an anonymous UTF-8 submission.md")
    parser.add_argument("submission", type=Path)
    args = parser.parse_args()
    config = read_json(task / "construct/workflow.json")
    agent = Constructor(config["kind"], model=config["model"], reasoning_effort=config["reasoning_effort"],
                        timeout=config["timeout"])
    inputs = {"problem": task / "problem", "solution": task / "solution", "rubric.json": task / "grading/rubric.json"}
    require(sha(inputs["rubric.json"]) == config["rubric_sha256"], "Frozen rubric has changed")
    rubric(read_json(inputs["rubric.json"]), {r["id"] for r in read_json(task / "problem/requirements.json")})
    require(args.submission.is_file(), "Expected a file with the submitted report")
    with TemporaryDirectory() as tmp:
        output = Path(tmp) / "report.json"
        judge(agent, inputs, args.submission, output)
        print(json.dumps(read_json(output), ensure_ascii=False, allow_nan=False))
