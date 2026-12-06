"""Shared identifiers and ordering for open-problem submissions."""
import hashlib
from collections.abc import Iterable
from datetime import date

from ..core.article import ArticleMetadata


def solution_id(source: str, problem_id: str, url: str) -> str:
    # Distinct formal submissions on the same problem can prove different statements.
    identifier = hashlib.sha256(url.encode()).hexdigest()[:12]
    return f"{source}:{problem_id}:{identifier}"


def recent_solutions(
    articles: Iterable[ArticleMetadata], start: date, end: date, limit: int,
) -> list[ArticleMetadata]:
    unique = {article.id: article for article in articles if start <= article.published_on <= end}
    return sorted(unique.values(), key=lambda article: (article.published_on, article.id), reverse=True)[:limit]
