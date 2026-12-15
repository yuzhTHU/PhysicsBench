"""Task construction interfaces, source preservation, replay and kernel checks."""
import argparse
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from email.message import Message
from pathlib import Path
from unittest.mock import patch

from physicsbench.cli.main import main
from physicsbench.constructor import (BaseConstructor, ComputationalPhysicsConstructor,
                                      ExperimentalPhysicsConstructor, TheoreticalPhysicsConstructor)
from physicsbench.constructor.sources import materialize
from physicsbench.constructor import lean_grade
from physicsbench.constructor import numeric_grade
from physicsbench.constructor.base_constructor import UnsuitableResearch
from physicsbench.constructor.theoretical_physics_constructor import attach_interface
from physicsbench.core import ResearchMetadata, TaskPath
from physicsbench.core.public_materials import check_public_materials

PDF = b"%PDF-1.7\npaper content used in tests\n%%EOF"
LEAN_PROJECT = Path(os.getenv("PHYSICS_BENCH_LEAN_PROJECT", Path(sys.prefix) / "physlib"))


class Response(io.BytesIO):
    def __init__(self, body, content_type):
        super().__init__(body)
        self.headers = Message()
        self.headers["Content-Type"] = content_type


def author_numerical(self, task, *args, **kwargs):
    experimental = isinstance(self, ExperimentalPhysicsConstructor)
    dest = "data/observations.txt" if experimental else "inputs/initial.txt"
    (task / "problem" / dest).write_text("3")
    (task / "problem/statement.md").write_text("Report the squared amplitude.")
    (task / "problem/submission_spec.md").write_text("Submit results.json containing intensity.")
    (task / "solution/answer.md").write_text("The amplitude is three and its square is nine.")
    (task / "solution/reference/results.json").write_text('{"intensity":9}')
    (task / "grading/rubric.json").write_text(json.dumps({"criteria": [
        {"id": "intensity", "description": "Squared amplitude", "points": 100, "atol": 1e-6, "rtol": 0}
    ]}))
    program = "analyze.py" if experimental else "simulate.py"
    (task / "solution" / program).write_text(
        "import json, sys\nfrom pathlib import Path\n"
        f"x = float((Path(sys.argv[1]) / {dest!r}).read_text())\n"
        "Path(sys.argv[2]).write_text(json.dumps({'intensity': x*x}))\n"
    )


class ConstructionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.pdf = self.base / "original.pdf"
        self.pdf.write_bytes(PDF)
        self.record = ResearchMetadata(id="local:test", source="local", title="A physical study", pdf_path=self.pdf)
        self.output = self.base / "tasks"

    def test_abstract_interface_and_model_options(self):
        self.assertEqual(BaseConstructor.__abstractmethods__, {"get_parser", "construct"})
        for cls in (ExperimentalPhysicsConstructor, TheoreticalPhysicsConstructor, ComputationalPhysicsConstructor):
            p = cls.get_parser()
            self.assertIsInstance(p, argparse.ArgumentParser)
            opts = p.parse_args([])
            self.assertEqual((opts.model, opts.reasoning_effort, opts.output), ("gpt-6.2-sol", "max", Path("benchmark/tasks")))
        with patch("physicsbench.constructor.base_constructor.subprocess.Popen") as launch:
            process = launch.return_value.__enter__.return_value
            process.returncode = 0
            def final_message(*args, **kwargs):
                argv = launch.call_args.args[0]
                Path(argv[argv.index("--output-last-message")+1]).write_text('{"status":"ready","msg":"done"}')
            process.communicate.side_effect = final_message
            ComputationalPhysicsConstructor(model="custom", reasoning_effort="high").author(TaskPath(self.base), "physics", "paper")
            argv = launch.call_args.args[0]
            self.assertIn("exec", argv)
            self.assertIn("custom", argv)
            self.assertIn('model_reasoning_effort="high"', argv)
            self.assertTrue(any(arg.startswith("developer_instructions=") for arg in argv))
            self.assertIn("--output-schema", argv)
            process.communicate.side_effect = None
            with self.assertRaisesRegex(RuntimeError, "no valid construction decision"):
                ComputationalPhysicsConstructor().author(TaskPath(self.base), "physics", "paper")

    def test_rejection_discards_draft_and_streams_to_next_record(self):
        reason = "原文第 3 节依赖完整观测样本。"
        stream = "\n".join(json.dumps(dict(self.record.to_dict(), id=key)) for key in ("review", "original"))
        def author(constructor, task, *args, **kwargs):
            if json.loads((task / "sources/metadata.json").read_text())["id"] == "review":
                (task / "problem/statement.md").write_text("partial draft")
                raise UnsuitableResearch(reason)
            author_numerical(constructor, task)
        with (patch.object(BaseConstructor, "author", author), patch("sys.stdin", io.StringIO(stream)),
              redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err):
            main(["construct", "computational_physics", "-o", str(self.output)])
        path, = out.getvalue().splitlines()
        self.assertEqual(json.loads(err.getvalue()), {"ok": False, "msg": reason})
        self.assertEqual(list(self.output.iterdir()), [Path(path)])
        with (patch.object(BaseConstructor, "_run_agent", return_value={"status": "unsuitable", "msg": reason}),
              patch("sys.stdin", io.StringIO(stream)), redirect_stdout(io.StringIO()) as out,
              redirect_stderr(io.StringIO()) as err):
            main(["construct", "experimental_physics", "-o", str(self.output), "--no-print-path"])
        self.assertEqual(out.getvalue(), "")
        self.assertEqual([json.loads(line)["msg"] for line in err.getvalue().splitlines()], [reason, reason])

    def test_construction_returns_candidate_without_reviewer_or_grader(self):
        def write_candidate(constructor, task, *args, **kwargs):
            author_numerical(constructor, task)
            (task / "problem/statement.md").write_text("See the original paper.")
            return {"status": "ready", "msg": "题包已写入"}
        for cls in (ComputationalPhysicsConstructor, ExperimentalPhysicsConstructor):
            with (self.subTest(cls=cls.__name__),
                  patch.object(BaseConstructor, "_run_agent", autospec=True, side_effect=write_candidate) as agent,
                  patch("subprocess.run", side_effect=AssertionError("construction invoked a grader or replay")),
                  patch.object(TaskPath, "validate", side_effect=AssertionError("construction invoked content checks"))):
                task = cls(output=self.output).construct(self.record)
                agent.assert_called_once()
                self.assertIsInstance(task, TaskPath)
                self.assertFalse((task / "solution/source_review.json").exists())
                with self.assertRaisesRegex(ValueError, "outside"):
                    check_public_materials(task / "problem")

    def test_authoring_errors_do_not_return_unsuitable_or_start_another_agent(self):
        with (patch.object(BaseConstructor, "_run_agent", return_value={"status": "error", "msg": "model offline"}),
              self.assertRaisesRegex(RuntimeError, "model offline")):
            ComputationalPhysicsConstructor(output=self.output).construct(self.record)
        with (patch.object(BaseConstructor, "_run_agent", side_effect=TimeoutError("author timeout")) as agent,
              self.assertRaisesRegex(TimeoutError, "author timeout")):
            ComputationalPhysicsConstructor(output=self.output).construct(self.record)
        agent.assert_called_once()
        self.assertEqual(list(self.output.iterdir()), [])

    def test_theoretical_cli_writes_a_candidate_before_any_proof_is_graded(self):
        # A toolchain pin is enough to package this fixture. There is no built Lean project.
        (self.base / "lean-toolchain").write_text("leanprover/lean4:v4.24.0")
        def write_candidate(constructor, task, *args, **kwargs):
            (task / "problem/statement.md").write_text("Prove the identity.")
            (task / "problem/submission_spec.md").write_text("Submit identity.lean.")
            (task / "solution/answer.md").write_text("Apply reflexivity.")
            (task / "grading/Challenge.lean").write_text("def identity : Prop := (1 : Nat) = 1")
            (task / "grading/rubric.json").write_text('{"criteria":[{"id":"identity","points":100,"description":"identity"}]}')
            (task / "solution/reference/identity.lean").write_text("by sorry")
            return {"status": "ready", "msg": "题包已写入"}
        with (patch.object(BaseConstructor, "_run_agent", autospec=True, side_effect=write_candidate) as agent,
              patch("sys.stdin", io.StringIO(json.dumps(self.record.to_dict()))), redirect_stdout(io.StringIO()) as out):
            main(["construct", "theoretical_physics", "--lean-project", str(self.base), "-o", str(self.output)])
        agent.assert_called_once()
        task = TaskPath(out.getvalue().strip())
        self.assertEqual((task / "solution/reference/identity.lean").read_text(), "by sorry")
        self.assertIn("def identity", (task / "problem/submission_spec.md").read_text())
        self.assertFalse((task / "solution/source_review.json").exists())

    def test_public_directory_must_supply_referenced_inputs(self):
        problem = self.base / "problem"
        folder = problem / "data"
        folder.mkdir(parents=True)
        (folder / "measurements.csv").write_text("x,y\n1,2")
        doc = problem / "statement.md"
        doc.write_text("[数据](data/measurements.csv)。提交 output/results.json。")
        (folder / "readme.md").write_text("[题面](../statement.md)")
        check_public_materials(problem)
        for mention in ("solution/answer.md", "参见互联网资料", "参见原论文", "请查阅该论文。", "See the paper for the data.",
                        "Use equation (8) in the article.", "../elsewhere.csv",
                        "[附件](missing.csv)", "[a]: %2E%2E/outside.pdf", "读取 missing.csv",
                        "https://example.org", "看文件 /home/author/input", "见 arXiv:2612.12520"):
            with self.subTest(mention=mention), self.assertRaises(ValueError):
                doc.write_text(mention)
                check_public_materials(problem)
        doc.write_text("Use the measurements.")
        with patch("physicsbench.core.public_materials.INPUT_LIMIT", 4), self.assertRaisesRegex(ValueError, "100 MB"):
            check_public_materials(problem)

    def test_packaged_lean_interface_is_public_and_can_be_inspected_separately(self):
        task = TaskPath(self.base / "staged")
        task.scaffold()
        spec = task / "problem/submission_spec.md"
        spec.write_text("Submit one proof term.")
        challenge = task / "grading/Challenge.lean"
        settings = {"toolchain": "leanprover/lean4:v4.24.0"}
        challenge.write_text("-- read solution/answer.md\ndef law : Prop := True\n")
        attach_interface(task, settings)
        with self.assertRaisesRegex(ValueError, "solution"):
            check_public_materials(task / "problem")
        challenge.write_text("def law : Prop := True\n")
        attach_interface(task, settings)
        self.assertEqual(spec.read_text().count("## Lean 形式化接口"), 1)
        check_public_materials(task / "problem")

    def test_reference_and_streaming_attachment_limit(self):
        dest = self.base / "sources"
        dest.mkdir()
        r = ResearchMetadata(id="paper:1", source="online", title="PDF", pdf_url="https://example.org/paper",
                             supplementary_urls=("https://example.org/appendix",),
                             data_urls=("https://example.org/small.csv", "https://example.org/big.csv"))
        def response(request, **kwargs):
            kind = request.full_url.rsplit("/", 1)[1]
            if kind in {"small.csv", "big.csv"}:
                return Response(b"a" * (1500 if kind=="small.csv" else 2000), "text/csv")
            return Response(PDF, "application/pdf")
        with (patch("physicsbench.constructor.sources.urlopen", side_effect=response),
              patch("physicsbench.constructor.sources.DATA_LIMIT", 2000)):
            materialize(r, dest, supplements=True, data=True)
        self.assertEqual((dest / "reference.pdf").read_bytes(), PDF)
        self.assertEqual((dest / "supplements/01.pdf").read_bytes(), PDF)
        self.assertEqual([p.name for p in (dest / "data").iterdir()], ["01.csv"])
        self.assertEqual(json.loads((dest / "metadata.json").read_text())["id"], r.id)
        items = json.loads((dest / "attachments.json").read_text())
        self.assertEqual([item["status"] for item in items], ["included", "included", "over_budget"])
        self.assertIn("500 bytes", items[-1]["detail"])

    def test_fallback_from_unavailable_local_and_landing_pdf(self):
        r = ResearchMetadata(id="alt", title="Paper", source="local", pdf_path=self.base / "moved.pdf",
                             pdf_url="https://example.org/stale", url="https://example.org/abstract")
        folder = self.base / "source"
        folder.mkdir()
        with (patch("physicsbench.constructor.sources.urlopen",
                    side_effect=[Response(b"<html/>", "text/html"), Response(PDF, "application/pdf")]) as fetch,
              patch("physicsbench.constructor.sources.find_pdf", return_value="https://example.org/correct.pdf")):
            materialize(r, folder, supplements=False, data=False)
        self.assertEqual((folder / "reference.pdf").read_bytes(), PDF)
        self.assertEqual(fetch.call_count, 2)

    def test_file_and_pipe_numeric_constructors_and_collision(self):
        relative = dict(self.record.to_dict(), pdf_path=self.pdf.name)
        inp = self.base / "input.json"
        inp.write_text(json.dumps(relative, indent=2))
        with patch.object(BaseConstructor, "author", author_numerical):
            out = io.StringIO()
            with redirect_stdout(out):
                main(["construct", "experimental_physics", "-i", str(inp), "-o", str(self.output)])
            task = TaskPath(out.getvalue().strip())
            self.assertEqual(task.parent, self.output)
            self.assertEqual((task / "sources/reference.pdf").read_bytes(), PDF)
            self.assertEqual(task.check_layout()[0]["points"], 100)
            self.assertEqual(numeric_grade.grade(task / "solution/reference", task)["score"], 100)
            self.assertEqual(numeric_grade.grade(self.base, task)["score"], 0)
            stream = "\n".join(json.dumps(dict(self.record.to_dict(), id=f"local:{i}")) for i in range(2))
            with patch("sys.stdin", io.StringIO(stream)), redirect_stdout(io.StringIO()) as quiet:
                main(["construct", "computational_physics", "-o", str(self.output), "--no-print-path"])
            self.assertEqual(quiet.getvalue(), "")
            self.assertEqual(len(list(self.output.iterdir())), 3)
            with self.assertRaises(FileExistsError):
                ExperimentalPhysicsConstructor(output=self.output).construct(self.record)

    def test_unavailable_sources_and_failed_author_leave_no_task(self):
        with self.assertRaisesRegex(ValueError, "PDF|pdf"):
            ComputationalPhysicsConstructor(output=self.output).construct(ResearchMetadata(id="x", source="x", title="x"))
        with patch.object(BaseConstructor, "author", return_value=None) as author, self.assertRaisesRegex(ValueError, "empty"):
            ComputationalPhysicsConstructor(output=self.output).construct(self.record)
        author.assert_called_once()
        self.assertEqual(list(self.output.iterdir()), [])

    def test_successful_elaboration_without_a_certificate_earns_no_credit(self):
        with patch.object(lean_grade, "compile_lean", return_value=(True, "")) as compile_step:
            ok, detail = lean_grade.verify_term([], "import Lean\n", "example_goal", "by rfl", "")
        self.assertFalse(ok)
        self.assertIn("certificate", detail)
        self.assertEqual(compile_step.call_count, 1)

    @unittest.skipUnless((LEAN_PROJECT / "lean-toolchain").is_file() and shutil.which("bwrap"),
                         "requires an offline Lean workspace")
    def test_certificate_for_a_different_proposition_is_rejected(self):
        (self.base / "environment.json").write_text(json.dumps({
            "toolchain": (LEAN_PROJECT / "lean-toolchain").read_text().strip()}))
        cmd = lean_grade.lean_command(LEAN_PROJECT, self.base)
        helper = Path(lean_grade.__file__).with_name("proof_certificate.lean").read_text()
        context = "import Lean\ndef trueGoal : Prop := True\ndef falseGoal : Prop := False\n" + helper
        cert = self.base / "proof.json"
        cert.touch()
        ok, detail = lean_grade.compile_lean(cmd, context + "\n"
            "theorem correct : trueGoal := True.intro\nrun_cmd PhysicsBenchCertificate.save `correct\n",
            certificate=cert, writable=True)
        self.assertTrue(ok, detail)
        self.assertGreater(cert.stat().st_size, 0)
        ok, detail = lean_grade.compile_lean(cmd, context + "\nrun_cmd PhysicsBenchCertificate.check `falseGoal\n",
                                           certificate=cert, receipt=lean_grade.KERNEL_RECEIPT)
        self.assertFalse(ok)
        self.assertIn("does not prove", detail)

    @unittest.skipUnless((LEAN_PROJECT / ".lake/build/lib/lean/PhysLean/Units/Dimension.olean").exists()
                         and shutil.which("bwrap"), "requires the prepared PhysLean 4.24 workspace")
    def test_theory_kernel_accepts_a_reference_and_rejects_sorry(self):
        def author(self, task, *args, **kwargs):
            for name in ("problem/statement.md", "problem/submission_spec.md", "solution/answer.md"):
                (task / name).write_text("Units of a product")
            (task / "grading/Challenge.lean").write_text(
                "import PhysLean.Units.Dimension\n"
                "def lengths : Prop := ∀ a b : Dimension, (a*b).length = a.length+b.length\n")
            (task / "grading/rubric.json").write_text('{"criteria":[{"id":"lengths","points":100,"description":"dimension"}]}')
            (task / "solution/reference/lengths.lean").write_text("by intro a b; rfl")
        with patch.object(BaseConstructor, "author", author):
            task = TheoreticalPhysicsConstructor(output=self.output, lean_project=LEAN_PROJECT).construct(self.record)
        self.assertIsInstance(task, TaskPath)
        self.assertIn("def lengths", (task / "problem/submission_spec.md").read_text())
        self.assertIn((LEAN_PROJECT / "lean-toolchain").read_text().strip(), (task / "problem/submission_spec.md").read_text())
        self.assertFalse((task / "solution/source_review.json").exists())
        self.assertEqual(lean_grade.grade(task / "solution/reference", LEAN_PROJECT, task / "grading")["score"], 100)
        (self.base / "lengths.lean").write_text("by sorry")
        self.assertEqual(lean_grade.grade(self.base, LEAN_PROJECT, task / "grading")["score"], 0)
