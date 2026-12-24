"""Historical summary checks and the five-digit grading rule."""
import argparse
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from ...store import read_json, sha
from . import prompts
from .sessions import Session, fields, require


def score(code):
    require(isinstance(code, str) and re.fullmatch("[012]{5}", code), f"Invalid grade code {code!r}")
    return sum(int(d) * w / 2 for d, w in zip(code, prompts.WEIGHTS.values(), strict=True))


def report(row):
    fields(row, "code", "reason")
    code = row["code"]
    total = score(code)
    criteria = [dict(id=k, score=int(d)*w/2) for d, (k, w) in zip(code, prompts.WEIGHTS.items(), strict=True)]
    return dict(code=code, score=total, max_score=100, reason=row["reason"], criteria=criteria)


def cases(rubric, i):
    """The five transformations and permutation in the original batch script."""
    descriptions = [
        "照录数值无证据", "原解全保留", "只保留完整建模和关键定性推理，无定量、验证、预测",
        "原解全保留用" + rubric["alternative"] + "同步变换",
        "根据" + rubric["wrong"] + "重写，未留独立正确依据",
    ]
    order = [(x * (1 + i % 4) + i) % 5 for x in range(5)]
    expected = ["00000", "22222", "22000", "22222", "00000"]
    return [descriptions[j] for j in order], [expected[j] for j in order]


def main(task):
    parser = argparse.ArgumentParser(description="Grade one anonymous UTF-8 submission.md")
    parser.add_argument("submission", type=Path)
    args = parser.parse_args()
    config = read_json(task / "construct/workflow.json")
    rubric = task / "grading/rubric.json"
    require(sha(rubric) == config["rubric_sha256"], "Frozen rubric has changed")
    require(args.submission.is_file(), "Expected a submission file")
    with TemporaryDirectory() as tmp, Session(config["model"], config["reasoning_effort"],
                                              config["timeout"]) as judge:
        inputs = {"problem": task / "problem", "solution": task / "solution",
                  "rubric.json": rubric, "submission.md": args.submission}
        row = judge.ask(Path(tmp), prompts.JUDGE, ["Q01"], inputs)["Q01"]
        result = report(row)
        result.update(model=judge.model, reasoning_effort=judge.effort, rubric_sha256=config["rubric_sha256"])
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
