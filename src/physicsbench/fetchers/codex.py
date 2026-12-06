"""Find physics results through a live Codex CLI research session."""
import hashlib
import json
import subprocess
import tempfile
from argparse import ArgumentParser
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from ..core.article import ArticleMetadata
from .base import BaseFetcher

DEFAULT_LIMIT = 10
DEFAULT_TIMEOUT = 180

_TEXT_FIELDS = ("title", "published_on", "url", "status", "summary", "proof_url")
_LIST_FIELDS = ("tags", "authors")
_FIELDS = (*_TEXT_FIELDS, *_LIST_FIELDS)
_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["articles"],
    "properties": {
        "articles": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": list(_FIELDS),
                "properties": {
                    **{field: {"type": "string"} for field in _TEXT_FIELDS},
                    **{field: {"type": "array", "items": {"type": "string"}} for field in _LIST_FIELDS},
                },
            },
        },
    },
}


class CodexFetcher(BaseFetcher):
    def __init__(
        self, *, prompt: str, limit: int = DEFAULT_LIMIT, timeout: int = DEFAULT_TIMEOUT, model: str | None = None,
    ):
        if not prompt.strip():
            raise ValueError("--prompt must not be empty")
        if limit < 1 or timeout < 1:
            raise ValueError("--limit and --timeout must be positive")
        self.prompt = prompt
        self.limit = limit
        self.timeout = timeout
        self.model = model

    @staticmethod
    def get_parser() -> ArgumentParser:
        parser = ArgumentParser(add_help=False)
        parser.add_argument("--prompt", required=True, help="Research request for Codex")
        parser.add_argument("--limit", type=int, default=DEFAULT_LIMIT, help="Maximum number of results")
        parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="Wall-clock budget in seconds")
        parser.add_argument("--model", help="Codex model override")
        return parser

    def fetch(self) -> list[ArticleMetadata]:
        today = datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
        guide = (Path(__file__).resolve().parents[1] / "guides/fetch.md").read_text(encoding="utf-8")
        prompt = (
            f"{self.prompt}\n\n---\n"
            + guide.format(today=today, limit=self.limit)
            + "\nJSON Schema:\n"
            + json.dumps(_SCHEMA, indent=2)
        )
        with tempfile.TemporaryDirectory(prefix="physicsbench-codex-") as directory:
            workspace = Path(directory)
            schema = workspace / "schema.json"
            message = workspace / "response.json"
            schema.write_text(json.dumps(_SCHEMA), encoding="utf-8")
            command = [
                "codex", "--search", "-a", "never", "exec",
                "--ignore-user-config", "--ephemeral", "--skip-git-repo-check", "--sandbox", "read-only",
                "--disable", "shell_tool", "--disable", "unified_exec",
                "--disable", "apps", "--disable", "browser_use",
                "--json", "--output-schema", str(schema), "--output-last-message", str(message),
            ]
            if self.model:
                command.extend(["--model", self.model])
            try:
                result = subprocess.run(
                    [*command, "-"], cwd=workspace, input=prompt, capture_output=True,
                    encoding="utf-8", errors="replace", timeout=self.timeout,
                )
            except FileNotFoundError as error:
                raise ValueError("Codex CLI executable 'codex' was not found on PATH") from error
            except subprocess.TimeoutExpired as error:
                raise ValueError(f"codex exec timed out after {self.timeout} seconds") from error

            events = [json.loads(line) for line in result.stdout.splitlines() if line.strip()]
            failed = next((event for event in events if event.get("type") == "turn.failed"), None)
            if result.returncode or failed:
                detail = (failed or {}).get("error", {}).get("message")
                if not detail:
                    detail = next(iter(reversed(result.stderr.strip().splitlines())), "no diagnostic")
                raise ValueError(f"codex exec failed: {detail}")
            if not any(event.get("type") == "item.completed" and event.get("item", {}).get("type") == "web_search"
                       for event in events):
                raise ValueError("codex exec did not complete a live web search")
            if not message.is_file():
                raise ValueError("codex exec did not write a structured final message")
            return self.parse(message.read_text(encoding="utf-8"))

    def parse(self, text: str) -> list[ArticleMetadata]:
        payload = json.loads(text)
        if not isinstance(payload, dict) or set(payload) != {"articles"} or not isinstance(payload["articles"], list):
            raise ValueError("Expected a JSON object with one 'articles' array")
        if len(payload["articles"]) > self.limit:
            raise ValueError(f"Codex returned more than {self.limit} articles")

        articles = {}
        for index, row in enumerate(payload["articles"], start=1):
            try:
                article = _article(row)
            except ValueError as error:
                raise ValueError(f"Invalid Codex article {index}: {error}") from error
            articles.setdefault(article.id, article)
        return list(articles.values())


def _canonical_url(value: str) -> str:
    parts = urlsplit(value)
    if (parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None
            or any(char.isspace() or ord(char) < 32 for char in value)):
        raise ValueError("expected an absolute HTTP(S) URL")
    return parts._replace(netloc=parts.netloc.lower(), fragment="").geturl()


def _article(row: object) -> ArticleMetadata:
    if not isinstance(row, dict) or set(row) != set(_FIELDS):
        raise ValueError("fields do not match the article schema")
    for field in _TEXT_FIELDS:
        if not isinstance(row[field], str):
            raise ValueError(f"{field} must be a string")
    for field in _LIST_FIELDS:
        if not isinstance(row[field], list) or any(not isinstance(value, str) for value in row[field]):
            raise ValueError(f"{field} must be an array of strings")

    published_on = date.fromisoformat(row["published_on"])
    if published_on.isoformat() != row["published_on"]:
        raise ValueError("published_on must use YYYY-MM-DD")
    title, status = row["title"].strip(), row["status"].strip()
    if not title or not status:
        raise ValueError("title and status must not be empty")
    url = _canonical_url(row["url"])
    digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
    return ArticleMetadata(
        id="codex:" + digest, source="codex", title=title, published_on=published_on, status=status,
        url=url, summary=row["summary"].strip(), authors=tuple(row["authors"]), tags=tuple(row["tags"]),
        proof_url=_canonical_url(row["proof_url"]) if row["proof_url"] else None,
    )
