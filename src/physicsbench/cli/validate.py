"""Validate a task directory and return a decision as JSON."""

import sys
from pathlib import Path

from ..core import TaskPath
from ..store import write_json
from ..validator import BaseValidator
from ._streams import read_paths, write_rows


def register(commands):
    parser = commands.add_parser("validate", help=__doc__,
                                 parents=[BaseValidator.get_parser(output_flags=("--validation-root",))])
    parser.add_argument("-i", "--input", type=Path, metavar="TASK", help="Task directory (default: one path per stdin line)")
    parser.add_argument("-o", "--output", dest="result_file", type=Path, metavar="JSON",
                        help="Write a decision to a JSON file, or JSON Lines for streamed input (default: stdout)")


def run(input: Path | None, result_file: Path | None, **options) -> None:
    validator = BaseValidator(**options)
    if input is None or input == Path("-"):
        write_rows((_decision(validator, path) for path in read_paths(sys.stdin)), result_file)
        return
    payload = _decision(validator, input)
    if result_file is None or result_file == Path("-"):
        write_rows([payload])
    else:
        write_json(result_file, payload)


def _decision(validator: BaseValidator, path: Path) -> dict:
    result = validator.validate(TaskPath(path))
    return {**result, "run_dir": str(result["run_dir"])}
