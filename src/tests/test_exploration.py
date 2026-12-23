"""Private research targets must survive hiding the route from the solver."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from physicsbench.constructor._exploration import _apply_edits, check_targets, edit_question, frame, read_probe
from physicsbench.constructor.construction_plan import check_theory_brief
from physicsbench.constructor._review import _alternative_check, _exploration_check, _require_shortcut_pairs, _solution_check
from physicsbench.constructor.research_graph import TheoreticalResearchGraph


class ExplorationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.plan = dict(question="What happens?", assets=[dict(filename="data.csv", description="data")],
                         inputs=[dict(id="prior", content="known relation", basis="secret link")],
                         objectives=[dict(id="secret_branch")])
        self.graph = dict(target_result_ids=["main", "part"])

    def test_probe_retains_disclosed_limits(self):
        reply = dict(target="law", first_inference="scale", competitor="shift",
                     test="zero limit", limits="local", stuck="coefficient unknown")
        self.assertEqual(read_probe(reply)["limits"], "local\ncoefficient unknown")
        del reply["test"]
        with self.assertRaises(ValueError):
            read_probe(reply)

    def test_numbered_roadmap_in_question(self):
        for question in ("具体地：(1) 求临界值；(2) 求渐近式", "（一）分类。 （二）讨论", "① 分类 ② 推导"):
            with self.assertRaisesRegex(ValueError, "integrated"):
                check_theory_brief({"question": question})
        check_theory_brief({"question": "Compare U(1) and SU(2) at O(1)."})

    @patch("physicsbench.constructor._exploration.GatewayAPI")
    def test_blind_selector_cannot_add_conditions_or_see_private_discoveries(self, api):
        bad = dict(question_audit="ok", inputs=[dict(index=1, keep=True, reason="bad")])
        good = dict(question_audit="ok", inputs=[dict(index=0, keep=False, reason="suggests route")])
        chat = api.return_value.chat_json
        chat.side_effect = [(bad, {}), (good, {}), ({"edits": []}, {})]
        graph = Mock(spec=TheoreticalResearchGraph, target_result_ids=["main", "part"])
        result = frame(self.plan, graph, self.directory, model=None, provider=None)
        self.assertEqual(chat.call_count, 3)
        self.assertEqual(chat.call_args.args[1], {"question": self.plan["question"]})
        for call in chat.call_args_list[:2]:
            self.assertEqual(call.args[1], dict(question="What happens?", inputs=["known relation"],
                                                materials=["data"]))
        self.assertEqual(result["inputs"], [])
        self.assertEqual(result["question"], self.plan["question"])
        report, = result["objectives"]
        self.assertEqual(report["result_ids"], ["main", "part"])
        self.assertNotIn("secret", json.dumps(report))

    def test_edits_must_match_unique_original_spans_and_preserve_scope(self):
        question = "Which modes grow? Compute the threshold."
        edit = dict(original="Which modes grow?", replacement="Characterize the modes.", reason="open sign")
        for edits in ([edit, edit], [dict(edit, original="unknown")], [dict(edit, original="e")],
                      [dict(edit, replacement="① guess ② verify")], [dict(edit, replacement="a\nb")]):
            with self.assertRaises(ValueError):
                _apply_edits(question, {"edits": edits})
        candidate = "Characterize the modes. Compute the threshold."
        for accept in (False, True):
            api = Mock()
            api.chat_json.side_effect = [({"edits": [edit]}, {}), (dict(accepted=[0] if accept else [], reason="scope"), {})]
            result = edit_question(api, question, self.directory)
            self.assertEqual(result, candidate if accept else question)
            reviewer_input = api.chat_json.call_args.args[1]
            self.assertEqual(reviewer_input["question"], question)
            self.assertNotIn("reason", reviewer_input["edits"][0])

    def test_scope_keeps_only_approved_edits(self):
        api = Mock()
        edits = [dict(original=x, replacement="neutral", reason="cue") for x in ["one", "two"]]
        api.chat_json.side_effect = [({"edits": edits}, {}), (dict(accepted=[1, 1], reason="duplicate"), {}),
                                     (dict(accepted=[1], reason="second only"), {})]
        self.assertEqual(edit_question(api, "one two", self.directory), "one neutral")

    @patch("physicsbench.constructor._exploration.GatewayAPI")
    def test_private_result_comparison_retries_missing_ids_then_flags_presupposition(self, api):
        graph = dict(target_result_ids=["main"], nodes=[dict(id="main", statement="theorem"),
                                                      dict(id="secret", statement="secret hint")])
        flagged = dict(id="main", link_given=True, outcome_given=False, anchor="problem", counterfactual="assumes existence")
        chat = api.return_value.chat_json
        chat.side_effect = [({"targets": []}, {}), ({"targets": [flagged]}, {})]
        result = check_targets("problem", graph, self.directory, model=None, provider=None)
        self.assertEqual(result, [flagged])
        self.assertNotIn("secret", json.dumps(chat.call_args.args[1]))

    def test_alternative_needs_a_real_positive_case_and_direct_comparison(self):
        cases = [dict(id="full", kind="correct"), dict(id="other", kind="correct"),
                 dict(id="thin", kind="partial")]
        pair = dict(higher="other", lower="thin")
        plan = dict(cases=cases, comparisons=[pair], shortcut_id="thin", alternative_id="other",
                    alternative_change="different variables", alternative_check="limit")
        self.assertEqual(_require_shortcut_pairs(plan), [pair])
        missing = {**plan, "alternative_id": "full", "comparisons": [pair]}
        pairs = _require_shortcut_pairs(missing)
        self.assertEqual(pairs[-1]["higher"], "full")
        self.assertEqual(pairs, missing["comparisons"])
        self.assertEqual(len(_require_shortcut_pairs(missing)), 2)
        for invalid in (dict(alternative_id="thin"), dict(alternative_id="unknown"), dict(alternative_check=" ")):
            with self.assertRaises(ValueError):
                _require_shortcut_pairs({**plan, **invalid})

    def test_review_blocks_hints_hidden_demands_and_indeterminate_predictions(self):
        result = dict(deletion_tests=[dict(id=k, necessary=True, removable_hint=False, effect="sets a scale",
                                           faithful=True, source_check="page 3")
                                      for k in ("question", "input:prior", "asset:data.csv")],
                      target_checks=[dict(id=k, motivated=True, disclosed=False, anchor="What happens", evidence="required for prediction")
                                     for k in ("main", "part")],
                      solvability=dict(anchor="What happens", inference="invariant", alternative="drift", discriminator="limit",
                                       underdetermined=False))
        self.assertEqual(_exploration_check(result, self.graph, self.plan, self.directory, "What happens?"), [])
        with self.assertRaisesRegex(ValueError, "anchor absent"):
            _exploration_check(result, self.graph, self.plan, self.directory, "Other?")
        result["target_checks"][0]["disclosed"] = True
        failures = _exploration_check(result, self.graph, self.plan, self.directory, "What happens?")
        self.assertIn("问题预设", failures[0])
        result["target_checks"][0]["disclosed"] = False
        item = result["deletion_tests"][1]
        item.update(faithful=False, source_check="wrong prefactor")
        failures = _exploration_check(result, self.graph, self.plan, self.directory, "What happens?")
        self.assertIn("wrong prefactor", failures[0])
        item.update(faithful=True, removable_hint=True)
        result["target_checks"][1]["motivated"] = False
        result["solvability"]["underdetermined"] = True
        self.assertEqual(len(_exploration_check(result, self.graph, self.plan, self.directory, "What happens?")), 3)
        for key in ("deletion_tests", "target_checks"):
            with self.assertRaisesRegex(ValueError, "exactly once"):
                _exploration_check({**result, key: result[key][:-1]}, self.graph, self.plan, self.directory, "What happens?")
        result["solvability"]["discriminator"] = " "
        with self.assertRaises(ValueError):
            _exploration_check(result, self.graph, self.plan, self.directory, "What happens?")

    def test_alternative_requires_valid_work_and_fair_deductions(self):
        review = dict(valid=True, fair=True, derivation="checked", deductions="missing proof")
        self.assertEqual(_alternative_check(review, self.directory), [])
        for field in ("valid", "fair"):
            self.assertTrue(_alternative_check({**review, field: False}, self.directory))
        with self.assertRaises(ValueError):
            _alternative_check({**review, "deductions": ""}, self.directory)

    def test_one_report_cannot_hide_missing_private_result(self):
        requirements = [{"id": name} for name in self.graph["target_result_ids"]]
        targets = [dict(id="main", complete=True, support="derived")]
        with self.assertRaisesRegex(ValueError, "exactly once"):
            _solution_check(dict(targets=targets), requirements, self.directory, "targets")
        targets.append(dict(id="part", complete=False, support="missing limit"))
        self.assertEqual(_solution_check(dict(targets=targets), requirements, self.directory, "targets"),
                         ["part：missing limit"])

    def test_standalone_judge_uses_top_level_rubric_ids(self):
        import io
        from physicsbench.constructor import rediscovery_grade as grader

        rubric = {"criteria": [{"id": "result", "points": 65}, {"id": "limits", "points": 35}]}
        materials = {"grading/rubric.json": rubric, "submission.md": "Grade my private_subclaim"}
        payload = {"choices": [{"message": {"content": '{"criteria":[]}'}}]}
        with patch.dict("os.environ", JUDGE_MODEL="model", JUDGE_API_BASE="https://invalid.test",
                        JUDGE_API_KEY="test"), patch.object(grader, "urlopen",
                        return_value=io.BytesIO(json.dumps(payload).encode())) as send:
            self.assertEqual(grader.judge(materials), {"criteria": []})
        system, user = json.loads(send.call_args.args[0].data)["messages"]
        self.assertIn(grader.criterion_ids({"result": 65, "limits": 35}), system["content"])
        self.assertIn('["result", "limits"]', system["content"])
        self.assertNotIn("private_subclaim", system["content"])
        self.assertEqual(json.loads(user["content"]), materials)
