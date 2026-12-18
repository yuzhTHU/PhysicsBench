"""Read complete metadata objects as soon as they arrive, including pretty-printed JSON."""
import json
import sys
from collections.abc import Iterable, Iterator
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path
from typing import TextIO

from ..core import ResearchMetadata


def open_input(path: Path | None) -> AbstractContextManager[TextIO]:
    if path is None or path == Path("-"):
        return nullcontext(sys.stdin)
    return path.open(encoding="utf-8")


def read_objects(lines: Iterable[str], *, description: str = "a JSON object") -> Iterator[tuple[int, dict]]:
    pending = ""
    start = 0
    for number, line in enumerate(lines, 1):
        if not pending:
            if not line.strip():
                continue
            start = number
        pending += line
        try:
            fields = json.loads(pending)
        except json.JSONDecodeError as error:
            if error.pos < len(pending.rstrip()):
                raise ValueError(f"input line {start}: {error.msg}") from error
            continue
        if not isinstance(fields, dict):
            raise ValueError(f"input line {start}: expected {description}")
        yield start, fields
        pending = ""
    if pending.strip():
        raise ValueError(f"input starting on line {start}: invalid or incomplete JSON")


def read_articles(lines: Iterable[str]) -> Iterator[ResearchMetadata]:
    for start, fields in read_objects(lines, description="a metadata object"):
        try:
            yield ResearchMetadata.from_dict(fields)
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"input line {start}: {error}") from error
