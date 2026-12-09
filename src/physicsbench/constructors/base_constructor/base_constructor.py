"""Common authoring workflow for discipline-specific task constructors."""
from abc import ABC, abstractmethod
from pathlib import Path

from ...core.article import ArticleMetadata
from ...task_creation import create_task


class BaseConstructor(ABC):
    @property
    @abstractmethod
    def prompt_path(self) -> Path:
        """Markdown instructions for authoring tasks in this discipline."""

    @property
    @abstractmethod
    def demo_task(self) -> Path:
        """A complete, validated task package that illustrates those instructions."""

    def construct(
        self, article: ArticleMetadata, prompt: str, workdir: Path, name: str, *,
        model: str | None = None, timeout: int = 900, check_timeout: int = 120,
    ) -> Path:
        return create_task(
            article, prompt, workdir, name, model=model, timeout=timeout, check_timeout=check_timeout,
            constructor_prompt=self.prompt_path.read_text(encoding="utf-8"), demo_task=self.demo_task,
        )
