"""Find recent full solutions in the Unsolved Science repository's submission tree."""
import json
import re
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import PurePosixPath
from urllib.error import HTTPError
from urllib.parse import quote

from ..core import ResearchMetadata
from .utils import PHYSICS_TERMS, RecentCollector, get, github_api, github_file

REPO = "Okidoki9903/unsolved-science"
DIRECTORY = "submissions/solutions"
NOVEL = {"new_result", "record_improvement", "unlabeled"}


def registered_verifier(problem: dict) -> bool:
    return bool(problem.get("verifier_plugin") or problem.get("verification", {}).get("verifier_plugin"))


def revision_at(day: date) -> str | None:
    rows = github_api(REPO, "commits", sha="main", until=day.isoformat() + "T23:59:59Z", per_page=1)
    return rows[0]["sha"] if rows else None


def solution_tree(ref: str | None, physics_ids: set[str]) -> dict[str, str]:
    if ref is None:
        return {}
    try:
        dirs = github_api(REPO, "contents/submissions", ref=ref)
    except HTTPError as error:
        if error.code == 404:
            return {}
        raise
    sha = next((entry["sha"] for entry in dirs if entry["name"] == "solutions"), None)
    if not sha:
        return {}
    tree = github_api(REPO, "git/trees/" + sha, recursive=1)
    if not tree["truncated"]:
        return {e["path"]: e["sha"] for e in tree["tree"] if e["type"] == "blob" and e["path"].partition("/")[0] in physics_ids}
    # GitHub can truncate large recursive trees. Physics directories are individually small.
    files = {}
    for folder in github_api(REPO, "git/trees/" + sha)["tree"]:
        if folder["type"] == "tree" and folder["path"] in physics_ids:
            subtree = github_api(REPO, "git/trees/" + folder["sha"], recursive=1)
            if subtree["truncated"]:
                raise ValueError("incomplete GitHub tree for " + folder["path"])
            files.update({folder["path"] + "/" + e["path"]: e["sha"] for e in subtree["tree"] if e["type"] == "blob"})
    return files


def parse_solution(path, row, problem, ref, files, overrides, start, end) -> ResearchMetadata | None:
    pid = problem["id"]
    if row.get("problem_id") != pid or row.get("contribution_type") != "solution" or row.get("replication_of"):
        return None
    solved = date.fromisoformat(row["date"])
    novelty = overrides.get(path, row.get("novelty", {}).get("class", "unlabeled"))
    if not start <= solved <= end or row.get("triage", {}).get("status") or novelty not in NOVEL:
        return None

    # Some imported arXiv problems were filed under a physics subfield solely by the index.
    topic = problem["title"] + " " + row.get("summary", "")
    if not pid.startswith("PHYS-") and not (PHYSICS_TERMS.search(topic) or re.search(r"\bphysics\b", topic, re.I)):
        return None

    def attachment(field):
        name = row.get(field) or ""
        relative = str(PurePosixPath(pid) / name)
        return relative if name and relative in files else None

    proof, artifact, paper = attachment("proof_file"), attachment("artifact_file"), attachment("paper")
    if not (proof and proof.lower().endswith(".lean")) and not (registered_verifier(problem) and artifact):
        return None
    blob = f"https://github.com/{REPO}/blob/{ref}/{DIRECTORY}/"
    raw = f"https://raw.githubusercontent.com/{REPO}/{ref}/{DIRECTORY}/"
    pdf = raw + quote(paper) if paper and paper.lower().endswith(".pdf") else None
    links = tuple(dict.fromkeys(blob + quote(p) for p in (proof, artifact, paper if not pdf else None) if p))
    subfield = problem.get("subfield", "")
    return ResearchMetadata(
        id="unsolved-science:" + path.removesuffix(".json"), source="unsolved-science",
        title=problem["title"], published_on=solved, solved_on=solved, summary=row.get("summary", ""),
        url=blob + quote(path), authors=(row["github_handle"],) if row.get("github_handle") else (),
        keywords=(subfield,) if subfield else (), pdf_url=pdf, supplementary_urls=links,
    )


class UnsolvedScienceCollector(RecentCollector):
    def iter_window(self) -> Iterator[ResearchMetadata]:
        ref = revision_at(self.end)
        if not ref:
            return
        catalogue = github_file(REPO, "web/data/shards/physical-sciences.json", ref)
        physics = {p["id"]: p for p in catalogue if p["field"] == "Physics & Astronomy"}
        files = solution_tree(ref, set(physics))
        if not files:
            return
        before = solution_tree(revision_at(self.start - timedelta(days=1)), set(physics))
        checked = {pid for pid, problem in physics.items() if registered_verifier(problem)}
        checked.update(path.partition("/")[0] for path in files if path.lower().endswith(".lean"))
        try:
            audit = github_file(REPO, "submissions/triage/novelty_overrides.json", ref)["overrides"]
        except HTTPError as error:
            if error.code != 404:
                raise
            audit = []  # Predates the novelty registry.
        overrides = {r["submission_path"].removeprefix(DIRECTORY + "/"): r["class"] for r in audit}
        for path, sha in files.items():
            pid = path.partition("/")[0]
            if (pid not in checked or path.count("/") != 1 or not path.endswith(".json")
                    or before.get(path) == sha or overrides.get(path, "unlabeled") not in NOVEL):
                continue
            # Raw content reads avoid spending a GitHub REST API call per submission.
            url = f"https://raw.githubusercontent.com/{REPO}/{ref}/{DIRECTORY}/{quote(path)}"
            row = json.loads(get(url))
            result = parse_solution(path, row, physics[pid], ref, files, overrides, self.start, self.end)
            if result is not None:
                yield result
