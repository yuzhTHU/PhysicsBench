"""Collect maintainer-confirmed physics solutions from Left to Solve's GitHub repository."""
from collections.abc import Iterator
from datetime import date
from urllib.parse import quote

from ..core import ResearchMetadata
from .utils import PHYSICS_TERMS, RecentCollector, github_api, github_file

REPO = "lefttosolve2/open-math-agents"
CATALOGUES = ("catalog.json", "extra.json", "extra2.json", "extra3.json.gz")


def catalogue_entries(payload: dict):
    for row in payload.get("problems", []):
        yield row["id"], row["title"], row.get("fields", []), row.get("statement") or "", row.get("ref")
    for row in payload.get("rows", []):
        if isinstance(row[0], int):
            # The MathOverflow dump stores the original numeric question id and separate tags.
            qid, title, fields, tags, _score, _views, _answers, _asked, _author, statement = row
            yield f"mo-{qid}", title, [*fields, *tags], statement, f"https://mathoverflow.net/questions/{qid}"
        else:
            key, title, _source, fields, statement, ref, *_ = row
            yield key, title, fields, statement, ref


class LeftToSolveCollector(RecentCollector):
    def iter_window(self) -> Iterator[ResearchMetadata]:
        reviews = github_file(REPO, "content/open_review.json")["confirmed"]
        pending = {key: r for key, r in reviews.items() if self.start <= date.fromisoformat(r["date"]) <= self.end}
        if not pending:
            return
        for catalogue in CATALOGUES:
            for key, title, fields, statement, ref in catalogue_entries(github_file(REPO, "data/" + catalogue)):
                review = pending.pop(key, None)
                if review is None:
                    continue
                text = " ".join([title, *fields, statement, review.get("note", "")])
                if not PHYSICS_TERMS.search(text) and "physics" not in text.casefold():
                    continue
                result = self.solution(key, title, fields, ref, review)
                if result is not None:
                    yield result
            if not pending:
                return
        for key, review in pending.items():
            if PHYSICS_TERMS.search(review.get("note", "")):
                result = self.solution(key, None, (), None, review)
                if result is not None:
                    yield result

    def solution(self, key, title, fields, ref, review) -> ResearchMetadata | None:
        proof_path = f"proofs/{key}.lean"
        number = int(review["pr"])
        pr = github_api(REPO, f"pulls/{number}")
        if not pr.get("merged_at"):
            return None
        page = 1
        while True:
            changes = github_api(REPO, f"pulls/{number}/files", per_page=100, page=page)
            added = any(file["filename"] == proof_path and file["status"] == "added" for file in changes)
            if added or len(changes) < 100:
                break
            page += 1
        links = []
        if added:
            # Only the PR that added the full proof establishes its publication date.
            published = date.fromisoformat(pr["merged_at"][:10])
            solved = published
            url = f"https://github.com/{REPO}/blob/{pr['merge_commit_sha']}/{quote(proof_path)}"
            links.append(pr["html_url"])
            author = (pr.get("user") or {}).get("login")
        else:
            # A confirmed solution can span several PRs. Its reduction PR can predate the solution.
            published, solved = None, date.fromisoformat(review["date"])
            url = pr["html_url"]
            author = None
            links.append(f"https://github.com/{REPO}/blob/main/content/open_review.json")
        if not self.start <= solved <= self.end:
            return None
        if isinstance(ref, str) and ref.startswith(("https://", "http://")):
            links.append(ref)
        return ResearchMetadata(
            id="left-to-solve:" + key, source="left-to-solve", title=title or pr.get("title") or key,
            published_on=published, solved_on=solved, url=url, summary=review.get("note", ""),
            authors=(author,) if author else (), keywords=tuple(fields),
            supplementary_urls=tuple(links),
        )
