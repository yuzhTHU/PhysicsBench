"""One public answer can be evaluated against several independent private tests."""

import json
import tempfile
import unittest
from pathlib import Path

from physicsbench.constructor.construction_plan import RUBRIC, check_rubric
from physicsbench.constructor.rediscovery_grade import check_scores, criterion_ids


class PrivateCriteriaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / RUBRIC).parent.mkdir()
        (self.root / "problem").mkdir()
        (self.root / "problem/instruction.md").write_text("Determine the low temperature limit")
        common = dict(requirement_id="response", description="prediction", evidence="derivation",
                      alternatives="equivalent units", partial_credit="none")
        self.criteria = [
            dict(common, id="limit", points=55, decision="binary",
                 public_anchor="low temperature limit", verification="take T to zero",
                 pass_if="proved zero limit", fail_if="nonzero or unsupported limit"),
            dict(common, id="argument", points=45, decision="judgment"),
        ]

    def validate(self):
        method = "scientific_rediscovery"
        (self.root / RUBRIC).write_text(json.dumps(dict(method=method, criteria=self.criteria)))
        return check_rubric(self.root, {"objectives": [{"id": "response"}]}, method)

    def test_private_criteria_are_opt_in(self):
        from physicsbench.constructor import TheoreticalPhysicsConstructor as Theory

        self.assertNotIn("pass_if", Theory().rubric_guide)
        args = Theory.get_parser().parse_args(["--private-criteria"])
        self.assertIn("pass_if", Theory(private_criteria=args.private_criteria).rubric_guide)
        self.assertNotIn("pass_if", Theory().rubric_guide)

    def test_multiple_checks_one_public_response(self):
        self.assertEqual(self.validate()["criteria"], self.criteria)
        for key, value in [("id", "argument"), ("requirement_id", "secret"),
                           ("public_anchor", "absent"), ("pass_if", ""), ("decision", "other"), ("points", 50)]:
            with self.subTest(key=key):
                before = self.criteria[0][key]
                self.criteria[0][key] = value
                with self.assertRaises(ValueError):
                    self.validate()
                self.criteria[0][key] = before

    def test_no_partial_binary_credit(self):
        entries = [dict(id="limit", score=55, comment="eq 1"),
                   dict(id="argument", score=23, comment="incomplete")]
        args = (entries, {"limit": 55, "argument": 45}, {"grade": None}, self.criteria)
        self.assertIn('"limit": [0, 55]', criterion_ids(args[1], self.criteria))
        self.assertEqual(check_scores(*args), entries)
        entries[0]["score"] = 20
        with self.assertRaisesRegex(ValueError, "Binary"):
            check_scores(*args)
        entries[0]["score"] = 0
        self.assertEqual(check_scores(*args), entries)
