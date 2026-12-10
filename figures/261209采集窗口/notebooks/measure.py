"""Re-run the 2026-12-09 collector window experiment from the project environment."""
import argparse
import csv
import gzip
import json
import os
import shutil
import subprocess
import time
from datetime import date
from functools import cache
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote, urlencode

from physicsbench.collector import ArxivCollector, BaseCollector, LeftToSolveCollector, UnsolvedScienceCollector
from physicsbench.collector import left_to_solve_collector as left
from physicsbench.collector import unsolved_science_collector as science
from physicsbench.collector import utils

AS_OF = date(2026, 12, 9)
MAX_DAYS = 90
ARXIV_DAYS = 7
REVISIONS = {
    left.REPO: "0b8b2cf95134ba80ad68fb567f97de47e692f89a",
    science.REPO: "8d9dae2b209316a83b3815da95d7df77185dd7d0",
}
DATA = Path(__file__).resolve().parents[3] / "data" / "261209采集窗口"


@cache
def repository_file(repo, path, ref="main"):
    """Read the collector's original file at the recorded Git revision."""
    if ref == "main":
        ref = REVISIONS[repo]
    content = utils.get(f"https://raw.githubusercontent.com/{repo}/{ref}/{quote(path)}")
    if path.endswith(".gz"):
        content = gzip.decompress(content)
    return json.loads(content)


def github_transport():
    # Reuse an existing CLI login when the Python client has no token.
    use_cli = (not (os.getenv("GH_TOKEN") or os.getenv("GITHUB_TOKEN")) and shutil.which("gh")
               and subprocess.run(["gh", "auth", "status", "--hostname", "github.com"],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0)

    @cache
    def request(repo, endpoint, **params):
        if endpoint == "commits" and params.get("sha") == "main":
            params["sha"] = REVISIONS[repo]
        if use_cli:
            route = f"repos/{repo}/{endpoint}"
            if params:
                route += "?" + urlencode(params)
            return json.loads(subprocess.check_output(["gh", "api", route]))
        return utils.github_api(repo, endpoint, **params)

    return request


def write_table(path, fields, rows):
    temporary = path.with_suffix(".tmp")
    with temporary.open("w", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)


def measure(*, arxiv_only=False):
    rows = [{"days": n, "arxiv": None} for n in range(1, MAX_DAYS + 1)]
    evidence = {}

    def count(records, n):
        ids = set()
        for record in records:
            ids.add(record.id)
            evidence.setdefault((record.source, record.id), {
                "source": record.source, "id": record.id, "first_window_days": n,
                "published_on": record.published_on, "solved_on": record.solved_on, "url": record.url,
            })
        return len(ids)

    # Tagging is one-to-one. Count the research IDs after all source filters.
    for row in rows[:ARXIV_DAYS]:
        n = row["days"]
        if n > 1:
            time.sleep(3)
        collector = ArxivCollector(days=n, as_of=AS_OF)
        row["arxiv"] = count(collector.iter_candidates(), n)
        print(f"arXiv  N={n:2}  {row['arxiv']}", flush=True)

    if arxiv_only:
        # The other two series were measured at the same immutable Git revisions.
        with (DATA / "counts.csv").open(encoding="utf-8", newline="") as f:
            for row, saved in zip(rows, csv.DictReader(f), strict=True):
                if row["days"] != int(saved["days"]):
                    raise ValueError("saved GitHub windows are out of order")
                for source in ("left_to_solve", "unsolved_science"):
                    row[source] = int(saved[source])
        with (DATA / "record-index.csv").open(encoding="utf-8", newline="") as f:
            for record in csv.DictReader(f):
                if record["source"] != "arxiv":
                    evidence[record["source"], record["id"]] = record
    else:
        measure_github(rows, count)

    DATA.mkdir(parents=True, exist_ok=True)
    write_table(DATA / "counts.csv", ["days", "arxiv", "left_to_solve", "unsolved_science"], rows)
    write_table(DATA / "record-index.csv", ["source", "id", "first_window_days", "published_on", "solved_on", "url"],
                [evidence[key] for key in sorted(evidence)])


def measure_github(rows, count):
    api = github_transport()
    # Run all windows through collect(), including each repository's own date
    # checks. Reuse only I/O responses and annotations of identical records.
    with (
        patch.object(left, "github_api", api), patch.object(science, "github_api", api),
        patch.object(left, "github_file", repository_file), patch.object(science, "github_file", repository_file),
        patch.object(science, "get", cache(utils.get)),
        patch.object(BaseCollector, "tag", classmethod(cache(BaseCollector.tag.__func__))),
    ):
        for source, cls in (("left_to_solve", LeftToSolveCollector), ("unsolved_science", UnsolvedScienceCollector)):
            previous = None
            for row in rows:
                n = row["days"]
                records = cls(days=n, as_of=AS_OF).collect()
                row[source] = count(records, n)
                assert row[source] == len(records)
                if row[source] != previous or n % 15 == 0:
                    print(f"{source}  N={n:2}  {row[source]}", flush=True)
                previous = row[source]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--arxiv-only", action="store_true", help="Reuse the previously measured GitHub series")
    measure(arxiv_only=parser.parse_args().arxiv_only)
