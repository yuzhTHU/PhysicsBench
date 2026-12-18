"""Grade an archived run and report rubric scores with provenance."""

import sys
from pathlib import Path

from ..core import TaskPath
from ..grade import BaseGrader
from ..store import read_json, write_json
from ._streams import read_paths, write_rows


def register(commands):
    parser = commands.add_parser("grade", parents=[BaseGrader.get_parser()], help=__doc__)
    parser.add_argument("-i", "--input", type=Path, nargs="+", metavar="PATH",
                        help="Task and run directories, or one recorded run directory (default: one run path per stdin line)")
    parser.add_argument("-o", "--output", type=Path, metavar="JSON",
                        help="Write scores to a JSON file, or JSON Lines for streamed input (default: stdout)")


def run(input: list[Path] | None, output: Path | None, **options) -> None:
    grader = BaseGrader(**options)
    if input is None or input == [Path("-")]:
        write_rows((grader.grade_report(_task_for_run(path), path) for path in read_paths(sys.stdin)), output)
        return
    if len(input) == 1:
        run_path, = input
        task_path = _task_for_run(run_path)
    elif len(input) == 2:
        task_path, run_path = input
    else:
        raise ValueError("Expected TASK RUN, or a recorded RUN containing run.json")
    result = grader.grade_report(TaskPath(task_path), run_path)
    if output is None or output == Path("-"):
        write_rows([result])
    else:
        write_json(output, result)


def _task_for_run(run: Path) -> TaskPath:
    metadata = run / "metadata.json"
    return TaskPath(read_json(metadata if metadata.is_file() else run / "run.json")["task_path"])
