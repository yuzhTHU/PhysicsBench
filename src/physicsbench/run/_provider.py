"""Host-only authentication for the solver's Responses relay."""

import json
import os
from pathlib import Path
from urllib.request import HTTPRedirectHandler, Request, build_opener

from ..api.gateways import GatewayRoute
from ..model import DEFAULT_BASE, Provider
from ..store import read_json

DEFAULT_MODELS = {"chatgpt": "gpt-6.2-sol", "openrouter": "qwen/qwen3.6-flash"}
_CHATGPT_CODEX = "https://chatgpt.com/backend-api/codex/responses"


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


class ChatGPTProvider:
    def __init__(self, model: str):
        self.model = model
        self.auth_path = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex")) / "auth.json"
        self._credentials()

    def _credentials(self) -> dict:
        try:
            auth = read_json(self.auth_path)
            tokens = auth["tokens"]
            if (auth.get("auth_mode", "chatgpt") != "chatgpt"
                    or not isinstance(tokens["access_token"], str) or not tokens["access_token"]):
                raise ValueError("expected a ChatGPT session")
        except (OSError, TypeError, AttributeError, KeyError, ValueError) as error:
            raise ValueError("ChatGPT requires a file-backed Codex login. Run codex login or use --provider openrouter.") from error
        return tokens

    def request(self, endpoint: str, data: dict, timeout: float = 120):
        if endpoint != "responses":
            raise ValueError("The ChatGPT relay serves the Responses API only")
        tokens = self._credentials()
        headers = {"Authorization": "Bearer " + tokens["access_token"], "Content-Type": "application/json",
                   "Accept": "text/event-stream", "User-Agent": "PhysicsBench/0.1"}
        if tokens.get("account_id"):
            headers["ChatGPT-Account-ID"] = tokens["account_id"]
        payload = {**data, "model": self.model, "store": False}
        request = Request(_CHATGPT_CODEX, data=json.dumps(payload).encode(), headers=headers)
        return build_opener(_NoRedirect()).open(request, timeout=timeout)


class OpenRouterSolverProvider(Provider):
    def __init__(self, model: str):
        slug = model.lower()
        if (":online" in slug or "search" in slug or slug.startswith(("perplexity/", "openrouter/", "@preset/"))):
            raise ValueError("Choose a fixed OpenRouter model without built-in web search")
        super().__init__(model, DEFAULT_BASE, "OPENROUTER_API_KEY")

    def request(self, endpoint: str, data: dict, timeout: float = 120):
        if endpoint != "responses":
            raise ValueError("The OpenRouter solver relay serves the Responses API only")
        body = {**data, "model": self.model, "plugins": [{"id": "web", "enabled": False}]}
        headers = {"Authorization": "Bearer " + self.key, "Content-Type": "application/json",
                   "User-Agent": "PhysicsBench/0.1"}
        request = Request(f"{self.base}/responses", data=json.dumps(body).encode(), headers=headers)
        return build_opener(_NoRedirect()).open(request, timeout=timeout)


def make_provider(name: str | None, model: str | None):
    if name == "chatgpt":
        return ChatGPTProvider(model)
    if name == "openrouter":
        return OpenRouterSolverProvider(model)
    return GatewayRoute(name, model)
