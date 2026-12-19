"""Exercise in-constructor review, consistency, clarity, grading, final decision, and rejection audit stages."""

import json
import tempfile
import unittest
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

from physicsbench.constructor._agent import _structured_result
from physicsbench.constructor._grading import compare_scores, score_record
from physicsbench.constructor._review import (
    TaskReviewer, ValidationEvidence, collect_post_revision_issues, record_stage_checks,
)
from physicsbench.constructor._review_prompts import EXTRACT_SCHEMA
from physicsbench.core import TaskPath


class ConstructorReviewTests(unittest.TestCase):
    def test_recovers_one_structured_gateway_response_with_surrounding_text(self):
        message = 'Extraction complete.\n\n{"markdown":"Evidence"}\nThanks.'
        self.assertEqual(_structured_result(message, EXTRACT_SCHEMA), {"markdown": "Evidence"})
        with self.assertRaisesRegex(ValueError, "one complete JSON object"):
            _structured_result(message + '\n{"markdown":"Different evidence"}', EXTRACT_SCHEMA)

    def test_problem_solution_and_grading_checks_run_with_citations_and_preserve_grading_failures(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            task = TaskPath(root / "task")
            task.scaffold("construct")
            for path in task.required:
                (task / path).write_text("fixture\n", encoding="utf-8")
            (task / "construct/research.json").write_text('{"main_question":"Q"}\n', encoding="utf-8")
            (task / "construct/public.json").write_text('{"question":"Q"}\n', encoding="utf-8")
            (task / "grading/rubric.json").write_text('{"criteria": []}', encoding="utf-8")

            reviewer = TaskReviewer()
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
                    self.assertEqual(inputs, {"problem", "construct", "solution", "reading_1.md", "reading_2.md", "reading_3.md"})
                    for index in range(1, 4):
                        reading = (work / f"reading_{index}.md").read_text()
                        self.assertIn(f"Independent reading reading_{index}", reading)
                        self.assertEqual(sum(line.startswith("## ") for line in reading.splitlines()), 6)
                    return {"review": "The public task leaves a boundary condition implicit.", "findings": [{
                        "severity": "blocking", "area": "problem", "risk": "条件未公开", "details": "三份解读均未识别预期边界条件。",
                        "evidence": [{"file": "reading_1.md", "start_line": 3, "end_line": 3},
                                     {"file": "problem/submission_spec.md", "start_line": 1, "end_line": 1},
                                     {"file": "construct/public.json", "start_line": 1, "end_line": 1}],
                    }]}
                if log.parent.parent.name == "problem_consistency" and log.name == "source.jsonl":
                    self.assertEqual(inputs, {"sources"})
                    return {"markdown": "Paper question\nPaper regime"}
                if log.parent.parent.name == "problem_consistency" and log.name == "problem.jsonl":
                    self.assertEqual(inputs, {"problem"})
                    return {"markdown": "Task question\nDifferent regime"}
                if log.parent.parent.name == "problem_consistency" and log.name == "review.jsonl":
                    self.assertEqual(inputs, {"source.md", "problem.md", "sources"})
                    return {"review": "Compared problem regime.", "findings": [{
                        "severity": "blocking", "area": "problem", "risk": "适用条件不一致", "details": "题面改变了原文的参数范围。",
                        "evidence": [{"file": "source.md", "start_line": 2, "end_line": 2},
                                     {"file": "problem.md", "start_line": 2, "end_line": 2}],
                    }]}
                if log.parent.parent.name == "solution_consistency" and log.name == "source.jsonl":
                    self.assertEqual(inputs, {"sources"})
                    return {"markdown": "Main conclusion: coefficient is +2\nValid for weak coupling"}
                if log.parent.parent.name == "solution_consistency" and log.name == "solution.jsonl":
                    self.assertEqual(inputs, {"problem", "solution"})
                    return {"markdown": "Derived conclusion: coefficient is -2\nValid for weak coupling"}
                if log.parent.parent.name == "solution_consistency" and log.name == "review.jsonl":
                    self.assertEqual(inputs, {"source.md", "solution.md", "sources"})
                    return {"review": "Sign differs from paper conclusion.", "findings": [{
                        "severity": "blocking", "area": "answer", "risk": "主结论符号不一致", "details": "参考答案的系数符号与原文相反。",
                        "evidence": [{"file": "source.md", "start_line": 1, "end_line": 1},
                                     {"file": "solution.md", "start_line": 1, "end_line": 1}],
                    }]}
                if log.name == "generate_cases.jsonl":
                    self.assertEqual(inputs, {"sources", "problem", "submissions"})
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
                self.assertEqual(inputs, {"checks.json", "expectations.json", "grading", "scores", "solution", "submissions"})
                checks = json.loads((work / "checks.json").read_text())
                self.assertEqual([row["passed"] for row in checks["ranges"]], [True, None, False])
                self.assertIsNone(checks["comparisons"][0]["passed"])
                return {"review": "Wrong answer awarded 100.", "findings": [{
                    "severity": "blocking", "area": "grading", "risk": "错误解得分偏高", "details": "错误解实得 100 分。",
                    "evidence": [{"file": "scores/wrong.json", "start_line": 2, "end_line": 5}],
                }]}

            val_dir = task / "construct/validation"
            with patch("physicsbench.constructor._review.run_agent", side_effect=agent):
                clarity, prob_consistency = reviewer.check_problem(task, val_dir / "problem/attempt_1")
                sol_consistency = reviewer.check_solution_consistency(task, val_dir / "solution/attempt_1/solution_consistency")
                grading = reviewer.check_grading_correctness(task, val_dir / "grading/attempt_1/grading_correctness")

            self.assertEqual((clarity.scope, prob_consistency.scope, sol_consistency.scope, grading.scope),
                             ("Problem Clarity", "Problem Consistency", "Solution Consistency", "Grading Correctness"))
            self.assertIn("construct/public.json:L1", clarity.findings[0])
            self.assertIn("problem.md:L2", prob_consistency.findings[0])
            self.assertIn("solution.md:L1", sol_consistency.findings[0])
            self.assertIn("scores/wrong.json:L2-L5", grading.findings[0])

    def test_stage_decision_final_decision_and_rejection_audit_receive_task_and_evidence(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            task = TaskPath(root / "task")
            task.scaffold("construct")
            (task / "sources/metadata.json").write_text('{"id":"p1"}\n', encoding="utf-8")
            (task / "sources/reference.pdf").write_bytes(b"%PDF-1.4\nbody")
            (task / "problem/statement.md").write_text("# 研究问题\n求响应。\n", encoding="utf-8")

            attempt_dir = task / "construct/validation/problem/attempt_1"
            clarity_dir = attempt_dir / "problem_clarity"
            clarity_dir.mkdir(parents=True)
            (clarity_dir / "review.md").write_text("Boundary condition ambiguous.\n", encoding="utf-8")
            initial = [ValidationEvidence("Problem Clarity", ["problem存在歧义质量风险：边界未说明。"], clarity_dir)]

            attempt_2 = task / "construct/validation/problem/attempt_2/problem_clarity"
            attempt_2.mkdir(parents=True)
            post = [ValidationEvidence("Problem Clarity", ["problem存在轻微表述质量风险：符号记号冗长。"], attempt_2)]

            def stage_judge(work, prompt, schema, log, **kwargs):
                self.assertTrue(kwargs["read_only"])
                self.assertEqual(set(schema["properties"]["decision"]["enum"]), {"ACCEPT", "REVISE", "DISCARD"})
                self.assertTrue((work / "problem_clarity/review.md").is_file())
                self.assertTrue((work / "problem/statement.md").is_file())
                return {"decision": "REVISE", "reason": "补充说明边界条件。"}

            with patch("physicsbench.constructor._review.run_agent", side_effect=stage_judge):
                verdict = TaskReviewer().decide_stage(
                    task, "build_problem", initial, attempt_dir, task_artifacts=("problem",),
                )
            self.assertEqual(verdict, {"decision": "REVISE", "reason": "补充说明边界条件。"})

            record_stage_checks(
                task, "problem",
                initial_evidence=initial,
                decision="REVISE",
                decision_reason=verdict["reason"],
                revised=True,
                post_revision_evidence=post,
            )
            remaining = collect_post_revision_issues(task)
            self.assertEqual(len(remaining), 1)
            self.assertIn("符号记号冗长", remaining[0]["finding"])

            def final_judge(work, prompt, schema, log, **kwargs):
                self.assertTrue(kwargs["read_only"])
                self.assertEqual(set(schema["properties"]["decision"]["enum"]), {"ACCEPT", "DISCARD"})
                self.assertTrue((work / "problem/statement.md").is_file())
                self.assertFalse((work / "solution/answer.md").exists())  # 0-byte scaffold omitted
                payload = json.loads(prompt.split("Post-reconstruction remaining issues and check summary JSON\n", 1)[1])
                self.assertEqual(payload["post_revision_remaining_issues"], remaining)
                return {"decision": "ACCEPT", "reason": "遗留问题仅涉及符号记号，不影响独立求解与评分。"}

            with patch("physicsbench.constructor._review.run_agent", side_effect=final_judge):
                final_verdict = TaskReviewer().decide_final_task(task)
            self.assertEqual(final_verdict["decision"], "ACCEPT")

            def auditor(work, prompt, schema, log, **kwargs):
                self.assertTrue(kwargs["read_only"])
                self.assertEqual(set(schema["properties"]["decision"]["enum"]), {"UPHOLD", "OVERRULE"})
                self.assertIn("缺乏关键数据", prompt)
                self.assertTrue((work / "sources/reference.pdf").is_file())
                return {"decision": "OVERRULE", "reason": "原文正文已完整给出所需参数，驳回该放弃理由。"}

            with patch("physicsbench.constructor._review.run_agent", side_effect=auditor):
                audit = TaskReviewer().audit_rejection(task, "build_solution", "缺乏关键数据")
            self.assertEqual(audit["decision"], "OVERRULE")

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
