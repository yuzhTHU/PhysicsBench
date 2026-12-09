"""Checks for the read-only metadata screening pipeline."""
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from physicsbench.api import BaseAPI
from physicsbench.cli import construct_task as task_cli
from physicsbench.cli import fetch, screen
from physicsbench.core.article import ArticleMetadata
from physicsbench.fetchers import ArxivFetcher
from physicsbench.screening import screen_articles


class ScreeningTests(unittest.TestCase):
    def setUp(self):
        self.articles = [
            ArticleMetadata(id=f"arxiv:{index}", source="arxiv", title=f"Article {index}",
                            published_on=date(2026, 12, 4), status="preprint", summary=f"Summary {index}")
            for index in (1, 2)
        ]

    def test_cli_screens_fetch_output_in_source_order(self):
        api = Mock(spec=BaseAPI)
        api.chat.return_value = json.dumps({"decisions": [
            {"id": "arxiv:2", "keep": False, "reason": "摘要未给出可检验结论"},
            {"id": "arxiv:1", "keep": True, "reason": "可复算给出的标度关系"},
        ]})
        client = Mock(return_value=api)
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "fetched.jsonl"
            with (patch.object(ArxivFetcher, "fetch", return_value=self.articles),
                  redirect_stdout(StringIO()) as fetch_stdout):
                self.assertEqual(fetch.main(["-o", str(source), "arxiv", "--limit", "2"]), 0)
            self.assertEqual(fetch_stdout.getvalue(), "")

            args = ["--model", "test/model", "-i", str(source)]
            with (patch.dict(screen.PROVIDERS, {"openrouter": client}),
                  patch("physicsbench.store.database", side_effect=AssertionError("unexpected catalogue access")),
                  redirect_stdout(StringIO()) as stdout):
                self.assertEqual(screen.main(args), 0)
            self.assertCountEqual(Path(tmp).iterdir(), [source])

        client.assert_called_once_with("test/model")
        api.chat.assert_called_once()
        sent = json.loads(api.chat.call_args.args[0][1]["content"])
        self.assertEqual([item["summary"] for item in sent], ["Summary 1", "Summary 2"])
        results = [json.loads(line) for line in stdout.getvalue().splitlines()]
        self.assertEqual([(row["id"], row["decision"]) for row in results],
                         [("arxiv:1", "保存"), ("arxiv:2", "不保存")])
        self.assertEqual(results[0]["reason"], "可复算给出的标度关系")

    def test_cli_defaults_connect_all_three_stages(self):
        api = Mock(spec=BaseAPI)
        api.chat.return_value = json.dumps({"decisions": [
            {"id": "arxiv:1", "keep": True, "reason": "可复算标度"},
            {"id": "arxiv:2", "keep": False, "reason": "缺少可检验结果"},
        ]})
        with (patch.object(ArxivFetcher, "fetch", return_value=self.articles),
              redirect_stdout(StringIO()) as fetched):
            self.assertEqual(fetch.main(["arxiv", "--limit", "2"]), 0)
        with (patch("sys.stdin", StringIO(fetched.getvalue())),
              patch.dict(screen.PROVIDERS, {"openrouter": Mock(return_value=api)}),
              redirect_stdout(StringIO()) as screened):
            self.assertEqual(screen.main(["--model", "test/model"]), 0)
        with (patch("sys.stdin", StringIO(screened.getvalue())),
              patch.object(task_cli, "create_task", return_value=Path("/tmp/work/arxiv-1")) as create,
              redirect_stdout(StringIO()) as output):
            self.assertEqual(task_cli.main(["-C", "/tmp/work", "--prompt", "复算标度"]), 0)
        self.assertEqual(create.call_args.args, (self.articles[0], "复算标度", Path("/tmp/work"), "arxiv-1"))
        self.assertEqual(output.getvalue(), "/tmp/work/arxiv-1\n")

    def test_cli_reads_stdin_and_writes_decisions_to_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / "screened.jsonl"
            api = Mock(spec=BaseAPI)
            api.chat.return_value = json.dumps({"decisions": [
                {"id": "arxiv:1", "keep": True, "reason": "可复算标度"},
            ]})
            source = StringIO(json.dumps(self.articles[0].to_dict()) + "\n")
            with (patch("sys.stdin", source),
                  patch.dict(screen.PROVIDERS, {"openrouter": Mock(return_value=api)}),
                  redirect_stdout(StringIO()) as stdout):
                self.assertEqual(screen.main(["--model", "test/model", "-i", "-", "-o", str(destination)]), 0)
            self.assertEqual(stdout.getvalue(), "")
            result = json.loads(destination.read_text(encoding="utf-8"))
            self.assertEqual((result["id"], result["decision"]), ("arxiv:1", "保存"))

    def test_cli_rejects_invalid_jsonl_from_default_stdin(self):
        api = Mock(spec=BaseAPI)
        with (patch("sys.stdin", StringIO("\n{}\n")),
              patch.dict(screen.PROVIDERS, {"openrouter": Mock(return_value=api)}),
              redirect_stderr(StringIO()) as stderr, self.assertRaises(SystemExit) as error):
            screen.main(["--model", "test/model"])
        self.assertEqual(error.exception.code, 1)
        self.assertIn("input line 2", stderr.getvalue())
        api.chat.assert_not_called()

    def test_rejects_model_output_with_missing_ids_or_non_boolean_labels(self):
        api = Mock(spec=BaseAPI)
        for rows, expected in (
            ([{"id": "arxiv:1", "keep": True, "reason": "复算标度"}], "缺少"),
            ([{"id": "arxiv:1", "keep": "false", "reason": "缺少结果"}], "布尔"),
            ([{"id": "some-other-paper", "keep": True, "reason": "复算标度"}], "未知"),
        ):
            with self.subTest(expected=expected):
                api.chat.return_value = json.dumps({"decisions": rows})
                decisions = screen_articles(self.articles, api)
                with self.assertRaisesRegex(ValueError, expected):
                    next(decisions)
