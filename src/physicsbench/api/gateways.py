"""Inference over an explicitly configured OpenAI-compatible API."""

import json
import os
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, build_opener

from ..model import Provider, parse_answer
from .base_api import BaseAPI


PROVIDER_HELP = "Provider label for run records (default: PHYSICS_BENCH_PROVIDER)"
_DEFAULT_KEY_ENV = "PHYSICS_BENCH_API_KEY"


def agent_environment(overrides: dict | None = None) -> dict:
    environment = {**os.environ, **(overrides or {})}
    secret_names = {_DEFAULT_KEY_ENV, "OPENAI_API_KEY", "OPENROUTER_API_KEY", "DEEPSEEK_API_KEY",
                    os.environ.get("PHYSICS_BENCH_KEY_ENV", _DEFAULT_KEY_ENV)}
    return {key: value for key, value in environment.items() if key not in secret_names}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


class GatewayRoute(Provider):
    """Send each inference request to the API selected by the caller."""

    def __init__(self, provider: str | None = None, model: str | None = None, *, vision: bool = False):
        base = os.environ.get("PHYSICS_BENCH_API_BASE")
        if not base:
            raise ValueError("Set PHYSICS_BENCH_API_BASE to your inference gateway's OpenAI-compatible API base URL")
        if model is None and vision:
            model = os.environ.get("PHYSICS_BENCH_VISION_MODEL")
        model = model or os.environ.get("PHYSICS_BENCH_MODEL")
        if not model:
            raise ValueError("Set PHYSICS_BENCH_MODEL or pass --model")
        key_env = os.environ.get("PHYSICS_BENCH_KEY_ENV", _DEFAULT_KEY_ENV)
        if key_env and not os.environ.get(key_env):
            raise ValueError(f"Set {key_env} or set PHYSICS_BENCH_KEY_ENV to an empty value for a keyless gateway")
        super().__init__(model, base, key_env, opener=build_opener(_NoRedirect()).open)
        self.provider = provider or os.environ.get("PHYSICS_BENCH_PROVIDER") or "openai-compatible"

    def request(self, endpoint: str, data: dict, timeout: float = 120):
        payload = dict(data)
        if endpoint == "responses":
            payload["store"] = False
            if (self.model.startswith("deepseek-")
                    and (payload.get("reasoning") or {}).get("effort") in {"xhigh", "max", "ultra"}):
                payload["reasoning"] = {**payload["reasoning"], "effort": "high"}
        return super().request(endpoint, payload, timeout)


class GatewayAPI(BaseAPI):
    def __init__(self, model: str | None = None, *, provider: str | None = None, vision: bool = False):
        self.route = GatewayRoute(provider, model, vision=vision)

    def _complete(self, data: dict, timeout: float) -> tuple[str, dict]:
        try:
            with self.route.request("chat/completions", data, timeout) as response:
                answer = json.load(response)
        except HTTPError as error:
            error.close()
            raise ValueError(f"{self.route.provider} chat returned HTTP {error.code}") from error
        try:
            choice = answer["choices"][0]
            content = choice["message"]["content"]
        except (KeyError, TypeError, IndexError) as error:
            raise ValueError("Inference gateway returned no chat completion") from error
        if choice.get("finish_reason") == "length" or not isinstance(content, str) or not content.strip():
            reason = choice.get("finish_reason", "unknown")
            raise ValueError(f"{self.route.provider} returned truncated or empty text (finish reason: {reason})")
        return content, {"provider": self.route.provider, "model": self.route.model,
                         "token_usage": answer.get("usage")}

    def chat(self, message: list[dict], *, timeout: float = 120) -> str:
        request = {"messages": message, "max_tokens": 8192}
        if self.route.model.startswith("deepseek-"):
            request["thinking"] = {"type": "disabled"}
        return self._complete(request, timeout)[0]

    def chat_json(self, instructions: str, material: dict, *, timeout: float,
                  max_tokens: int = 16384, reasoning_effort: str = "low") -> tuple[dict, dict]:
        request = {
            "messages": [{"role": "system", "content": instructions + "\nReturn one JSON object."},
                         {"role": "user", "content": json.dumps(material, ensure_ascii=False)}],
            "response_format": {"type": "json_object"}, "max_tokens": max_tokens,
        }
        if self.route.model.startswith("deepseek-"):
            request["thinking"] = {"type": "disabled" if reasoning_effort == "low" else "enabled"}
            if reasoning_effort != "low":
                request["reasoning_effort"] = "max" if reasoning_effort in {"max", "ultra"} else "high"
        content, usage = self._complete(request, timeout)
        usage["reasoning_effort"] = reasoning_effort
        answer = parse_answer(content)
        if not isinstance(answer, dict):
            raise ValueError("Expected a JSON object from the inference gateway")
        return answer, usage
