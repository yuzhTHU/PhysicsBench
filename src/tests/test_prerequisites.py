"""Private source notes stay out of public and grading artifacts."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from physicsbench.constructor import TheoreticalPhysicsConstructor, prerequisites
from physicsbench.constructor.staged_constructor import StagedConstructor
from physicsbench.store import read_json


class PrerequisiteTests(unittest.TestCase):
    def test_only_verified_quotes_and_refresh_on_attachment_change(self):
        with tempfile.TemporaryDirectory() as name, patch.object(prerequisites, "pages_of") as pages, \
                patch.object(prerequisites, "GatewayAPI") as gateway:
            task = Path(name)
            sources = task / "sources"
            sources.mkdir()
            (sources / "reference.pdf").write_bytes(b"mock")
            pages.return_value = {"2": "Independent calibration on page two"}
            item = dict(kind="input", page=2, quote="Independent calibration", reason="observed")
            ask = gateway.return_value.chat_json
            ask.return_value = (dict(items=[item, dict(item, page=1), dict(item, quote="invented input")]), {})
            for _ in range(2):
                prerequisites.audit(task, model="test", provider="mock")
            self.assertEqual(ask.call_count, 1)
            evidence = read_json(task / "construct/prerequisites.json")
            self.assertEqual(evidence["items"], [item])
            self.assertEqual(evidence["discarded"], 2)
            (sources / "attachments.json").write_text("[]")
            prerequisites.audit(task, model="test", provider="mock")
            self.assertEqual(ask.call_count, 2)

    def test_only_source_readers_receive_audit(self):
        cls = TheoreticalPhysicsConstructor
        for enabled in (False, True):
            args = cls.get_parser().parse_args(["--audit-prerequisites"] if enabled else [])
            constructor = cls(audit_prerequisites=args.audit_prerequisites)
            for stage in ("research", "public", "derivation", "answer", "cases", "rubric"):
                with patch.object(prerequisites, "audit") as audit, patch.object(StagedConstructor, "_stage") as run:
                    constructor._stage(Path("."), None, None, stage, "prompt", inputs=())
                    expected = enabled and stage in ("research", "public")
                    self.assertEqual(audit.called, expected)
                    self.assertEqual("construct/prerequisites.json" in run.call_args.kwargs["inputs"], expected)
