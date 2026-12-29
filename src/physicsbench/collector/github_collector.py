"""Find recent original physics results reported on GitHub."""
from datetime import date
from urllib.parse import urlsplit

from ..core import ResearchMetadata
from .codex_collector import CodexCollector
from .utils import model_metadata, web_url

_GITHUB_HOSTS = (
    "github.com", "api.github.com", "gist.github.com",
    "raw.githubusercontent.com", "gist.githubusercontent.com",
)


def _github_url(value: str | None) -> str | None:
    try:
        url = web_url(value)
    except ValueError:
        return None
    return url if url and urlsplit(url).hostname in _GITHUB_HOSTS else None


class GithubCollector(CodexCollector):
    default_prompt = "Find the latest original physics research results reported on GitHub."
    search_domains = _GITHUB_HOSTS
    search_instructions = (
        "Research exclusively on GitHub, including when the requested topic mentions an external site. "
        "Scope searches to GitHub and open only GitHub-hosted pages or files. Compare dates across "
        "candidates and report the newest verified findings first. Use a dated commit, release, "
        "pull request, issue, or discussion that states what the researchers derived, simulated, or "
        "measured and what they found. Use a permalink to that evidence as the primary URL. Check "
        "the authors' novelty and prior-work notes. Establish which physical conclusion is new and "
        "when it was first reported. A recent push, software release, reproduction, or formalization "
        "of known physics does not establish a new finding. An intermediate reduction with open "
        "subgoals qualifies only if the authors establish an independently new physical conclusion. "
        "Omit candidates whose novelty or date cannot be established from GitHub. Only include "
        "GitHub-hosted PDFs, supplements, and data links."
    )

    def _read_result(self, row: dict, today: date) -> ResearchMetadata | None:
        if not isinstance(row, dict):
            raise ValueError("expected a GitHub research result object")
        url = _github_url(row.get("url"))
        if not url:
            return None
        # Drop off-site PDFs before model_metadata derives a canonical ID from either URL.
        fields = dict(row, url=url, pdf_url=_github_url(row.get("pdf_url")))
        for name in ("supplementary_urls", "data_urls"):
            links = row.get(name, [])
            if not isinstance(links, list):
                raise ValueError(f"{name} must be an array of URLs")
            fields[name] = [link for value in links if (link := _github_url(value))]
        record = model_metadata(fields, source="github")
        if record.published_on is None or record.published_on > today:
            return None
        return record


GithubConstructor = GithubCollector
