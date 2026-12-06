"""Regression coverage for the Codex fetcher's research and result contract."""
import json
import subprocess
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from physicsbench.core.article import ArticleMetadata
from physicsbench.fetchers import CodexFetcher

ARTICLE = {
    "title": "An example result",
    "published_on": "2026-12-02",
    "url": "https://EXAMPLE.org/paper",
    "status": "preprint",
    "summary": "A short description of the result.",
    "proof_url": "",
    "authors": ["A. Author"],
    "tags": ["fluid dynamics"],
}
SEARCH = {"type": "item.completed", "item": {"type": "web_search"}}


class CodexFetcherTests(unittest.TestCase):
    def test_initial_prompt_and_structured_result(self):
        request = "Find recent results in fluid mechanics."

        def fake_exec(command, *, cwd, input, timeout, **options):
            self.assertEqual(command[:5], ["codex", "--search", "-a", "never", "exec"])
            self.assertEqual(command[-1], "-")
            self.assertEqual(timeout, 8)
            self.assertTrue(input.startswith(request + "\n\n"))
            self.assertIn("Before returning, check", input)
            self.assertIn("YYYY-MM-DD", input)
            self.assertIn("up to 2", input)
            schema = Path(command[command.index("--output-schema") + 1])
            self.assertEqual(schema.parent, cwd)
            self.assertIn("articles", json.loads(schema.read_text())["properties"])
            output = Path(command[command.index("--output-last-message") + 1])
            output.write_text(json.dumps({"articles": [ARTICLE, {**ARTICLE, "url": ARTICLE["url"] + "#section"}]}))
            return subprocess.CompletedProcess(command, 0, json.dumps(SEARCH), "")

        with patch("physicsbench.fetchers.codex.subprocess.run", side_effect=fake_exec):
            rows = CodexFetcher(prompt=request, limit=2, timeout=8).fetch()
        self.assertEqual(len(rows), 1)
        self.assertIsInstance(rows[0], ArticleMetadata)
        self.assertEqual(rows[0].source, "codex")
        self.assertEqual(rows[0].published_on, date(2026, 12, 2))
        self.assertEqual(rows[0].url, "https://example.org/paper")
        self.assertEqual(rows[0].authors, ("A. Author",))

    def test_requires_search_and_rejects_invalid_metadata(self):
        fetcher = CodexFetcher(prompt="Find recent results")
        with patch("physicsbench.fetchers.codex.subprocess.run",
                   return_value=subprocess.CompletedProcess("codex", 0, "", "")):
            with self.assertRaisesRegex(ValueError, "did not complete a live web search"):
                fetcher.fetch()
        for field, value in [("published_on", "2026-02-30"), ("url", "paper"), ("authors", "A. Author")]:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "Invalid Codex article 1"):
                fetcher.parse(json.dumps({"articles": [{**ARTICLE, field: value}]}))
        self.assertEqual(fetcher.parse('{"articles": []}'), [])
