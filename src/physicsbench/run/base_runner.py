"""Public interface for running a constructed task."""

import argparse
from abc import ABC, abstractmethod
from pathlib import Path

from ..core import TaskPath


class BaseRunner(ABC):
    @staticmethod
    @abstractmethod
    def get_parser() -> argparse.ArgumentParser:
        """Describe the runner's command-line options."""

    @abstractmethod
    def run(self, task: TaskPath) -> tuple[TaskPath, Path]:
        """Return the task and its archived run directory."""
