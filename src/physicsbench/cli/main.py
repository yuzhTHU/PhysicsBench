"""Command-line interface for the PhysicsBench pipeline."""
import argparse
import os
import subprocess
import sys
from collections.abc import Sequence
from xml.etree.ElementTree import ParseError

from . import analysis, collect, construct, datasets, grade, run


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="physics-bench")
    commands = parser.add_subparsers(dest="command", required=True)
    collect.register(commands)
    construct.register(commands)
    datasets.register(commands)
    run.register(commands)
    grade.register(commands)
    analysis.register(commands)
    options = vars(parser.parse_args(argv))
    command = options.pop("command")
    try:
        if command == "collect":
            source, output = options.pop("source"), options.pop("output")
            collect.run(source, output, options)
        elif command == "datasets":
            datasets.run(**options)
        elif command == "construct":
            construct.run(**options)
        elif command == "run":
            run.run(**options)
        elif command == "grade":
            grade.run(**options)
        else:
            analysis.run(**options)
    except BrokenPipeError:
        with open(os.devnull, "w") as sink:
            os.dup2(sink.fileno(), sys.stdout.fileno())
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, ParseError, subprocess.SubprocessError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
