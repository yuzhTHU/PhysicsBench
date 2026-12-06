"""JSON Lines input and output for the standalone pipeline commands."""
import json
import sys
from collections.abc import Iterable, Iterator
from pathlib import Path

from ..core.article import ArticleMetadata
from ..store import write_file


def read_articles(lines: Iterable[str]) -> Iterator[ArticleMetadata]:
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError("expected an article JSON object")
            article = ArticleMetadata.from_dict(record)
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(f"input line {number}: {error}") from error
        yield article


def write_jsonl(records: Iterable[dict], output: Path | None) -> None:
    lines = (json.dumps(record, ensure_ascii=False, allow_nan=False) + "\n" for record in records)
    if output is None:
        sys.stdout.writelines(lines)
    else:
        write_file(output, "".join(lines))
