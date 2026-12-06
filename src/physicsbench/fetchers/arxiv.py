"""Fetch recent arXiv preprints through the Atom API."""
import re
import time
from argparse import ArgumentParser
from collections.abc import Callable, Sequence
from datetime import date
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

from ..core.article import ArticleMetadata
from ._http import get
from .base import DEFAULT_LIMIT, RecentFetcher, recent_parser

ARXIV = "https://export.arxiv.org/api/query"
CATEGORIES = {
    "cond-mat.mtrl-sci": "D1", "quant-ph": "D2", "hep-ph": "D3", "astro-ph.SR": "D4",
    "physics.plasm-ph": "D5", "cond-mat.stat-mech": "D6", "physics.flu-dyn": "D7",
    "physics.optics": "D8", "cond-mat.soft": "D9",
}
ATOM = {"a": "http://www.w3.org/2005/Atom"}


class ArxivFetcher(RecentFetcher):
    def __init__(
        self,
        *,
        start: date | None = None,
        as_of: date | None = None,
        limit: int = DEFAULT_LIMIT,
        categories: Sequence[str] | None = None,
        read: Callable[[str], bytes] = get,
    ):
        super().__init__(start=start, as_of=as_of, limit=limit, read=read)
        self.categories = tuple(CATEGORIES if categories is None else categories)
        if not self.categories or any(not re.fullmatch(r"[A-Za-z0-9.*-]+", category) for category in self.categories):
            raise ValueError("Expected at least one valid arXiv category")

    @staticmethod
    def get_parser() -> ArgumentParser:
        parser = recent_parser()
        parser.add_argument(
            "--category", dest="categories", action="append",
            help="Repeat to choose arXiv categories (default: the nine PhysicsBench categories)",
        )
        return parser

    def fetch(self) -> list[ArticleMetadata]:
        categories = " OR ".join("cat:" + category for category in self.categories)
        window = f"{self.start:%Y%m%d}0000 TO {self.end:%Y%m%d}2359"
        query = f"({categories}) AND submittedDate:[{window}]"
        results: dict[str, ArticleMetadata] = {}
        offset = 0
        while len(results) < self.limit:
            size = min(100, self.limit - len(results))
            params = dict(search_query=query, sortBy="submittedDate", sortOrder="descending",
                          start=offset, max_results=size)
            feed = ET.fromstring(self.read(ARXIV + "?" + urlencode(params)))
            if feed.tag != "{http://www.w3.org/2005/Atom}feed":
                raise ValueError("Expected an arXiv Atom feed")
            entries = feed.findall("a:entry", ATOM)
            for item in entries:
                url = item.findtext("a:id", default="", namespaces=ATOM)
                if "/abs/" not in url:
                    raise ValueError("arXiv returned an error entry")
                published_on = date.fromisoformat(item.findtext("a:published", default="", namespaces=ATOM)[:10])
                if not self.start <= published_on <= self.end:
                    continue
                version = url.rsplit("/abs/", 1)[1]
                key = "arxiv:" + re.sub(r"v[0-9]+$", "", version)
                tags = tuple(el.attrib["term"] for el in item.findall("a:category[@term]", ATOM))
                authors = tuple(el.text for el in item.findall("a:author/a:name", ATOM) if el.text)
                results.setdefault(key, ArticleMetadata(
                    id=key, source="arxiv", published_on=published_on, status="preprint",
                    title=" ".join(item.findtext("a:title", default="", namespaces=ATOM).split()),
                    url="https://arxiv.org/abs/" + version, version=version, tags=tags, authors=authors,
                    domain=next((CATEGORIES[tag] for tag in tags if tag in CATEGORIES), ""),
                    summary=" ".join(item.findtext("a:summary", default="", namespaces=ATOM).split()),
                ))
            if len(entries) < size or len(results) >= self.limit:
                break
            offset += len(entries)
            time.sleep(3)
        return list(results.values())[:self.limit]
