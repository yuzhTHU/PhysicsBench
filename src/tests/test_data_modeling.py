import json
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest

from physicsbench.constructor.data_modeling import DataModelingConstructor
from physicsbench.constructor.measurement import Measurement


class TestModeling(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dest = Path(tmp.name) / "task"
        self.rows = [Measurement((i,), 450+i, 800+i) for i in range(5)]
        self.build = DataModelingConstructor("Predict flux.").construct

    def test_isolation_and_reward(self):
        p = self.build(self.dest, self.rows, train=[1, 0], test=[4, 3])
        data = (p / 'environment/public/data.json').read_text()
        self.assertEqual(json.loads(data)['test'], [[4], [3]])
        for i in [452, 453, 454, 802, 803, 804]:
            self.assertNotIn(str(i), data)
        score = runpy.run_path(str(p / 'tests/check.py'))['score']
        truth = json.loads((p / 'tests/truth.json').read_text())
        self.assertEqual(truth, [454, 453])
        f = self.dest.parent / 'answer'
        self.assertEqual(score(f, truth), 0)
        for values, expected in [(truth, 1), ([908, 906], 0.5), ([True, 1], 0),
                                 ([1], 0), ([0, 1], 0), ([float('nan'), 1], 0)]:
            f.write_text(json.dumps(dict(prediction=values)))
            self.assertAlmostEqual(score(f, truth), expected)

    def test_reject_leakage(self):
        for train in [[1, 2], [0, 0], [-1], [True], []]:
            with self.assertRaises(ValueError):
                self.build(self.dest, self.rows, train=train, test=[2])
        with self.assertRaises(ValueError):
            self.build(self.dest, self.rows, train=[1], test=[2], groups=list('XYYZZ'))
        self.assertFalse(self.dest.exists())
