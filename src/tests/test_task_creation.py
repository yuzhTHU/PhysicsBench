"""Task construction interfaces, source preservation, inline checks, revision, rejection auditing, replay and kernel checks."""
import argparse
import inspect
import io
import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from email.message import Message
from http.client import IncompleteRead
from pathlib import Path
from unittest.mock import patch

from physicsbench.cli.main import main
from physicsbench.constructor import (BaseConstructor, ComputationalPhysicsConstructor,
                                      ExperimentalPhysicsConstructor, TaskRejection,
                                      TheoreticalPhysicsConstructor, UnsuitableResearch)
from physicsbench.constructor import harbor_task, lean_grade, numeric_grade
from physicsbench.constructor.construction_plan import read_public
from physicsbench.constructor.research_graph import TheoreticalResearchGraph
from physicsbench.constructor.sources import materialize, stage_local_materials
from physicsbench.core import ResearchMetadata, TaskPath
from physicsbench.core.public_materials import check_public_materials
from physicsbench.grade import BaseGrader
from physicsbench.run import CodexRunner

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
        self.assertEqual(BaseConstructor.__abstractmethods__,
                         {"build_dag", "build_problem", "build_solution", "build_grading"})
        self.assertTrue(issubclass(TheoreticalPhysicsConstructor, BaseConstructor))
        for method_name in ("build_dag", "build_problem", "build_solution", "build_grading"):
            sig = inspect.signature(getattr(TheoreticalPhysicsConstructor, method_name))
            params = list(sig.parameters.values())
            self.assertEqual([p.name for p in params], ["self", "task"])
            self.assertEqual(params[1].annotation, TaskPath)
            self.assertEqual(sig.return_annotation, TaskPath)

        for cls in (ExperimentalPhysicsConstructor, TheoreticalPhysicsConstructor, ComputationalPhysicsConstructor):
            p = cls.get_parser()
            self.assertIsInstance(p, argparse.ArgumentParser)
            opts = p.parse_args([])
            effort = "low"
            self.assertEqual(cls().reasoning_effort, effort)
            self.assertEqual(cls(reasoning_effort="high").reasoning_effort, "high")
            self.assertEqual((opts.provider, opts.model, opts.reasoning_effort, opts.output),
                             (None, None, effort, Path("benchmark/tasks")))
            self.assertEqual((opts.include_data, opts.supplements, opts.include_code), (True, True, True))
        with (patch.dict("os.environ", {"PHYSICS_BENCH_API_BASE": "https://inference.example.test/v1",
                                        "PHYSICS_BENCH_MODEL": "test-model", "PHYSICS_BENCH_KEY_ENV": ""}),
              patch("physicsbench.constructor.base_constructor.subprocess.Popen") as launch):
            process = launch.return_value.__enter__.return_value
            process.returncode = 0

            def final_message(*args, **kwargs):
                argv = launch.call_args.args[0]
                Path(argv[argv.index("--output-last-message") + 1]).write_text('{"status":"ready","msg":"done"}')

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
    def scripted(
        self,
        cls,
        *,
        bad_rubric=False,
        errata=None,
        check_tool=False,
        public_unsuitable_once=False,
        derivation_unsuitable_once=False,
        stage_decisions=None,
        post_revision_finding=False,
        discovery_failures=(),
        shortcut_score=50,
        reference_score=100,
        incomplete_solution=False,
        misquoted_once=False,
        final_decision="ACCEPT",
        audit_decisions=None,
    ):
        constructor = cls()
        stage_decisions = dict(stage_decisions or {})
        audit_iter = iter(audit_decisions or ())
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
        case = {"description": "A scoring case", "observable_evidence": "Observable step",
                "why": "Distinguishes mastery", "requirement_id": "response"}
        criterion = {"id": "invented" if bad_rubric else "response", "points": 100,
                     "description": "Response", "evidence": "Correct result",
                     "partial_credit": "Partial derivation", "alternatives": "Equivalent expansion"}
        if constructor.numeric:
            criterion.update(role="discovery", atol=0.001, rtol=0.001)
        rubric = {"method": constructor.method, "criteria": [criterion]}
        public_files = {"problem/requirements.json"}
        public_files.update({"problem/instruction.md"} if constructor.harbor else
                            {"problem/statement.md", "problem/submission_spec.md"})
        if constructor.measured:
            public_files.add("problem/data/data.csv")
        research = {"construct/research.json"}
        approval = {"construct/public.json"}
        answer_files = {"solution/answer.md"}
        if constructor.harbor:
            answer_files.add("solution/solve.sh")
        if constructor.numeric:
            answer_files.update({f"solution/{constructor.reference_program}", "solution/reference/results.json",
                                 "solution/reference/replay.json"})

        derivation_calls = 0

        def stage(work, logs, route, harness, prompt, *args, **kwargs):
            nonlocal derivation_calls, public_unsuitable_once
            expected_files = {p.relative_to(work).as_posix() for p in work.rglob("*") if p.is_file()
                              and "previous_attempt" not in p.parts}
            self.assertEqual(harness, "codex")
            self.assertEqual(kwargs["science"], constructor.numeric)
            if "Write construct/research.json" in prompt:
                self.assertTrue({"sources/metadata.json", "sources/reference.pdf", "sources/data-inventory.json"} <= expected_files)
                meta = json.loads((work / "sources/metadata.json").read_text())
                if meta["id"] == "review" and "overruled by the audit reviewer" not in prompt:
                    outputs = {"construct/research.json": {"out_of_scope": "review", "reason": "Review only.",
                                                           "source_locator": "page 1"}}
                else:
                    outputs = {"construct/research.json": graph}
            elif "Write construct/public.json" in prompt:
                self.assertTrue((research | {"sources/metadata.json", "sources/reference.pdf"}) <= expected_files)
                if public_unsuitable_once:
                    public_unsuitable_once = False
                    self.assertIn("missing_open_data", prompt)
                    outputs = {"construct/public.json": {
                        "unsuitable": "missing_open_data", "reason": "Missing amplitude data.",
                        "source_locator": "page 2",
                    }}
                else:
                    outputs = {"construct/public.json": public}
            elif "Write construct/derivation.json" in prompt:
                derivation_calls += 1
                self.assertTrue((public_files | research | approval | {"sources/metadata.json", "sources/reference.pdf"}) <= expected_files)
                if derivation_unsuitable_once and derivation_calls == 1:
                    outputs = {"construct/derivation.json": {
                        "unsuitable": "missing_open_data",
                        "reason": "Key calibration table not open-sourced.",
                        "source_locator": "page 2",
                    }}
                else:
                    outputs = {"construct/derivation.json": derivation}
            elif "Write solution/answer.md" in prompt:
                self.assertEqual(expected_files, public_files | {"construct/derivation.json"})
                self.assertNotIn("Private closure", (work / ("problem/instruction.md" if constructor.harbor else "problem/statement.md")).read_text())
                outputs = {"solution/answer.md": "## response\n\nThe squared amplitude is nine."}
                if constructor.numeric:
                    if "Revise the solution artifacts" in prompt:
                        prior = work / "previous_attempt/solution"
                        self.assertTrue((prior / constructor.reference_program).is_file())
                        self.assertFalse((prior / "reference").exists())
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
                outputs = {"construct/scoring_cases.json": {
                    "cases": [dict(case, kind=k) for k in ("correct", "partial", "error")]
                }}
            elif "Write grading/rubric.json" in prompt:
                self.assertEqual(expected_files, public_files | answer_files | {"construct/scoring_cases.json"})
                outputs = {"grading/rubric.json": rubric}
            else:
                self.fail(f"Unexpected authoring prompt {prompt}")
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
            return {"status": "finished"}

        expectations = {
            "cases": [
                {"id": "right", "kind": "correct", "min_score": 90, "max_score": 100, "rationale": "full"},
                {"id": "partial", "kind": "partial", "min_score": 30, "max_score": 60, "rationale": "half"},
                {"id": "wrong", "kind": "incorrect", "min_score": 0, "max_score": 10, "rationale": "wrong"},
            ],
            "comparisons": [
                {"higher": "right", "lower": "partial", "rationale": "more complete"},
                {"higher": "partial", "lower": "wrong", "rationale": "has valid steps"},
            ],
        }

        def review_agent(work, prompt, schema, log, **kwargs):
            review_agent.calls.append(log.name)
            if log.stem.startswith("reading_"):
                return {key: f"Reading {log.stem}" for key in
                        ("known", "target", "constraints", "deliverables", "ambiguities", "alternatives")}
            if log.name in {"source.jsonl", "problem.jsonl", "solution.jsonl"}:
                return {"markdown": "Line 1 claim\nLine 2 regime"}
            if log.name == "generate_cases.jsonl":
                scores_by_id = {"right": 9.0, "partial": 9.0, "wrong": 0.0}
                for item in expectations["cases"]:
                    dest = work / "submissions" / item["id"]
                    dest.mkdir(parents=True, exist_ok=True)
                    if constructor.numeric:
                        (dest / "results.json").write_text(
                            json.dumps({"response": scores_by_id[item["id"]]} if item["id"] != "partial" else {}),
                            encoding="utf-8",
                        )
                    else:
                        (dest / "submission.md").write_text(f"## response\n\nCase {item['id']}", encoding="utf-8")
                if "shortcut_id" in schema["properties"]:
                    return dict(expectations, shortcut_id="partial", alternative_id="right",
                                alternative_change="use conservation", alternative_check="small amplitude")
                return expectations
            if log.name in {"review.jsonl", "review_retry.jsonl"}:
                scope_dir = log.parent.parent.name
                attempt_name = log.parent.parent.parent.name
                findings = []
                if post_revision_finding and attempt_name == "attempt_2" and scope_dir == "problem_clarity":
                    findings = [{
                        "severity": "minor",
                        "area": "problem",
                        "risk": "轻微符号提示",
                        "details": "重构后仍保留了一处非致命的符号习惯差异。",
                        "evidence": [{"file": "problem/instruction.md" if constructor.harbor else "problem/statement.md", "start_line": 1, "end_line": 1}],
                    }]
                result = {"review": f"Checked {scope_dir} ({attempt_name}).", "findings": findings}
                if "alternative" in schema["properties"]:
                    result["alternative"] = dict(valid=True, fair=True, derivation="independent", deductions="none")
                if "judgments" in schema["properties"]:
                    self.assertTrue((work / "problem/instruction.md").is_file())
                    self.assertTrue((work / "construct/research.json").is_file())
                    self.assertTrue((work / "blind.json").is_file())
                    self.assertFalse((work / "construct/public.json").exists())
                    self.assertNotIn("Measured previously", (work / "public_map.json").read_text())
                    result.update(deletion_tests=[dict(id=k, necessary=True, removable_hint=False, effect="changes input",
                                                      faithful=True, source_check="verified page 1")
                                                  for k in ("input:initial", "question")],
                                  target_checks=[dict(id="law", motivated=True, disclosed=False, evidence="response", anchor="Characterize")],
                                  solvability=dict(anchor="amplitude", inference="square", alternative="linear", discriminator="scaling",
                                                   underdetermined=False))
                    result.update(judgments=[{"id": "closure", "public_effect": "Unspecified", "disclosure": "open"}],
                                  independent_step="Find a closure", preserves_target=True,
                                  preserves_discovery=True, rationale="Checked public scope and closure.")
                    if misquoted_once and log.name == "review.jsonl":
                        result["solvability"]["anchor"] = "Private closure"
                    for attempt, flag in discovery_failures:
                        if attempt == attempt_name:
                            result[flag] = False
                if scope_dir == "solution_consistency" and constructor.harbor:
                    self.assertTrue((work / "problem/instruction.md").is_file())
                    self.assertTrue((work / "solution/answer.md").is_file())
                    self.assertIn("deliverables", schema["properties"])
                    result["targets"] = [dict(id="law", complete=True, support="square")]
                    result["deliverables"] = [dict(id="response", support="Check table in response",
                                                   complete=not incomplete_solution or attempt_name == "attempt_2")]
                return result
            if log.name == "stage_decision.jsonl":
                stage_key = log.parent.parent.parent.name  # problem | solution | grading
                step_name = f"build_{stage_key}"
                chosen = stage_decisions.get(step_name, "ACCEPT")
                return {"decision": chosen, "reason": f"Stage {step_name} decision: {chosen}"}
            if log.name == "final_decision.jsonl":
                review_agent.final_prompts.append(prompt)
                return {"decision": final_decision, "reason": f"Final decision: {final_decision}"}
            if log.name.startswith("rejection_audit_"):
                chosen = next(audit_iter, "UPHOLD")
                result = {"decision": chosen, "reason": f"Audit decision: {chosen}"}
                if "already_valid" in schema["properties"]:
                    result.update(already_valid=True, refutations=[])
                return result
            self.fail(f"Unexpected review agent log {log}")

        def grader_agent(work, prompt, schema, log, **options):
            if options.get("inference") is not None:
                options["inference"].update(provider="test", model="test")
            sub = work / "run/submission.md"
            text = sub.read_text(encoding="utf-8") if sub.is_file() else ""
            score = 100 if "right" in text else (shortcut_score if "partial" in text else 0)
            if text == "## response\n\nThe squared amplitude is nine.":
                score = reference_score
            return {"criteria": [{"id": "response", "score": score, "comment": f"Scored {score}"}]}

        def blind_call(prompt, material, **kwargs):
            if set(material) == {"question"}:
                return {"edits": []}, {}
            if "targets" in material:
                self.assertEqual(set(material), {"instruction", "targets"})
                self.assertEqual(set(material["targets"][0]), {"id", "claim"})
                return dict(targets=[dict(id="law", link_given=False, outcome_given=False, anchor="Characterize", counterfactual="value still unknown")]), {}
            if "instruction" in material:
                self.assertEqual(set(material), {"instruction"})
                self.assertNotIn("Private law", material["instruction"])
                return dict(target="response", first_inference="square", competitor="linear",
                            test="compare scaling", limits="small amplitudes"), {}
            self.assertEqual(material, {"question": public["question"], "inputs": ["Known amplitude is 3."],
                                        "materials": []})
            return dict(question_audit="Neutral", inputs=[dict(index=0, keep=True, reason="sets scale")]), {}

        stage.calls = 0
        review_agent.calls = []
        review_agent.final_prompts = []
        with (patch("physicsbench.constructor.staged_constructor.GatewayRoute") as route,
              patch("physicsbench.constructor.staged_constructor.invoke", side_effect=stage) as invoke_mock,
              patch("physicsbench.constructor._review.run_agent", side_effect=review_agent) as review_mock,
              patch("physicsbench.constructor._exploration.GatewayAPI") as gateway,
              patch("physicsbench.grade.base_grader.run_agent", side_effect=grader_agent)):
            route.return_value.configure_mock(provider="test", model="test")
            gateway.return_value.chat_json.side_effect = blind_call
            invoke_mock.review_agent = review_agent
            invoke_mock.review_mock = review_mock
            yield invoke_mock

    def test_rejection_discards_draft_and_streams_to_next_record(self):
        stream = "\n".join(json.dumps(dict(self.record.to_dict(), id=key)) for key in ("review", "original"))
        with (self.scripted(TheoreticalPhysicsConstructor, audit_decisions=["UPHOLD"]),
              patch("sys.stdin", io.StringIO(stream)),
              redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err):
            main(["construct", "theoretical_physics", "-o", str(self.output)])
        path, = out.getvalue().splitlines()
        self.assertEqual(json.loads(err.getvalue()), {"ok": False, "msg": "Review only. (page 1)"})
        self.assertEqual(list(self.output.iterdir()), [Path(path)])

    def test_construct_raises_rejection_in_python_when_auditor_upholds(self):
        review_record = ResearchMetadata(id="review", source="local", title="Review paper", pdf_path=self.pdf)
        with (self.scripted(TheoreticalPhysicsConstructor, audit_decisions=["UPHOLD"]),
              self.assertRaisesRegex(UnsuitableResearch, "Review only")):
            TheoreticalPhysicsConstructor(output=self.output).construct(review_record)
        self.assertIs(TaskRejection, UnsuitableResearch)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_rejection_audit_overrules_rejections_across_dag_derivation_stage_and_final_review(self):
        # 1. Overrule build_dag rejection + overrule derivation rejection + overrule stage DISCARD + overrule final DISCARD
        review_record = ResearchMetadata(id="review", source="local", title="Has hidden theory", pdf_path=self.pdf)
        with self.scripted(
            TheoreticalPhysicsConstructor,
            derivation_unsuitable_once=True,
            stage_decisions={"build_problem": "DISCARD"},
            final_decision="DISCARD",
            audit_decisions=["OVERRULE", "OVERRULE", "OVERRULE", "OVERRULE"],
        ):
            task = TheoreticalPhysicsConstructor(output=self.output).construct(review_record)
        self.assertIsInstance(task, TaskPath)
        audits = json.loads((task / "construct/validation/rejection_audits.json").read_text())
        self.assertEqual([row["step"] for row in audits],
                         ["build_dag", "build_problem", "build_solution", "final_review"])
        self.assertTrue(all(row["decision"] == "OVERRULE" for row in audits))
        checks = json.loads((task / "construct/checks.json").read_text())
        self.assertEqual(checks["problem"]["decision"], "OVERRULED_DISCARD")
        self.assertTrue(checks["problem"]["revised"])

    def test_stage_revise_reconstructs_once_without_reasking_stage_agent_and_hands_issues_to_final_agent(self):
        with self.scripted(
            TheoreticalPhysicsConstructor,
            stage_decisions={
                "build_problem": "REVISE",
                "build_solution": "REVISE",
                "build_grading": "REVISE",
            },
            post_revision_finding=True,
        ) as invoke_mock:
            task = TheoreticalPhysicsConstructor(output=self.output).construct(self.record)

        # Authoring calls: 1 (dag) + 2 (public x2) + 4 (derivation+answer x2) + 4 (cases+rubric x2) = 11
        self.assertEqual(invoke_mock.call_count, 11)
        # Stage decision agent called ONLY ONCE per stage (3 times total), never re-asked after attempt_2!
        self.assertEqual(invoke_mock.review_agent.calls.count("stage_decision.jsonl"), 3)
        checks = json.loads((task / "construct/checks.json").read_text())
        for key in ("problem", "solution", "grading"):
            self.assertEqual(checks[key]["decision"], "REVISE")
            self.assertTrue(checks[key]["revised"])
            self.assertIsNotNone(checks[key]["post_revision_checks"])
        self.assertEqual(len(checks["problem"]["remaining_findings"]), 1)
        # Final acceptance agent received the post-revision remaining issue
        self.assertEqual(len(invoke_mock.review_agent.final_prompts), 1)
        self.assertIn("轻微符号提示", invoke_mock.review_agent.final_prompts[0])

    def test_incomplete_quantitative_answer_forces_revision(self):
        with self.scripted(TheoreticalPhysicsConstructor, incomplete_solution=True):
            task = TheoreticalPhysicsConstructor(output=self.output).construct(self.record)
        checks = json.loads((task / "construct/checks.json").read_text())["solution"]
        self.assertEqual(checks["decision"], "REVISE")
        self.assertFalse(checks["remaining_findings"])

    def test_shortcut_must_be_compared_and_score_below_full_answer(self):
        from physicsbench.constructor._review import _require_shortcut_pairs

        cases = [{"id": "right", "kind": "correct"}, {"id": "partial", "kind": "partial"}]
        with self.assertRaisesRegex(ValueError, "fully justified"):
            _require_shortcut_pairs(dict(cases=cases, shortcut_id="partial", comparisons=[]))
        with self.scripted(TheoreticalPhysicsConstructor, shortcut_score=100), self.assertRaisesRegex(
            TaskRejection, "未超过"
        ):
            TheoreticalPhysicsConstructor(output=self.output).construct(self.record)

    def test_shortcut_above_predeclared_ceiling_blocks_even_if_ranked_second(self):
        with self.scripted(TheoreticalPhysicsConstructor, shortcut_score=99), self.assertRaisesRegex(
            TaskRejection, "超过预设上限"
        ):
            TheoreticalPhysicsConstructor(output=self.output).construct(self.record)

    def test_reference_replay_below_positive_floor_blocks_publication(self):
        with self.scripted(TheoreticalPhysicsConstructor, reference_score=81), self.assertRaisesRegex(
            TaskRejection, "参考解回放"
        ):
            TheoreticalPhysicsConstructor(output=self.output).construct(self.record)

    def test_discovery_review_requires_complete_judgment_coverage(self):
        from physicsbench.constructor._review import _discovery_check

        row = {"id": "closure", "public_effect": "Not hinted", "disclosure": "open"}
        result = dict(independent_step="Construct a proof", preserves_target=True,
                      preserves_discovery=True, rationale="Nontrivial proof remains.")
        for rows in ([], [row, row], [dict(row, id="other")]):
            with self.assertRaisesRegex(ValueError, "exactly once"):
                _discovery_check(dict(result, judgments=rows), self.theory_graph(), self.output)
        self.assertEqual(_discovery_check(dict(result, judgments=[]), {"nodes": []}, self.output), [])
        for classification in ("open", "necessary", "avoidable_hint"):
            review = dict(result, judgments=[dict(row, disclosure=classification)])
            findings = _discovery_check(review, self.theory_graph(), self.output)
            self.assertEqual(bool(findings), classification == "avoidable_hint")

    def test_recheck_bad_quote_without_rewriting_problem(self):
        with self.scripted(TheoreticalPhysicsConstructor, misquoted_once=True) as calls:
            task = TheoreticalPhysicsConstructor(output=self.output).construct(self.record)
        self.assertEqual(calls.call_count, 6)
        self.assertEqual(calls.review_agent.calls.count("review_retry.jsonl"), 1)
        evidence = task / "construct/validation/problem/attempt_1/problem_consistency"
        self.assertTrue((evidence / "invalid_review.json").is_file())
        self.assertEqual(json.loads((evidence / "findings.json").read_text()), [])

    def test_revise_leaked_route_or_weakened_target_despite_accept(self):
        for flag in ("preserves_discovery", "preserves_target"):
            with self.subTest(flag=flag), self.scripted(
                TheoreticalPhysicsConstructor, discovery_failures=[("attempt_1", flag)]
            ):
                task = TheoreticalPhysicsConstructor(output=self.output).construct(self.record)
                checks = json.loads((task / "construct/checks.json").read_text())["problem"]
                self.assertEqual(checks["decision"], "REVISE")
                self.assertFalse(checks["remaining_findings"])
                shutil.rmtree(task)

    def test_second_problem_repair_is_checked_again(self):
        with self.scripted(TheoreticalPhysicsConstructor, discovery_failures=[
                ("attempt_1", "preserves_target"), ("attempt_2", "preserves_discovery")]):
            task = TheoreticalPhysicsConstructor(output=self.output).construct(self.record)
        checks = json.loads((task / "construct/checks.json").read_text())
        self.assertEqual(checks["problem"]["remaining_findings"], [])
        self.assertIn("attempt_3", checks["problem"]["post_revision_checks"][0]["evidence_dir"])

    def test_unresolved_discovery_blocker_cannot_be_overruled(self):
        with self.scripted(TheoreticalPhysicsConstructor, audit_decisions=["OVERRULE"],
                           discovery_failures=[("attempt_1", "preserves_target"),
                                               ("attempt_2", "preserves_discovery"),
                                               ("attempt_3", "preserves_discovery")]):
            with self.assertRaisesRegex(TaskRejection, "Unresolved blocking"):
                TheoreticalPhysicsConstructor(output=self.output).construct(self.record)
            self.assertFalse(list(self.output.iterdir()))

    def test_missing_public_inputs_are_audited_before_rendering(self):
        for cls in (TheoreticalPhysicsConstructor, ComputationalPhysicsConstructor, ExperimentalPhysicsConstructor):
            with self.subTest(cls=cls), self.scripted(cls, public_unsuitable_once=True, check_tool=True) as calls:
                with self.assertRaisesRegex(TaskRejection, "Missing amplitude data"):
                    cls(output=self.output).construct(self.record)
                self.assertEqual(calls.call_count, 2)
                self.assertTrue(any(name.startswith("rejection_audit_") for name in calls.review_agent.calls))
                self.assertFalse(list(self.output.iterdir()))

    @unittest.skipUnless(shutil.which("bwrap"), "requires the offline numeric runtime")
    def test_numeric_audits_revision_replay_and_final_review(self):
        for cls in (ComputationalPhysicsConstructor, ExperimentalPhysicsConstructor):
            with self.subTest(cls=cls), self.scripted(
                cls, public_unsuitable_once=True, derivation_unsuitable_once=True,
                stage_decisions={"build_problem": "REVISE", "build_solution": "REVISE", "build_grading": "DISCARD"},
                post_revision_finding=True, final_decision="DISCARD", audit_decisions=["OVERRULE"] * 4,
                check_tool=True,
            ) as calls:
                task = cls(output=self.output).construct(self.record)
                self.assertEqual(calls.review_agent.calls.count("stage_decision.jsonl"), 3)
                self.assertEqual(len(calls.review_agent.final_prompts), 1)
                self.assertIn("轻微符号提示", calls.review_agent.final_prompts[0])
                checks = json.loads((task / "construct/checks.json").read_text())
                for key in ("problem", "solution", "grading"):
                    self.assertTrue(checks[key]["revised"])
                    self.assertTrue(checks[key]["post_revision_checks"])
                audits = json.loads((task / "construct/validation/rejection_audits.json").read_text())
                self.assertEqual([item["step"] for item in audits],
                                 ["build_problem", "build_solution", "build_grading", "final_review"])
                self.assertEqual(numeric_grade.grade(task / "solution/reference", task)["score"], 100)
                for attempt in ("attempt_1", "attempt_2"):
                    scores = task / "construct/validation/grading" / attempt / "grading_correctness/scores"
                    self.assertEqual(json.loads((scores / "right.json").read_text())["score_on_100"], 100)
                    self.assertEqual(json.loads((scores / "wrong.json").read_text())["score_on_100"], 0)

    def test_direct_base_constructor_subclass_stages_all_sources_and_runs_four_steps_and_final_review(self):
        testcase = self

        class MinimalConstructor(BaseConstructor):
            discipline = "custom"

            def __init__(self, **kwargs):
                super().__init__(**kwargs)
                self.order = []

            def build_dag(self, task: TaskPath) -> TaskPath:
                self.order.append("build_dag")
                testcase.assertTrue((task / "sources/reference.pdf").is_file())
                testcase.assertTrue((task / "sources/supplements/01.pdf").is_file())
                testcase.assertTrue((task / "sources/data/01.csv").is_file())
                testcase.assertTrue((task / "sources/code/01.zip").is_file())
                (task / "construct/dag.json").write_text('{"ok":true}\n', encoding="utf-8")
                return task

            def build_problem(self, task: TaskPath) -> TaskPath:
                self.order.append("build_problem")
                (task / "problem/statement.md").write_text("# 研究问题\n求值。\n", encoding="utf-8")
                (task / "problem/submission_spec.md").write_text("# 提交规范\n提交结果。\n", encoding="utf-8")
                return task

            def build_solution(self, task: TaskPath) -> TaskPath:
                self.order.append("build_solution")
                (task / "solution/answer.md").write_text("## res\n\n答案。\n", encoding="utf-8")
                return task

            def build_grading(self, task: TaskPath) -> TaskPath:
                self.order.append("build_grading")
                (task / "grading/rubric.json").write_text(
                    '{"criteria":[{"id":"res","points":100,"description":"结果"}]}\n', encoding="utf-8",
                )
                (task / "grading/grade.py").write_text("print('ok')\n", encoding="utf-8")
                return task

        record = ResearchMetadata(
            id="paper:full",
            source="online",
            title="Full materials",
            url="https://github.com/example/physics-code",
            pdf_path=self.pdf,
            supplementary_urls=("https://example.org/supp.pdf",),
            data_urls=("https://example.org/table.csv",),
        )

        def fetch(request, **kwargs):
            url = request.full_url
            if url.endswith(".pdf"):
                return Response(PDF, "application/pdf")
            if url.endswith(".csv"):
                return Response(b"a,b\n1,2\n", "text/csv")
            if url.endswith(".zip"):
                return Response(b"PK\x03\x04repo", "application/zip")
            self.fail(f"Unexpected download URL {url}")

        def review_agent(work, prompt, schema, log, **kwargs):
            if log.name == "final_decision.jsonl":
                self.assertTrue((work / "construct/dag.json").is_file())
                self.assertTrue((work / "sources/code/01.zip").is_file())
                return {"decision": "DISCARD", "reason": "尝试放弃整题。"}
            if log.name.startswith("rejection_audit_"):
                self.assertIn("尝试放弃整题", prompt)
                return {"decision": "UPHOLD", "reason": "审核确认放弃整题。"}
            self.fail(f"Unexpected review call {log}")

        ctor = MinimalConstructor(output=self.output)
        with (patch("physicsbench.constructor.sources.urlopen", side_effect=fetch),
              patch("physicsbench.constructor._review.run_agent", side_effect=review_agent),
              self.assertRaisesRegex(TaskRejection, "尝试放弃整题")):
            ctor.construct(record)
        self.assertEqual(ctor.order, ["build_dag", "build_problem", "build_solution", "build_grading"])
        self.assertEqual(list(self.output.iterdir()), [])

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
        with (self.scripted(TheoreticalPhysicsConstructor, check_tool=True) as invoke_mock,
              patch("sys.stdin", io.StringIO(json.dumps(self.record.to_dict()))), redirect_stdout(io.StringIO()) as out):
            main(["construct", "theoretical_physics", "-o", str(self.output)])
        task = TaskPath(out.getvalue().strip())
        self.assertEqual(invoke_mock.call_count, 6)
        self.assertEqual((task / "sources/reference.pdf").read_bytes(), PDF)
        self.assertEqual(json.loads((task / "construct/research.json").read_text()), self.theory_graph())
        self.assertNotIn("tables", json.loads((task / "construct/public.json").read_text()))
        self.assertEqual(task.validate()[0]["points"], 100)
        requirements = json.loads((task / "task/environment/public/requirements.json").read_text())
        self.assertEqual([row["id"] for row in requirements], ["response"])
        self.assertNotIn("result_ids", requirements[0])
        self.assertEqual(task.check_layout()[0]["deliverable"], requirements[0])
        self.assertTrue((task / "construct/checks.json").is_file())
        self.assertTrue((task / "construct/validation/final_decision.json").is_file())

    def test_harbor_theory_is_standalone_and_grades_partial_credit(self):
        with self.scripted(TheoreticalPhysicsConstructor):
            task = TheoreticalPhysicsConstructor(output=self.output).construct(self.record)
        self.assertEqual({item.name for item in task.iterdir()}, {"sources", "construct", "task"})
        package = task / "task"
        config = tomllib.loads((package / "task.toml").read_text())
        self.assertEqual(config["environment"]["network_mode"], "no-network")
        self.assertEqual(config["verifier"]["environment_mode"], "separate")
        self.assertEqual(config["verifier"]["env"]["JUDGE_API_KEY"], "${JUDGE_API_KEY}")
        public = package / "environment/public"
        self.assertEqual({p.name for p in public.iterdir()}, {"instruction.md", "requirements.json"})
        self.assertFalse((public / "instruction.md").is_symlink())
        self.assertTrue((public / "instruction.md").samefile(package / "instruction.md"))
        instruction = (package / "instruction.md").read_text()
        for phrase in ("# 研究问题", "# 提交规范", "/logs/artifacts/"):
            self.assertIn(phrase, instruction)
        for script in ("solution/solve.sh", "tests/test.sh"):
            subprocess.run(["sh", "-n", package / script], check=True)
        reference = package / "tests/solution/answer.md"
        self.assertFalse(reference.is_symlink())
        self.assertTrue(reference.samefile(package / "solution/answer.md"))
        self.assertFalse((package / "tests/answer.md").exists())
        extra = package / "solution/reference/results.json"
        extra.parent.mkdir()
        extra.write_text('{"value": 9}')
        stale = package / "tests/solution/obsolete.txt"
        stale.write_text("obsolete")
        harbor_task.verifier(task)
        self.assertFalse(stale.exists())
        self.assertFalse((package / "tests/solution/solve.sh").exists())
        self.assertTrue(extra.samefile(package / "tests/solution/reference/results.json"))
        grade = runpy.run_path(str(package / "tests/grade.py"))["grade"]
        output = self.base / "verifier"
        submission = self.base / "submission"
        submission.mkdir()
        grade(submission, public, output)
        self.assertEqual(float((output / "reward.txt").read_text()), 0)
        (submission / "submission.md").write_text("Partial derivation")

        def judge(materials):
            self.assertEqual(materials["problem/instruction.md"], instruction)
            self.assertEqual(materials["solution/reference/results.json"], extra.read_text())
            self.assertNotIn("solution/solve.sh", materials)
            self.assertEqual(materials["solution/answer.md"], (package / "solution/answer.md").read_text())
            return {"criteria": [{"id": "response", "score": 37.5, "comment": "partial"}]}

        with patch.dict(grade.__globals__, judge=judge):
            grade(submission, public, output)
        self.assertEqual(float((output / "reward.txt").read_text()), 0.375)
        self.assertEqual(json.loads((output / "grade.json").read_text())["score"], 37.5)
        with patch.dict(grade.__globals__, judge=lambda _: {"criteria": []}), self.assertRaises(ValueError):
            grade(submission, public, output)
        self.assertFalse((output / "reward.txt").exists())

    def test_local_theory_runner_sees_only_harbor_public_inputs(self):
        with self.scripted(TheoreticalPhysicsConstructor):
            task = TheoreticalPhysicsConstructor(output=self.output).construct(self.record)

        def solve(work, logs, provider, harness, prompt, *args, **kwargs):
            submission = (work / kwargs["last_message"]).parent / "submission"
            self.assertEqual({p.name for p in work.rglob("*") if p.is_file()},
                             {"instruction.md", "requirements.json"})
            self.assertIn(submission.relative_to(work).as_posix(), (work / "instruction.md").read_text())
            (submission / "submission.md").write_text("solution")
            return {"status": "finished"}

        with (patch("physicsbench.run.codex_runner.make_provider"),
              patch("physicsbench.run.codex_runner.invoke", side_effect=solve)):
            _, run = CodexRunner(provider="openrouter", model="test/model", output=self.base / "run").run(task)
        self.assertEqual((run / "submission/submission.md").read_text(), "solution")
        self.assertIn("/logs/artifacts/", (task / "task/instruction.md").read_text())
        (run / "submission/submission.md").unlink()
        metadata = BaseGrader().grade_report(task, run)["metadata"]
        self.assertFalse(metadata["submission_ready"])
        self.assertEqual(metadata["run_status"], "finished")

    def test_source_erratum_requires_independent_evidence_and_stays_private(self):
        erratum = {"printed_locator": "page 3 text", "printed": "amplitude times 2", "corrected": "amplitude squared",
                   "justification": "Substitution in the separate equation reproduces the reported value.",
                   "evidence": [{"source_locator": "page 4 Eq. 7", "check": "3 squared is 9, which is reported."}]}
        with self.scripted(TheoreticalPhysicsConstructor, errata=[erratum]):
            task = TheoreticalPhysicsConstructor(output=self.output).construct(self.record)
        derivative = json.loads((task / "construct/derivation.json").read_text())
        self.assertEqual(derivative["errata"], [erratum])
        self.assertNotIn("amplitude squared", (task / "task/instruction.md").read_text())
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
        task = TaskPath(self.base / "task")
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
        with (patch("physicsbench.constructor.staged_constructor.GatewayRoute") as route,
              patch("physicsbench.constructor.staged_constructor.invoke", side_effect=author) as invoke_mock):
            route.return_value.configure_mock(provider="test", model="test")
            result = instance._stage(task, None, activity, "research", "Write the graph",
                                     inputs=(), outputs=(artifact,), check=instance._read_research)
        self.assertEqual(invoke_mock.call_count, 2)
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
        task = TaskPath(self.base / "task")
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
        with (patch("physicsbench.constructor.staged_constructor.GatewayRoute") as route,
              patch("physicsbench.constructor.staged_constructor.invoke", side_effect=author) as invoke_mock):
            route.return_value.configure_mock(provider="test", model="test")
            TheoreticalPhysicsConstructor()._stage(task, None, activity, "public", "Select the asset",
                                                   inputs=("sources",), outputs=(artifact,), check=lambda _: None)
        self.assertEqual(invoke_mock.call_count, 2)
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

    def test_materialize_discovers_and_deduplicates_publisher_data_and_code(self):
        dest = self.base / "sources"
        dest.mkdir()
        local = self.base / "materials"
        local.mkdir()
        (local / "observations.csv").write_bytes(b"x\n1\n")
        (local / "solver.py").write_bytes(b"print(1)\n")
        doi = "10.1038/s12345-026-12345-6"
        url = "https://static-content.springer.com/esm/art%3A10.1038%2Fs12345-026-12345-6/MediaObjects/study.csv"
        code_url = url.replace("study.csv", "code.zip")
        html = (f'<a data-track-label="Source data Fig. 1" href="{url}">Data</a>'
                f'<a data-track-label="Supplementary code" href="{code_url}">Code</a>')
        record = ResearchMetadata.from_dict(dict(self.record.to_dict(), doi=doi))
        with patch("physicsbench.constructor.sources.urlopen", side_effect=[
            Response(html.encode(), "text/html"),
            Response(b"x\n1\n", "text/csv"),
            Response(b"PK\x03\x04code", "application/zip"),
        ]) as fetch:
            materialize(record, dest, supplements=False, data=True, code=True)
        stage_local_materials(local, dest)
        self.assertEqual(fetch.call_count, 3)
        self.assertEqual((dest / "code/01.zip").read_bytes(), b"PK\x03\x04code")
        self.assertEqual((dest / "code/local/solver.py").read_bytes(), b"print(1)\n")
        remote_code, remote_data, copied_code, copied_data = sorted(
            json.loads((dest / "attachments.json").read_text()),
            key=lambda row: ("local_file" in row, row["group"]),
        )
        self.assertEqual((remote_data["url"], remote_code["url"]), (url, code_url))
        self.assertEqual((copied_data["status"], copied_data["file"]), ("duplicate", remote_data["file"]))
        self.assertEqual((copied_code["status"], copied_code["group"]), ("included", "code"))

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
                             data_urls=("https://example.org/small.csv", "https://example.org/big.csv"),
                             code_urls=("https://example.org/sim.py",))

        def response(request, **kwargs):
            kind = request.full_url.rsplit("/", 1)[1]
            if kind in {"small.csv", "big.csv"}:
                return Response(b"a" * (1500 if kind == "small.csv" else 2000), "text/csv")
            if kind == "sim.py":
                return Response(b"x = 1\n", "text/x-python")
            return Response(PDF, "application/pdf")

        with (patch("physicsbench.constructor.sources.urlopen", side_effect=response),
              patch("physicsbench.constructor.sources.DATA_LIMIT", 2000)):
            materialize(r, dest, supplements=True, data=True, code=True)
        self.assertEqual((dest / "reference.pdf").read_bytes(), PDF)
        self.assertEqual((dest / "supplements/01.pdf").read_bytes(), PDF)
        self.assertEqual([p.name for p in (dest / "data").iterdir()], ["01.csv"])
        self.assertEqual((dest / "code/01.py").read_bytes(), b"x = 1\n")
        self.assertEqual(json.loads((dest / "metadata.json").read_text())["id"], r.id)
        items = json.loads((dest / "attachments.json").read_text())
        self.assertEqual([item["status"] for item in items], ["included", "included", "over_budget", "included"])
        self.assertIn("500 bytes", items[2]["detail"])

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
        with (patch("physicsbench.constructor.staged_constructor.GatewayRoute") as route,
              patch("physicsbench.constructor.staged_constructor.invoke", return_value={"status": "finished"}) as agent,
              self.assertRaisesRegex(ValueError, "research.json")):
            route.return_value.configure_mock(provider="test", model="test")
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
