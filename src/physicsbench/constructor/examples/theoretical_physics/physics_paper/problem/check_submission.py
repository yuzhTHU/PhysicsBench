"""Validate a submission using public information only."""
import argparse
import csv
import json
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read_table(path, columns, key):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if sorted(reader.fieldnames or []) != sorted(columns):
            raise ValueError(f"{path.name}: expected columns {columns}")
        rows = {}
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{path.name}: malformed row")
            identifier = row[key].strip()
            if identifier in rows:
                raise ValueError(f"{path.name}: duplicate key {identifier}")
            rows[identifier] = {name: value.strip() for name, value in row.items()}
        return rows


def check(folder, stage="combined", *, check_probability_bounds=True):
    spec = json.loads((HERE / "submission_schema.json").read_text())
    config = json.loads((HERE / "experiment.json").read_text())
    decisions = read_table(folder / "decisions.csv", **spec["decisions.csv"])
    expected = set(config["decisions"])
    if stage == "numeric":
        expected = {"five_site"}
    elif stage == "function":
        expected.remove("five_site")
    if set(decisions) != expected:
        raise ValueError("Missing or unexpected case key for this stage")
    if any(row["has_zero"] not in {"yes", "no"} for row in decisions.values()):
        raise ValueError("Decisions must be yes or no")
    if stage != "function":
        probabilities = read_table(folder / "probabilities.csv", **spec["probabilities.csv"])
        if set(probabilities) != set(config["sites"]):
            raise ValueError("Missing or unexpected site key")
        entries = [row["probability"] for row in probabilities.values()]
        if decisions["five_site"]["has_zero"] == "yes":
            values = [Fraction(item) for item in entries]
            if check_probability_bounds and (any(x < 0 or x > 1 for x in values)
                                             or abs(sum(values) - 1) > Fraction(5, 10**6)):
                raise ValueError("Probabilities must lie in [0,1] and sum to one within 0.000005")
        elif any(entries):
            raise ValueError("Leave all probabilities empty for an absent state")
    if stage != "numeric" and not (folder / "answer.md").read_text(encoding="utf-8-sig").strip():
        raise ValueError("answer.md is empty")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path)
    parser.add_argument("--stage", choices=("combined", "numeric", "function"), default="combined")
    args = parser.parse_args()
    try:
        check(args.submission, args.stage)
    except (OSError, ValueError, ZeroDivisionError, csv.Error) as error:
        parser.exit(1, f"Invalid submission: {error}\n")
    print("Submission format OK")
