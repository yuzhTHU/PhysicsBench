"""Exercise the batch CLI contracts with local stand-ins for the model stages."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from physicsbench.cli.main import main
from physicsbench.constructor import TheoreticalPhysicsConstructor
from physicsbench.core import ResearchMetadata, TaskPath
from physicsbench.grade import BaseGrader
from physicsbench.run import CodexRunner
from physicsbench.store import write_json
from physicsbench.validator import BaseValidator


class PipelineStreamTests(unittest.TestCase):
    def setUp(self):
        resource = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(resource)
        self.tasks = [TaskPath(self.root / name) for name in ("task A", "task B ")]
        metadata = [
            ResearchMetadata(id=f"fixture:{number}", source="local", title="Benchmark fixture").to_dict()
            for number in range(3)
        ]
        self.metadata_lines = io.StringIO("\n".join(map(json.dumps, metadata)))
        self.rejection = {"ok": False, "msg": "无法转成理论题"}

    def construct_paths(self):
        with (
            patch.object(TheoreticalPhysicsConstructor, "construct",
                         side_effect=[self.tasks[0], self.rejection, self.tasks[1]]),
            patch("sys.stdin", self.metadata_lines),
            redirect_stdout(io.StringIO()) as stdout,
            redirect_stderr(io.StringIO()) as stderr,
        ):
            self.assertEqual(main(["construct", "theoretical_physics"]), 0)
        self.assertEqual(json.loads(stderr.getvalue()), self.rejection)
        self.assertEqual(stdout.getvalue().splitlines(), list(map(str, self.tasks)))
        return stdout.getvalue().splitlines(keepends=True)

    def test_construct_to_validate_writes_each_decision_before_reading_the_next_path(self):
        lines = self.construct_paths()
        stdout = io.StringIO()

        def paths():
            yield lines[0]
            self.assertEqual(json.loads(stdout.getvalue())["reason"], self.tasks[0].name)
            yield "\n"
            yield lines[1]

        def validate(_, task):
            return {"decision": "ACCEPT", "reason": task.name, "run_dir": self.root / task.name}

        with (patch.object(BaseValidator, "validate", autospec=True, side_effect=validate),
              patch("sys.stdin", paths()), redirect_stdout(stdout)):
            self.assertEqual(main(["validate"]), 0)
        self.assertEqual([json.loads(line)["reason"] for line in stdout.getvalue().splitlines()],
                         [task.name for task in self.tasks])

    def test_construct_to_run_to_grade_emits_one_run_and_score_array_per_task(self):
        lines = self.construct_paths()
        stdout = io.StringIO()
        run_base = self.root / "batch run"
        run_paths = [run_base, run_base.with_name("batch run-2")]

        def paths():
            yield lines[0]
            self.assertEqual(stdout.getvalue(), f"{run_paths[0]}\n")
            yield lines[1]

        def solve(runner, task):
            write_json(runner.output / "run.json", {"task_path": str(task)})
            return task, runner.output

        with (patch.object(CodexRunner, "run", autospec=True, side_effect=solve),
              patch("sys.stdin", paths()), redirect_stdout(stdout)):
            self.assertEqual(main(["run", "codex", "-o", str(run_base)]), 0)
        self.assertEqual(stdout.getvalue().splitlines(), list(map(str, run_paths)))

        output = self.root / "scores.jsonl"

        def runs():
            yield f"{run_paths[0]}\n"
            first_score = json.loads(output.read_text())
            self.assertEqual(first_score["criteria"][0]["comment"], self.tasks[0].name)
            yield f"{run_paths[1]}\n"

        def score(_, task, run):
            self.assertEqual(run, run_paths[self.tasks.index(task)])
            return {"criteria": [{"id": "proof", "score": 100, "comment": task.name}]}

        with (patch.object(BaseGrader, "grade_report", autospec=True, side_effect=score),
              patch("sys.stdin", runs()), redirect_stdout(io.StringIO()) as silent):
            self.assertEqual(main(["grade", "-o", str(output)]), 0)
        self.assertEqual(silent.getvalue(), "")
        self.assertEqual([json.loads(line)["criteria"][0]["comment"] for line in output.read_text().splitlines()],
                         [task.name for task in self.tasks])

    def test_empty_pipe_leaves_existing_outputs_intact(self):
        output = self.root / "existing.jsonl"
        output.write_text("previous output", encoding="utf-8")
        for command in (["validate", "-o", str(output)], ["run", "codex"], ["grade", "-o", str(output)]):
            with (patch("sys.stdin", io.StringIO("\n")),
                  redirect_stdout(io.StringIO()) as stdout, redirect_stderr(io.StringIO()) as stderr):
                self.assertEqual(main(command), 0)
            self.assertEqual((stdout.getvalue(), stderr.getvalue()), ("", ""))
        self.assertEqual(output.read_text(), "previous output")
