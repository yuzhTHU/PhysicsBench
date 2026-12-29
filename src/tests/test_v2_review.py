import unittest

from physicsbench.constructor.v2_review import screen


class ScreenTests(unittest.TestCase):
    def setUp(self):
        self.flags = dict(fatal=False, unsupported=False, incomplete=False)

    def test_scientific_risk(self):
        for flag in ("fatal", "unsupported"):
            self.assertEqual(screen(100, {**self.flags, flag: True}), "review")

    def test_incomplete_is_separate(self):
        self.assertEqual(screen(80, {**self.flags, "incomplete": True}), "eligible")
        self.assertEqual(screen(79.9, self.flags), "below")

    def test_missing_is_unknown(self):
        for value in (None, {}, {"fatal": False}, {**self.flags, "fatal": "false"}):
            self.assertEqual(screen(100, value), "unverified")

    def test_score_range(self):
        for x in (True, None, float("nan"), -1, 101):
            with self.assertRaises(ValueError):
                screen(x, self.flags)
