"""Score the four numeric outputs against the hidden calibration reference."""
import argparse
import json
from math import isclose
from pathlib import Path

CRITERIA = {
    "offset_mm": (20, 1e-6),
    "stiffness_n_per_m": (25, 1e-4),
    "stiffness_sd_n_per_m": (15, 1e-4),
    "reduced_chi2": (10, 1e-6),
}


def score(submission: Path) -> dict:
    reference = Path(__file__).parent / "reference/results.json"
    expected = json.loads(reference.read_text(encoding="utf-8"))
    received = json.loads((submission / "results.json").read_text(encoding="utf-8"))
    items = []
    for field, (maximum, tolerance) in CRITERIA.items():
        value = received.get(field)
        passed = type(value) in (int, float) and isclose(value, expected[field], rel_tol=0, abs_tol=tolerance)
        items.append({
            "id": field, "max": maximum, "score": maximum if passed else 0,
            "reason": "within tolerance" if passed else "missing or outside tolerance",
        })
    return {
        "objective": items,
        "objective_total": sum(item["score"] for item in items),
        "objective_max": sum(item["max"] for item in items),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    args.report.write_text(json.dumps(score(args.submission), indent=2) + "\n", encoding="utf-8")
