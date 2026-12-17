"""Regression checks for the isolated TaskPath runner and rubric grader."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from physicsbench.cli.main import main
from physicsbench.core import TaskPath
from physicsbench.grade import BaseGrader
from physicsbench.run import BaseRunner, CodexRunner
from physicsbench.run._provider import OpenRouterSolverProvider
from physicsbench.store import read_json, write_json


class RunGradeTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory)
        self.task = TaskPath(self.root / "the task")
        self.task.scaffold()
        for path in self.task.required:
            (self.task / path).write_text(path, encoding="utf-8")
        write_json(self.task / "grading/rubric.json", {"criteria": [
            {"id": "speed", "points": 55, "description": "Recover the speed"},
            {"id": "direction", "points": 45, "description": "Recover the direction"},
        ]})

    def test_run_archives_only_submissions_and_records_its_task(self):
        output = self.root / "run"

        def solver(work, logs, provider, harness, prompt, timeout, calls, **options):
            self.assertEqual(sorted(p.name for p in work.glob("*.md")), ["statement.md", "submission_spec.md"])
            self.assertFalse((work / "grading").exists())
            self.assertFalse((work / "solution").exists())
            self.assertFalse((work / "sources").exists())
            self.assertEqual((logs, harness, options["reasoning_effort"]), (output, "codex", "low"))
            self.assertTrue(options["json_events"])
            final = work / options["last_message"]
            submission = final.parent / "submission"
            self.assertIn(submission.relative_to(work).as_posix(), prompt)
            write_json(submission / "results.json", {"speed": 3})
            final.write_text("Final note.", encoding="utf-8")
            (work / "experiment.py").write_text("scratch", encoding="utf-8")
            (work / "statement.md").write_text("edited copy", encoding="utf-8")
            usage = {"input_tokens": 12, "cached_input_tokens": 7, "output_tokens": 5, "reasoning_output_tokens": 2}
            (logs / "stdout.log").write_text(json.dumps({"type": "turn.completed", "usage": usage}) + "\n")
            return {"status": "finished", "exit_code": 0, "calls": 2}

        with (patch("physicsbench.run.codex_runner.make_provider") as provider,
              patch("physicsbench.run.codex_runner.invoke", side_effect=solver)):
            task, dest = CodexRunner(provider="openrouter", model="test/model", output=output,
                                     reasoning_effort="low").run(self.task)
        self.assertIs(task, self.task)
        self.assertIsInstance(CodexRunner(), BaseRunner)
        self.assertEqual(dest, output)
        provider.assert_called_once_with("openrouter", "test/model")
        self.assertTrue((dest / "final.md").is_file())
        self.assertEqual(read_json(dest / "submission/results.json"), {"speed": 3})
        self.assertEqual(read_json(dest / "run.json")["task_path"], str(self.task))
        metadata = read_json(dest / "metadata.json")
        self.assertEqual((metadata["agent"], metadata["model"], metadata["reasoning_effort"]),
                         ("codex", "test/model", "low"))
        self.assertEqual(metadata["token_usage"]["total_tokens"], 17)
        self.assertEqual(metadata["token_usage"]["cached_input_tokens"], 7)
        self.assertGreaterEqual(metadata["seconds"], 0)
        self.assertFalse((dest / "experiment.py").exists())
        self.assertFalse((dest / "grade.json").exists())
        self.assertEqual((task / "problem/statement.md").read_text(), "problem/statement.md")

    def test_default_directories_are_unique_and_custom_path_is_exclusive(self):
        started = datetime(2026, 12, 15, 4, 35, 8, tzinfo=timezone.utc)
        with patch("physicsbench.run.codex_runner._RUNS", self.root / "runs"):
            runner = CodexRunner()
            first, second, third = (runner._output_directory(self.task, started) for _ in range(3))
        self.assertEqual([first.name, second.name, third.name],
                         ["the task-20261215043508", "the task-20261215043508-2", "the task-20261215043508-3"])
        with self.assertRaises(FileExistsError):
            CodexRunner(output=first)._output_directory(self.task, started)
        with self.assertRaisesRegex(ValueError, "outside the task"):
            CodexRunner(output=self.task / "run")._output_directory(self.task, started)

    def test_grader_preserves_rubric_order_and_checks_observed_scores(self):
        run = self.root / "run"
        write_json(run / "submission/results.json", {"speed": 3})
        write_json(run / "metadata.json", {"agent": "codex", "task_path": str(self.task),
                                            "provider": "openrouter", "model": "solver", "reasoning_effort": "low"})
        criteria = [
            {"id": "direction", "score": 0, "comment": "缺少方向。"},
            {"id": "speed", "score": 55, "comment": "速度数值正确。"},
        ]

        def judge(work, prompt, schema, log, **options):
            options["inference"].update(provider="test-gateway", model=options["model"])
            self.assertEqual({p.name for p in work.iterdir()}, {"grading", "solution", "run"})
            self.assertTrue((work / "solution/answer.md").is_file())
            self.assertTrue((work / "run/submission/results.json").is_file())
            self.assertIn("python3 grading/grade.py run/submission", prompt)
            write_json(work / "grade.stdout", {"score": 55, "max_score": 100, "criteria": [
                {"id": "speed", "score": 55}, {"id": "direction", "score": 0},
            ]})
            (work / "grade.exit").write_text("0", encoding="utf-8")
            log.write_text(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 3}}))
            return {"criteria": criteria}

        with patch("physicsbench.grade.base_grader.run_agent", side_effect=judge):
            grader = BaseGrader(model="grader", reasoning_effort="medium")
            report = grader.grade_report(self.task, run)
            self.assertEqual(report["criteria"], list(reversed(criteria)))
            self.assertEqual((report["score"], report["max_score"]), (55, 100))
            self.assertEqual((report["task_path"], report["run_path"], report["run_metadata_path"]),
                             (str(self.task), str(run), str(run / "metadata.json")))
            self.assertEqual((report["solver"]["model"], report["metadata"]["model"]), ("solver", "grader"))
            self.assertEqual(report["metadata"]["reasoning_effort"], "medium")
            self.assertEqual(report["metadata"]["token_usage"]["total_tokens"], 13)
            self.assertEqual(grader.grade(self.task, run), list(reversed(criteria)))
            criteria[0]["score"] = 45
            with self.assertRaisesRegex(ValueError, "differs from the grading program"):
                BaseGrader().grade(self.task, run)

    def test_cli_pipes_a_run_path_and_accepts_direct_task_and_run_paths(self):
        run = self.root / "a run"
        write_json(run / "run.json", {"task_path": str(self.task)})
        expected = {"task_path": str(self.task), "run_path": str(run), "run_metadata_path": None,
                    "criteria": [{"id": "speed", "score": 55, "comment": "速度正确。"}], "metadata": {}}
        with (patch.object(CodexRunner, "run", autospec=True, return_value=(self.task, run)) as solve,
              patch.object(BaseGrader, "grade_report", autospec=True, return_value=expected) as grade):
            stdout = io.StringIO()
            with patch("sys.stdin", io.StringIO(str(self.task) + "\n")), redirect_stdout(stdout):
                self.assertEqual(main(["run", "codex", "--provider", "openrouter"]), 0)
            self.assertEqual(stdout.getvalue(), str(run) + "\n")
            self.assertEqual(solve.call_args.args[0].provider, "openrouter")
            self.assertEqual(solve.call_args.args[1], self.task)
            grades = io.StringIO()
            with patch("sys.stdin", stdout), redirect_stdout(grades):
                stdout.seek(0)
                self.assertEqual(main(["grade"]), 0)
            self.assertEqual(grade.call_args.args[1:], (self.task, run))
            self.assertEqual(json.loads(grades.getvalue()), expected)
            path = self.root / "grades.json"
            with redirect_stdout(io.StringIO()) as silent:
                self.assertEqual(main(["grade", "-i", str(self.task), str(run), "-o", str(path)]), 0)
            self.assertEqual(silent.getvalue(), "")
            self.assertEqual(read_json(path), expected)

    def test_openrouter_fixed_model_cannot_select_web_search(self):
        with self.assertRaisesRegex(ValueError, "without built-in web search"):
            OpenRouterSolverProvider("vendor/model:online")
        with (patch.dict("os.environ", {"OPENROUTER_API_KEY": "fixture"}),
              patch("physicsbench.run._provider.build_opener") as opener):
            provider = OpenRouterSolverProvider("vendor/model")
            provider.request("responses", {"model": "another/model", "input": []})
        req = opener.return_value.open.call_args.args[0]
        self.assertEqual(req.full_url, "https://openrouter.ai/api/v1/responses")
        self.assertEqual(json.loads(req.data), {"model": "vendor/model", "input": [],
                                                "plugins": [{"id": "web", "enabled": False}]})
