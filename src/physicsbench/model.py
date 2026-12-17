"""Provider calls for optional triage/judging and the isolated solver relay."""
import json
import os
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

DEFAULT_BASE = "https://openrouter.ai/api/v1"


class Provider:
    def __init__(self, model, base, key_env, *, opener=None):
        self.model = model
        self.base = base.rstrip("/")
        url = urlsplit(base)
        if not (url.scheme == "https" or url.scheme == "http" and url.hostname in {"localhost", "127.0.0.1", "::1"}):
            raise ValueError("Use HTTPS for remote inference or HTTP on localhost")
        if url.username or url.password or url.query or url.fragment:
            raise ValueError("Credentials and query strings do not belong in --api-base")
        if key_env == "OPENROUTER_API_KEY" and url.hostname != "openrouter.ai":
            raise ValueError("Choose the matching --key-env when using a different provider")
        self.key = os.environ.get(key_env, "") if key_env else ""
        if key_env and not self.key:
            raise ValueError(f"Missing credential in {key_env}; for local keyless inference pass --key-env ''")
        self._opener = opener

    def request(self, endpoint, data, timeout=120):
        data = dict(data, model=self.model)
        hdr = {"Content-Type": "application/json", "User-Agent": "PhysicsBench/0.1"}
        if self.key:
            hdr["Authorization"] = "Bearer " + self.key
        if endpoint == "messages":
            hdr["anthropic-version"] = "2023-06-01"
            if self.key:
                hdr["x-api-key"] = self.key
        req = Request(f"{self.base}/{endpoint}", data=json.dumps(data).encode(), headers=hdr)
        return (self._opener or urlopen)(req, timeout=timeout)

    def _completion_text(self, request, timeout) -> str:
        try:
            with self.request("chat/completions", request, timeout) as response:
                answer = json.load(response)
        except HTTPError as err:
            err.close()
            raise ValueError(f"Inference provider returned HTTP {err.code}") from err
        try:
            return _final_text(answer["choices"][0]["message"]["content"])
        except (IndexError, KeyError, TypeError) as err:
            raise ValueError("Inference provider returned no chat completion") from err

    def chat(self, message: list[dict[str, str]], *, timeout: float = 120) -> str:
        return self._completion_text({"messages": message}, timeout)

    def chat_json(self, instruction, material, timeout=120):
        request = {"messages": [{"role": "system", "content": instruction},
                                {"role": "user", "content": json.dumps(material, ensure_ascii=False)}],
                   "response_format": {"type": "json_object"}, "max_tokens": 8192}
        result = parse_answer(self._completion_text(request, timeout))
        if not isinstance(result, dict):
            raise ValueError("Expected a JSON object from the model")
        return result


def _final_text(text) -> str:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Model returned no final text; check output budget or choose another model")
    return text


def parse_answer(text):
    text = _final_text(text).strip()
    if text.startswith("```") and text.endswith("```"):
        text = text.split("\n", 1)[1].rsplit("```", 1)[0]
    return json.loads(text)
