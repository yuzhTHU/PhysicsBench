"""Offline workflow tests. Patch only the CLI transport, never the production scoring path."""
from collections import Counter
from contextlib import redirect_stdout, redirect_stderr
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from physicsbench.cli.main import main
from physicsbench.constructor.constructor_261224 import Constructor, WORKFLOW, artifacts, evaluation, grading, prompts
from physicsbench.constructor.constructor_261224.sessions import Session
from physicsbench.core import ResearchMetadata, TaskPath
from physicsbench.store import read_json, write_file, write_json


class Scores(unittest.TestCase):
    def test_session_must_keep_the_same_thread(self):
        with Session(prompts.HIGH, "high", 30, persistent=True) as session:
            session.thread = str(uuid4())
            with patch("subprocess.Popen") as run:
                process = run.return_value.__enter__.return_value
                process.returncode = 0
                data = dict(type="thread.started", thread_id=str(uuid4()))
                process.communicate.return_value = (json.dumps(data).encode(), b"")
                with self.assertRaisesRegex(ValueError, "different thread"):
                    session.execute("test")

    def test_codes_and_cases(self):
        for code, value in [("22222", 100), ("22000", 40), ("22100", 50), ("12000", 32.5), ("00000", 0)]:
            self.assertEqual(grading.score(code), value)
        for bad in ["22220\n", 22100, "11300", "11", "", "12000 "]:
            with self.assertRaises(ValueError):
                grading.score(bad)
        for i in range(39):
            descriptions, codes = grading.cases(dict(alternative="反号", wrong="混淆"), i)
            self.assertEqual(len(set(descriptions)), 5)
            self.assertEqual(sorted(map(grading.score, codes)), [0, 0, 40, 100, 100])

    def test_historical_fits(self):
        for means, edi, slope, info in [
            ([16.602564, 40.256410, 80.448718, 96.987179], 164.226502, .273220, .006618),
            ([13.615385, 24.884615, 54.807692, 77.884615], 168.426545, .184588, .007339),
            ([8.5, 7.5, 20, 86.5], 171.17, .29297, .019879),
        ]:
            fit = evaluation.fit(means)
            self.assertAlmostEqual(fit["edi"], edi, places=2)
            self.assertAlmostEqual(fit["slope"], slope, places=5)
            self.assertAlmostEqual(fit["info"], info, places=5)
            self.assertEqual(fit["passed"], edi > 170)
        self.assertEqual(evaluation.fit([0, 0, 100, 100])["status"], "separated")
        self.assertEqual(evaluation.fit([27.5, 100, 100, 100])["status"], "separated")
        self.assertEqual(evaluation.fit([50]*4)["status"], "flat")
        self.assertEqual(evaluation.order(list(range(39)))[:4], [0, 17, 34, 12])
        self.assertEqual(len(set(evaluation.order(list(range(34))))), 34)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        pdf = self.root / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.7\nprivate discovery\n%%EOF")
        self.meta = ResearchMetadata(id="test:1", title="Private", source="local", pdf_path=pdf)
        self.calls = []
        self.reject = set()
        self.reject_problem = set()
        self.reject_answer = set()
        self.incomplete = False
        self.repair = False
        self.bad_guess = False
        self.enterContext(patch.object(Session, "execute", autospec=True, side_effect=self.transport))

    def test_formula_is_not_a_link_and_unavailable_inputs_are_still_blocked(self):
        task = self.root / "draft"
        text = artifacts.problem(task, dict(statement="𝒵=exp[−W/(k_BT)](∑_{j,n}exp[−ε/(k_BT)])^N"))
        self.assertIn("] (∑", text)
        self.assertEqual((task / "problem/statement.md").read_text().strip(), text)
        for statement in ["Use solution/answer.md", "exp[file](missing.md)", "[link](https://example.org)"]:
            with self.assertRaises(ValueError):
                artifacts.problem(task, dict(statement=statement))

    def transport(self, session, message):
        args = session.command()
        if session.turn == 1:
            self.assertNotIn("resume", args)
            self.assertIn("--no-read-memories", args)
            self.assertIn("--no-subagents", args)
            session.thread = str(uuid4())
        else:
            self.assertEqual(args[-3:], ["resume", session.thread, "-"])
            self.assertNotIn("--no-subagents", args)
        path = session.work / f"turn_{session.turn}"
        ids, prompt = message.split("本轮题号 ")[1].split("\n", 1)
        ids = ids.split(", ")
        ctx = read_json(path / "context.json") if (path / "context.json").exists() else {}
        role = next(r for r in ["SCREEN", "DRAFT", "READ", "EDIT", "SOLVE", "REFERENCE", "EXPERIMENT",
                                "ADJUDICATE", "RUBRIC", "AUDIT", "CASES", "JUDGE", "EXAM"]
                    if prompt.startswith(getattr(prompts, r)))
        self.calls.append((role, session.model, session.effort, session.thread, ids))
        if role in ("READ", "SOLVE", "EXAM"):
            self.assertEqual({f.name for f in path.iterdir()}, set(ids))
            self.assertNotIn("private discovery", "".join(f.read_text() for f in path.rglob("*") if f.is_file()))
            self.assertNotIn("private directions", prompt)
        result = {}
        for k in ids:
            if role == "SCREEN":
                self.assertTrue((path / k / "sources/reference.pdf").exists())
                row = dict(decision="keep", evidence="p. 1", task="question")
            elif role == "DRAFT":
                row = dict(action="drop" if k in self.reject else "keep",
                           statement="Known observations x=3. Find response", evidence="p. 2")
            elif role == "READ":
                row = dict(ok=True, reading="interpretation", evidence="yes")
            elif role == "EDIT":
                row = dict(action="drop" if k in self.reject_problem else "keep", evidence="yes")
                if self.repair and k == "C01":
                    row.update(action="revise", statement="Revised question")
                    self.repair = False
            elif role == "SOLVE":
                row = dict(complete=not self.incomplete, solution="work", checks="numerical")
            elif role == "REFERENCE":
                row = dict(answer="9", checks="limit")
            elif role in ("AUDIT", "EXPERIMENT"):
                row = dict(ok=True, evidence="checked")
            elif role == "ADJUDICATE":
                row = dict(action="drop" if k in self.reject_answer else "keep",
                           answer="3 squared is 9", evidence="limit")
            elif role == "RUBRIC":
                row = dict(criteria={k: k for k in prompts.WEIGHTS}, alternative="反号", wrong="混淆")
            elif role == "CASES":
                self.assertEqual(ctx[k].keys(), {"statement", "cases"})
                codes = []
                for s in ctx[k]["cases"]:
                    if s.startswith("原解"):
                        codes.append("22222")
                    elif s.startswith("只保留"):
                        codes.append("22000")
                    else:
                        codes.append("11111" if self.bad_guess else "00000")
                row = dict(codes=codes, evidence="summary only")
            elif role == "EXAM":
                row = dict(answer=("10000", "01000", "22000", "22212")[list(evaluation.ECI).index(session.model)])
            else:
                code = ctx[k]["submission"] if ctx else (path / "submission.md").read_text()
                row = dict(code=code, reason="observed")
            result[k] = row
        write_json(path / "result.json", result)
        return "OK"

    def build(self, counts=(1, 0, 0), **kwargs):
        papers = [replace(self.meta, id=f"{label}{i}", task_types=(label,))
                  for label, count in zip(prompts.LABELS, counts, strict=True) for i in range(count)]
        agent = Constructor("mixed", output=self.root / "tasks", prompt="private directions", **kwargs)
        results = agent.construct_many(papers)
        self.run_dir = agent.last_run
        return results

    def test_full_historical_batch_shape_and_isolation(self):
        self.repair = True
        self.reject = {f"{p}{n:02d}" for p, first, last in (("T", 30, 34), ("C", 13, 33), ("E", 6, 33))
                       for n in range(first, last+1)}
        self.reject_problem = {f"T{n}" for n in range(24, 30)}
        self.reject_answer = {"T02"}
        batch_results = self.build((34, 33, 33))
        results = [item for item in batch_results if not isinstance(item, dict)]
        self.assertEqual(len(results), 39)
        for task in results:
            self.assertEqual(len(task.validate()), 5)
        child = [r for r in self.calls if r[2] == "medium"]
        self.assertEqual(len(set(r[3] for r in child)), 19)
        self.assertEqual(Counter(r[0] for r in child),
                         dict(SCREEN=3, READ=7, SOLVE=6, EXPERIMENT=1, AUDIT=1, CASES=1))
        self.assertEqual([len(r[4]) for r in child if r[0] == "SOLVE"], [8, 8, 6, 6, 6, 6])
        self.assertEqual([len(r[4]) for r in child if r[0] == "READ"], [29]*3 + [40]*3 + [1])
        self.assertEqual([r[4] for r in child if r[0] == "READ"][-1], ["C01"])
        self.assertEqual(Counter(r[1] for r in child if r[0] == "READ"),
                         {prompts.ASTRA: 3, prompts.SOL: 2, prompts.HIGH: 2})
        self.assertEqual(len({r[3] for r in self.calls if r[2] == "high"}), 1)
        summary = read_json(self.run_dir / "summary.json")
        self.assertEqual(summary["counts"], dict(input=100, source=46, problem=40, answer=39, grading=39))
        self.assertEqual(summary["by_domain"]["grading"], dict(T=22, C=12, E=5))

    def test_cli_published_grader_and_freeze(self):
        meta = self.root / "meta.json"
        write_json(meta, dict(self.meta.to_dict(), pdf_path="paper.pdf"))
        with redirect_stdout(StringIO()) as out:
            self.assertEqual(main(["construct", "theoretical_physics", "--workflow", WORKFLOW,
                                   "-i", str(meta), "-o", str(self.root / "batch")]), 0)
        task = TaskPath(out.getvalue().strip())
        self.assertEqual(read_json(task / "construct/workflow.json")["reasoning_effort"], "high")
        submission = self.root / "submission.md"
        write_file(submission, "12000")
        with patch("sys.argv", ["grade.py", str(submission)]), redirect_stdout(StringIO()) as result:
            grading.main(task)
            self.assertEqual(json.loads(result.getvalue())["score"], 32.5)
            write_file(task / "grading/rubric.json", "{}")
            with self.assertRaisesRegex(ValueError, "Frozen"):
                grading.main(task)

    def test_mixed_cli_rejection_and_success(self):
        self.reject = {"T01"}
        stream = "\n".join(json.dumps(dict(self.meta.to_dict(), id=k, task_types=[k]))
                           for k in prompts.LABELS)
        with (patch("sys.stdin", StringIO(stream)), redirect_stdout(StringIO()) as out,
              redirect_stderr(StringIO()) as err):
            main(["construct", "mixed", "-o", str(self.root / "batch")])
        self.assertFalse(json.loads(err.getvalue())["ok"])
        self.assertEqual(len(out.getvalue().splitlines()), 2)
        self.assertEqual(sum(r[0] == "READ" for r in self.calls), 3)

    def test_incomplete_retried_only_at_answer(self):
        self.incomplete = True
        result, = self.build(max_revisions=1)
        self.assertEqual(result["stage"], "answer")
        self.assertEqual(sum(r[0] == "SOLVE" for r in self.calls), 2)
        self.assertFalse(any(r[0] == "RUBRIC" for r in self.calls))

    def test_guess_rejected_and_no_publication(self):
        self.bad_guess = True
        result, = self.build(max_revisions=1)
        self.assertEqual(result["stage"], "grading")
        self.assertEqual(sum(r[0] == "CASES" for r in self.calls), 2)
        self.assertEqual([d.name for d in (self.root / "tasks").iterdir()], ["_runs"])

    def test_timeout_is_not_scientific_rejection(self):
        with patch.object(Session, "execute", side_effect=TimeoutError("timeout")):
            with self.assertRaises(TimeoutError):
                self.build()
        self.assertEqual([d.name for d in (self.root / "tasks").iterdir()], ["_runs"])

    def test_optional_exam_context_and_fresh_retests(self):
        self.build((0, 14, 0), evaluate=True)
        items = [r for r in self.calls if r[0] == "EXAM"]
        self.assertEqual(len({r[3] for r in items}), 24)
        self.assertEqual(sum(len(r[4]) for r in items), 14*4 + 13*20)
        result = read_json(self.run_dir / "irt.json")
        self.assertEqual(len(result["selected"]), 13)
        self.assertEqual(len(result["confirmation"]["items"]), 13)
        self.assertEqual(len({r[3] for r in self.calls if r[0] in ("DRAFT", "JUDGE")}), 1)

    def test_invalid_options(self):
        with self.assertRaisesRegex(ValueError, "task_types"):
            Constructor("mixed").construct(self.meta)
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            main(["construct", "experimental_physics", "--evaluate"])
