import unittest
from concurrent.futures import ThreadPoolExecutor

from physicsbench.constructor.measurement import ArchiveSession, Measurement


class TestArchive(unittest.TestCase):
    def setUp(self):
        self.rows = (Measurement((1,), 98), Measurement((2,), 99), Measurement((3,), 100))
        self.s = ArchiveSession(self.rows, hidden=(1,), budget=2)

    def test_isolation(self):
        self.assertNotIn('99', str(self.s.view()))
        for ids in ([0, 1], [True], [-1], [0, 0], [1.0], [], [4]):
            with self.assertRaises(ValueError):
                self.s.measure(ids)
        self.assertEqual(self.s.view()['remaining'], 2)
        self.s.measure([0])[0]['value'] = 1
        self.s.view()['measurements'].clear()
        self.assertEqual(self.s.view()['measurements'][0][0]['value'], 98)
        with self.assertRaises(ValueError):
            self.s.measure([0])
        self.assertEqual(self.s.measure([2])[0]['value'], 100)

    def test_concurrent_budget(self):
        s = ArchiveSession(self.rows, hidden=(), budget=1)
        with ThreadPoolExecutor(3) as pool:
            jobs = [pool.submit(s.measure, [i]) for i in range(3)]
        self.assertEqual(sum(j.exception() is None for j in jobs), 1)
        self.assertEqual(s.view()['remaining'], 0)

    def test_invalid_archive(self):
        for v in (float('nan'), False, float('inf')):
            with self.assertRaises(ValueError):
                Measurement((1,), v)
        with self.assertRaises(ValueError):
            ArchiveSession(self.rows * 2, hidden=(), budget=1)
        with self.assertRaises(ValueError):
            ArchiveSession(self.rows, hidden=(1,), budget=3)
