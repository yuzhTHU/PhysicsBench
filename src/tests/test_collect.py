"""Offline regression tests for research intake and its installed CLI contract."""
import io
import json
import tempfile
import unittest
from contextlib import chdir, redirect_stdout
from dataclasses import replace
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch
from urllib.parse import parse_qs, urlsplit

from physicsbench.cli import collect as cli
from physicsbench.collector import (
    ArxivCollector, BaseCollector, CodexCollector, GithubCollector, LeftToSolveCollector, ResearchMetadata,
)
from physicsbench.collector import arxiv_collector, codex_collector, left_to_solve_collector, unsolved_science_collector
from physicsbench.collector.local_collector import LocalCollector
from physicsbench.collector.utils import model_metadata


DAY = date(2026, 12, 9)


def entry(key, day, category):
    return (f"<entry><id>https://arxiv.org/abs/{key}</id><title>Result</title><summary>We prove a bound.</summary>"
            f"<published>{day}T00:00:00Z</published><updated>2026-12-09</updated><category term='{category}'/></entry>")


def decision(key, origin="this_work", kind="physical_finding", reason="新测量"):
    return {"key": key, "origin": origin, "result_type": kind, "reason": reason}


def codex_session(*messages, searched=True):
    events = [{"type": "item.completed", "item": {"type": "web_search"}}] if searched else []
    events.extend({"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(message)}}
                  for message in messages)
    process = MagicMock()
    process.__enter__.return_value = process
    process.wait.return_value = 0
    process.stdout = map(json.dumps, events)
    return process


class IntakeTests(unittest.TestCase):
    def test_arxiv_sends_research_evidence_and_matches_unordered_model_decisions(self):
        mixed = ResearchMetadata(id="arxiv:2612.00001", source="arxiv", title="A review of fluxes",
                                 summary="We review earlier models and derive the first upper bound for this system.",
                                 keywords=("hep-th",), journal_reference="Phys. Rev. (2026)")
        tool = replace(mixed, id="arxiv:2612.00002", title="A faster flux solver",
                       summary="We reproduce published values and report execution time.", journal_reference=None)
        api = Mock()
        api.chat.return_value = json.dumps({"decisions": [
            decision(1, kind="method_or_resource", reason="仅比较软件运行速度。"),
            decision(0, reason="推导了新的通量上界。"),
        ]})
        decisions = ArxivCollector(screen_api=api).screen_batch([mixed, tool])
        self.assertEqual([d.keep for d in decisions], [True, False])
        self.assertIn("上界", decisions[0].reason)
        system, user = api.chat.call_args.args[0]
        self.assertEqual((system["role"], user["role"]), ("system", "user"))
        self.assertEqual(json.loads(user["content"]), [
            {"key": 0, "title": mixed.title, "abstract": mixed.summary, "categories": ["hep-th"],
             "journal_reference": mixed.journal_reference},
            {"key": 1, "title": tool.title, "abstract": tool.summary, "categories": ["hep-th"],
             "journal_reference": None},
        ])

    def test_arxiv_retries_malformed_decisions_and_surfaces_unresolved_failures(self):
        first = ResearchMetadata(id="arxiv:2612.00001", source="arxiv", title="First")
        records = [first, replace(first, id="arxiv:2612.00002", title="Second")]
        yes = decision(0)
        no = decision(1, origin="prior_work", reason="介绍本组之前测得的结果")
        api = Mock()
        collector = ArxivCollector(screen_api=api)
        for malformed in ([], [yes, yes], [yes, dict(no, key=2)], [dict(yes, key=False), no],
                          [dict(yes, origin="authors"), no], [yes, dict(no, result_type=["physical_finding"])],
                          [yes, dict(no, reason=" ")]):
            with self.subTest(malformed=malformed):
                api.chat.reset_mock()
                api.chat.side_effect = [json.dumps({"decisions": malformed}),
                                        json.dumps({"decisions": [yes, no]})]
                self.assertEqual([d.keep for d in collector.screen_batch(records)], [True, False])
                self.assertEqual(api.chat.call_count, 2)
        api.chat.side_effect = ["```broken```", "{}"]
        with self.assertRaisesRegex(ValueError, "arxiv:2612.00001.*arxiv:2612.00002"):
            collector.screen_batch(records)
        api.chat.side_effect = TimeoutError("provider timed out")
        with self.assertRaises(TimeoutError):
            collector.screen_batch(records)

    def test_arxiv_deposit_keeps_earlier_journal_reference(self):
        from xml.etree import ElementTree as ET
        raw = entry("2612.13215v1", DAY, "quant-ph").replace(
            "<entry>", '<entry xmlns="http://www.w3.org/2005/Atom" xmlns:ax="http://arxiv.org/schemas/atom">'
        ).replace("</entry>", "<ax:journal_ref>Int. J. Theor. Phys. 64 (2025)</ax:journal_ref>"
                  "<ax:doi>10.1007/s10773-025-06191-3</ax:doi></entry>")
        item = arxiv_collector.parse_entry(ET.fromstring(raw), DAY, DAY)
        self.assertEqual(item.published_on, DAY)
        self.assertIn("2025", item.journal_reference)
        self.assertEqual(item.doi, "10.1007/s10773-025-06191-3")

    def setUp(self):
        self.enterContext(patch.dict("os.environ", {"PHYSICS_BENCH_API_BASE": "https://inference.example.test/v1",
                                                    "PHYSICS_BENCH_MODEL": "test-model", "PHYSICS_BENCH_KEY_ENV": ""}))
        self.tag_api = self.enterContext(patch("physicsbench.collector.base_collector.GatewayAPI")).return_value
        self.tag_api.chat.return_value = json.dumps({"task_types": ["理论物理"], "physics_domains": ["D7"]})

    def test_arxiv_window_category_version_and_pagination(self):
        self.assertEqual(BaseCollector.__abstractmethods__, {"get_parser", "collect"})
        self.assertEqual(ArxivCollector.get_parser().parse_args([]).days, 90)
        pages = [
            [entry("2612.00001v1", "2026-12-07", "quant-ph"), entry("2612.00002v1", DAY, "cs.AI")],
            [entry("2612.00003v2", "2026-12-08", "physics.flu-dyn")],
        ]

        def api(url):
            query = parse_qs(urlsplit(url).query)
            self.assertIn("submittedDate:[202612080000 TO 202612092359]", query["search_query"][0])
            offset = int(query["start"][0])
            self.assertIn(offset, (0, 2))
            rows = pages[0 if offset == 0 else 1]
            return ('<feed xmlns="http://www.w3.org/2005/Atom" xmlns:os="http://a9.com/-/spec/opensearch/1.1/">'
                    '<os:totalResults>3</os:totalResults>' + "".join(rows) + "</feed>").encode()

        screen_api = Mock()
        screen_api.chat.return_value = json.dumps({"decisions": [decision(0)]})
        with patch.object(arxiv_collector, "get", side_effect=api), patch.object(arxiv_collector.time, "sleep"):
            item, = ArxivCollector(days=2, as_of=DAY, screen_api=screen_api).collect()
        screen_api.chat.assert_called_once()
        self.tag_api.chat.assert_called_once()
        self.assertEqual((item.id, item.published_on, item.version), ("arxiv:2612.00003", date(2026, 12, 8), 2))
        self.assertEqual((item.physics_domains, item.task_types), (("D7",), ("理论物理",)))
        self.assertEqual(item.pdf_url, "https://arxiv.org/pdf/2612.00003v2")

    def test_arxiv_cli_only_tags_and_emits_admissions_and_limit_counts_them(self):
        def feed(entries):
            return ('<feed xmlns="http://www.w3.org/2005/Atom" xmlns:os="http://a9.com/-/spec/opensearch/1.1/">'
                    '<os:totalResults>4</os:totalResults>' + ''.join(entries) + '</feed>').encode()

        review = entry("2612.00001v1", DAY, "hep-ex").replace("Result", "A review of fluctuations")
        original = entry("2612.00002v2", DAY, "quant-ph").replace("Result", "A new bound")
        pages = [feed([review]), feed([review]), feed([original])]
        with tempfile.TemporaryDirectory() as name:
            output = Path(name)
            for opt in ([], ["-o", name]):
                with self.subTest(opt=opt):
                    self.tag_api.chat.reset_mock()
                    buffer = io.StringIO()
                    with (patch.object(arxiv_collector, "get", side_effect=pages) as get,
                          patch.object(arxiv_collector.time, "sleep"),
                          patch.object(arxiv_collector, "GatewayAPI") as model, redirect_stdout(buffer)):
                        model.return_value.chat.side_effect = [
                            json.dumps({"decisions": [decision(0, origin="prior_work", reason="回顾既有结果")]}),
                            json.dumps({"decisions": [decision(0, reason="新的上界")]}),
                        ]
                        cli.main(["collect", "arxiv", "-N", "1", "--as-of", str(DAY), "--limit", "1",
                                  "--screen-model", "test/screener", *opt])
                    model.assert_called_once_with("test/screener", provider=None)
                    self.assertEqual(model.return_value.chat.call_count, 2)
                    self.assertEqual(get.call_count, 3)
                    self.tag_api.chat.assert_called_once()
                    if opt:
                        self.assertEqual(buffer.getvalue(), "")
                        saved, = output.glob("*.json")
                        emitted = json.loads(saved.read_text())
                    else:
                        emitted = json.loads(buffer.getvalue())
                    self.assertEqual(emitted["id"], "arxiv:2612.00002")

    def test_arxiv_starts_model_only_after_date_and_physics_filter(self):
        raw = ('<feed xmlns="http://www.w3.org/2005/Atom">' +
               entry("2612.00001v1", DAY, "physics.ed-ph") + entry("2612.00002v1", "2026-12-07", "hep-th") +
               '</feed>').encode()
        with patch.object(arxiv_collector, "get", return_value=raw), patch.object(arxiv_collector, "GatewayAPI") as model:
            self.assertEqual(ArxivCollector(days=1, as_of=DAY).collect(), [])
            model.assert_not_called()
        self.tag_api.chat.assert_not_called()

    def test_mathoverflow_catalogue_joins_the_review_id(self):
        rows = [[13933, "Dropping three bodies", ["Analysis"], ["classical-mechanics"],
                 102, 8347, 1, "2010-02-03", "R. Montgomery", "Three bodies under Newtonian gravity"]]
        item, = left_to_solve_collector.catalogue_entries({"rows": rows})
        self.assertEqual(item[:3], ("mo-13933", "Dropping three bodies", ["Analysis", "classical-mechanics"]))
        self.assertEqual(item[-1], "https://mathoverflow.net/questions/13933")

    def test_left_to_solve_uses_original_proof_and_separate_confirmation(self):
        records = {
            "current": {"date": "2026-12-09", "pr": 42},
            "old": {"date": "2026-12-09", "pr": 43},
            "reduction": {"date": "2026-12-08", "pr": 44},
            "math": {"date": "2026-12-09", "pr": 45, "note": "a surprising integer identity"},
        }
        catalogue = {"problems": [{"id": k, "title": "An Ising result" if k != "math" else "Integer identity"}
                                  for k in records]}

        def api(repo, endpoint, **params):
            number = int(endpoint.split("/")[1])
            key = {42: "current", 43: "old", 44: "reduction"}[number]
            if endpoint.endswith("/files"):
                folder = "reductions" if key == "reduction" else "proofs"
                return [{"filename": f"{folder}/{key}.lean", "status": "added"}]
            day = "2026-11-01" if key == "old" else "2026-12-08"
            return {"merged_at": day + "T00:00:00Z", "merge_commit_sha": "commit",
                    "html_url": f"https://github.com/{repo}/pull/{number}"}

        with (patch.object(left_to_solve_collector, "github_file", side_effect=[{"confirmed": records}, catalogue]),
              patch.object(left_to_solve_collector, "github_api", side_effect=api)):
            rows = LeftToSolveCollector(days=2, as_of=DAY).collect()
        self.assertEqual([r.id for r in rows], ["left-to-solve:current", "left-to-solve:reduction"])
        self.assertTrue(rows[0].url.endswith("/commit/proofs/current.lean"))
        self.assertEqual(rows[0].published_on, date(2026, 12, 8))
        self.assertIsNone(rows[1].published_on)
        self.assertEqual(rows[1].solved_on, date(2026, 12, 8))

    def test_unsolved_requires_new_complete_physics_solution_with_evidence(self):
        pid = "PHYS-0007"
        path = pid + "/result.json"
        files = {path: "sha", pid + "/artifacts/p.lean": "proof", pid + "/artifacts/report.pdf": "pdf"}
        row = {"problem_id": pid, "date": str(DAY), "contribution_type": "solution",
               "summary": "A new quantum bound", "proof_file": "artifacts/p.lean", "paper": "artifacts/report.pdf"}
        problem = {"id": pid, "field": "Physics & Astronomy", "title": "Quantum bound", "subfield": "Quantum Physics"}

        def collect(change=None, audit=None, previous=None):
            module = unsolved_science_collector
            with (patch.object(module, "revision_at", side_effect=["head", "base"]),
                  patch.object(module, "github_file", side_effect=[[problem], {"overrides": audit or []}]),
                  patch.object(module, "solution_tree", side_effect=[files, previous or {}]),
                  patch.object(module, "get", return_value=json.dumps(row | (change or {})).encode())):
                return module.UnsolvedScienceCollector(days=1, as_of=DAY).collect()

        self.tag_api.chat.return_value = json.dumps({"task_types": ["理论物理"], "physics_domains": ["D2"]})
        item, = collect()
        self.assertEqual(item.physics_domains, ("D2",))
        self.assertTrue(item.pdf_url.endswith("/artifacts/report.pdf"))
        for change in ({"contribution_type": "milestone"}, {"replication_of": "prior"},
                       {"triage": {"status": "partial_progress"}}, {"date": "2026-12-08"}, {"proof_file": "missing.lean"}):
            self.assertEqual(collect(change), [])
        self.assertEqual(collect(audit=[{"submission_path": "submissions/solutions/" + path, "class": "assumed_core_step"}]), [])
        self.assertEqual(collect(previous=files), [])

    def test_idempotent_version_upgrades_and_streaming(self):
        base = ResearchMetadata(id="arxiv:2612.12345", title="Paper", source="arxiv",
                                pdf_url="https://arxiv.org/pdf/2612.12345v1", version=1)
        newer = replace(base, version=10, pdf_url=base.pdf_url[:-1] + "10")
        with tempfile.TemporaryDirectory() as name, chdir(name):
            output = Path("out")
            with patch.object(ArxivCollector, "iter_candidates", return_value=iter([base, newer, base])):
                cli.main(["collect", "arxiv", "-o", str(output)])
            path, = output.glob("*.json")
            self.assertEqual(json.loads(path.read_text())["version"], 10)
            self.assertEqual(self.tag_api.chat.call_count, 2)
            stamp = path.stat().st_mtime_ns
            with patch.object(ArxivCollector, "iter_candidates", return_value=iter([newer, base])):
                cli.main(["collect", "arxiv", "-o", str(output)])
            self.assertEqual(path.stat().st_mtime_ns, stamp)
            self.assertEqual(self.tag_api.chat.call_count, 2)
            self.assertFalse(Path("data/papers").exists())
        stream = io.StringIO()

        def generate():
            yield base
            self.assertEqual(len(stream.getvalue().splitlines()), 1)
            yield base
            yield newer

        with patch.object(ArxivCollector, "iter_candidates", side_effect=generate), redirect_stdout(stream):
            cli.main(["collect", "arxiv"])
        emitted = [json.loads(line) for line in stream.getvalue().splitlines()]
        self.assertEqual([row["version"] for row in emitted], [1, 10])
        self.assertEqual([row["physics_domains"] for row in emitted], [["D7"], ["D7"]])
        self.assertEqual(self.tag_api.chat.call_count, 4)

    def test_local_files_deduplicate_and_pdf_prefers_durable_link(self):
        with tempfile.TemporaryDirectory() as name, chdir(name):
            docs = Path("docs")
            docs.mkdir()
            pdf = b"%PDF-1.4\ntest paper"
            (docs / "a.pdf").write_bytes(pdf)
            (docs / "b.pdf").write_bytes(pdf)
            (docs / "c.md").write_text("Second result")
            output = docs / "out"
            api = Mock()
            api.chat.side_effect = [json.dumps({"title": "Paper"}), json.dumps({"title": "Note"})]
            with (patch("physicsbench.collector.local_collector.GatewayAPI", return_value=api),
                  patch("physicsbench.collector.local_collector.document_content", return_value="text")):
                cli.main(["collect", "local", str(docs), "-o", str(output)])
                cli.main(["collect", "local", str(docs), "-o", str(output)])
            self.assertEqual(api.chat.call_count, 2)
            self.assertEqual(len(list(output.glob("*.json"))), 2)
            cached, = Path("data/papers").glob("*.pdf")
            self.assertEqual(cached.read_bytes(), pdf)
            local = LocalCollector(docs, api=api)
            self.assertTrue(local.directory.is_absolute())
            item = ResearchMetadata(id="x", source="local", title="Paper", pdf_url="https://arxiv.org/pdf/2612.12345v1",
                                    pdf_path=(docs / "a.pdf").resolve())
            with patch.object(cli, "find_pdf", return_value=item.pdf_url):
                linked = cli.resolve_pdf(item, Path("unused"))
            self.assertEqual(linked.pdf_url, item.pdf_url)
            self.assertIsNone(linked.pdf_path)
            self.assertFalse(Path("unused").exists())
            with patch.object(cli, "find_pdf", return_value=None):
                offline_copy = cli.resolve_pdf(item, Path("data/papers"))
            self.assertEqual(offline_copy.pdf_path, cached.resolve())
            self.assertIsNone(offline_copy.pdf_url)

    def test_temporary_pdf_download_is_cached_once_and_rejects_non_pdf(self):
        with tempfile.TemporaryDirectory() as name, chdir(name):
            papers = Path("papers")
            out = Path("out")
            out.mkdir()
            url = "https://example.org/download?token=temporary"
            item = ResearchMetadata(id="web:test", source="codex", title="test", url=url, pdf_url=url)
            with patch.object(cli, "urlopen", return_value=io.BytesIO(b"%PDF-1.4\nbody")) as get:
                cli.save_record(item, out, papers)
                cli.save_record(item, out, papers)
                get.assert_called_once()
            saved, = out.glob("*.json")
            row = json.loads(saved.read_text())
            self.assertIsNone(row["url"])
            self.assertIsNone(row["pdf_url"])
            self.assertEqual(Path(row["pdf_path"]).read_bytes(), b"%PDF-1.4\nbody")
            with patch.object(cli, "urlopen", return_value=io.BytesIO(b"<html>error</html>")), self.assertRaises(ValueError):
                cli.save_record(replace(item, id="web:other"), out, papers)
            self.assertEqual(len(list(out.iterdir())), 1)
            self.assertEqual(len(list(papers.iterdir())), 1)

    def test_codex_live_search_events_and_cross_source_identity(self):
        row = {"title": "Waves", "url": "https://arxiv.org/abs/2612.01234v2", "published_on": str(DAY)}
        proc = codex_session(row, {"results": [row]})
        with patch.object(codex_collector.subprocess, "Popen", return_value=proc) as launch:
            record, = CodexCollector(prompt="Find waves").collect()
        command = launch.call_args.args[0]
        self.assertIn("exec", command)
        self.assertIn("--search", command)
        self.assertFalse(any("allowed_domains" in arg for arg in command))
        self.assertIn("Find waves", proc.stdin.write.call_args.args[0])
        self.assertEqual((record.id, record.version), ("arxiv:2612.01234", 2))
        proc = codex_session({"results": [row]}, searched=False)
        with patch.object(codex_collector.subprocess, "Popen", return_value=proc), self.assertRaisesRegex(ValueError, "search"):
            CodexCollector(prompt="Find waves").collect()
        url = "https://github.com/Okidoki9903/unsolved-science/blob/main/submissions/solutions/PHYS-1/solution.json"
        self.assertEqual(model_metadata({"title": "Test", "url": url}, source="codex").id,
                         "unsolved-science:PHYS-1/solution")

    def test_github_cli_limits_search_and_emits_only_github_evidence(self):
        url = "https://github.com/example/waves/pull/3"
        supplement = "https://raw.githubusercontent.com/example/waves/abc/appendix.pdf"
        data = "https://github.com/example/waves/releases/download/v1/results.csv"
        external = "https://arxiv.org/pdf/2010.01234"
        row = {"title": "Measured wave speed", "url": url, "published_on": "2020-11-30",
               "pdf_url": external, "supplementary_urls": [external, supplement], "data_urls": [data, external]}
        proc = codex_session(dict(row, url=external), dict(row, url="https://github.com.example.org/result"),
                             dict(row, published_on=""), dict(row, published_on="9999-12-31"),
                             row, {"results": [row]})
        stdout = io.StringIO()
        with patch.object(codex_collector.subprocess, "Popen", return_value=proc) as launch, redirect_stdout(stdout):
            cli.main(["collect", "github", "--prompt", "Find wave speeds", "--limit", "1", "--model", "test-model"])
        command = launch.call_args.args[0]
        self.assertIn("--search", command)
        domains = next(arg for arg in command if arg.startswith("tools.web_search.allowed_domains="))
        name, value = domains.split("=", 1)
        self.assertEqual(name, "tools.web_search.allowed_domains")
        self.assertEqual(set(json.loads(value)), set(GithubCollector.search_domains))
        self.assertEqual(command[command.index("--model") + 1], "test-model")
        prompt = proc.stdin.write.call_args.args[0]
        self.assertIn("Find wave speeds", prompt)
        self.assertIn("exclusively on GitHub", prompt)
        self.tag_api.chat.assert_called_once()
        result = json.loads(stdout.getvalue())
        self.assertEqual((result["source"], result["url"], result["pdf_url"]), ("github", url, None))
        self.assertEqual((result["supplementary_urls"], result["data_urls"]), ([supplement], [data]))
        self.assertEqual(result["id"], model_metadata({"title": row["title"], "url": url}, source="codex").id)

    def test_github_default_topic_and_hosted_pdf(self):
        self.assertEqual(GithubCollector.get_parser().parse_args([]).prompt, GithubCollector().prompt)
        url = "https://github.com/example/waves/releases/tag/v1"
        pdf = "https://raw.githubusercontent.com/example/waves/abc/fulltext.pdf"
        row = {"title": "Waves", "url": url, "pdf_url": pdf, "published_on": str(DAY)}
        record = GithubCollector()._read_result(row, DAY)
        self.assertEqual((record.url, record.pdf_url, record.published_on), (url, pdf, DAY))
