"""Read-only fetchers for supported sources."""
from .arxiv import ArxivFetcher
from .codex import CodexFetcher
from .left_to_solve import LeftToSolveFetcher
from .manual import ManualDocumentFetcher
from .unsolved_science import UnsolvedScienceFetcher

FETCHERS = {
    "arxiv": ArxivFetcher,
    "codex": CodexFetcher,
    "lefttosolve": LeftToSolveFetcher,
    "unsolved": UnsolvedScienceFetcher,
    "manual": ManualDocumentFetcher,
}
