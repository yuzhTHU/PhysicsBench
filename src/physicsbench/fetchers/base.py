"""Interface for collecting article metadata without persisting it."""
from abc import ABC, abstractmethod
from argparse import ArgumentParser
from collections.abc import Callable, Iterable
from datetime import date, datetime
from zoneinfo import ZoneInfo

from ..core.article import ArticleMetadata
from ..core.dates import three_months_before
from ._http import get

DEFAULT_LIMIT = 36


class BaseFetcher(ABC):
    @abstractmethod
    def fetch(self) -> Iterable[ArticleMetadata]:
        """Return the metadata available for this fetcher's parameters."""

    @staticmethod
    @abstractmethod
    def get_parser() -> ArgumentParser:
        """Return the command-line options accepted by this fetcher's constructor."""


class RecentFetcher(BaseFetcher):
    """Share date-window and HTTP settings among the online fetchers."""

    def __init__(
        self,
        *,
        start: date | None = None,
        as_of: date | None = None,
        limit: int = DEFAULT_LIMIT,
        read: Callable[[str], bytes] = get,
    ):
        self.end = as_of or datetime.now(ZoneInfo("Asia/Shanghai")).date()
        self.start = start if start is not None else three_months_before(self.end)
        if self.start > self.end:
            raise ValueError("--start must be on or before --as-of")
        if limit < 1:
            raise ValueError("--limit must be positive")
        self.limit = limit
        self.read = read


def recent_parser() -> ArgumentParser:
    parser = ArgumentParser(add_help=False)
    parser.add_argument("--start", type=date.fromisoformat, help="Inclusive start date (default: three months before --as-of)")
    parser.add_argument("--as-of", type=date.fromisoformat, help="Inclusive end date (default: today in Asia/Shanghai)")
    parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="Maximum number of matching records (default: %(default)s)")
    return parser
