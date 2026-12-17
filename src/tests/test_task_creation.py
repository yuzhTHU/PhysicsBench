"""Task construction interfaces, source preservation, replay and kernel checks."""
import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from email.message import Message
from http.client import IncompleteRead
from pathlib import Path
from unittest.mock import patch

from physicsbench.cli.main import main
from physicsbench.constructor import (BaseConstructor, ComputationalPhysicsConstructor,
                                      ExperimentalPhysicsConstructor, TheoreticalPhysicsConstructor)
from physicsbench.constructor.construction_plan import read_public
from physicsbench.constructor.sources import materialize, stage_local_materials
from physicsbench.constructor import lean_grade
from physicsbench.constructor import numeric_grade
from physicsbench.constructor.research_graph import TheoreticalResearchGraph
from physicsbench.core import ResearchMetadata, TaskPath
from physicsbench.core.public_materials import check_public_materials
from physicsbench.grade import BaseGrader

PDF = b"%PDF-1.7\npaper content used in tests\n%%EOF"
LEAN_PROJECT = Path(os.getenv("PHYSICS_BENCH_LEAN_PROJECT", Path(sys.prefix) / "physlib"))


class Response(io.BytesIO):
    def __init__(self, body, content_type):
        super().__init__(body)
        self.headers = Message()
        self.headers["Content-Type"] = content_type

    def geturl(self):
        return "https://example.org/attachment"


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
            effort = "low" if cls is TheoreticalPhysicsConstructor else "max"
            self.assertEqual((opts.provider, opts.model, opts.reasoning_effort, opts.output),
                             (None, None, effort, Path("benchmark/tasks")))
        with (patch.dict("os.environ", {"PHYSICS_BENCH_API_BASE": "https://inference.example.test/v1",
                                      "PHYSICS_BENCH_MODEL": "test-model", "PHYSICS_BENCH_KEY_ENV": ""}),
              patch("physicsbench.constructor.base_constructor.subprocess.Popen") as launch):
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

    def theory_graph(self, judgment="research_judgment"):
        def node(key, kind, statement, parents):
            return {"id": key, "kind": kind, "statement": statement, "source_locator": "page 2",
                    "source_evidence": "Paper evidence", "depends_on": parents}
        return {"main_question": "Characterize the response.", "main_result_id": "law",
                "target_result_ids": ["law"], "nodes": [
            node("initial", "required_prior", "Known amplitude is 3.", []),
            node("closure", judgment, "Private closure", []),
            node("law", "result", "Private law", ["initial", "closure"]),
        ]}

    @contextmanager
    def scripted(self, cls, *, issue=None, bad_rubric=False, errata=None, check_tool=False):
        constructor = cls()
        graph = self.theory_graph(constructor.judgment_kind)
        public = {
            "question": "Characterize the response.", "assets": [],
            "inputs": [{"id": "initial", "use": "premise", "content": "Known amplitude is 3.",
                        "source_locator": "page 2", "basis": "Measured previously"}],
            "objectives": [{"id": "response", "request": "Give the response.", "scope": "Small amplitudes.",
                            "format": "Unitless scalar.", "result_ids": ["law"]}],
        }
        if constructor.measured:
            public["tables"] = [{"filename": "data.csv", "source_locator": "page 2", "description": "Measured amplitudes.",
                                 "columns": ["amplitude"], "rows": [[3]]}]
        derivation = {
            "overview": "Derive the response", "premise_checks": [
                {"id": "initial", "source_locator": "page 2", "verified": "Given amplitude is 3"}],
            "judgments": [{"id": "closure", "choice": "Close the equation", "rationale": "The setup permits it",
                           "applicability": "Small amplitudes", "alternatives": "An equivalent expansion"}],
            "steps": [{"result_ids": ["law"], "derivation": "Differentiate and substitute", "source_locator": "page 2"}],
            "deliverables": [{"id": "response", "answer": "The response is nine", "support": "The squared amplitude"}],
            "conclusion": "The response is nine", "limitations": [], "issues": [],
        }
        if errata is not None:
            derivation["errata"] = errata
        case = {"description": "A partial derivation", "observable_evidence": "One step",
                "why": "Missing the derived result", "requirement_id": "response"}
        criterion = {"id": "invented" if bad_rubric else "response", "points": 100,
                     "description": "Response", "evidence": "Correct result",
                     "partial_credit": "Partial derivation", "alternatives": "Equivalent expansion"}
        if constructor.numeric:
            criterion.update(role="discovery", atol=0.001, rtol=0.001)
        rubric = {"method": constructor.method, "criteria": [criterion]}
        public_files = {"problem/statement.md", "problem/submission_spec.md", "problem/requirements.json"}
        if constructor.measured:
            public_files.add("problem/data/data.csv")
        sources = {"sources/metadata.json", "sources/reference.pdf", "sources/data-inventory.json"}
        research = {"construct/research.json"}
        approval = {"construct/public.json"}
        answer_files = {"solution/answer.md"}
        if constructor.numeric:
            answer_files.update({f"solution/{constructor.reference_program}", "solution/reference/results.json",
                                 "solution/reference/replay.json"})

        def stage(work, logs, route, harness, prompt, *args, **kwargs):
            expected_files = {p.relative_to(work).as_posix() for p in work.rglob("*") if p.is_file()
                              and "previous_attempt" not in p.parts}
            self.assertEqual(harness, "codex")
            self.assertEqual(kwargs["science"], constructor.numeric)
            if "Write construct/research.json" in prompt:
                self.assertEqual(expected_files, sources)
                meta = json.loads((work / "sources/metadata.json").read_text())
                if meta["id"] == "review":
                    outputs = {"construct/research.json": {"out_of_scope": "review", "reason": "Review only.",
                                                           "source_locator": "page 1"}}
                else:
                    outputs = {"construct/research.json": graph}
            elif "Write construct/public.json" in prompt:
                self.assertEqual(expected_files, research | sources)
                outputs = {"construct/public.json": public}
            elif "Write construct/derivation.json" in prompt:
                self.assertEqual(expected_files, public_files | sources | research | approval)
                issues = [issue] if issue is not None and stage.calls == 2 else []
                outputs = {"construct/derivation.json": dict(derivation, issues=issues)}
            elif "Write solution/answer.md" in prompt:
                self.assertEqual(expected_files, public_files | {"construct/derivation.json"})
                self.assertNotIn("Private closure", (work / "problem/statement.md").read_text())
                outputs = {"solution/answer.md": "## response\n\nThe squared amplitude is nine."}
                if constructor.numeric:
                    if constructor.measured:
                        choose = "x = float(next(csv.DictReader((root / 'data/data.csv').open()))['amplitude'])\n"
                    else:
                        choose = ("x = float(re.search(r'amplitude is ([0-9]+)', "
                                  "(root / 'statement.md').read_text()).group(1))\n")
                    outputs[f"solution/{constructor.reference_program}"] = (
                        "import csv, json, re, sys\nimport numpy as np\nfrom pathlib import Path\n"
                        "root = Path(sys.argv[1])\n" + choose +
                        "Path(sys.argv[2]).write_text(json.dumps({'response': float(np.square(x))}))\n")
            elif "Write construct/scoring_cases.json" in prompt:
                self.assertEqual(expected_files, public_files | answer_files)
                outputs = {"construct/scoring_cases.json": {"cases": [dict(case, kind=k) for k in ("partial", "error")]}}
            elif "Write grading/rubric.json" in prompt:
                self.assertEqual(expected_files, public_files | answer_files | {"construct/scoring_cases.json"})
                outputs = {"grading/rubric.json": rubric}
            else:
                self.fail(f"Unexpected prompt {prompt}")
            stage.calls += 1
            for path, artifact in outputs.items():
                target = work / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(artifact if isinstance(artifact, str) else json.dumps(artifact), encoding="utf-8")
            if check_tool:
                result = subprocess.run([sys.executable, "-I", str(kwargs["author_check"])], cwd=work,
                                        capture_output=True, text=True, check=False, timeout=10)
                self.assertTrue(result.stdout, result.stderr)
                diagnostic = json.loads(result.stdout)
                expected_failure = bad_rubric and "grading/rubric.json" in outputs
                self.assertEqual(result.returncode, int(expected_failure), diagnostic)
                self.assertEqual(diagnostic["ok"], not expected_failure)
                self.assertIn(diagnostic["artifact"], outputs)
                if expected_failure:
                    self.assertIn("one rubric criterion per public deliverable", diagnostic["error"])
                if issue and "construct/derivation.json" in outputs and outputs["construct/derivation.json"]["issues"]:
                    self.assertEqual(diagnostic["reported_issues"], 1)
            return {"status": "finished"}

        stage.calls = 0
        with (patch("physicsbench.constructor.staged_constructor.GatewayRoute") as route,
              patch("physicsbench.constructor.staged_constructor.invoke", side_effect=stage) as invoke):
            route.return_value.configure_mock(provider="test", model="test")
            yield invoke

    def test_rejection_discards_draft_and_streams_to_next_record(self):
        stream = "\n".join(json.dumps(dict(self.record.to_dict(), id=key)) for key in ("review", "original"))
        with (self.scripted(TheoreticalPhysicsConstructor), patch("sys.stdin", io.StringIO(stream)),
              redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err):
            main(["construct", "theoretical_physics", "-o", str(self.output)])
        path, = out.getvalue().splitlines()
        self.assertEqual(json.loads(err.getvalue()), {"ok": False, "msg": "Review only. (page 1)"})
        self.assertEqual(list(self.output.iterdir()), [Path(path)])

    def test_construction_returns_candidate_without_independent_validation(self):
        with (self.scripted(TheoreticalPhysicsConstructor),
              patch.object(TaskPath, "validate", side_effect=AssertionError("Used independent validation"))):
            task = TheoreticalPhysicsConstructor(output=self.output).construct(self.record)
        self.assertIsInstance(task, TaskPath)
        self.assertTrue((task / "construct/activity.json").is_file())

    def test_authoring_errors_do_not_return_unsuitable_or_start_another_agent(self):
        with (patch("physicsbench.constructor.staged_constructor.GatewayRoute"),
              patch("physicsbench.constructor.staged_constructor.invoke",
                    return_value={"status": "error", "error": "model offline"}) as agent,
              self.assertRaisesRegex(RuntimeError, "model offline")):
            ComputationalPhysicsConstructor(output=self.output).construct(self.record)
        agent.assert_called_once()
        self.assertEqual(list(self.output.iterdir()), [])

    def test_theoretical_graph_is_typed_and_validated(self):
        graph = self.theory_graph()
        typed = TheoreticalResearchGraph.from_dict(graph)
        self.assertEqual(typed.to_dict(), graph)
        self.assertEqual(typed.ids_of("research_judgment"), {"closure"})
        self.assertEqual(typed.targets, {"law"})
        legacy = dict(graph)
        del legacy["target_result_ids"]
        self.assertEqual(TheoreticalResearchGraph.from_dict(legacy).to_dict(), legacy)
        with self.assertRaisesRegex(ValueError, "invalid node kind"):
            graph["nodes"][0]["kind"] = "experimental_protocol"
            TheoreticalResearchGraph.from_dict(graph)
        graph = self.theory_graph()
        graph["nodes"][-1]["depends_on"].remove("closure")
        with self.assertRaisesRegex(ValueError, "unique sink"):
            TheoreticalResearchGraph.from_dict(graph)
        graph = self.theory_graph()
        result = graph["nodes"][-1]
        result["depends_on"].append("left")
        graph["nodes"].extend([dict(result, id="left", depends_on=["right"]),
                               dict(result, id="right", depends_on=["left"])])
        with self.assertRaisesRegex(ValueError, "acyclic"):
            TheoreticalResearchGraph.from_dict(graph)

    def test_theoretical_cli_builds_a_locked_public_contract(self):
        with (self.scripted(TheoreticalPhysicsConstructor, check_tool=True) as invoke,
              patch("sys.stdin", io.StringIO(json.dumps(self.record.to_dict()))), redirect_stdout(io.StringIO()) as out):
            main(["construct", "theoretical_physics", "-o", str(self.output)])
        task = TaskPath(out.getvalue().strip())
        self.assertEqual(invoke.call_count, 6)
        self.assertEqual((task / "sources/reference.pdf").read_bytes(), PDF)
        self.assertEqual(json.loads((task / "construct/research.json").read_text()), self.theory_graph())
        self.assertNotIn("tables", json.loads((task / "construct/public.json").read_text()))
        self.assertEqual(task.validate()[0]["points"], 100)
        requirements = json.loads((task / "problem/requirements.json").read_text())
        self.assertEqual([row["id"] for row in requirements], ["response"])
        self.assertNotIn("result_ids", requirements[0])
        self.assertEqual(task.check_layout()[0]["deliverable"], requirements[0])

    def test_theoretical_constructor_repairs_the_public_contract(self):
        issue = {"kind": "source_mismatch", "public_id": "initial", "source_locator": "page 3",
                 "problem": "Dropped brackets", "correction": "Restore the brackets"}
        with self.scripted(TheoreticalPhysicsConstructor, issue=issue, check_tool=True) as invoke:
            task = TheoreticalPhysicsConstructor(output=self.output).construct(self.record)
        self.assertEqual(invoke.call_count, 8)
        self.assertIn("Restore the brackets", invoke.call_args_list[3].args[4])
        activity = json.loads((task / "construct/activity.json").read_text())
        self.assertEqual(activity["stages"][2]["public_issues"], [issue])

    def test_source_erratum_requires_independent_evidence_and_stays_private(self):
        erratum = {"printed_locator": "page 3 text", "printed": "amplitude times 2", "corrected": "amplitude squared",
                   "justification": "Substitution in the separate equation reproduces the reported value.",
                   "evidence": [{"source_locator": "page 4 Eq. 7", "check": "3 squared is 9, which is reported."}]}
        with self.scripted(TheoreticalPhysicsConstructor, errata=[erratum]):
            task = TheoreticalPhysicsConstructor(output=self.output).construct(self.record)
        derivative = json.loads((task / "construct/derivation.json").read_text())
        self.assertEqual(derivative["errata"], [erratum])
        self.assertNotIn("amplitude squared", (task / "problem/statement.md").read_text())
        erratum["evidence"][0]["source_locator"] = erratum["printed_locator"]
        with (self.scripted(TheoreticalPhysicsConstructor, errata=[erratum]),
              self.assertRaisesRegex(ValueError, "independent source locator")):
            TheoreticalPhysicsConstructor(output=self.base / "another").construct(self.record)

    def test_theoretical_rubric_cannot_add_an_unrequested_deliverable(self):
        with self.scripted(TheoreticalPhysicsConstructor, bad_rubric=True, check_tool=True), self.assertRaisesRegex(
            ValueError, "one rubric criterion per public deliverable"
        ):
            TheoreticalPhysicsConstructor(output=self.output).construct(self.record)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_theoretical_format_retry_receives_its_own_draft(self):
        task = self.base / "task"
        task.mkdir()
        artifact = "construct/research.json"
        bad = {"wrong": True}
        graph = self.theory_graph()

        def author(work, logs, route, harness, prompt, *args, **kwargs):
            previous = work / "previous_attempt" / artifact
            if previous.is_file():
                self.assertEqual(json.loads(previous.read_text()), bad)
                self.assertIn("Previous attempt did not match", prompt)
            (work / artifact).write_text(json.dumps(graph if previous.is_file() else bad))
            return {"status": "finished"}

        activity = []
        instance = TheoreticalPhysicsConstructor()
        with patch("physicsbench.constructor.staged_constructor.invoke", side_effect=author) as invoke:
            result = instance._stage(task, None, activity, "research", "Write the graph",
                                     inputs=(), outputs=(artifact,), check=instance._read_research)
        self.assertEqual(invoke.call_count, 2)
        self.assertEqual(result.to_dict(), graph)
        self.assertIn("format_feedback", activity[0])

    def test_public_directory_must_supply_referenced_inputs(self):
        problem = self.base / "problem"
        folder = problem / "data"
        folder.mkdir(parents=True)
        (folder / "measurements.csv").write_text("x,y\n1,2")
        doc = problem / "statement.md"
        doc.write_text(r"已知 $[x](1+βᵢ^(−1/2))$，以及 \([y](1+x)\)、\[[z](y+x)\]。"
                       "[数据](data/measurements.csv)。提交 output/results.json。")
        (folder / "readme.md").write_text("[题面](../statement.md)")
        check_public_materials(problem)
        for mention in ("solution/answer.md", "参见互联网资料", "参见原论文", "请查阅该论文。", "See the paper for the data.",
                        "Use equation (8) in the article.", "../elsewhere.csv",
                        "[附件](missing.csv)", "[a]: %2E%2E/outside.pdf", "读取 missing.csv",
                        "https://example.org", "看文件 /home/author/input", "见 arXiv:2612.12520",
                        "$[x](1+y)$ and [data](missing.csv)", r"$\href{https://example.org}{x}$"):
            with self.subTest(mention=mention), self.assertRaises(ValueError):
                doc.write_text(mention)
                check_public_materials(problem)
        doc.write_text("Use the measurements.")
        with patch("physicsbench.core.public_materials.INPUT_LIMIT", 4), self.assertRaisesRegex(ValueError, "100 MB"):
            check_public_materials(problem)

    def test_public_author_cannot_supply_an_unstaged_asset(self):
        task = self.base / "task"
        source = task / "sources/data"
        source.mkdir(parents=True)
        (source / "measured.csv").write_text("x\n1\n")
        artifact = "construct/public.json"

        def author(work, logs, route, harness, prompt, *args, **kwargs):
            self.assertEqual(json.loads((work / "sources/data-inventory.json").read_text()), ["data/measured.csv"])
            if not (work / "previous_attempt" / artifact).exists():
                (work / "sources/data/invented.csv").write_text("x\n42\n")
            else:
                self.assertIn("Files were added to a staged input directory", prompt)
            (work / artifact).write_text("{}")
            return {"status": "finished"}

        activity = []
        with patch("physicsbench.constructor.staged_constructor.invoke", side_effect=author) as invoke:
            TheoreticalPhysicsConstructor()._stage(task, None, activity, "public", "Select the asset",
                                                   inputs=("sources",), outputs=(artifact,), check=lambda _: None)
        self.assertEqual(invoke.call_count, 2)
        self.assertFalse((source / "invented.csv").exists())

    def test_experimental_public_plan_requires_packaged_measurements(self):
        task = self.base / "task"
        (task / "construct").mkdir(parents=True)
        (task / "sources").mkdir()
        graph = TheoreticalResearchGraph.from_dict(self.theory_graph())
        plan = {"question": "Find the response.", "inputs": [], "assets": [], "tables": [],
                "objectives": [{"id": "response", "request": "Find the response.", "scope": "Small amplitudes.",
                                "format": "Unitless scalar.", "result_ids": ["law"]}]}
        (task / "construct/public.json").write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError, "actual pre-inference measurements"):
            read_public(task, graph, task / "sources", measured=True)

    def test_theory_public_plan_normalizes_legacy_empty_tables_and_rejects_rows(self):
        task = self.base / "task"
        (task / "construct").mkdir(parents=True)
        (task / "sources").mkdir()
        graph = TheoreticalResearchGraph.from_dict(self.theory_graph())
        plan = {"question": "Find the response.", "inputs": [], "assets": [],
                "objectives": [{"id": "response", "request": "Find the response.", "scope": "Small amplitudes.",
                                "format": "Unitless scalar.", "result_ids": ["law"]}], "tables": []}
        public = task / "construct/public.json"
        public.write_text(json.dumps(plan))
        self.assertNotIn("tables", read_public(task, graph, task / "sources", measured=False))
        plan["tables"] = [{"filename": "observations.csv"}]
        public.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError, "Remove tables from this public plan"):
            read_public(task, graph, task / "sources", measured=False)

    def test_download_retains_publisher_file_format_from_content_disposition(self):
        dest = self.base / "sources"
        dest.mkdir()
        record = ResearchMetadata.from_dict(dict(self.record.to_dict(), data_urls=["https://example.org/download"]))
        download = Response(b"x,y\n1,2\n", "application/octet-stream")
        download.headers["Content-Disposition"] = 'attachment; filename="measurements.csv"'
        with patch("physicsbench.constructor.sources.urlopen", return_value=download):
            materialize(record, dest, supplements=False, data=True)
        self.assertEqual((dest / "data/01.csv").read_bytes(), b"x,y\n1,2\n")
        item, = json.loads((dest / "attachments.json").read_text())
        self.assertEqual((item["status"], item["url"]), ("included", "https://example.org/download"))

    def test_materialize_discovers_and_deduplicates_publisher_data(self):
        dest = self.base / "sources"
        dest.mkdir()
        local = self.base / "materials"
        local.mkdir()
        (local / "observations.csv").write_bytes(b"x\n1\n")
        doi = "10.1038/s12345-026-12345-6"
        url = "https://static-content.springer.com/esm/art%3A10.1038%2Fs12345-026-12345-6/MediaObjects/study.csv"
        html = (f'<a data-track-label="Source data Fig. 1" href="{url}">Data</a>'
                f'<a data-track-label="Supplementary code" href="{url.replace("study.csv", "code.zip")}">Code</a>')
        record = ResearchMetadata.from_dict(dict(self.record.to_dict(), doi=doi))
        with patch("physicsbench.constructor.sources.urlopen", side_effect=[Response(html.encode(), "text/html"),
                                                                             Response(b"x\n1\n", "text/csv")]) as fetch:
            materialize(record, dest, supplements=False, data=True)
        stage_local_materials(local, dest)
        self.assertEqual(fetch.call_count, 2)
        remote, copied = json.loads((dest / "attachments.json").read_text())
        self.assertEqual(remote["url"], url)
        self.assertEqual((copied["status"], copied["file"]), ("duplicate", remote["file"]))

    def test_incomplete_publisher_response_preserves_staged_material(self):
        dest = self.base / "sources"
        dest.mkdir()
        record = ResearchMetadata.from_dict(dict(self.record.to_dict(), doi="10.1038/s12345-026-12345-6"))
        response = Response(b"", "text/html")
        with (patch.object(response, "read", side_effect=IncompleteRead(b"truncated")),
              patch("physicsbench.constructor.sources.urlopen", return_value=response), redirect_stderr(io.StringIO())):
            materialize(record, dest, supplements=False, data=True)
        self.assertEqual((dest / "reference.pdf").read_bytes(), PDF)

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

    @unittest.skipUnless(shutil.which("bwrap"), "requires the offline numeric runtime")
    def test_file_and_pipe_numeric_constructors_and_collision(self):
        relative = dict(self.record.to_dict(), pdf_path=self.pdf.name)
        inp = self.base / "input.json"
        inp.write_text(json.dumps(relative, indent=2))
        with self.scripted(ExperimentalPhysicsConstructor, check_tool=True):
            out = io.StringIO()
            with redirect_stdout(out):
                main(["construct", "experimental_physics", "-i", str(inp), "-o", str(self.output)])
            task = TaskPath(out.getvalue().strip())
            self.assertEqual(task.parent, self.output)
            self.assertEqual((task / "sources/reference.pdf").read_bytes(), PDF)
            self.assertEqual(task.validate()[0]["points"], 100)
            self.assertEqual(numeric_grade.grade(task / "solution/reference", task)["score"], 100)
            self.assertEqual(numeric_grade.grade(self.base, task)["score"], 0)
            self.assertEqual(json.loads((task / "solution/reference/results.json").read_text()), {"response": 9.0})
            with patch("physicsbench.grade.base_grader.run_agent", side_effect=AssertionError("numeric grading used a model")):
                report = BaseGrader().grade_report(task, task / "solution/reference")
            self.assertEqual(report["score"], 100)
            self.assertEqual(report["metadata"]["agent"], "numeric")
            with self.assertRaises(FileExistsError):
                ExperimentalPhysicsConstructor(output=self.output).construct(self.record)

        with self.scripted(ComputationalPhysicsConstructor):
            stream = "\n".join(json.dumps(dict(self.record.to_dict(), id=f"local:{i}")) for i in range(2))
            with patch("sys.stdin", io.StringIO(stream)), redirect_stdout(io.StringIO()) as quiet:
                main(["construct", "computational_physics", "-o", str(self.output), "--no-print-path"])
        self.assertEqual(quiet.getvalue(), "")
        self.assertEqual(len(list(self.output.iterdir())), 3)

    def test_unavailable_sources_and_failed_author_leave_no_task(self):
        with (patch("physicsbench.constructor.staged_constructor.GatewayRoute"),
              self.assertRaisesRegex(ValueError, "PDF|pdf")):
            ComputationalPhysicsConstructor(output=self.output).construct(ResearchMetadata(id="x", source="x", title="x"))
        with (patch("physicsbench.constructor.staged_constructor.GatewayRoute"),
              patch("physicsbench.constructor.staged_constructor.invoke", return_value={"status": "finished"}) as agent,
              self.assertRaisesRegex(ValueError, "research.json")):
            ComputationalPhysicsConstructor(output=self.output).construct(self.record)
        self.assertEqual(agent.call_count, 2)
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
        task = TaskPath(self.base / "legacy")
        task.scaffold("solution/reference")
        (task / "grading/Challenge.lean").write_text(
            "import PhysLean.Units.Dimension\n"
            "def lengths : Prop := ∀ a b : Dimension, (a*b).length = a.length+b.length\n")
        (task / "grading/rubric.json").write_text('{"criteria":[{"id":"lengths","points":100,"description":"dimension"}]}')
        (task / "grading/environment.json").write_text(json.dumps({"toolchain": (LEAN_PROJECT / "lean-toolchain").read_text().strip()}))
        shutil.copyfile(Path(lean_grade.__file__).with_name("proof_certificate.lean"), task / "grading/proof_certificate.lean")
        (task / "solution/reference/lengths.lean").write_text("by intro a b; rfl")
        self.assertEqual(lean_grade.grade(task / "solution/reference", LEAN_PROJECT, task / "grading")["score"], 100)
        (self.base / "lengths.lean").write_text("by sorry")
        self.assertEqual(lean_grade.grade(self.base, LEAN_PROJECT, task / "grading")["score"], 0)
