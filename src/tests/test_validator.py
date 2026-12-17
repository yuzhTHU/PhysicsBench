"""Exercise the validation stages without making model calls."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from physicsbench.cli.main import main
from physicsbench.core import TaskPath
from physicsbench.validator import BaseValidator, ValidationEvidence
from physicsbench.validator._agent import _structured_result
from physicsbench.validator._grading import compare_scores, score_record
from physicsbench.validator._prompts import EXTRACT_SCHEMA


class ValidationTests(unittest.TestCase):
    def test_recovers_one_structured_gateway_response_with_surrounding_text(self):
        message = 'Extraction complete.\n\n{"markdown":"Evidence"}\nThanks.'
        self.assertEqual(_structured_result(message, EXTRACT_SCHEMA), {"markdown": "Evidence"})
        with self.assertRaisesRegex(ValueError, "one complete JSON object"):
            _structured_result(message + '\n{"markdown":"Different evidence"}', EXTRACT_SCHEMA)

    def test_collects_parallel_scopes_and_preserves_grading_failures(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            task = TaskPath(root / "task")
            task.scaffold()
            for path in task.required:
                (task / path).write_text("fixture\n", encoding="utf-8")
            (task / "grading/rubric.json").write_text('{"criteria": []}', encoding="utf-8")
            output = root / "evidence"
            validator = BaseValidator(**vars(BaseValidator.get_parser().parse_args(["-o", str(output)])))
            parallel = Barrier(2)
            independent_readings = Barrier(3)
            expectations = {
                "cases": [
                    {"id": "right", "kind": "correct", "min_score": 90, "max_score": 100, "rationale": "both"},
                    {"id": "partial", "kind": "partial", "min_score": 30, "max_score": 60, "rationale": "one"},
                    {"id": "wrong", "kind": "incorrect", "min_score": 0, "max_score": 10, "rationale": "neither"},
                ],
                "comparisons": [{"higher": "right", "lower": "partial", "rationale": "completeness"}],
            }

            def agent(work, prompt, schema, log, **kwargs):
                inputs = {path.name for path in work.iterdir()}
                if log.stem.startswith("reading_"):
                    self.assertEqual(inputs, {"problem"})
                    self.assertTrue(kwargs["read_only"])
                    self.assertIn("Do not solve any part", prompt)
                    independent_readings.wait(timeout=10)
                    return {key: f"Independent reading {log.stem}" for key in
                            ("known", "target", "constraints", "deliverables", "ambiguities", "alternatives")}
                if log.parent.parent.name == "problem_clarity":
                    self.assertEqual(inputs, {"problem", "solution", "reading_1.md", "reading_2.md", "reading_3.md"})
                    self.assertEqual([path.name for path in (work / "solution").iterdir()], ["answer.md"])
                    for index in range(1, 4):
                        reading = (work / f"reading_{index}.md").read_text()
                        self.assertIn(f"Independent reading reading_{index}", reading)
                        self.assertEqual(sum(line.startswith("## ") for line in reading.splitlines()), 6)
                    return {"review": "The answer requires an unstated condition.", "findings": [{
                        "area": "problem", "risk": "条件未公开", "details": "三份解读均未识别参考答案要求的条件。",
                        "evidence": [{"file": "reading_1.md", "start_line": 3, "end_line": 3},
                                     {"file": "problem/submission_spec.md", "start_line": 1, "end_line": 1},
                                     {"file": "solution/answer.md", "start_line": 1, "end_line": 1}],
                    }]}
                if log.name == "source.jsonl":
                    self.assertEqual(inputs, {"sources"})
                    parallel.wait(timeout=10)
                    return {"markdown": "Paper question\nPaper regime"}
                if log.name == "task.jsonl":
                    self.assertEqual(inputs, {"problem", "solution"})
                    self.assertEqual([p.name for p in (work / "solution").iterdir()], ["answer.md"])
                    return {"markdown": "Task question\nDifferent regime"}
                if log.name == "generate_cases.jsonl":
                    self.assertEqual(inputs, {"sources", "problem", "submissions"})
                    parallel.wait(timeout=10)
                    for case in expectations["cases"]:
                        dest = work / "submissions" / case["id"]
                        dest.mkdir()
                        (dest / "results.json").write_text("{}", encoding="utf-8")
                    return expectations
                if log.name.endswith("-score.jsonl"):
                    self.assertEqual(inputs, {"submission", "solution", "grading"})
                    case_id = log.name.removesuffix("-score.jsonl")
                    (work / "grade.exit").write_text("2" if case_id == "partial" else "0", encoding="utf-8")
                    (work / "grade.stdout").write_text(json.dumps({"score": 100, "max_score": 100}), encoding="utf-8")
                    return {"analysis": f"Scorer observed {case_id}"}
                if log.parent.parent.name == "source_faithfulness":
                    self.assertEqual(inputs, {"source.md", "task.md"})
                    return {"review": "Compared regime.", "findings": [{
                        "area": "problem", "risk": "适用条件不一致", "details": "题面改变了原文的参数范围。",
                        "evidence": [{"file": "source.md", "start_line": 2, "end_line": 2},
                                     {"file": "task.md", "start_line": 2, "end_line": 2}],
                    }]}
                self.assertEqual(inputs, {"checks.json", "expectations.json", "grading", "scores", "solution", "submissions"})
                checks = json.loads((work / "checks.json").read_text())
                self.assertEqual([row["passed"] for row in checks["ranges"]], [True, None, False])
                self.assertIsNone(checks["comparisons"][0]["passed"])
                return {"review": "Wrong answer awarded 100.", "findings": [{
                    "area": "grading", "risk": "错误解得分偏高", "details": "错误解实得 100 分。",
                    "evidence": [{"file": "scores/wrong.json", "start_line": 2, "end_line": 5}],
                }]}

            with patch("physicsbench.validator.base_validator.run_agent", side_effect=agent):
                source, grading, clarity = validator.collect_validation_evidence(task)
            self.assertEqual((source.scope, grading.scope, clarity.scope),
                             ("Source Faithfulness", "Grading Correctness", "Problem Clarity"))
            self.assertEqual(source.evidence_dir.parent, grading.evidence_dir.parent)
            self.assertEqual(clarity.evidence_dir.parent, source.evidence_dir.parent)
            self.assertEqual(source.evidence_dir.parent.parent, output / "task")
            self.assertIn("source.md:L2", source.findings[0])
            self.assertIn("scores/wrong.json:L2-L5", grading.findings[0])
            self.assertIn("solution/answer.md:L1", clarity.findings[0])
            self.assertEqual(json.loads((grading.evidence_dir / "findings.json").read_text()), grading.findings)
            self.assertTrue((grading.evidence_dir / "submissions/wrong/results.json").is_file())
            self.assertEqual(json.loads((clarity.evidence_dir / "findings.json").read_text()), clarity.findings)

    def test_validate_hands_the_decision_agent_all_evidence_directories(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            task = TaskPath(root / "task")
            run_dir = root / "validation/task/run-test"
            source = run_dir / "source_faithfulness"
            grading = run_dir / "grading_correctness"
            clarity = run_dir / "problem_clarity"
            evidence = [
                ValidationEvidence("Source Faithfulness", ["problem存在范围质量风险：条件不完整。"], source),
                ValidationEvidence("Grading Correctness", [], grading),
                ValidationEvidence("Problem Clarity", ["problem存在条件未公开质量风险：要求仅见于答案。"], clarity),
            ]
            source.mkdir(parents=True)
            grading.mkdir()
            clarity.mkdir()
            (source / "review.md").write_text("Missing applicability condition.\n", encoding="utf-8")
            (grading / "checks.json").write_text('{"ranges": []}\n', encoding="utf-8")
            (clarity / "reading_1.md").write_text("I could not identify the condition.\n", encoding="utf-8")
            reason = "按 source_faithfulness/review.md 补齐题面的适用条件。"

            def judge(work, prompt, schema, log, **kwargs):
                self.assertEqual(json.loads(prompt.split("Validation evidence JSON\n", 1)[1]), [
                    {"scope": evidence[0].scope, "findings": evidence[0].findings, "evidence_dir": source.name},
                    {"scope": evidence[1].scope, "findings": [], "evidence_dir": grading.name},
                    {"scope": evidence[2].scope, "findings": evidence[2].findings, "evidence_dir": clarity.name},
                ])
                self.assertEqual(set(schema["properties"]["decision"]["enum"]), {"ACCEPT", "REVISE", "DISCARD"})
                self.assertEqual(log, run_dir / "logs/decision.jsonl")
                self.assertEqual((work / source.name / "review.md").read_text(), "Missing applicability condition.\n")
                self.assertEqual(json.loads((work / grading.name / "checks.json").read_text()), {"ranges": []})
                self.assertTrue((work / clarity.name / "reading_1.md").is_file())
                return {"decision": "REVISE", "reason": reason}

            with (patch.object(BaseValidator, "collect_validation_evidence", return_value=evidence) as collect,
                  patch("physicsbench.validator.base_validator.run_agent", side_effect=judge)):
                result = BaseValidator().validate(task)
            collect.assert_called_once_with(task)
            self.assertEqual(result, {"decision": "REVISE", "reason": reason, "run_dir": run_dir})
            self.assertEqual(json.loads((run_dir / "decision.json").read_text()), {**result, "run_dir": str(run_dir)})

    def test_validate_cli_reads_stdin_or_input_and_writes_stdout_or_a_file(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            task = TaskPath(root / "task with spaces")
            validation_root = root / "validation"
            run_dir = validation_root / task.name / "run-test"
            result = {"decision": "ACCEPT", "reason": "证据充分。", "run_dir": run_dir}
            payload = {**result, "run_dir": str(run_dir)}
            with patch.object(BaseValidator, "validate", autospec=True, return_value=result) as validate:
                stdout = io.StringIO()
                with patch("sys.stdin", io.StringIO(f"{task}\n")), redirect_stdout(stdout):
                    self.assertEqual(main(["validate", "--validation-root", str(validation_root)]), 0)
                self.assertEqual(json.loads(stdout.getvalue()), payload)
                validator, received = validate.call_args.args
                self.assertEqual((validator.output, received), (validation_root, task))

                path = root / "output/decision.json"
                stdout = io.StringIO()
                with redirect_stdout(stdout):
                    self.assertEqual(main(["validate", "-i", str(task), "-o", str(path),
                                           "--validation-root", str(validation_root)]), 0)
                self.assertEqual(stdout.getvalue(), "")
                self.assertEqual(json.loads(path.read_text()), payload)
                validator, received = validate.call_args.args
                self.assertEqual((validator.output, received), (validation_root, task))

    def test_grade_replay_uses_outputs_and_never_substitutes_model_estimates(self):
        with tempfile.TemporaryDirectory() as name:
            work = Path(name)
            (work / "grade.exit").write_text("0\n", encoding="utf-8")
            (work / "grade.stdout").write_text('{"score": 3, "max_score": 5}', encoding="utf-8")
            score = score_record(work, "Model thinks this should get 100.")
            self.assertEqual(score["score_on_100"], 60)
            (work / "grade.stdout").write_text('{"score": true, "max_score": 5}', encoding="utf-8")
            self.assertIsNone(score_record(work, "Malformed output.")["score_on_100"])
        cases = {"cases": [], "comparisons": [{"higher": "a", "lower": "b", "rationale": "different"}]}
        scores = {"a": {"score_on_100": 60}, "b": {"score_on_100": 60}}
        self.assertFalse(compare_scores(cases, scores)["comparisons"][0]["passed"])
