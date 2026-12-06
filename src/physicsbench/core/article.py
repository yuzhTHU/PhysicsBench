"""Metadata exchanged between source fetchers and pipeline stages."""
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Literal, Self


@dataclass(frozen=True)
class ArticleMetadata:
    id: str
    source: str
    title: str
    published_on: date
    status: str
    url: str = ""
    summary: str = ""
    tags: tuple[str, ...] = ()
    authors: tuple[str, ...] = ()
    domain: str = ""
    visibility: Literal["public", "private"] = "public"
    version: str | None = None
    problem_id: str | None = None
    proof_url: str | None = None
    local_path: Path | None = None
    sha256: str | None = None

    def to_dict(self) -> dict:
        record = asdict(self)
        record["published_on"] = self.published_on.isoformat()
        if self.local_path is not None:
            record["local_path"] = str(self.local_path)
        return record

    @classmethod
    def from_dict(cls, record: dict) -> Self:
        values = dict(record)
        values["published_on"] = date.fromisoformat(values["published_on"])
        if values.get("local_path") is not None:
            values["local_path"] = Path(values["local_path"])
        for field in ("tags", "authors"):
            if field not in values:
                continue
            items = values[field]
            if not isinstance(items, (list, tuple)) or any(not isinstance(item, str) for item in items):
                raise ValueError(f"{field} must be an array of strings")
            values[field] = tuple(items)
        article = cls(**values)
        for field in ("id", "source", "title", "status", "summary", "url"):
            if not isinstance(getattr(article, field), str):
                raise ValueError(f"{field} must be a string")
        return article
