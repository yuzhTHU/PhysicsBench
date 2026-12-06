"""Fetch machine-checked physics solutions from Unsolved Science."""
import json
from argparse import ArgumentParser
from collections.abc import Iterator
from datetime import date

from ..core.article import ArticleMetadata
from ._solutions import recent_solutions, solution_id
from .base import RecentFetcher, recent_parser

# The GitHub project generates this verified catalogue on deployment.
UNSOLVED = "https://www.unsolvedscience.org/data/verified.json"


class UnsolvedScienceFetcher(RecentFetcher):
    @staticmethod
    def get_parser() -> ArgumentParser:
        return recent_parser()

    def fetch(self) -> list[ArticleMetadata]:
        return self.parse(json.loads(self.read(UNSOLVED)))

    def parse(self, payload: dict) -> list[ArticleMetadata]:
        rows = payload["entries"]
        if not isinstance(rows, list):
            raise ValueError("Unexpected Unsolved Science feed shape")
        return recent_solutions(self._articles(rows), self.start, self.end, self.limit)

    @staticmethod
    def _articles(rows: list[dict]) -> Iterator[ArticleMetadata]:
        for row in rows:
            if (row.get("field") != "Physics & Astronomy" or row.get("contribution_type") != "solution"
                    or row.get("evidence_level") != "machine_checked_solution"
                    or row.get("novelty_class") in {"known", "known_result", "formalization"}):
                continue
            when, url = row["date"], row["submission_url"]
            if not when or not url:
                continue
            yield ArticleMetadata(
                id=solution_id("unsolved", row["problem_id"], url), source="unsolved", title=row["title"],
                published_on=date.fromisoformat(when), url=url, status="machine_checked_solution",
                tags=(row["subfield"], row.get("statement_review") or "unreviewed"), summary=row.get("summary") or "",
                problem_id=row["problem_id"], proof_url=row.get("proof_url"),
            )
