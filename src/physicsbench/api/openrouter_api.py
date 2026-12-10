"""Text chat through the OpenRouter API."""
from ..model import DEFAULT_BASE, Provider
from .base_api import BaseAPI


class OpenRouterAPI(BaseAPI):
    def __init__(self, model: str):
        self._provider = Provider(model, DEFAULT_BASE, "OPENROUTER_API_KEY")

    def chat(self, message: list[dict[str, str | list[dict]]], *, timeout: float = 120) -> str:
        return self._provider.chat(message, timeout=timeout)
