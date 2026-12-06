"""Fetch solved whole open problems from Left to Solve."""
import json
import re
from argparse import ArgumentParser
from collections.abc import Iterator
from datetime import date

from ..core.article import ArticleMetadata
from ._solutions import recent_solutions, solution_id
from .base import RecentFetcher, recent_parser

LEFT = "https://lefttosolve.com/api/solved"
CROSSOVER = re.compile(
    r"\b(quantum|ising|percolation|brownian|random walks?|self[- ]avoiding walks?|statistical mechanics|"
    r"thermodynamics|spin (?:chain|glass)|hydrodynamics|schr[oö]dinger|turbulence|hydrogen spectrum)\b",
    re.I,
)


class LeftToSolveFetcher(RecentFetcher):
    @staticmethod
    def get_parser() -> ArgumentParser:
        return recent_parser()

    def fetch(self) -> list[ArticleMetadata]:
        return self.parse(json.loads(self.read(LEFT)))

    def parse(self, payload: dict) -> list[ArticleMetadata]:
        rows = payload["solved"]
        if not isinstance(rows, list):
            raise ValueError("Unexpected Left to Solve feed shape")
        return recent_solutions(self._articles(rows), self.start, self.end, self.limit)

    @staticmethod
    def _articles(rows: list[dict]) -> Iterator[ArticleMetadata]:
        for row in rows:
            title = row["title"] or ""
            if row.get("outcome") != "open" or row.get("step") or not CROSSOVER.search(title):
                continue
            when, url = row["created_at"], row["pr_url"]
            if not when or not url:
                continue
            yield ArticleMetadata(
                id=solution_id("lefttosolve", row["problem_id"], url), source="lefttosolve", title=title,
                published_on=date.fromisoformat(when[:10]), url=url, status="open_solved",
                tags=("math-physics candidate",), summary=row.get("polarity") or "",
                problem_id=row["problem_id"], proof_url=row.get("proof_url"),
            )
