"""Score the public tables and the grader's transcription of a submitted rule."""
import argparse
import csv
import json
import sys
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "problem"))
from check_submission import check as check_submission


def load_rows(path, keys, field):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if sorted(reader.fieldnames or []) != sorted([*keys, field]):
            raise ValueError(f"{path.name}: invalid columns")
        rows = {}
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{path.name}: malformed row")
            key = tuple(row[name].strip() for name in keys)
            if key in rows:
                raise ValueError(f"{path.name}: duplicate key {key}")
            rows[key] = row[field].strip()
        return rows


def matches(value, reference, tolerance):
    try:
        actual = Fraction(value)
        return 0 <= actual <= 1 and abs(actual - Fraction(reference)) <= tolerance
    except (ValueError, ZeroDivisionError):
        return False


def score(submission, transfer, stage="combined"):
    check_submission(submission, stage, check_probability_bounds=False)
    spec = json.loads((HERE / "score_spec.json").read_text())
    points = spec["points"]
    tolerance = Fraction(spec["absolute_tolerance"])
    items = []

    def record(name, awarded, detail):
        items.append(dict(id=name, score=awarded, maximum=points[name], detail=detail))

    decisions = load_rows(submission / "decisions.csv", ["case"], "has_zero")
    expected = load_rows(HERE / "reference/decisions.csv", ["case"], "has_zero")
    for key, rule in [("five_site", "A_exists"), ("copy_I", "B2_copy_I"), ("copy_II", "B2_copy_II")]:
        if (key,) not in decisions:
            continue
        correct = decisions.get((key,)) == expected[(key,)]
        record(rule, points[rule] if correct else 0, key)

    if stage != "function":
        reference = load_rows(HERE / "reference/probabilities.csv", ["site"], "probability")
        actual = load_rows(submission / "probabilities.csv", ["site"], "probability")
        correct = [site[0] for site, value in reference.items() if matches(actual.get(site, ""), value, tolerance)]
        record("A_probabilities", points["A_probabilities"] * len(correct) / len(reference), correct)

    if stage != "numeric":
        if transfer is None:
            record("B1_transfer", None, "Awaiting grader transcription")
        else:
            gold = load_rows(HERE / "transfer_reference.csv", ["case", "site"], "probability")
            actual = load_rows(transfer, ["case", "site"], "probability")
            if actual.keys() - gold.keys():
                raise ValueError("Unexpected transfer key")
            outcomes = {}
            for case in spec["transfer_cases"]:
                outcomes[case] = all(matches(actual.get(key, ""), value, tolerance)
                                     for key, value in gold.items() if key[0] == case)
            record("B1_transfer", points["B1_transfer"] * sum(outcomes.values()) / len(outcomes), outcomes)

    checked = [item for item in items if item["score"] is not None]
    return dict(stage=stage, objective=items, objective_total=sum(item["score"] for item in checked),
                objective_checked_max=sum(item["maximum"] for item in checked),
                objective_max=sum(item["maximum"] for item in items), complete=len(checked) == len(items))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--transfer", type=Path)
    parser.add_argument("--stage", choices=("combined", "numeric", "function"), default="combined")
    args = parser.parse_args()
    try:
        report = score(args.submission, args.transfer, args.stage)
        args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, ZeroDivisionError, csv.Error) as error:
        parser.exit(1, f"Scoring failed: {error}\n")
    print(f'{report["objective_total"]:g}/{report["objective_checked_max"]} checked objective points')
