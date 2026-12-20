import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from physicsbench.constructor.datasets import recovery
from physicsbench.store import sha, read_json, write_json
from test_task_creation import Response


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "source"
        self.src.mkdir()
        pdf = self.src / "reference.pdf"
        pdf.write_bytes(b"%PDF-1.6")
        write_json(self.src / "metadata.json", {"doi": "10.1000/test", "title": "Sky survey"})
        write_json(self.src / "datasets.json", {"datasets": [], "paper_sha256": sha(pdf)})
        self.skill = self.root / "survey"
        self.skill.mkdir()
        (self.skill / "SKILL.md").write_text("Inspect the survey page. Example https://wrong.example/")
        self.api = Mock()
        self.out = self.root / "out"
        self.quote = "Full survey available online"

    def run_agent(self, budget=90):
        with patch.object(recovery.subprocess, "run") as pdf:
            pdf.return_value.stdout = self.quote.encode()
            return recovery.recover(self.src, self.api, [self.root], budget, output=self.out)

    def test_follow_publisher_with_skills_and_review(self):
        self.api.chat_json.side_effect = [
            ({"actions": [{"id": 1, "tool": "inspect", "skill": "survey"}]}, {}),
            ({"actions": [{"id": 2, "tool": "download", "evidence": self.quote}]}, {}),
            ({"actions": []}, {}),
            ({"files": [{"id": 1, "kind": "study_data", "leaks": "fit"}]}, {})]
        page = Response(b'<a href="data.csv?token=hidden">table</a>', "text/html")
        with patch.object(recovery, "public_open", side_effect=[page, Response(b"x,fit\n1,2", "text/csv")]):
            files, left = self.run_agent()
        item, = files
        self.assertEqual(left, 81)
        self.assertTrue(item["private_only"])
        self.assertEqual(item["audit"]["leaks"], "fit")
        self.assertTrue((self.out / item["file"]).is_relative_to(self.out / "private_data"))
        self.assertFalse((self.src / "recovery.json").exists())
        self.assertNotIn("hidden", (self.out / "recovery.json").read_text())
        self.assertEqual(read_json(self.out / "recovery.json")["catalog"][1]["parent"], 1)
        self.assertIn("Inspect the survey", self.api.chat_json.call_args_list[0].args[1]["skills"][0]["example"])

    def test_no_model_invented_targets_or_unverified_quotes(self):
        self.api.chat_json.return_value = ({"actions": [
            {"id": 999, "tool": "download", "url": "http://localhost"},
            {"id": 1, "tool": "download", "evidence": "invented quotation"}]}, {})
        with patch.object(recovery, "public_open") as fetch:
            self.assertEqual(self.run_agent(), ([], 90))
            fetch.assert_not_called()

    def test_budget_and_html(self):
        self.api.chat_json.side_effect = [
            ({"actions": [{"id": 1, "tool": "inspect"}]}, {}),
            ({"actions": [{"id": i, "tool": "download", "evidence": self.quote} for i in [2,3]]}, {}),
            ({"actions": []}, {})]
        with (patch.object(recovery, "inspect", return_value=[
                ("https://example.org/a.csv", "a"), ("https://example.org/b.csv", "b")]),
              patch.object(recovery, "public_open", side_effect=[
                  Response(b"12345678", "text/csv"), Response(b"<html", "text/html")])):
            self.assertEqual(self.run_agent(6), ([], 6))
        self.assertFalse(list(self.out.rglob("*.part")))

    def test_cli_retry_reserves_recovered_bytes_and_preserves_audit(self):
        from contextlib import redirect_stdout
        import io
        from physicsbench.cli.main import main
        from physicsbench.constructor.datasets import discovery
        meta = self.root / "paper.json"
        write_json(meta, {"id": "p", "source": "local", "title": "Sky survey",
                          "pdf_path": "source/reference.pdf", "doi": "10.1000/test"})
        self.api.chat_json.side_effect = [
            ({"question": "Infer the orbit", "items": []}, {}),
            ({"actions": [{"id": 1, "tool": "inspect"}]}, {}),
            ({"actions": [{"id": 2, "tool": "download", "evidence": self.quote}]}, {}),
            ({"actions": []}, {}),
            ({"files": [{"id": 1, "kind": "model_choice"}]}, {})]
        with (patch("physicsbench.cli.datasets.GatewayAPI", return_value=self.api),
              patch.object(discovery.subprocess, "run") as pdf,
              patch.object(recovery, "inspect", return_value=[("https://example.org/a.csv", "table")]),
              patch.object(recovery, "public_open", return_value=Response(b"data,123", "text/csv")),
              redirect_stdout(io.StringIO())):
            pdf.return_value.stdout = b'<pdf2xml><page number="1"><text>Full survey available online</text></page></pdf2xml>'
            main(["datasets", "-i", str(meta), "-o", str(self.out), "--recovery-skills", str(self.root)])
            main(["datasets", "--retry", "-o", str(self.out)])
        entry, = read_json(self.out / "attachments.json")
        self.assertEqual(entry["audit"]["kind"], "model_choice")
        self.assertEqual(entry["bytes"], 8)
        self.assertFalse((self.out / "data").exists())
