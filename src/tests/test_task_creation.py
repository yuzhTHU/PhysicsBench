"""Tests for publishing verified Codex-authored task directories."""
import json
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from physicsbench.cli import construct_task as task_cli
from physicsbench.constructors import ExperimentalPhysicsConstructor
from physicsbench.core.article import ArticleMetadata
from physicsbench.task_creation import MAX_PROBLEM_BYTES, create_task, verify_task


def write(task, name, text):
    path = task / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def example(task):
    write(task, "problem/problem.md", "计算给定数据的平方。")
    write(task, "problem/input_data/value.txt", "3\n")
    write(task, "problem/check_submission.py", """
import json
import sys
from pathlib import Path

assert not Path("/answer").exists()
candidate = Path(sys.argv[1]) / "submission.json"
if not candidate.is_file():
    raise SystemExit(1)
if not isinstance(json.loads(candidate.read_text())["square"], int):
    raise SystemExit(1)
""")
    write(task, "answer/answer.md", "输入 3 的平方为 9。")
    write(task, "answer/rubrics.md", "客观 70 分，主观 30 分。")
    write(task, "answer/verification.json", json.dumps({
        "source_check": "样例参考声明 3²=9",
        "independent_check": "直接相乘得到 9",
        "objective_points": 70,
        "subjective_points": 30,
    }))
    write(task, "answer/reference/submission.json", '{"square": 9}')
    write(task, "answer/incorrect/submission.json", '{"square": 6}')
    write(task, "answer/reference_solution.py", """
import json
import sys
from pathlib import Path

assert not Path("/answer").exists()
value = int((Path(sys.argv[1]) / "input_data/value.txt").read_text())
(Path(sys.argv[2]) / "submission.json").write_text(json.dumps({"square": value * value}))
""")
    write(task, "answer/score_objective.py", """
import json
import sys
from pathlib import Path

expected = json.loads((Path(__file__).parent / "reference/submission.json").read_text())
submitted = json.loads((Path(sys.argv[1]) / "submission.json").read_text())
Path(sys.argv[2]).write_text(json.dumps({"objective_total": 70 if expected == submitted else 0, "objective_max": 70}))
""")


class TaskCreationTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("bwrap"), "requires Linux bubblewrap")
    def test_publishes_only_after_offline_checker_scorer_and_replay(self):
        article = ArticleMetadata("arxiv:example", "arxiv", "Test result", date(2026, 12, 6), "preprint")
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)

            def author(cwd, target, received_article, prompt, model, timeout, *, constructor_context):
                self.assertEqual(cwd, workdir)
                self.assertEqual(target.name, "example")
                self.assertEqual(received_article, article)
                self.assertEqual(prompt, "复算一项可验证的预测")
                self.assertFalse((workdir / "example").exists())
                example(target)

            with patch("physicsbench.task_creation._codex", side_effect=author):
                task = create_task(article, "复算一项可验证的预测", workdir, "example", check_timeout=15)
                with self.assertRaisesRegex(ValueError, "already exists"):
                    create_task(article, "测试", workdir, "example")
            result = json.loads((task / "answer/verification.json").read_text(encoding="utf-8"))
            self.assertEqual(result["source_id"], article.id)
            self.assertEqual(result["host_checks"]["objective_reference_score"], 70)
            self.assertEqual(result["host_checks"]["objective_incorrect_score"], 0)
            self.assertTrue(result["host_checks"]["reference_replayed"])
            self.assertEqual(list(workdir.iterdir()), [task])

    @unittest.skipUnless(shutil.which("bwrap"), "requires Linux bubblewrap")
    def test_checker_that_accepts_empty_submissions_cannot_publish(self):
        article = ArticleMetadata("arxiv:example", "arxiv", "Test result", date(2026, 12, 6), "preprint")
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)

            def author(cwd, target, received_article, prompt, model, timeout, *, constructor_context):
                example(target)
                write(target, "problem/check_submission.py", "raise SystemExit(0)\n")

            with patch("physicsbench.task_creation._codex", side_effect=author):
                with self.assertRaisesRegex(ValueError, "reject an empty submission"):
                    create_task(article, "测试", workdir, "example")
            self.assertEqual(list(workdir.iterdir()), [])

    @unittest.skipUnless(shutil.which("bwrap"), "requires Linux bubblewrap")
    def test_experimental_constructor_stages_prompt_and_valid_demo_through_cli(self):
        article = ArticleMetadata("arxiv:experiment", "arxiv", "Calibration", date(2026, 12, 8), "preprint")
        with tempfile.TemporaryDirectory() as directory:
            workdir = Path(directory)

            def author(cwd, target, received_article, prompt, model, timeout, *, constructor_context):
                self.assertEqual(received_article, article)
                self.assertEqual(prompt, "")
                self.assertIn("实验物理制题指导", constructor_context)
                demo = target.parent / ".authoring-demo"
                self.assertIn(demo.relative_to(cwd).as_posix(), constructor_context)
                self.assertEqual((demo / "problem/problem.md").read_bytes(),
                                 (ExperimentalPhysicsConstructor().demo_task / "problem/problem.md").read_bytes())
                shutil.copytree(demo, target)

            source = StringIO(json.dumps(article.to_dict()) + "\n")
            args = ["--constructor", "experimental", "-C", directory]
            with (patch("physicsbench.task_creation._codex", side_effect=author),
                  patch("sys.stdin", source), redirect_stdout(StringIO()) as stdout):
                self.assertEqual(task_cli.main(args), 0)
            task = Path(stdout.getvalue().strip())
            self.assertEqual(task, workdir / "arxiv-experiment")
            self.assertEqual(list(workdir.iterdir()), [task])
            checks = json.loads((task / "answer/verification.json").read_text())["host_checks"]
            self.assertEqual(checks["objective_reference_score"], 70)
            self.assertLess(checks["objective_incorrect_score"], 70)
            self.assertTrue(checks["reference_replayed"])

    def test_rejects_oversize_input_before_running_scripts(self):
        with tempfile.TemporaryDirectory() as directory:
            task = Path(directory)
            example(task)
            with (task / "problem/input_data/oversize.dat").open("wb") as data:
                data.truncate(MAX_PROBLEM_BYTES + 1)
            with patch("physicsbench.task_creation._offline_python") as execute:
                with self.assertRaisesRegex(ValueError, "1 GB"):
                    verify_task(task, 10)
            execute.assert_not_called()
