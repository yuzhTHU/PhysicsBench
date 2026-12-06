"""Offline regression checks for provenance, scoring, and isolation boundaries."""
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from physicsbench import author, dashboard, runner, sources
from types import SimpleNamespace
from physicsbench.cli import fetch as fetch_cli
from physicsbench.core.article import ArticleMetadata
from physicsbench.fetchers import ManualDocumentFetcher
from physicsbench.relay import offline_request, relay
from physicsbench.runner import capture_submission, command
from physicsbench.store import TASKS, catalogue, database, read_json, three_months_before, write_json
from physicsbench.tasks import grade, new_task, objective_score, validate


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_arxiv_uses_first_submission_and_deduplicates_versions(self):
        self.assertEqual(three_months_before(date(2024, 5, 31)), date(2024, 2, 29))
        def entry(ver, day):
            return f"<entry><id>http://arxiv.org/abs/2612.9v{ver}</id><title>A</title><summary>Result</summary><published>{day}T00:00:00Z</published><updated>2026-12-02</updated><category term='physics.flu-dyn'/></entry>"
        feed = ('<feed xmlns="http://www.w3.org/2005/Atom">' + entry(1, "2026-07-12") + entry(2, "2026-11-11") * 2 + "</feed>").encode()
        with patch.object(sources, "get", return_value=feed):
            rows = sources.arxiv(date(2026,9,3), date(2026,12,3), 5, ["physics.flu-dyn"])
        self.assertEqual([r["id"] for r in rows], ["arxiv:2612.9"])
        self.assertEqual(rows[0]["version"], "2612.9v2")

    def test_only_recent_whole_solutions_and_repeated_fetches(self):
        def rec(outcome="open", day="2026-11-29"):
            return {"title":"A random walk","problem_id":"p","pr_url":"https://example.org/p","created_at":day,
                    "outcome":outcome,"step":outcome=="step"}
        payload = {"solved":[rec("pending"),rec("step"),rec(day="2025-06-02"),rec(),rec()]}
        db_open = lambda: database(self.root)
        with patch.object(sources, "get", return_value=json.dumps(payload).encode()), patch.object(sources, "database", db_open):
            for _ in range(2):
                self.assertEqual(sources.collect(["lefttosolve"],date(2026,12,3),30,[]), [])
        with db_open() as db:
            self.assertEqual(len(catalogue(db)),1)
        with patch.object(sources,"get",side_effect=OSError("offline")),patch.object(sources,"database",db_open):
            self.assertEqual(sources.collect(["lefttosolve"],date(2026,12,3),30,[]),["lefttosolve"])
        with db_open() as db:
            self.assertEqual(len(catalogue(db)),1)
        with patch.object(sources,"get",return_value=b'{"solved":[]}'),patch.object(sources,"database",db_open):
            sources.collect(["lefttosolve"],date(2026,12,3),30,[])
        with db_open() as db:
            self.assertEqual(catalogue(db),[])
            self.assertEqual(len(catalogue(db, archived=True)),1)
        common = dict(title="X",problem_id="p",field="Physics & Astronomy",subfield="Optics",
                      contribution_type="solution",submission_url="https://example.org/s",date="2026-11-30")
        entries = [{**common,"evidence_level":level} for level in
                   ("machine_checked_partial","milestone","formalized_known_result","machine_checked_solution")]
        selected = sources.solutions("unsolved",{"entries":entries},date(2026,9,3),date(2026,12,3),20)
        self.assertEqual(len(selected),1)
        self.assertEqual(selected[0]["status"], "machine_checked_solution")

    def test_manual_document_stays_out_of_public_html(self):
        source = self.root/"note.md"
        source.write_text("unpublished-result-sentinel")
        db_open = lambda: database(self.root)
        with patch.object(sources,"DATA",self.root), patch.object(sources,"database",db_open):
            key = sources.ingest(source,"private-title-sentinel",date(2026,12,1))
            self.assertEqual(key,sources.ingest(source,"private-title-sentinel",date(2026,12,1)))
        with db_open() as db:
            rec = catalogue(db)[0]
        parent = self.root/"tasks"
        with patch("physicsbench.tasks.DATA",self.root):
            task = new_task(rec,"private-paper",parent)
        self.assertFalse(any((task/"problem").iterdir()))
        self.assertEqual((task/"editorial"/rec["document"]).read_bytes(),source.read_bytes())
        with patch.object(dashboard,"database",db_open),patch.object(dashboard,"TASKS",parent):
            dashboard.dashboard(self.root/"index.html")
        for needle in ("private-title-sentinel","unpublished-result-sentinel",key):
            self.assertNotIn(needle,(self.root/"index.html").read_text())

    def test_fetch_cli_prints_manual_metadata_without_saving_it(self):
        files = [self.root / "first.md", self.root / "second.txt"]
        for path in files:
            path.write_text(path.stem, encoding="utf-8")
        received = []
        fetch = ManualDocumentFetcher.fetch

        def observe(fetcher):
            for article in fetch(fetcher):
                received.append(article)
                yield article

        args = ["manual", *(str(path) for path in files), "--date", "2026-12-06"]
        with (patch.object(ManualDocumentFetcher, "fetch", observe),
              patch.object(sources, "DATA", self.root),
              patch.object(sources, "database", side_effect=AssertionError("unexpected catalogue write")),
              patch("physicsbench.store.database", side_effect=AssertionError("unexpected catalogue write")),
              redirect_stdout(StringIO()) as stdout):
            self.assertEqual(fetch_cli.main(args), 0)
        output = [ArticleMetadata.from_dict(json.loads(line)) for line in stdout.getvalue().splitlines()]
        self.assertEqual(output, received)
        self.assertCountEqual(self.root.iterdir(), files)
        self.assertEqual([article.local_path for article in received], files)
        self.assertTrue(all(isinstance(article, ArticleMetadata) for article in received))
        self.assertTrue(all(article.published_on == date(2026, 12, 6) for article in received))

    def test_scoring_freezes_rules_and_cannot_invent_points(self):
        task = TASKS/"delayed-modes-d6"
        _,rubric = validate(task)
        answer = read_json(task/"answer/reference.json")
        shutil.copytree(task/"answer",self.root/"reference")
        write_json(self.root/"run.json",{"status":"submitted"})
        write_json(self.root/"submission.json",answer)
        self.assertEqual(grade(self.root)["objective_score"],65)
        self.assertIsNone(grade(self.root)["total"])
        review=[dict(id=r["id"],points=r["points"],reason="Matches the derivation",category="passed") for r in rubric["subjective"]]
        self.assertEqual(grade(self.root,review,"independent")["total"],100)
        review[0]["points"] = 200
        with self.assertRaises(ValueError):
            grade(self.root,review,"independent")
        self.assertEqual(grade(self.root)["total"],100)
        for bad in (float("nan"),True,"0.7071"):
            wrong=objective_score(rubric,{**answer,"sync_radius":bad})
            self.assertEqual(wrong[0]["points"],0)
        broken = self.root/"broken"
        shutil.copytree(task,broken)
        rubric["objective"][0]["points"] = 1
        write_json(broken/"answer/rubric.json",rubric)
        with self.assertRaises(ValueError):
            validate(broken)

    def test_full_answer_in_format_example_is_rejected(self):
        copied = self.root / "leaky"
        shutil.copytree(TASKS / "delayed-modes-d6", copied)
        with (copied / "problem/problem.md").open("a") as f:
            f.write("\n```json\n" + json.dumps(read_json(copied/"answer/reference.json")) + "\n```\n")
        with self.assertRaisesRegex(ValueError, "reveals"):
            validate(copied)

    def test_wall_prediction_against_published_targets(self):
        task = TASKS/"wall-pressure-d7"
        output = json.loads(subprocess.check_output(["python3",str(task/"answer/reproduce.py")]))
        _,rules = validate(task)
        self.assertEqual(sum(r["points"] for r in objective_score(rules,output)),70)
        output["counts"] = [2,3]
        self.assertEqual(sum(r["points"] for r in objective_score(rules,output)),50)

    def test_automatic_author_handoff_checks_package_before_exposing_it(self):
        parent = self.root / "tasks"
        evidence = self.root / "source.txt"
        evidence.write_text("primary evidence")
        record = dict(id="arxiv:test", source="arxiv", date="2026-12-01", url="https://arxiv.org/abs/example",
                      title="Sample", domain="D6", visibility="public")

        def author_cli(work, logs, provider, harness, prompt, timeout, calls):
            self.assertIn("validate.py", prompt)
            self.assertEqual((work/"evidence/1-source.txt").read_text(), "primary evidence")
            out = work / "my-task"
            for name in ("problem", "answer"):
                shutil.copytree(TASKS/"delayed-modes-d6"/name, out/name, dirs_exist_ok=True)
            meta = read_json(TASKS/"delayed-modes-d6/task.json")
            meta.update(source_id=record["id"], source_date=record["date"], source_url=record["url"])
            write_json(out/"task.json", meta)
            return {"status": "finished", "calls": 1}

        with patch.object(author,"TASKS",parent), patch.object(author,"DATA",self.root), patch.object(author,"invoke",author_cli):
            out = author.author(record,"my-task",SimpleNamespace(model="mock"),"cc",10,2,[evidence])
            self.assertEqual(validate(out)[0]["stage"],"generated")
            self.assertFalse((out/"evidence").exists())
            self.assertTrue((out/"editorial/evidence.json").is_file())
            with self.assertRaises(ValueError):
                author.author(record,"my-task",SimpleNamespace(model="mock"),"cc",10,2,[evidence])

    def test_structured_author_retries_schema_errors_within_budget(self):
        task = self.root / "draft"
        shutil.copytree(TASKS/"delayed-modes-d6", task)
        evidence = self.root / "evidence"
        evidence.mkdir()
        (evidence/"primary.md").write_text("Verified example")
        proposal = dict(title="Dynamics", domain="D6", method="理论", scope="Fixed delay",
                        problem_md=(task/"problem/problem.md").read_text(),
                        answer_md=(task/"answer/answer.md").read_text(),
                        reference=read_json(task/"answer/reference.json"), rubric=read_json(task/"answer/rubric.json"))
        provider = Mock()
        provider.chat_json.side_effect = [{**proposal, "domain":"wrong"}, proposal]
        report = author.structured_draft(task,evidence,"Guide",provider,60,2)
        self.assertEqual(report["calls"], 2)
        self.assertEqual(validate(task)[0]["stage"], "generated")
        self.assertIn("validation_error", provider.chat_json.call_args.args[1])

    def test_normal_runner_archives_initial_inputs_and_grades_separately(self):
        task = TASKS / "delayed-modes-d6"
        reference = read_json(task / "answer/reference.json")

        def solver(work, logs, provider, harness, prompt, timeout, calls):
            self.assertEqual([p.name for p in work.iterdir()], ["problem.md"])
            write_json(work / "submission.json", reference)
            (work / "problem.md").write_text("solver changed its copy")
            return {"status":"finished","calls":1,"timed_out":False,"exit_code":0}

        with patch.object(runner,"RUNS",self.root), patch.object(runner,"invoke",solver), patch.object(runner,"harness_version",return_value="test"):
            path, record = runner.run(task,"cc",SimpleNamespace(model="test",base="http://localhost/v1"),20,2)
        self.assertEqual(record["status"],"submitted")
        self.assertEqual((path/"problem/problem.md").read_bytes(),(task/"problem/problem.md").read_bytes())
        self.assertNotEqual((path/"workspace/problem.md").read_bytes(),(path/"problem/problem.md").read_bytes())
        self.assertEqual(read_json(path/"grade.json")["objective_score"],65)
        self.assertEqual(read_json(path/"reference/reference.json"),reference)

    def test_solver_transport_accepts_local_tools_only(self):
        self.assertTrue(offline_request({"tools":[{"type":"function","name":"read_file"}]}))
        self.assertFalse(offline_request({"tools":[{"type":"web_search_preview"}]}))
        self.assertFalse(offline_request({"mcp_servers":[{"type":"url"}]}))
        self.assertFalse(offline_request({"input":[{"image_url":"https://example.org/input.png"}]}))
        self.assertTrue(offline_request({"messages":[{"role":"user","content":"See https://example.org as text."}]}))

    def test_timeout_preserves_finished_file_but_rejects_symlinks(self):
        work = self.root/"work"
        work.mkdir()
        write_json(work/"submission.json",{"report":"written before deadline"})
        record = {"status":"timeout","timed_out":True}
        capture_submission(work,self.root,record)
        self.assertEqual(record,{"status":"submitted","timed_out":True})
        (work/"submission.json").unlink()
        (work/"submission.json").symlink_to(self.root/"submission.json")
        record={"status":"finished"}
        capture_submission(work,self.root,record)
        self.assertEqual(record["status"],"invalid_submission")

    @unittest.skipUnless(shutil.which("bwrap") and shutil.which("codex"),"needs local Linux bwrap and Codex")
    def test_solver_namespace_has_no_repo_home_or_network_route(self):
        work=self.root/"work"
        work.mkdir()
        (work/"input.txt").write_text("visible")
        host_secret=self.root/"hidden-reference"
        host_secret.write_text("hidden")
        with relay(self.root/"route.sock",None,0):
            cmd=command("codex","mock",work,self.root/"route.sock")
            boundary=cmd.index("/worker.py",cmd.index("--"))
            probe=("from pathlib import Path; import os; "
                   "assert Path('/work/input.txt').read_text()=='visible'; "
                   f"assert not Path({str(host_secret)!r}).exists(); "
                   f"assert not Path({str(TASKS)!r}).exists(); "
                   "assert 'OPENROUTER_API_KEY' not in os.environ; "
                   "assert len(Path('/proc/net/route').read_text().splitlines())==1")
            subprocess.run(cmd[:boundary+1]+["/usr/bin/python3","-c",probe],check=True,timeout=10)


if __name__ == "__main__":
    unittest.main()
