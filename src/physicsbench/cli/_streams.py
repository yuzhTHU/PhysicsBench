"""Line-oriented paths and JSON output for pipeline commands."""

import json
import sys
from collections.abc import Iterable, Iterator
from contextlib import ExitStack
from pathlib import Path


def read_paths(lines: Iterable[str]) -> Iterator[Path]:
    for line in lines:
        path = line.rstrip("\r\n")
        if path.strip():
            yield Path(path)


def write_rows(rows: Iterable, output: Path | None = None) -> None:
    """Flush each result as a JSON line after it has been produced."""
    with ExitStack() as resources:
        stream = sys.stdout if output is None or output == Path("-") else None
        for row in rows:
            if stream is None:
                output.parent.mkdir(parents=True, exist_ok=True)
                stream = resources.enter_context(output.open("w", encoding="utf-8"))
            print(json.dumps(row, ensure_ascii=False, allow_nan=False), file=stream, flush=True)
