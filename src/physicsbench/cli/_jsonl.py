"""JSON Lines input and output for the standalone pipeline commands."""
import json
import sys
from collections.abc import Iterable, Iterator
from contextlib import AbstractContextManager, nullcontext
from pathlib import Path
from typing import TextIO

from ..core.article import ArticleMetadata
from ..store import write_file


def open_input(path: Path | None) -> AbstractContextManager[TextIO]:
    if path is None or path == Path("-"):
        return nullcontext(sys.stdin)
    return path.open(encoding="utf-8")


def read_articles(lines: Iterable[str], *, skip_rejected: bool = False) -> Iterator[ArticleMetadata]:
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError("expected an article JSON object")
            decision = record.pop("decision", None)
            record.pop("reason", None)
            if decision not in (None, "保存", "不保存"):
                raise ValueError("expected a screening decision of 保存 or 不保存")
            article = ArticleMetadata.from_dict(record)
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"input line {number}: {error}") from error
        if not skip_rejected or decision != "不保存":
            yield article


def write_jsonl(records: Iterable[dict], output: Path | None) -> None:
    lines = (json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n" for record in records)
    if output is None:
        sys.stdout.writelines(lines)
    else:
        write_file(output, "".join(lines))
