"""Check report aggregation, IRT identification and CLI input formats."""

import io
import json
import math
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from physicsbench.analyze import irt, summarize
from physicsbench.analysis import irt_4pl, irt_fixed
from physicsbench.analysis.difficulty import check_difficulty
from physicsbench.analysis.public_eci import EPOCH_ECI_CSV, load_eci_scores
from physicsbench.cli.main import main
from physicsbench.core.codex_usage import read_codex_usage
from physicsbench.store import write_json


def report(model, task, score, maximum=100, effort="low"):
    return {"solver": {"agent": "codex", "provider": "chatgpt", "model": model, "reasoning_effort": effort},
            "task_path": task, "score": score, "max_score": maximum}


class AnalysisTests(unittest.TestCase):
    def test_difficulty_requires_complete_valid_panel_and_real_scores(self):
        anchors = {"a": 150, "b": 165, "c": 175}
        rows = [dict(report(m, "task", 0), metadata={"run_status": "finished", "submission_ready": True,
                                                   "model": "judge"}) for m in anchors]

        def check(records):
            return check_difficulty(records, ["task"], list(anchors), eci_scores=anchors)

        self.assertTrue(check(rows)["passed"])
        self.assertFalse(check([dict(r, score=100) for r in rows])["passed"])
        self.assertEqual(check(rows[:-1])["missing"], [{"task_path": "task", "model": "c"}])
        with self.assertRaisesRegex(ValueError, "repeated"):
            check(rows + rows)
        rows[0]["metadata"]["submission_ready"] = False
        self.assertIsNone(check(rows)["mean_edi"])
        rows[0]["metadata"].update(submission_ready=True, run_status="timeout")
        self.assertFalse(check(rows)["passed"])

    def test_difficulty_cli_fails_closed_and_writes_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tasks, scores, grades, output = [root / n for n in ("tasks", "scores", "grades", "result")]
            tasks.write_text(str(root))
            scores.write_text("Model,eci\na,150\nb,165\nc,175\n")
            rows = [dict(report(m, str(root), 99), metadata={"run_status": "finished",
                         "submission_ready": True, "model": "judge"}) for m in "abc"]
            grades.write_text("".join(json.dumps(r) + "\n" for r in rows))
            with self.assertRaises(SystemExit), patch("sys.stderr", io.StringIO()):
                main(["analysis", "irt-fixed", "-i", str(grades), "-o", str(output),
                      "--eci-file", str(scores), "--check-tasks", str(tasks), "--check-models", *"abc"])
            result = json.loads(output.read_text())
            self.assertFalse(result["passed"])
            self.assertEqual(result["valid_runs"], 3)

    def test_average_is_per_task_and_agent_configurations_remain_distinct(self):
        result = summarize([
            report("solver", "a", 1, 2), report("solver", "a", 100), report("solver", "b", 25),
            report("solver", "a", 80, effort="high"),
        ])
        agents = {row["reasoning_effort"]: row for row in result["agents"]}
        self.assertEqual(agents["low"]["average_score"], 50)
        self.assertEqual((agents["low"]["task_count"], agents["low"]["run_count"]), (2, 3))
        self.assertEqual(agents["high"]["average_score"], 80)

    def test_irt_respects_missing_pairs_and_separates_disconnected_components(self):
        rows = [
            report("low", "easy", 30), report("low", "hard", 0),
            report("mid", "hard", 38), report("mid", "easy", 75),
            report("high", "easy", 100), report("high", "hard", 88),
            report("separate", "unshared", 100),
        ]
        fitted = irt(rows)
        capabilities = {row["model"]: row for row in fitted["agents"]}
        tasks = {row["task_path"]: row for row in fitted["tasks"]}
        self.assertLess(capabilities["low"]["eci"], capabilities["mid"]["eci"])
        self.assertLess(capabilities["mid"]["eci"], capabilities["high"]["eci"])
        self.assertLess(tasks["easy"]["edi"], tasks["hard"]["edi"])
        self.assertAlmostEqual(math.prod(tasks[name]["slope"] for name in ("easy", "hard")), 1)
        self.assertAlmostEqual(sum(capabilities[name]["eci"] for name in ("low", "mid", "high")), 0)
        self.assertNotEqual(capabilities["separate"]["component"], capabilities["mid"]["component"])
        self.assertEqual(sum(component["pair_count"] for component in fitted["components"]), len(rows))
        self.assertTrue(all(row["slope"] > 0 for row in fitted["tasks"]))
        self.assertEqual(irt(rows[::-1]), fitted)

    def test_cli_accepts_stdin_jsonl_directory_and_pretty_printed_reports(self):
        first, second = report("a", "x", 25), report("b", "x", 75)
        rows = "\n".join(map(json.dumps, (first, second))) + "\n"
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            source = root / "reports.jsonl"
            source.write_text(rows, encoding="utf-8")
            out = root / "irt.json"
            with redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(main(["analysis", "irt", "-i", str(source), "-o", str(out)]), 0)
            self.assertEqual(stdout.getvalue(), "")
            self.assertEqual(len(json.loads(out.read_text())["agents"]), 2)

            pretty = root / "separate"
            write_json(pretty / "first.json", first)
            write_json(pretty / "second.json", second)
            with redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(main(["analysis", "summary", "-i", str(pretty)]), 0)
            self.assertEqual(json.loads(stdout.getvalue()), summarize([first, second]))
            with patch("sys.stdin", io.StringIO(rows)), redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(main(["analysis", "summary"]), 0)
            self.assertEqual(json.loads(stdout.getvalue()), summarize([first, second]))

    def test_unreported_usage_remains_unknown(self):
        with tempfile.TemporaryDirectory() as name:
            log = Path(name) / "events.jsonl"
            self.assertIsNone(read_codex_usage(log))
            log.write_text('{"type":"turn.failed"}\nPartial log\n', encoding="utf-8")
            self.assertIsNone(read_codex_usage(log))

    def test_invalid_scores_fail_in_both_analyses(self):
        for analyze in (summarize, irt):
            with self.assertRaisesRegex(ValueError, "positive max_score"):
                analyze([report("a", "x", 105)])

    def test_joint_4pl_recovers_distinct_lower_and_upper_asymptotes(self):
        parameters = {"full": (0.02, .98, 1.4, .2), "ceiling": (.04, .7, 1.7, -.2),
                      "floor": (.3, .95, 1.25, .4)}
        rows = []
        for index in range(37):
            ability = (index - 18) / 4
            for task, (lower, upper, slope, difficulty) in parameters.items():
                probability = lower + (upper - lower) / (1 + math.exp(-slope * (ability - difficulty)))
                rows.append(report(f"agent-{index:02d}", task, probability, maximum=1))
        fitted = irt_4pl(rows, score_noise=.06)
        tasks = {row["task_path"]: row for row in fitted["tasks"]}
        self.assertEqual(fitted["model"], "4pl_beta_map")
        self.assertTrue(all(0 < row["g"] < row["u"] < 1 and row["slope"] > 0 for row in tasks.values()))
        self.assertLess(tasks["ceiling"]["u"], .8)
        self.assertGreater(tasks["floor"]["g"], .2)
        self.assertGreater(tasks["full"]["u"], .9)
        self.assertAlmostEqual(math.prod(row["slope"] for row in tasks.values()), 1)
        self.assertLess(fitted["agents"][0]["eci"], fitted["agents"][-1]["eci"])
        with patch("sys.stdin", io.StringIO("\n".join(map(json.dumps, rows)))), redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(main(["analysis", "irt-4pl", "--score-noise", ".06"]), 0)
        self.assertEqual(json.loads(stdout.getvalue()), fitted)

    def test_fixed_eci_pools_efforts_and_fit_uses_public_units(self):
        public = {"Model A": 130, "Model B": 146, "Model C": 163, "Model D": 178}
        rows = []
        for name, eci in public.items():
            score = 1 / (1 + math.exp(-.085 * (eci - 151)))
            model = "provider/" + name.lower().replace(" ", "-")
            rows.append(report(model, "calibrated", score - .02, maximum=1, effort="low"))
            rows.append(report(model, "calibrated", score + .02, maximum=1, effort="high"))
        rows.append(report("alias-a", "calibrated", rows[0]["score"] + .02, maximum=1))
        rows.append(report("alias-a", "one-anchor", .8, maximum=1))
        fit = irt_fixed(rows, public, model_map={"alias-a": "Model A"})
        self.assertEqual({row["model"]: row["eci"] for row in fit["agents"]}, public)
        self.assertEqual(fit["agents"][0]["input_models"], ["alias-a", "provider/model-a"])
        self.assertEqual(fit["agents"][0]["run_count"], 4)
        fitted, insufficient = fit["tasks"]
        self.assertAlmostEqual(fitted["edi"], 151, delta=2)
        self.assertAlmostEqual(fitted["slope"], .085, delta=.02)
        self.assertEqual(fitted["model_count"], 4)
        self.assertEqual(insufficient["fit_status"], "insufficient_distinct_eci")
        self.assertIsNone(insufficient["edi"])
        self.assertIsNone(insufficient["slope"])
        self.assertNotIn("g", fitted)

    def test_official_csv_download_and_explicit_name_mapping(self):
        csv = b"Model,Display name,eci\nPublished A,Published A,130.0\nPublished B,Published B,168.5\n"
        with patch("physicsbench.analysis.public_eci.urlopen", return_value=io.BytesIO(csv)) as download:
            self.assertEqual(load_eci_scores(), {"Published A": 130, "Published B": 168.5})
            download.assert_called_once_with(EPOCH_ECI_CSV, timeout=15)
        rows = [report("not-in-epoch", "a", 15), report("published-b", "a", 80)]
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            csv_file, alias_file = root / "eci.csv", root / "aliases.json"
            csv_file.write_bytes(csv)
            write_json(alias_file, {"not-in-epoch": "Published A"})
            with self.assertRaisesRegex(ValueError, "No published ECI match for not-in-epoch"):
                irt_fixed(rows, load_eci_scores(csv_file))
            with patch("sys.stdin", io.StringIO("\n".join(map(json.dumps, rows)))), redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(main(["analysis", "irt-fixed", "--eci-file", str(csv_file),
                                       "--model-map", str(alias_file)]), 0)
            fitted = json.loads(stdout.getvalue())
            self.assertEqual(fitted["scale"]["eci_source"], str(csv_file))
            self.assertEqual([row["eci"] for row in fitted["agents"]], [130, 168.5])
            self.assertEqual(fitted["tasks"][0]["fit_status"], "fitted")
