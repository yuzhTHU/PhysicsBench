"""Record scientific review and compare independently replayed evidence."""
import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PUBLIC = HERE.parent / "problem"
sys.path.insert(0, str(PUBLIC))
from check_submission import check, read_evidence


def score(folder, review_file, replayed):
    check(folder)
    spec = json.loads((HERE / "score_spec.json").read_text())
    scores = []
    notes = json.loads(review_file.read_text()) if review_file else {}
    items = spec["review_items"]
    if review_file and set(notes) != {item["id"] for item in items}:
        raise ValueError("Review must cover exactly the listed scientific criteria")
    fractions = {"full": 1, "partial": 0.5, "none": 0}
    for item in items:
        code = item["id"]
        points, reason = None, "pending scientific review"
        if review_file:
            note = notes[code]
            if note["level"] not in fractions or not str(note["reason"]).strip():
                raise ValueError(f"Invalid review for {code}")
            points, reason = item["max"] * fractions[note["level"]], note["reason"]
        scores.append(dict(id=code, maximum=item["max"], score=points, comment=reason))
    if spec["replay_points"]:
        points, reason = None, "pending independent replay"
        if replayed:
            if folder.resolve() == replayed.resolve():
                raise ValueError("Use a separate replay directory")
            table = json.loads((PUBLIC / "submission_schema.json").read_text())["tables"]["evidence.csv"]
            submitted = read_evidence(folder / "evidence.csv", table)
            try:
                fresh = read_evidence(replayed / "evidence.csv", table)
                match = fresh.keys() == submitted.keys() and all(
                    math.isclose(v, fresh[k], rel_tol=1e-7, abs_tol=1e-10) for k,v in submitted.items()
                )
            except (OSError, ValueError):
                match = False
            points = spec["replay_points"] if match else 0
            reason = "replayed table matches" if match else "replayed table missing or different"
        scores.append(dict(id="R1", maximum=spec["replay_points"], score=points, comment=reason))
    total = sum(row["score"] for row in scores) if all(row["score"] is not None for row in scores) else None
    return dict(items=scores, total=total, maximum=spec["total"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--replayed", type=Path)
    args = parser.parse_args()
    result = score(args.submission, args.review, args.replayed)
    args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
