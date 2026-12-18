"""Check the submission format before scientific grading."""

import argparse
import json
from pathlib import Path


def check_submission(directory: Path) -> dict:
    report = directory / "submission.md"
    if report.is_symlink() or not report.is_file():
        return {"ready": False, "reason": "Missing submission.md"}
    try:
        ready = bool(report.read_text(encoding="utf-8").strip())
    except UnicodeDecodeError:
        return {"ready": False, "reason": "Expected UTF-8 in submission.md"}
    return {"ready": ready, "reason": "Ready for scientific grading" if ready else "submission.md is empty"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("submission", type=Path)
    args = parser.parse_args()
    print(json.dumps(check_submission(args.submission)))
