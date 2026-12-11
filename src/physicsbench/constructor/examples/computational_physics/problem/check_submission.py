"""Check the submission format using only the public schema."""
import argparse
import csv
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read_evidence(path, table):
    rows = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != table["columns"]:
            raise ValueError(f"{path.name}: incorrect columns")
        for row in reader:
            if None in row or any(not (value or "").strip() for value in row.values()):
                raise ValueError(f"{path.name}: incomplete or extra field")
            key = tuple(row[name].strip() for name in table["keys"])
            value = float(row["value"])
            if key in rows or not math.isfinite(value):
                raise ValueError(f"{path.name}: duplicate key or invalid value {key}")
            rows[key] = value
    if not rows:
        raise ValueError(f"{path.name}: empty table")
    return rows


def check(folder):
    schema = json.loads((HERE / "submission_schema.json").read_text())
    for name in schema["required_files"]:
        path = folder / name
        if not path.is_file() or not path.read_text(encoding="utf-8-sig").strip():
            raise ValueError(f"missing or empty: {name}")
    for name, table in schema["tables"].items():
        read_evidence(folder / name, table)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        check(args.folder)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"CHECK FAILED: {error}\n")
    print("CHECK PASSED")
