import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
import tomllib

from physicsbench.constructor.harbor_native import (
    ResearchEnvironment, ScientificVerifier, construct_native,
)


class TestNativeTask(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'task'
        self.env = ResearchEnvironment('locked instruction','FROM python:3.11',{'input/data':'123'})
        self.verifier = ScientificVerifier('exit 1', {'hidden/score':'SECRET'})

    def test_isolation_and_no_answer(self):
        root = construct_native(self.root, self.env, self.verifier)
        self.assertEqual((root/'instruction.md').read_text(), 'locked instruction')
        self.assertFalse((root/'solution').exists())
        self.assertEqual((root/'tests/hidden/score').read_text(), 'SECRET')
        self.assertFalse(any('SECRET' in f.read_text() for f in (root/'environment').rglob('*') if f.is_file()))
        cfg = tomllib.loads((root/'task.toml').read_text())
        self.assertEqual(cfg['verifier']['environment_mode'], 'separate')
        with self.assertRaises(FileExistsError):
            construct_native(root, self.env, self.verifier)

    def test_unsafe_inputs_leave_no_task(self):
        for name in ['../bad', '/bad', 'x/../../bad', '.hidden', 'x//y', '']:
            with self.assertRaises(ValueError):
                construct_native(self.root, self.env, ScientificVerifier('exit 0', {name:'x'}))
            self.assertFalse(self.root.exists())

    def test_optional_oracle(self):
        construct_native(self.root, self.env, ScientificVerifier('exit 0', oracle_script='echo example'))
        self.assertTrue((self.root/'solution/solve.sh').stat().st_mode & 0o111)
