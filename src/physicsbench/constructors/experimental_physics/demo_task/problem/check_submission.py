"""Check the experimental calibration submission layout."""
import argparse
import json
import math
from pathlib import Path

FIELDS = {"offset_mm", "stiffness_n_per_m", "stiffness_sd_n_per_m", "reduced_chi2"}


def check(submission: Path) -> None:
    results = json.loads((submission / "results.json").read_text(encoding="utf-8"))
    if not isinstance(results, dict) or results.keys() != FIELDS:
        raise ValueError("results.json must contain the four prescribed fields")
    if any(type(value) not in (float, int) or not math.isfinite(value) for value in results.values()):
        raise ValueError("All results must be finite numbers")
    if results["stiffness_n_per_m"] <= 0 or results["stiffness_sd_n_per_m"] <= 0 or results["reduced_chi2"] < 0:
        raise ValueError("Stiffness and uncertainty must be positive, and reduced chi-square nonnegative")
    if not (submission / "report.md").read_text(encoding="utf-8").strip():
        raise ValueError("report.md must explain the fit")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path)
    try:
        check(parser.parse_args().submission)
    except (OSError, ValueError, OverflowError) as error:
        parser.exit(1, f"{error}\n")
