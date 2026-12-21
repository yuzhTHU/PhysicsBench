"""Materialize the primary paper and optional direct attachments inside a task."""
import re
import shutil
import sys
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

from ..collector.utils import arxiv_links, arxiv_reference, find_pdf, web_url
from ..core.public_materials import PUBLIC_ASSET_TYPES
from ..core.research import ResearchMetadata
from ..store import read_json, sha, write_json
from ..tasks import files_in
from .datasets.inventory import acquire
from .datasets.recovery import recover

DATA_LIMIT = 100_000_000
CODE_ONLY_TYPES = {
    ".py", ".ipynb", ".lean", ".jl", ".m", ".r", ".c", ".cpp", ".cc", ".h", ".hpp",
    ".f", ".f90", ".rs", ".go", ".js", ".ts", ".sh", ".bash", ".yaml", ".yml", ".toml",
    ".ini", ".cfg", ".cmake", ".sql", ".tar", ".tgz", ".bz2", ".xz", ".md",
}
CODE_ASSET_TYPES = PUBLIC_ASSET_TYPES | CODE_ONLY_TYPES


class AttachmentTooLarge(ValueError):
    pass


class _NatureLinks(HTMLParser):
    def __init__(self, doi: str):
        super().__init__()
        self.prefix = f"/esm/art:{doi}/MediaObjects/"
        self.supplements: list[str] = []
        self.data: list[str] = []
        self.code: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        values = dict(attrs)
        label = (values.get("data-track-label") or "").lower()
        url = values.get("href") or ""
        link = urlsplit(url)
        path = unquote(link.path)
        if not (link.scheme == "https"
                and link.hostname in {"static-content.springer.com", "static-content.springer-cdn.net"}
                and path.startswith(self.prefix)):
            return
        suffix = Path(path).suffix.lower()
        if label.startswith(("source data", "supplementary data")) and suffix in PUBLIC_ASSET_TYPES:
            self.data.append(url)
        elif label.startswith(("supplementary code", "supplementary software", "code", "software")) and suffix in CODE_ASSET_TYPES:
            self.code.append(url)
        elif label.startswith(("supplementary information", "supplementary pdf", "supplementary note")) and suffix == ".pdf":
            self.supplements.append(url)


def _publisher_links(doi: str | None) -> tuple[list[str], list[str], list[str]]:
    if not doi or not re.fullmatch(r"10\.1038/s\d{5}-\d{3}-\d{5}-[a-z0-9]", doi.lower()):
        return [], [], []
    doi = doi.lower()
    request = Request(f"https://www.nature.com/articles/{doi.split('/')[-1]}", headers={"User-Agent": "PhysicsBench/0.1"})
    try:
        with urlopen(request, timeout=15) as response:
            parser = _NatureLinks(doi)
            parser.feed(response.read(4_000_000).decode("utf-8", errors="replace"))
            return parser.supplements, parser.data, parser.code
    except (HTTPException, OSError, ValueError) as error:
        print(f"Publisher data listing unavailable: {error}", file=sys.stderr)
        return [], [], []


def _github_code_url(url: str | None) -> str | None:
    if not url:
        return None
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    path = unquote(parts.path).strip("/")
    if host == "raw.githubusercontent.com":
        return url if Path(path).suffix.lower() in CODE_ASSET_TYPES else None
    if host != "github.com":
        return None
    segments = [seg for seg in path.split("/") if seg]
    if len(segments) == 2:
        owner, repo = segments[0], segments[1].removesuffix(".git")
        return f"https://github.com/{owner}/{repo}/archive/HEAD.zip"
    if len(segments) >= 5 and segments[2] in {"blob", "raw"}:
        owner, repo, _, ref, *rest = segments
        joined = "/".join(rest)
        if Path(joined).suffix.lower() in CODE_ASSET_TYPES:
            return f"https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{joined}"
    if len(segments) >= 4 and segments[2] == "tree":
        owner, repo, _, ref = segments[:4]
        return f"https://github.com/{owner}/{repo}/archive/{ref}.zip"
    return None


def _discovered_code_urls(research: ResearchMetadata) -> list[str]:
    found: list[str] = list(research.code_urls)
    primary = _github_code_url(research.url)
    if primary:
        found.append(primary)
    for match in re.finditer(r"https://(?:github\.com|raw\.githubusercontent\.com)/[^\s<>()\"'\]]+", research.summary or ""):
        candidate = _github_code_url(match.group(0).rstrip(".,;:"))
        if candidate:
            found.append(candidate)
    return list(dict.fromkeys(found))


def transfer(url: str, path: Path, *, pdf: bool, limit: int | None = None, filenames: list[str] | None = None,
             opener=None) -> bool:
    request = Request(web_url(url), headers={"User-Agent": "PhysicsBench/0.1"})
    with (opener or urlopen)(request, timeout=60) as response:
        length = response.headers.get("Content-Length", "")
        if limit is not None and length.isdecimal() and int(length) > limit:
            raise AttachmentTooLarge(f"{length} bytes declared, {limit} bytes of data budget available")
        prefix = response.read(1024)
        if limit is not None and len(prefix) > limit:
            raise AttachmentTooLarge(f"at least {len(prefix)} bytes, {limit} bytes of data budget available")
        if not prefix or (pdf and b"%PDF-" not in prefix):
            return False
        if not pdf and (response.headers.get_content_type() == "text/html"
                        or prefix.lstrip().lower().startswith((b"<!doctype html", b"<html"))):
            return False
        with path.open("wb") as out:
            out.write(prefix)
            while chunk := response.read(65536):
                if limit is not None and out.tell() + len(chunk) > limit:
                    raise AttachmentTooLarge(f"at least {out.tell() + len(chunk)} bytes, {limit} bytes of data budget available")
                out.write(chunk)
            if length.isdecimal() and out.tell() != int(length):
                raise OSError("Incomplete HTTP response for source attachment")
            if filenames is not None:
                filenames.extend(name for name in (response.headers.get_filename(),
                                                    unquote(urlsplit(response.geturl()).path),
                                                    unquote(urlsplit(url).path)) if name)
            return True


def copy_paper(research: ResearchMetadata, target: Path) -> None:
    for local in (research.pdf_path, research.source_path):
        if local and local.is_file():
            try:
                with local.open("rb") as stream:
                    if b"%PDF-" in stream.read(1024):
                        stream.seek(0)
                        with target.open("wb") as out:
                            shutil.copyfileobj(stream, out)
                        return
            except (PermissionError, FileNotFoundError):
                continue

    def links():
        if research.pdf_url:
            yield research.pdf_url
        ref = arxiv_reference(research.url)
        if ref:
            yield arxiv_links(*ref)[1]
        if research.url:
            yield find_pdf(web_url(research.url))

    tried = set()
    failure = "no full-text PDF"
    for url in links():
        if not url or url in tried:
            continue
        tried.add(url)
        try:
            if transfer(url, target, pdf=True):
                return
        except (HTTPException, OSError, ValueError) as error:
            failure = str(error)
    raise ValueError(f"{research.id}: {failure}; supply a readable pdf_path or a full-text pdf_url")


def materialize(research: ResearchMetadata, sources: Path, *,
                supplements: bool, data: bool, code: bool = False,
                data_api=None, private_limit: int | None = None, recovery_skills=()) -> None:
    write_json(sources / "metadata.json", research.to_dict())
    copy_paper(research, sources / "reference.pdf")
    attachments = []
    remaining = DATA_LIMIT if private_limit is None else private_limit
    if remaining <= 0:
        raise ValueError("Private data budget must be positive")

    need_publisher = bool(research.doi) and (
        (supplements and not research.supplementary_urls)
        or data
        or (code and not research.code_urls)
    )
    pub_supplements, pub_data, pub_code = _publisher_links(research.doi) if need_publisher else ([], [], [])
    supplement_urls = research.supplementary_urls or (pub_supplements if supplements else ())
    code_urls = (_discovered_code_urls(research) + (pub_code if not research.code_urls else [])) if code else list(research.code_urls)

    groups = (
        ("supplements", dict.fromkeys(supplement_urls), supplements, {".pdf"}),
        ("data", dict.fromkeys(research.data_urls), data, PUBLIC_ASSET_TYPES),
        ("code", dict.fromkeys(code_urls), code, CODE_ASSET_TYPES),
    )
    for group, urls, requested, allowed_types in groups:
        if group == "data" and requested:
            records, remaining = acquire(sources, remaining, research.data_urls, pub_data, api=data_api)
            attachments.extend(records)
            if recovery_skills:
                recovered, remaining = recover(sources, data_api, recovery_skills, remaining)
                attachments.extend(recovered)
            continue
        for i, url in enumerate(urls, 1):
            item = {"group": group, "url": url, "status": "not_requested"}
            attachments.append(item)
            if not requested:
                continue
            folder = sources / group
            folder.mkdir(exist_ok=True)
            is_pdf = group == "supplements"
            path = folder / f"{i:02d}.{'pdf' if is_pdf else 'bin'}"
            try:
                names: list[str] = []
                saved = transfer(url, path, pdf=is_pdf, limit=None if is_pdf else remaining,
                                 filenames=None if is_pdf else names)
                if not saved:
                    raise ValueError("URL did not return the requested file type")
                if not is_pdf:
                    suffix = next((Path(name).suffix.lower() for name in names
                                   if Path(name).suffix.lower() in allowed_types), None)
                    if suffix is None:
                        raise ValueError(f"Source {group} response has no supported attachment format")
                    dest = path.with_suffix(suffix)
                    path.rename(dest)
                    path = dest
                size = path.stat().st_size
                item.update(status="included", file=str(path.relative_to(sources)), bytes=size, sha256=sha(path))
                if not is_pdf:
                    remaining -= size
            except (HTTPException, OSError, ValueError) as error:
                path.unlink(missing_ok=True)
                item.update(status="over_budget" if isinstance(error, AttachmentTooLarge) else "unavailable",
                            detail=str(error))
                print(f"Optional {group} item {i} unavailable: {error}", file=sys.stderr)
    if attachments:
        write_json(sources / "attachments.json", attachments)


def stage_local_materials(directory: Path, sources: Path, *, private_limit: int | None = None) -> None:
    """Include locally available artifacts before the constructor reads the source."""
    manifest = sources / "attachments.json"
    attachments = read_json(manifest) if manifest.is_file() else []
    included = {item["file"]: item["bytes"] for item in attachments
                if item["group"] in {"data", "code"} and item["status"] == "included"}
    budget = DATA_LIMIT if private_limit is None else private_limit
    remaining = budget - sum(included.values())
    by_digest = {(size, sha(sources / path)): path for path, size in included.items()}
    for file in files_in(directory):
        suffix = file.suffix.lower()
        if suffix == ".pdf":
            group = "supplements"
        elif suffix in PUBLIC_ASSET_TYPES:
            group = "data"
        elif suffix in CODE_ONLY_TYPES:
            group = "code"
        else:
            continue
        rel = file.relative_to(directory)
        entry = {"group": group, "local_file": rel.as_posix()}
        size = file.stat().st_size
        budgeted = group in {"data", "code"}
        identity = (size, sha(file)) if budgeted and 0 < size <= budget else None
        if identity in by_digest:
            entry.update(status="duplicate", file=by_digest[identity], bytes=size)
        elif size == 0 or (budgeted and size > remaining):
            entry.update(status="empty" if size == 0 else "over_budget")
        else:
            path = Path(group) / "local" / rel
            target = sources / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)
            entry.update(status="included", file=path.as_posix(), bytes=size, sha256=sha(target))
            if identity is not None:
                by_digest[identity] = path.as_posix()
            if budgeted:
                remaining -= size
        attachments.append(entry)
    if attachments:
        write_json(manifest, attachments)


def prepare_datasets(directory: Path, research: ResearchMetadata | None = None, *,
                     data_api=None, private_limit: int | None = None, recovery_skills=()) -> dict:
    """Prepare a separate acquisition directory or retry its failed transfers."""
    manifest = directory / "datasets.json"
    if research is not None:
        directory.mkdir(parents=True, exist_ok=False)
        materialize(research, directory, supplements=False, data=True, data_api=data_api,
                    private_limit=private_limit, recovery_skills=recovery_skills)
    else:
        if not (directory / ".dataset-workspace").is_file():
            raise ValueError("Retry requires a directory created by the datasets command")
        if private_limit is None:
            private_limit = read_json(manifest).get("private_budget_bytes", DATA_LIMIT)
        previous = directory / "recovery.json"
        retained = read_json(previous)["files"] if previous.exists() else []
        for f in retained:
            path = directory / "private_data" / Path(f["file"]).name
            if (path.is_symlink() or not path.is_file() or path.stat().st_size != f["bytes"]
                    or sha(path) != f["sha256"]):
                raise ValueError("Recovered file changed. Use a fresh acquisition directory")
        reserve = sum(f["bytes"] for f in retained)
        records, remaining = acquire(directory, private_limit, retry=True, reserved=reserve)
        records.extend(retained)
        if recovery_skills:
            recovered, remaining = recover(directory, data_api, recovery_skills, remaining)
            records.extend(recovered)
        existing = directory / "attachments.json"
        others = [r for r in read_json(existing) if r["group"] != "data"] if existing.exists() else []
        write_json(existing, records + others)
    (directory / ".dataset-workspace").touch()
    state = read_json(manifest)
    recovery = directory / "recovery.json"
    return {"manifest": str(manifest.resolve()), "discovery_error": state["discovery_error"],
            "recovered_files": len(read_json(recovery)["files"]) if recovery.exists() else 0,
            "datasets": {row["id"]: row["status"] for row in state["datasets"]}}
