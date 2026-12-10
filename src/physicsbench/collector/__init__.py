"""Source-specific research intake."""
from ..core import ResearchMetadata
from .arxiv_collector import ArxivCollector
from .base_collector import BaseCollector
from .codex_collector import CodexCollector
from .left_to_solve_collector import LeftToSolveCollector
from .local_collector import LocalCollector
from .unsolved_science_collector import UnsolvedScienceCollector

COLLECTORS = {
    "arxiv": ArxivCollector,
    "left-to-solve": LeftToSolveCollector,
    "unsolved-science": UnsolvedScienceCollector,
    "codex": CodexCollector,
    "local": LocalCollector,
}

__all__ = [
    "ResearchMetadata", "BaseCollector", "ArxivCollector", "LeftToSolveCollector",
    "UnsolvedScienceCollector", "CodexCollector", "LocalCollector", "COLLECTORS",
]
