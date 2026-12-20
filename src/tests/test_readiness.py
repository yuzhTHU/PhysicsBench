import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

from physicsbench.cli.main import main
from physicsbench.collector.readiness import screen
from physicsbench.constructor.datasets.columns import parse_table, project, separate
from physicsbench.constructor.construction_plan import read_public
from physicsbench.core.research import ResearchMetadata
from physicsbench.store import write_file, write_json


class TestReadiness(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pdf = self.root / "reference.pdf"
        self.pdf.write_bytes(b"%PDF-1.6")
        self.record = ResearchMetadata(id="test", source="local", title="Study",
                                       task_types=("实验物理",), pdf_path=self.pdf)
        self.quotes = [{"page": 1, "quote": q} for q in ["Calibration samples", "Public measurements"]]
        self.pages = {"1": "Calibration samples. Public measurements."}
        self.answer = dict(priority="first", kind="experimental", evidence=self.quotes,
                           available=["samples"], missing=[], risks=[], question="measure?", reason="private")
        self.api = Mock()
        self.challenge = dict(feasible=True, reason="small", evidence=self.quotes)
        self.api.chat_json.side_effect = lambda prompt, *a, **k: (
            self.challenge if prompt.startswith("Independently") else self.answer, {})

    def test_quality_gate(self):
        with patch("physicsbench.collector.readiness.pages_of", return_value=self.pages):
            original = self.answer
            def priority(**changes):
                self.answer = dict(original, **changes)
                return screen(self.record, self.pdf, self.api)["priority"]
            self.assertEqual(priority(), "first")
            self.challenge["feasible"] = False
            self.assertEqual(priority(), "review")
            self.challenge["feasible"] = True
            self.assertEqual(priority(kind="computational"), "review")
            self.assertEqual(priority(missing=["units"]), "review")
            self.assertEqual(priority(evidence=self.quotes[:1]*2), "review")
            self.assertEqual(priority(priority="fetch", missing=["table"]), "review")
            self.assertEqual(priority(priority="fetch", missing=["table"], lead=self.quotes[1]), "fetch")
            self.assertEqual(priority(priority="blocked", missing=["raw"], evidence=[]), "review")
            self.pages["1"] += " Catalog available in machine-readable form."
            self.assertEqual(priority(priority="blocked", missing=["raw"]), "fetch")
            self.pages["1"] += " The code is available here."
            self.assertEqual(priority(priority="fetch", missing=["raw"],
                                      lead={"page": 1, "quote": "The code is available here"}), "review")

    def test_cli_stream(self):
        meta = self.root / "paper.json"
        write_json(meta, dict(self.record.to_dict(), pdf_path="reference.pdf"))
        args = ["collect", "screen", "-i", str(meta), "-o", str(self.root / "out")]
        with patch("physicsbench.api.gateways.GatewayAPI", return_value=self.api), \
                patch("physicsbench.collector.readiness.pages_of", return_value=self.pages):
            with redirect_stdout(io.StringIO()) as stream:
                self.assertEqual(main(args), 0)
                self.assertEqual(ResearchMetadata.from_dict(json.loads(stream.getvalue())), self.record)
            with redirect_stdout(io.StringIO()) as stream:
                self.assertEqual(main(args + ["--priority", "blocked"]), 0)
                self.assertFalse(stream.getvalue())
        self.assertEqual(len(list((self.root / "out").glob("screen-*.json"))), 1)

    def test_parse(self):
        names, rows = parse_table("Byte-by-byte Description\n 1- 3 F3.1 km x Position\n"
                                  " 5- 6 I2 --- ID Number\n----\nNote (1)\n----\n1.2 42\n")
        self.assertEqual(names[0], "x [km] Position")
        self.assertEqual(rows, [["1.2", "42"]])
        for bad in ["1 2\n3 4", "a,b\n1,2,3", 'a,b\n"1\n2",3', "a a\n1 2"]:
            with self.assertRaises((ValueError, csv.Error)):
                parse_table(bad)

    def test_projection(self):
        names, rows = parse_table("ID,x,y,z,w\n1,2.00,9,3,7\n2,-1e3,8,NA,6\n")
        roles = dict(zip("12345", ["prior", "measurement", "result", "prior", "calibration"]))
        vote = dict(roles=roles, rows_safe=True, reason="external")
        second = dict(vote, roles={**roles, "5": "choice"})
        self.assertEqual(project(names, rows, [vote, second]), ([1], "v1\n2.00\n-1e3\n"))
        self.assertEqual(project(names, rows, [vote, {}]), ([], ""))

    @patch("physicsbench.constructor.datasets.columns.pages_of", return_value={})
    def test_quarantine_and_integrity(self, _):
        write_file(self.root / "private_data/a.csv", "x,y\n1,2\n3,4\n")
        for safe in [True, False]:
            out = self.root / str(safe)
            vote = dict(id=1, roles={"1": "prior", "2": "result"}, reason="test", rows_safe=safe)
            self.api.chat_json.side_effect = None
            self.api.chat_json.return_value = {"tables": [vote]}, {}
            report = separate(self.root, self.api, output=out)
            row, = report["files"]
            self.assertEqual(row["status"], "candidate" if safe else "quarantined")
            self.assertEqual((out / row["file"]).read_text(), "v1\n1\n3\n")
            self.assertEqual((out / "data").exists(), safe)
            if safe:
                (out / "reference.pdf").write_bytes(self.pdf.read_bytes())
                asset = dict(filename="input.csv", source_locator="table", description="values",
                             source_path=row["file"])
                write_json(out / "construct/public.json",
                           dict(question="Q", inputs=[], objectives=[], assets=[asset]))
                write_file(out / row["file"], "v1\n4\n")
                with self.assertRaisesRegex(ValueError, "Unverified"):
                    read_public(out, Mock(targets=set(), ids_of=lambda *a: set()), out, False)
