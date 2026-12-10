"""Common interface for text conversations with an LLM."""
from abc import ABC, abstractmethod


class BaseAPI(ABC):
    @abstractmethod
    def chat(self, message: list[dict[str, str | list[dict]]], *, timeout: float = 120) -> str:
        """Send an ordered list of role/content messages and return the assistant's text."""
