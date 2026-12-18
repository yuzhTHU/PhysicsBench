"""Windowing, source access and bibliographic fields shared by collectors."""
import argparse
import gzip
import hashlib
import json
import os
import re
import time
from abc import abstractmethod
from collections.abc import Iterator
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from itertools import islice
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, quote, unquote, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen

from ..core import ResearchMetadata
from ..api.gateways import PROVIDER_HELP
from .base_collector import StreamingCollector


def positive_int(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


class RecentCollector(StreamingCollector):
    def __init__(self, *, days: int = 90, as_of: date | None = None, limit: int | None = None,
                 provider: str | None = None):
        self.provider = provider
        if days < 1 or (limit is not None and limit < 1):
            raise ValueError("days and limit must be positive")
        self.end = as_of or datetime.now(timezone.utc).date()
        self.start = self.end - timedelta(days=days - 1)
        self.limit = limit

    @staticmethod
    def get_parser() -> argparse.ArgumentParser:
        parser = argparse.ArgumentParser(add_help=False)
        parser.add_argument("-N", "--days", type=positive_int, default=90, help="Number of UTC calendar days, including today (default: 90)")
        parser.add_argument("--as-of", type=date.fromisoformat, help="Last day of the window (YYYY-MM-DD)")
        parser.add_argument("--limit", type=positive_int, help="Stop after this many matching results")
        parser.add_argument("--provider", help=PROVIDER_HELP)
        return parser

    def iter_candidates(self) -> Iterator[ResearchMetadata]:
        yield from islice(self.iter_window(), self.limit)

    @abstractmethod
    def iter_window(self) -> Iterator[ResearchMetadata]:
        """Read results in the configured date window."""


def get(url: str, *, accept: str = "*/*") -> bytes:
    request = Request(url, headers={"User-Agent": "PhysicsBench/0.1 (research metadata)", "Accept": accept})
    if urlsplit(url).hostname == "api.github.com":
        token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
        if token:
            request.add_unredirected_header("Authorization", f"Bearer {token}")
    for attempt in range(3):
        try:
            with urlopen(request, timeout=30) as response:
                return response.read()
        except HTTPError as error:
            if error.code in (403, 429) and error.headers.get("X-RateLimit-Remaining") == "0":
                raise ValueError("GitHub API rate limit reached. Use GITHUB_TOKEN or retry after the reset.") from error
            if attempt == 2 or error.code not in (429, 500, 502, 503, 504):
                raise
            delay = error.headers.get("Retry-After", "")
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
            delay = ""
        time.sleep(int(delay) if delay.isdecimal() else 3 * (attempt + 1))


def github_api(repo: str, endpoint: str, **params):
    url = f"https://api.github.com/repos/{repo}/{endpoint}"
    if params:
        url += "?" + urlencode(params)
    return json.loads(get(url, accept="application/vnd.github+json"))


def github_file(repo: str, path: str, ref: str = "main"):
    url = f"https://api.github.com/repos/{repo}/contents/{quote(path)}?{urlencode({'ref': ref})}"
    body = get(url, accept="application/vnd.github.raw+json")
    if path.endswith(".gz"):
        body = gzip.decompress(body)
    return json.loads(body)


PHYSICS_TERMS = re.compile(
    r"\b(?:"
    r"plasma|fusion reactor|magnetohydrodynamic|"
    r"turbulen|hydrodynamic|fluid dynamic|fluid mechanic|viscosity|"
    r"soft matter|biophysic|colloid|polymer|active matter|"
    r"optics|optical|photonics|ultrafast|laser|"
    r"astrophysic|cosmolog|black hole|galax|gravitational|spacetime|"
    r"particle physics|nuclear physics|neutrino|hadron|quantum field|high.energy physics|"
    r"statistical (mechanic|physics)|stochastic mechanic|random walks?|self.avoiding walks?|brownian|ising|percolation|thermodynamic|"
    r"condensed matter|superconduct|quantum material|semiconductor|magnetism|"
    r"quantum|atomic physics|cold atoms?|schr[oö]dinger)", re.I,
)


def web_url(value: str | None) -> str | None:
    if not value:
        return None
    if not isinstance(value, str):
        raise ValueError("expected an HTTP(S) URL")
    value = value.strip()
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"} or not parts.hostname or parts.username or any(c.isspace() for c in value):
        raise ValueError(f"invalid HTTP(S) URL: {value!r}")
    return value


class PDFLinks(HTMLParser):
    """Common scholarly HTML metadata, as supplied by publisher landing pages."""
    def __init__(self):
        super().__init__()
        self.href = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and (attrs.get("name") or "").lower() == "citation_pdf_url":
            self.href = attrs.get("content")
        elif tag == "link" and attrs.get("type") == "application/pdf" and not self.href:
            self.href = attrs.get("href")


def find_pdf(url: str) -> str | None:
    request = Request(url, headers={"User-Agent": "PhysicsBench/0.1", "Range": "bytes=0-65535"})
    try:
        with urlopen(request, timeout=10) as response:
            prefix = response.read(1024)
            if b"%PDF-" in prefix:
                return url
            if response.headers.get_content_type() != "text/html":
                return None
            parser = PDFLinks()
            parser.feed((prefix + response.read(64512)).decode("utf-8", errors="replace"))
            if parser.href:
                return web_url(urljoin(response.geturl(), parser.href))
    except (OSError, ValueError):
        return None
    return None


_ARXIV = re.compile(r"/(?:abs|pdf|html)/(\d{4}\.\d{4,5}|[a-z][a-z0-9.-]*/\d{7})(?:v([1-9]\d*))?(?:\.pdf)?/?$", re.I)


def arxiv_reference(url: str | None) -> tuple[str, int | None] | None:
    if not url:
        return None
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    path = parts.path
    if host in {"doi.org", "dx.doi.org"} and path.lower().startswith("/10.48550/arxiv."):
        path = "/abs/" + path[len("/10.48550/arxiv."):]
    elif host not in {"arxiv.org", "www.arxiv.org", "export.arxiv.org"}:
        return None
    match = _ARXIV.fullmatch(path)
    if match:
        return match[1].lower(), int(match[2]) if match[2] else None
    return None


def arxiv_links(key: str, version: int | None) -> tuple[str, str]:
    full_id = key + (f"v{version}" if version else "")
    return f"https://arxiv.org/abs/{full_id}", f"https://arxiv.org/pdf/{full_id}"


def temporary_key(key: str) -> bool:
    name = key.lower()
    return name.startswith(("x-amz-", "x-goog-")) or name in {
        "expires", "signature", "sig", "token", "access_token", "policy", "key-pair-id", "se",
    }


def temporary_url(url: str) -> bool:
    return any(temporary_key(key) for key, _ in parse_qsl(urlsplit(url).query))


def url_id(url: str) -> str:
    parts = urlsplit(url)
    if parts.hostname in {"doi.org", "dx.doi.org"}:
        return "doi:" + unquote(parts.path).strip("/").lower()
    if parts.hostname in {"github.com", "raw.githubusercontent.com"}:
        path = unquote(parts.path)
        match = re.fullmatch(r"/lefttosolve2/open-math-agents/(?:blob/|raw/)?[^/]+/proofs/([^/]+)\.lean", path, re.I)
        if match:
            return "left-to-solve:" + match[1]
        match = re.fullmatch(r"/Okidoki9903/unsolved-science/(?:blob/|raw/)?[^/]+/submissions/solutions/([^/]+/[^/]+)\.json", path, re.I)
        if match:
            return "unsolved-science:" + match[1]
    params = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not k.lower().startswith("utm_") and not temporary_key(k)]
    canonical = urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), urlencode(params), parts.fragment))
    return "web:" + hashlib.sha256(canonical.encode()).hexdigest()


MODEL_FIELDS = ("title", "summary", "published_on", "url", "pdf_url",
                "authors", "keywords", "supplementary_urls", "data_urls")
ARRAY_FIELDS = {"authors", "keywords", "supplementary_urls", "data_urls"}
FIELD_GUIDE = (
    "Extract title, summary (how the main result was obtained and what was found), published_on "
    "(earliest publication/solution date, YYYY-MM-DD), authors, keywords, url (primary source), "
    "pdf_url (direct full-text PDF for this work), supplementary_urls and data_urls (links only). "
    "Use arrays of strings for authors, keywords, supplementary_urls and data_urls, and strings for other fields. "
    "For unknown values use empty strings or arrays. Never attribute a cited paper's URL or date to this work."
)


def model_metadata(row: dict, *, source: str, fallback_id: str | None = None) -> ResearchMetadata:
    if not isinstance(row, dict) or not isinstance(row.get("title"), str) or not row["title"].strip():
        raise ValueError("expected research metadata with a title")
    for key in ARRAY_FIELDS:
        items = row.get(key, [])
        if not isinstance(items, list) or not all(isinstance(v, str) for v in items):
            raise ValueError(f"{key} must be an array of strings")
    for key in set(MODEL_FIELDS) - ARRAY_FIELDS:
        if row.get(key) is not None and not isinstance(row[key], str):
            raise ValueError(f"{key} must be a string")
    url, pdf = web_url(row.get("url")), web_url(row.get("pdf_url"))
    arxiv = arxiv_reference(url) or arxiv_reference(pdf)
    version = None
    if arxiv:
        key, version = arxiv
        pdf_ref = arxiv_reference(pdf)
        if version is None and pdf_ref and pdf_ref[0] == key:
            version = pdf_ref[1]
        identifier = "arxiv:" + key
        url, pdf = arxiv_links(key, version)
    elif url or pdf:
        identifier = url_id(url or pdf)
    elif fallback_id:
        identifier = fallback_id
    else:
        raise ValueError("a public research result requires a source URL")
    return ResearchMetadata(
        id=identifier, source=source, title=row["title"].strip(), summary=row.get("summary") or "",
        published_on=date.fromisoformat(row["published_on"]) if row.get("published_on") else None,
        authors=tuple(row.get("authors", [])), keywords=tuple(row.get("keywords", [])),
        url=url, pdf_url=pdf, version=version,
        supplementary_urls=tuple(web_url(v) for v in row.get("supplementary_urls", []) if v),
        data_urls=tuple(web_url(v) for v in row.get("data_urls", []) if v),
        code_urls=tuple(web_url(v) for v in row.get("code_urls", []) if v),
    )
