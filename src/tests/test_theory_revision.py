import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from physicsbench.constructor import TheoreticalPhysicsConstructor
from physicsbench.constructor.theory_revision import Revision, calibrated, check_review, normalize_private_ids


class AnalyticTests(unittest.TestCase):
    def test_private_ids(self):
        rows = [dict(id="wkB_limit", requirement_id="response"), dict(id="threshold_H1")]
        normalize_private_ids(rows)
        self.assertEqual(rows, [dict(id="wkb_limit", requirement_id="response"), dict(id="threshold_h1")])
        for bad in ("WKB_limit", "1abc", "bad-key", None):
            with self.assertRaises(ValueError):
                normalize_private_ids([rows[0], dict(id=bad)])

    @patch("physicsbench.constructor.theory_revision.GatewayAPI")
    def test_recover_missing_derivation_and_replay(self, api):
        from physicsbench.constructor import construction_plan as plan
        from physicsbench.store import read_json

        with tempfile.TemporaryDirectory() as name:
            task = Path(name)
            r = Revision(Mock(derivation_guide="", judgment_kind="research_judgment"), task)
            r.paper = {}
            graph = Mock(targets={"a", "b"})
            graph.to_dict.return_value = {}
            draft = {"steps": [{"result_ids": ["a"]}]}
            extra = {"steps": [{"result_ids": ["b"]}]}

            def check(*args):
                steps = read_json(task / plan.DERIVATION)["steps"]
                if len(steps) < 2:
                    raise plan.MissingTargetDerivations("b")
                self.assertEqual(steps, draft["steps"] + extra["steps"])
                return []

            r.api.chat_json.side_effect = [(draft, {}), (draft, {}), (extra, {})]
            with patch.object(plan, "read_derivation", side_effect=check):
                for _ in range(2):
                    self.assertEqual(r.derive(task, graph, {}, "question", "derive1", {}), [])
            self.assertEqual(r.api.chat_json.call_count, 3)

    def test_extra_cycles(self):
        for options in (dict(extra_cycles=1), dict(extra_cycles=-1, analytic_revisions=True)):
            with self.assertRaises(ValueError):
                TheoreticalPhysicsConstructor(**options)
        c = TheoreticalPhysicsConstructor(analytic_revisions=True, extra_cycles=5)
        self.assertEqual(c.extra_cycles, 5)
        self.assertEqual(TheoreticalPhysicsConstructor.get_parser().parse_args([]).extra_cycles, 0)

    def test_explicit_mode(self):
        parser = TheoreticalPhysicsConstructor.get_parser()
        self.assertFalse(parser.parse_args([]).analytic_revisions)
        self.assertTrue(parser.parse_args(["--analytic-revisions"]).analytic_revisions)
        c = TheoreticalPhysicsConstructor(analytic_revisions=True)
        self.assertFalse(c.include_data or c.include_code or c.supplements)
        with self.assertRaises(ValueError):
            TheoreticalPhysicsConstructor(analytic_revisions=True, local_materials=Path("."))

    def test_reselection_is_opt_in(self):
        with self.assertRaises(ValueError):
            TheoreticalPhysicsConstructor(reselect_derivation=True)
        parser = TheoreticalPhysicsConstructor.get_parser()
        self.assertFalse(parser.parse_args([]).reselect_derivation)
        self.assertTrue(parser.parse_args(["--analytic-revisions", "--reselect-derivation"]).reselect_derivation)

    @patch("physicsbench.constructor.theory_revision.GatewayAPI")
    def test_reselect_once_on_missing_data(self, api):
        from physicsbench.constructor.theory_revision import TaskRejection
        with tempfile.TemporaryDirectory() as name:
            task = Path(name)
            (task / "task").mkdir()
            (task / "task/instruction.md").write_text("question")
            c = Mock(reselect_derivation=True)
            r = Revision(c, task)
            r.problem = Mock(return_value={})
            r.derive = Mock(return_value={"unsuitable": "missing_open_data", "reason": "missing"})
            graph = Mock()
            graph.to_dict.return_value = {"id": "new"}
            r.reselect = Mock(return_value=(graph, {"target": "model"}))
            with self.assertRaisesRegex(TaskRejection, "missing"):
                r.complete(task, Mock())
            r.reselect.assert_called_once()
            self.assertEqual(r.problem.call_count, 2)
            self.assertIs(r.problem.call_args.args[1], graph)
            for enabled, kind in [(False, "missing_open_data"), (True, "unsolvable")]:
                c.reselect_derivation = enabled
                r.derive.return_value["unsuitable"] = kind
                with self.assertRaises(TaskRejection):
                    r.complete(task, Mock())
            r.reselect.assert_called_once()

    def test_replay_thresholds(self):
        self.assertTrue(calibrated(dict(reference=80, alternative=80, shortcut=40)))
        for key, value in (("alternative", 79), ("reference", 79), ("shortcut", 41)):
            scores = dict(reference=100, alternative=100, shortcut=0)
            scores[key] = value
            self.assertFalse(calibrated(scores))
        with self.assertRaises(ValueError):
            check_review({"stage": "pass"})

    @patch("physicsbench.constructor.theory_revision.GatewayAPI")
    def test_cache_rechecks_and_rejects_input_changes(self, api):
        with tempfile.TemporaryDirectory() as name:
            r = Revision(Mock(), Path(name))
            r.api.chat_json.side_effect = [({}, {}), ({"x": 1}, {})]
            self.assertEqual(r.ask("test", "p", {}, lambda v: v["x"]), 1)
            self.assertEqual(r.ask("test", "p", {}, lambda v: v["x"] + 1), 2)
            self.assertEqual(r.api.chat_json.call_count, 2)
            with self.assertRaisesRegex(ValueError, "inputs changed"):
                r.ask("test", "p", {"different": 1})

    @patch("physicsbench.constructor.theory_revision.GatewayAPI")
    def test_failed_calibration_keeps_same_submission_and_reuses_answer(self, api):
        with tempfile.TemporaryDirectory() as name:
            from physicsbench.core.task_path import TaskPath
            task = TaskPath(name)
            folder = task / "task/environment/public"
            folder.mkdir(parents=True)
            (task / "task/instruction.md").write_text("question")
            (folder / "requirements.json").write_text("[]")
            r = Revision(Mock(), Path(name))
            r.paper = {}
            r.problem = Mock(return_value={})
            r.derive = Mock(return_value=[])
            r.answer = Mock(return_value="answer")
            r.grading = Mock(return_value={})
            r.ask = Mock(side_effect=[{}, {"stage": "accept"}, {"stage": "accept"}])
            examples = {"alternative": "reasoned", "shortcut": "guess"}
            r.replay = Mock(side_effect=[
                dict(submissions=examples, totals=dict(reference=100, alternative=100, shortcut=score))
                for score in (72, 30)])
            with patch.object(TaskPath, "validate"):
                r.complete(task, Mock())
            self.assertEqual(r.replay.call_args.args[-1], examples)
            self.assertEqual(r.grading.call_count, 2)
            r.answer.assert_called_once()
            r.problem.assert_called_once()
