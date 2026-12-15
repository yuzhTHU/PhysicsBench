"""Run Codex on a public problem and print the archived run directory."""

import sys
from pathlib import Path

from ..core import TaskPath
from ..run import CodexRunner
from ._streams import read_paths


def register(commands):
    parser = commands.add_parser("run", help=__doc__)
    runners = parser.add_subparsers(dest="runner", required=True)
    codex = runners.add_parser("codex", parents=[CodexRunner.get_parser()])
    codex.add_argument("-i", "--input", type=Path, metavar="TASK", help="Task directory (default: one path per stdin line)")


def run(runner: str, input: Path | None, output: Path | None = None, **options) -> None:
    if runner != "codex":
        raise ValueError(f"Unsupported runner: {runner}")
    paths = read_paths(sys.stdin) if input is None or input == Path("-") else (input,)
    for index, path in enumerate(paths, 1):
        destination = output
        if output is not None and index > 1:
            destination = output.with_name(f"{output.name}-{index}")
        _, archived_run = CodexRunner(output=destination, **options).run(TaskPath(path))
        print(archived_run, flush=True)
