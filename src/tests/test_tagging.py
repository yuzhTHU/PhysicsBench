"""Shared taxonomy, model output and migration of previously saved intake records."""
import hashlib
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from physicsbench.cli import collect as cli
from physicsbench.collector import COLLECTORS, BaseCollector, ResearchMetadata
from physicsbench.core.research import DOMAINS


def old_file(directory, record):
    row = record.to_dict()
    del row["task_types"], row["physics_domains"]
    row.update(research_type="theoretical", domain="D8")
    key = hashlib.sha256(record.id.encode()).hexdigest()
    path = directory / f"research-{key}.json"
    path.write_text(json.dumps(row), encoding="utf-8")
    return path


class TaggingTests(unittest.TestCase):
    def setUp(self):
        self.paper = ResearchMetadata(id="example", source="local", title="Optical response of quantum materials",
                                      keywords=("ultrafast optics",), summary="We derive and measure the response.")
        self.labels = {"task_types": ["实验物理", "理论物理", "实验物理"], "physics_domains": ["D8", "D1", "D8"]}

    def test_all_sources_share_the_classifier_and_send_the_same_scientific_metadata(self):
        api = Mock()
        api.chat.return_value = json.dumps(self.labels)
        messages = []
        for source, collector in COLLECTORS.items():
            self.assertIs(collector.tag.__func__, BaseCollector.tag.__func__)
            record = replace(self.paper, source=source, id=source, source_path=Path("/input/sample"))
            result = collector.tag(record, api=api)
            self.assertEqual(result, replace(record, task_types=("理论物理", "实验物理"), physics_domains=("D1", "D8")))
            self.assertEqual(record.task_types, ())
            self.assertEqual(ResearchMetadata.from_dict(json.loads(json.dumps(result.to_dict()))), result)
            messages.append(api.chat.call_args.args[0])
        self.assertTrue(all(m == messages[0] for m in messages))
        self.assertEqual(json.loads(messages[0][1]["content"]), {
            "title": self.paper.title, "summary": self.paper.summary, "keywords": list(self.paper.keywords)})
        for code, meaning in DOMAINS.items():
            self.assertIn(code, messages[0][0]["content"])
            self.assertIn(meaning, messages[0][0]["content"])

    def test_other_is_exclusive_within_its_own_axis(self):
        combinations = [(["其他"], ["D1", "D8"]), (["理论物理", "计算物理"], ["Others"]), (["其他"], ["Others"])]
        for tasks, domains in combinations:
            with self.subTest(tasks=tasks, domains=domains):
                api = Mock()
                api.chat.return_value = json.dumps({"task_types": tasks, "physics_domains": domains})
                result = BaseCollector.tag(self.paper, api=api)
                self.assertEqual(result.to_dict()["task_types"], tasks)
                self.assertEqual(result.to_dict()["physics_domains"], domains)
                api.chat.assert_called_once()

    def test_invalid_model_tags_are_rejected_then_corrected(self):
        invalid = [{"task_types": ["其他", "实验物理"], "physics_domains": ["D1"]},
                   {"task_types": ["计算物理"], "physics_domains": ["Others", "D1"]},
                   {"task_types": [], "physics_domains": ["D1"]},
                   {"task_types": "实验物理", "physics_domains": ["D1"]},
                   {"task_types": ["理论物理"], "physics_domains": ["D10"]},
                   {"physics_domains": ["D8"]}]
        for bad in invalid:
            with self.subTest(bad=bad):
                api = Mock()
                api.chat.side_effect = [json.dumps(bad), json.dumps(self.labels)]
                self.assertEqual(BaseCollector.tag(self.paper, api=api).physics_domains, ("D1", "D8"))
                self.assertEqual(api.chat.call_count, 2)
        api = Mock()
        api.chat.return_value = "not JSON"
        with self.assertRaisesRegex(ValueError, "invalid tags for example"):
            BaseCollector.tag(self.paper, api=api)
        self.assertEqual(api.chat.call_count, 2)

    def test_backfill_uses_saved_version_and_preserves_it_after_a_failed_model_response(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            newer = replace(self.paper, id="arxiv:2612.12345", source="arxiv", version=2, pdf_url="https://arxiv.org/pdf/2612.12345v2")
            older = replace(newer, version=1, title="Superseded title")
            path = old_file(directory, newer)
            original = path.read_bytes()
            legacy = ResearchMetadata.from_dict(json.loads(original))
            self.assertEqual((legacy.task_types, legacy.physics_domains), (("理论物理",), ("D8",)))
            with (patch("physicsbench.collector.base_collector.OpenRouterAPI") as provider,
                  patch.object(cli, "resolve_pdf", side_effect=AssertionError("unexpected PDF retrieval"))):
                api = provider.return_value
                api.chat.side_effect = ["{}", "{}", json.dumps(self.labels)]
                with self.assertRaises(ValueError):
                    cli.save_record(older, directory, directory)
                self.assertEqual(original, path.read_bytes())
                cli.save_record(older, directory, directory)
                self.assertEqual(json.loads(api.chat.call_args.args[0][1]["content"])["title"], newer.title)
                stamp = path.stat().st_mtime_ns
                cli.save_record(older, directory, directory)
                self.assertEqual((path.stat().st_mtime_ns, api.chat.call_count), (stamp, 3))
            row = json.loads(path.read_bytes())
            self.assertEqual((row["version"], row["pdf_url"]), (2, newer.pdf_url))
            self.assertEqual(row["physics_domains"], ["D1", "D8"])

    def test_local_backfill_reuses_extracted_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            source = base / "note.md"
            source.write_text("sample")
            output = base / "output"
            output.mkdir()
            record = replace(self.paper, sha256=hashlib.sha256(source.read_bytes()).hexdigest(), source_path=source)
            path = old_file(output, record)
            with (patch("physicsbench.collector.base_collector.OpenRouterAPI") as provider,
                  patch("physicsbench.collector.local_collector.document_content", side_effect=AssertionError("unexpected extraction"))):
                provider.return_value.chat.return_value = json.dumps(self.labels)
                for _ in range(2):
                    self.assertEqual(cli.main(["collect", "local", str(base), "-o", str(output)]), 0)
                provider.return_value.chat.assert_called_once()
            self.assertEqual(json.loads(path.read_bytes())["task_types"], ["理论物理", "实验物理"])
