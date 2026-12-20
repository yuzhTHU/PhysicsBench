import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

from physicsbench.cli.main import main
from physicsbench.constructor.datasets import discovery, resolver
from physicsbench.constructor.sources import materialize
from physicsbench.core.research import ResearchMetadata
from physicsbench.store import read_json
from test_task_creation import Response

DOI = "https://doi.org/10.5281/zenodo.123"
XML = f"""<pdf2xml><page number="2"><text>Data availability</text>
<text>Observations available under accession ID OBS42 from
<a href="{DOI}">Archive</a>.</text><text>10.5281/zenodo.123.</text>
<text>Code availability</text><text>https://github.com/x/y</text>
<text>References</text><text>10.1038/other</text></page></pdf2xml>""".encode()


class DatasetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "download"
        self.pdf = self.root / "article.pdf"
        self.pdf.write_bytes(b"%PDF-1.6")
        self.record = ResearchMetadata(id="paper", title="Example", source="local", pdf_path=self.pdf)
        self.metadata = self.root / "article.json"
        self.metadata.write_text(json.dumps(dict(self.record.to_dict(), pdf_path="article.pdf")))

    def test_extract_context_and_deduplicate(self):
        with patch.object(discovery.subprocess, "run") as run:
            run.return_value.stdout = XML
            rows, warning = discovery.discover(self.pdf, [DOI], [DOI])
        self.assertIsNone(warning)
        row, = rows
        self.assertEqual(row["url"], DOI)
        self.assertEqual([r["origin"] for r in row["evidence"]], ["metadata", "publisher", "pdf", "pdf"])
        evidence = row["evidence"][2]
        self.assertEqual((evidence["page"], evidence["label"], evidence["accession_ids"]),
                         (2, "Archive", ["OBS42"]))

    def test_real_datahugger_zenodo_adapter(self):
        with patch("requests.get") as get:
            get.return_value.json.return_value = {"files": [
                {"key": "flux.csv", "links": {"self": "https://zenodo.org/files/1"},
                 "checksum": "md5:123", "size": 6}]}
            row, = resolver.listing(DOI)
        self.assertEqual(get.call_args.args[0], "https://zenodo.org/api/records/123")
        self.assertEqual((row["name"], row["hash_type"], row["hash"]), ("flux.csv", "md5", "123"))

    def test_figshare_version(self):
        with patch("requests.get") as get:
            get.return_value.json.return_value = {"files": [
                {"name": "a.csv", "download_url": "https://figshare.com/files/12",
                 "computed_md5": "123", "size": 6}]}
            row, = resolver.listing("https://doi.org/10.6084/m9.figshare.123.v2")
        self.assertEqual(get.call_args.args[0], "https://api.figshare.com/v2/articles/123/versions/2")
        self.assertEqual(row["name"], "a.csv")

    def test_no_following_sentence_false_positive(self):
        xml = b"""<pdf2xml><page number="1"><text>Thanks to https://example.org/.</text>
        <text>Our data are available from https://example.org/observations.csv.</text>
        </page></pdf2xml>"""
        self.assertEqual([url for url, _ in discovery.extract(xml)], ["https://example.org/observations.csv"])

    def test_partial_and_retry(self):
        specs = [{"name": "../flux.csv", "link": "https://example.org/1", "size": 2,
                  "hash_type": "sha256", "hash": hashlib.sha256(b"a1").hexdigest()},
                 {"name": "obs.csv", "link": "https://example.org/2", "size": 2}]
        with (patch.object(discovery.subprocess, "run") as poppler,
              patch.object(resolver, "resolve", return_value=specs),
              patch.object(resolver, "public_open", side_effect=[Response(b"xx", "text/csv"),
                                                                Response(b"b2", "text/csv")]),
              redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()),
              self.assertRaises(SystemExit) as exc):
            poppler.return_value.stdout = XML
            main(["datasets", "-i", str(self.metadata), "-o", str(self.out)])
        self.assertEqual(exc.exception.code, 1)
        self.assertEqual(json.loads(out.getvalue())["datasets"], {"D001": "partial"})
        self.assertEqual([p.name for p in (self.out / "data").iterdir()], ["01-0002.csv"])
        with (patch.object(resolver, "public_open", return_value=Response(b"a1", "text/csv")) as fetch,
              redirect_stdout(io.StringIO()) as out):
            main(["datasets", "--retry", "-o", str(self.out)])
        self.assertEqual(json.loads(out.getvalue())["datasets"], {"D001": "included"})
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(fetch.call_args.args[0].full_url, specs[0]["link"])
        files = read_json(self.out / "attachments.json")
        self.assertEqual(files[0]["sha256"], specs[0]["hash"])
        (self.out / files[1]["file"]).write_bytes(b"xx")
        with (patch.object(resolver, "public_open", return_value=Response(b"b2", "text/csv")) as fetch,
              redirect_stdout(io.StringIO())):
            main(["datasets", "--retry", "-o", str(self.out)])
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(fetch.call_args.args[0].full_url, specs[1]["link"])

    def test_budget_and_no_data(self):
        with (patch.object(discovery.subprocess, "run") as poppler,
              patch.object(resolver, "resolve", return_value=[
                  {"name": "big.fits", "link": "https://example.org/1", "size": 100000001}]),
              patch.object(resolver, "public_open") as fetch, redirect_stderr(io.StringIO())):
            materialize(self.record, self.root / "disabled", supplements=False, data=False)
            poppler.assert_not_called()
            poppler.return_value.stdout = XML
            materialize(self.record, self.out, supplements=False, data=True)
            fetch.assert_not_called()
        self.assertEqual(read_json(self.out / "datasets.json")["datasets"][0]["status"], "over_budget")

    def test_private_targets_rejected(self):
        for url in ("file:///etc/hosts", "http://127.0.0.1/data.csv", "http://[::1]/"):
            with self.assertRaises(ValueError):
                resolver.check_public(url)

    def test_model_keeps_dataset_reference_private_and_rejects_invented_addresses(self):
        from physicsbench.constructor.datasets.reading import classify
        from unittest.mock import Mock
        xml = f"""<pdf2xml><page number="4"><fontspec family="TimesSC&OSF"/>
        <text>Data availability. See [55].</text><text>References</text>
        <text>[55] Simulations [Dataset], Zenodo, {DOI}.</text>
        <text>https://orcid.org/123 10.1103/article</text></page></pdf2xml>""".encode()
        api = Mock()
        api.chat_json.return_value = ({"question": "Determine the dynamics", "items": [
            {"id": 1, "role": "code"}, {"id": 99, "role": "prior", "url": "https://fake.org"}]}, {})
        rows, audit = classify(xml, (), (), api)
        self.assertEqual([(x["url"], x["role"]) for x in rows], [(DOI, "uncertain")])
        self.assertEqual(len(audit["invalid_items"]), 1)
        self.assertEqual(audit["candidate_count"], 1)
        self.assertTrue(audit["decisions"][0]["dataset_reference"])
        self.assertIn("See [55]", api.chat_json.call_args.args[1]["pages"]["4"])

    def test_roles_budget_and_public_boundary(self):
        from unittest.mock import Mock
        from physicsbench.core import public_materials
        from physicsbench.constructor import sources
        api = Mock()
        xml = b"""<pdf2xml><page number="1">
        <text>Raw observations https://example.org/raw.csv</text>
        <text>Fitted predictions https://example.org/result.csv</text>
        <text>Code https://github.com/x/y</text></page></pdf2xml>"""
        api.chat_json.return_value = ({"question": "Measure flux", "items": [
            {"id": 1, "role": "observation", "page": 1, "quote": "Raw observations"},
            {"id": 2, "role": "result", "page": 1, "quote": "Fitted predictions"},
            {"id": 3, "role": "code"}]}, {"provider": "test"})
        with (patch.object(discovery.subprocess, "run") as pdf,
              patch.object(resolver, "public_open", side_effect=[Response(b"data", "text/csv"),
                                                                Response(b"fit", "text/csv")]) as fetch,
              patch.object(sources, "DATA_LIMIT", 2)):
            pdf.return_value.stdout = xml
            materialize(self.record, self.out, supplements=False, data=True, data_api=api, private_limit=7)
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual((self.out / "data/01.csv").read_bytes(), b"data")
        self.assertEqual((self.out / "private_data/02.csv").read_bytes(), b"fit")
        self.assertFalse((self.out / "data/02.csv").exists())
        self.assertEqual(public_materials.INPUT_LIMIT, 100000000)
        with patch.object(public_materials, "INPUT_LIMIT", 3), self.assertRaises(ValueError):
            public_materials.check_input_size([self.out / "data/01.csv"])

    def test_no_model_when_disabled_and_unverified_input_is_private(self):
        from unittest.mock import Mock
        from physicsbench.constructor.datasets.reading import classify
        api = Mock()
        materialize(self.record, self.out, supplements=False, data=False, data_api=api)
        api.chat_json.assert_not_called()
        api.chat_json.return_value = ({"question": "test", "items": [
            {"id": 1, "role": "prior", "page": 2, "quote": "invented quote"}]}, {})
        rows, _ = classify(XML, (), (), api)
        self.assertEqual(rows[0]["role"], "uncertain")

    def test_model_cli_retries_without_reclassifying(self):
        with (patch("physicsbench.cli.datasets.GatewayAPI") as gateway,
              patch.object(discovery.subprocess, "run") as pdf,
              redirect_stdout(io.StringIO())):
            pdf.return_value.stdout = XML
            gateway.return_value.chat_json.return_value = ({"question": "test", "items": []}, {})
            main(["datasets", "-i", str(self.metadata), "-o", str(self.out),
                  "--dataset-discovery", "model", "--private-data-mb", "2000"])
            main(["datasets", "--retry", "-o", str(self.out)])
            gateway.return_value.chat_json.assert_called_once()
        self.assertEqual(read_json(self.out / "datasets.json")["private_budget_bytes"], 2_000_000_000)
