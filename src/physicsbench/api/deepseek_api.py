"""Text chat through the DeepSeek API."""
from ..model import Provider
from .base_api import BaseAPI


class DeepseekAPI(BaseAPI):
    def __init__(self, model: str):
        self._provider = Provider(model, "https://api.deepseek.com", "DEEPSEEK_API_KEY")

    def chat(self, message: list[dict[str, str | list[dict]]], *, timeout: float = 120) -> str:
        return self._provider.chat(message, timeout=timeout)
