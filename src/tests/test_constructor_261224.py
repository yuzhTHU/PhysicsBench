"""Exercise real task packaging, checks and routing. Only the model boundary is scripted."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from physicsbench.cli.main import main
from physicsbench.constructor.constructor_261224 import Constructor, WORKFLOW, artifacts, grading, prompts
from physicsbench.constructor.constructor_261224.pipeline import STAGES
from physicsbench.core import ResearchMetadata, TaskPath
from physicsbench.store import read_json, write_file, write_json


def research():
    def node(name, role, parents):
        return dict(id=name, kind=role, depends_on=parents, claim="private discovery", locator="p. 2")
    return dict(question="Determine response", targets=["t1"], nodes=[
        node("a", "observation", []), node("b", "decision", ["a"]), node("t1", "result", ["b"])])


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        pdf = self.root / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.7\nprivate discovery\n%%EOF")
        self.meta = ResearchMetadata(id="test:1", title="Private", source="local", pdf_path=pdf)
        self.workspaces = set()
        self.calls = []
        self.returns = []
        self.batches = 0
        self.complete = True
        self.bad_guess = False
        self.decline_answer = False
        self.enterContext(patch.object(Constructor, "_run_agent", side_effect=self.agent))

    def agent(self, work, rules, message, *, extra_args):
        self.assertNotIn(work, self.workspaces)
        self.workspaces.add(work)
        self.assertIn("--no-read-memories", extra_args)
        names = {p.name for p in work.iterdir()}
        if message in (prompts.READ, prompts.SOLVE):
            self.assertEqual(names, {"problem"})
            self.assertNotIn("private discovery", "".join(p.read_text() for p in work.rglob("*") if p.is_file()))
            self.assertNotIn("private directions", message)
        if message.startswith(prompts.EXTRACT):
            self.assertEqual(names, {"sources"})
            self.calls.append("extract")
            reply = dict.fromkeys(("question", "finding", "decision", "inputs"), "independent")
        elif message == prompts.READ:
            self.calls.append("read")
            reply = dict.fromkeys(prompts.READING_FIELDS, "interpretation")
        elif message == prompts.SOLVE:
            self.calls.append("solve")
            reply = dict(complete=self.complete, solution="independent", checks="limit")
        elif message == prompts.CASES:
            self.assertEqual(names, {"sources", "problem"})
            self.calls.append("cases")
            self.batches += 1
            reply = {}
            for key, total in zip(grading.KINDS, (100, 100, 50, 0, 20), strict=True):
                reply[key] = dict(submission=f"report {self.batches} {key} {total}",
                                  minimum=total, maximum=total, reason="evidence")
        elif message == prompts.JUDGE:
            self.assertEqual(names, {"submission.md", "problem", "solution", "rubric.json"})
            report = (work / "submission.md").read_text()
            self.calls.append(report)
            fraction = int(report.split()[-1]) / 100
            if self.bad_guess and "guess" in report:
                fraction = 1
            reply = dict(criteria=[dict(id=k, score=v*fraction, reason="observed")
                                   for k, v in prompts.WEIGHTS.items()])
        elif message.startswith("Independently audit the answer"):
            self.calls.append("audit rejection")
            reply = dict(return_to="problem", evidence="r1 needs units", fix="repair evidence")
        elif message.startswith(prompts.REVIEW):
            stage = message.split("Stage: ")[1].split(".")[0]
            self.calls.append("audit " + stage)
            checks = json.loads(message.split("\nHost checks:")[0].splitlines()[-1])
            reply = {key: dict(passed=True, return_to=stage, evidence="p. 2", fix="none") for key in checks}
            if self.returns and self.returns[0][0] == stage:
                _, target = self.returns.pop(0)
                reply[next(iter(checks))].update(passed=False, return_to=target, fix="repair evidence")
        else:
            stage = next(k for k in STAGES if message.startswith(prompts.AUTHOR[k]))
            self.calls.append(stage)
            if "repair evidence" in message:
                self.assertIn("previous.json", names)
            if stage == "source":
                reply = research()
            elif stage == "problem":
                write_file(work / "data/obs.csv", "x\n3\n")
                reply = dict(statement="Use data/obs.csv", disclosure=[dict(node="a", basis="private discovery")],
                             mapping={"r1": ["t1"]}, requirements=[dict(id="r1", request="Find the response")])
            elif stage == "answer":
                if self.decline_answer:
                    self.decline_answer = False
                    return dict(status="unsuitable", msg="Missing units")
                write_file(work / "replay.py", "print(3**2)")
                reply = dict(items=[dict(id="r1", derivation="square", result="9", verification="test",
                                         limits="small", locator="page 2")])
            else:
                reply = dict(criteria=[dict(id=k, points=v, requirements=["r1"], description=k,
                                            full="correct", partial="some", zero="absent", alternatives="valid")
                                       for k, v in prompts.WEIGHTS.items()])
        write_json(work / "result.json", reply)
        return {"status": "ready", "msg": "ok"}

    def build(self, **options):
        return Constructor("theoretical_physics", output=self.root / "tasks",
                           prompt="private directions", **options).construct(self.meta)

    def test_cli_all_disciplines_and_calibrated_grader(self):
        path = self.root / "meta.json"
        write_json(path, dict(self.meta.to_dict(), pdf_path="paper.pdf"))
        for kind in prompts.DISCIPLINES:
            with redirect_stdout(StringIO()) as out:
                self.assertEqual(main(["construct", kind, "--workflow", WORKFLOW, "-i", str(path),
                                       "-o", str(self.root / "tasks")]), 0)
            task = TaskPath(out.getvalue().strip())
            self.assertEqual(len(task.validate()), 5)
            history = read_json(task / "construct/workflow.json")["history"]
            self.assertEqual([r["stage"] for r in history], list(STAGES))
            self.assertEqual((task / "solution/replay.py").exists(), kind != "theoretical_physics")
            submission = self.root / "submission.md"
            write_file(submission, "report actual 50")
            with patch("sys.argv", ["grade.py", str(submission)]), redirect_stdout(StringIO()) as result:
                grading.main(task)
            self.assertEqual(json.loads(result.getvalue())["score"], 50)
            write_file(task / "grading/rubric.json", "{}")
            with patch("sys.argv", ["grade.py", str(submission)]), self.assertRaisesRegex(ValueError, "Frozen"):
                grading.main(task)
        self.assertEqual(self.calls.count("read"), 9)
        self.assertEqual(self.calls.count("solve"), 3)

    def test_return_to_source_and_problem_reblind(self):
        self.returns = [("problem", "source"), ("answer", "problem")]
        task = self.build()
        self.assertTrue(task.is_dir())
        self.assertEqual(self.calls.count("extract"), 2)
        self.assertEqual(self.calls.count("read"), 9)
        self.assertEqual(self.calls.count("solve"), 2)
        self.assertEqual(self.calls.count("grading"), 1)

    def test_replay_before_new_cases(self):
        self.returns = [("grading", "grading")]
        task = self.build()
        self.assertTrue(task.is_dir())
        self.assertEqual(self.calls.count("report 1 full 100"), 2)
        self.assertEqual(self.calls[-7], "cases")
        self.assertEqual(self.calls[-8], "report 1 guess 20")
        self.assertEqual(self.batches, 2)

    def test_changed_problem_invalidates_banks(self):
        self.returns = [("grading", "problem")]
        self.assertTrue(self.build().is_dir())
        self.assertEqual(self.calls.count("report 1 full 100"), 1)
        self.assertEqual(self.calls.count("solve"), 2)
        self.assertEqual(self.calls.count("read"), 6)

    def test_incomplete_blind_solution_cannot_pass(self):
        self.complete = False
        result = self.build(max_revisions=1)
        self.assertIn("incomplete", result["msg"])
        self.assertEqual(self.calls.count("solve"), 2)
        self.assertNotIn("grading", self.calls)
        self.assertFalse(list((self.root / "tasks").iterdir()))

    def test_lucky_guess_blocks_even_when_reviewer_passes(self):
        self.bad_guess = True
        rejection = self.build(max_revisions=0)
        self.assertIn("must outrank guess", rejection["msg"])
        self.assertFalse(list((self.root / "tasks").iterdir()))

    def test_tool_failure_aborts_and_no_draft_is_published(self):
        with patch.object(Constructor, "_run_agent", side_effect=TimeoutError("timeout")):
            with self.assertRaises(TimeoutError):
                self.build()
        self.assertFalse(list((self.root / "tasks").iterdir()))

    def test_rejects_bad_graph_and_leaks(self):
        graph = research()
        graph["nodes"][1]["depends_on"] = ["t1"]
        with self.assertRaises(ValueError):
            artifacts.graph(graph, "theoretical_physics")
        plan = dict(statement="Use solution/answer.md", requirements=[dict(id="r1", request="test")],
                    mapping={"r1": ["t1"]}, disclosure=[dict(node="a", basis="input")])
        with self.assertRaisesRegex(ValueError, "outside"):
            artifacts.problem(plan, research(), self.root, "theoretical_physics")
        plan["disclosure"][0]["node"] = "b"
        with self.assertRaisesRegex(ValueError, "disclose"):
            artifacts.problem(plan, research(), self.root, "theoretical_physics")

    def test_defaults_and_invalid_options(self):
        agent = Constructor("theoretical_physics")
        self.assertEqual(agent.output, Path("output", WORKFLOW).resolve())
        self.assertEqual((agent.model, agent.reasoning_effort), ("gpt-6.3-astra", "medium"))
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            main(["construct", "experimental_physics", "--max-revisions", "3"])

    def test_author_rejection_audited_and_repaired(self):
        self.decline_answer = True
        task = self.build()
        self.assertTrue(task.is_dir())
        self.assertIn("audit rejection", self.calls)
        self.assertEqual(self.calls.count("read"), 6)
        self.assertEqual(self.calls.count("answer"), 2)

    def test_missing_experimental_measurements(self):
        plan = dict(statement="Measure response", requirements=[dict(id="r1", request="test")],
                    mapping={"r1": ["t1"]}, disclosure=[dict(node="a", basis="input")])
        with self.assertRaisesRegex(ValueError, "measurements"):
            artifacts.problem(plan, research(), self.root, "experimental_physics")

    def test_rejects_unavailable_and_unscored_requirements(self):
        draft = dict(criteria=[dict(id=k, points=v, requirements=["r1"], description=k, full="full",
                                   partial="partial", zero="zero", alternatives="other")
                               for k, v in prompts.WEIGHTS.items()])
        with self.assertRaisesRegex(ValueError, "Unscored"):
            artifacts.rubric(draft, {"r1", "r2"})
        draft["criteria"][0]["requirements"] = ["hidden"]
        with self.assertRaisesRegex(ValueError, "public"):
            artifacts.rubric(draft, {"r1"})

    def test_cli_rejection_then_success(self):
        self.returns = [("source", "discard")]
        stream = "\n".join(json.dumps(dict(self.meta.to_dict(), id=k)) for k in ("first", "second"))
        with (patch("sys.stdin", StringIO(stream)), redirect_stdout(StringIO()) as out,
              redirect_stderr(StringIO()) as err):
            main(["construct", "theoretical_physics", "--workflow", WORKFLOW, "-o", str(self.root / "batch")])
        self.assertFalse(json.loads(err.getvalue())["ok"])
        self.assertIn("second", out.getvalue())
        self.assertEqual(len(list((self.root / "batch").iterdir())), 1)
