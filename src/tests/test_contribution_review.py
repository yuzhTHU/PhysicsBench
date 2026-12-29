import unittest

from physicsbench.constructor.contribution_review import review_scope, ScopeReview


class TestScopeReview(unittest.TestCase):
    def test_proxy(self):
        requests = []
        def check(prompt):
            requests.append(prompt)
            return dict(essential='mode switching', bypass='only aggregate power',
                        decision='gap', remedy='test which modes dominate')
        review = review_scope(claim={'claim': 'mode switching'}, instruction='compare power',
                              source_text='optical experiment', reviewer=check)
        self.assertEqual(review.decision, 'gap')
        self.assertTrue(requests[0].endswith(
            '[{"claim": "mode switching"}, "compare power", "optical experiment"]'))

    def test_invalid_is_not_a_pass(self):
        for result in [('a', '', 'covered', 'ok'), ('a', 'b', 'unverified', 'c')]:
            with self.assertRaises(ValueError):
                ScopeReview(*result)
