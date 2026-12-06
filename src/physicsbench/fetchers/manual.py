"""Describe files supplied by hand, using the caller's publication date."""
import hashlib
from argparse import ArgumentParser
from collections.abc import Iterator, Sequence
from datetime import date
from pathlib import Path

from ..core.article import ArticleMetadata
from .base import BaseFetcher

FORMATS = {".md", ".txt", ".pdf", ".csv", ".json"}


class ManualDocumentFetcher(BaseFetcher):
    def __init__(
        self, *, files: Sequence[Path], published_on: date, title: str | None = None, public: bool = False,
    ):
        if not files:
            raise ValueError("Supply at least one document")
        if title is not None and len(files) != 1:
            raise ValueError("--title requires exactly one file")
        self.files = files
        self.published_on = published_on
        self.title = title
        self.public = public

    @staticmethod
    def get_parser() -> ArgumentParser:
        parser = ArgumentParser(add_help=False)
        parser.add_argument("files", metavar="FILE", nargs="+", type=Path)
        parser.add_argument("--date", dest="published_on", required=True, type=date.fromisoformat,
                            help="Date of the result for all supplied files")
        parser.add_argument("--title", help="Override the title for a single file")
        parser.add_argument("--public", action="store_true", help="Mark metadata as public (default: private)")
        return parser

    def fetch(self) -> Iterator[ArticleMetadata]:
        seen = set()
        for path in self.files:
            path = path.resolve(strict=True)
            if not path.is_file() or path.suffix.lower() not in FORMATS:
                raise ValueError("Expected a PDF, Markdown, text, CSV or JSON file")
            with path.open("rb") as file:
                digest = hashlib.file_digest(file, "sha256").hexdigest()
            if digest in seen:
                continue
            seen.add(digest)
            yield ArticleMetadata(
                id="manual:" + digest, source="manual", title=self.title or path.stem,
                published_on=self.published_on, status="provided",
                visibility="public" if self.public else "private", local_path=path, sha256=digest,
            )
