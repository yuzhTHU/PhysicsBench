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

DATA_LIMIT = 100_000_000


class AttachmentTooLarge(ValueError):
    pass


class _NatureDataLinks(HTMLParser):
    def __init__(self, doi: str):
        super().__init__()
        self.prefix = f"/esm/art:{doi}/MediaObjects/"
        self.urls = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        values = dict(attrs)
        label = (values.get("data-track-label") or "").lower()
        if not label.startswith(("source data", "supplementary data")):
            return
        url = values.get("href") or ""
        link = urlsplit(url)
        path = unquote(link.path)
        if (link.scheme == "https" and link.hostname in {"static-content.springer.com", "static-content.springer-cdn.net"}
                and path.startswith(self.prefix) and Path(path).suffix.lower() in PUBLIC_ASSET_TYPES):
            self.urls.append(url)


def _publisher_data_urls(doi: str | None) -> list[str]:
    if not doi or not re.fullmatch(r"10\.1038/s\d{5}-\d{3}-\d{5}-[a-z0-9]", doi.lower()):
        return []
    doi = doi.lower()
    request = Request(f"https://www.nature.com/articles/{doi.split('/')[-1]}", headers={"User-Agent": "PhysicsBench/0.1"})
    try:
        with urlopen(request, timeout=15) as response:
            parser = _NatureDataLinks(doi)
            parser.feed(response.read(4_000_000).decode("utf-8", errors="replace"))
            return parser.urls
    except (HTTPException, OSError, ValueError) as error:
        print(f"Publisher data listing unavailable: {error}", file=sys.stderr)
        return []


def transfer(url: str, path: Path, *, pdf: bool, limit: int | None = None, filenames: list[str] | None = None) -> bool:
    request = Request(web_url(url), headers={"User-Agent": "PhysicsBench/0.1"})
    with urlopen(request, timeout=60) as response:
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


def materialize(research: ResearchMetadata, sources: Path, *, supplements: bool, data: bool) -> None:
    write_json(sources / "metadata.json", research.to_dict())
    copy_paper(research, sources / "reference.pdf")
    attachments = []
    remaining = DATA_LIMIT
    data_urls = research.data_urls or (_publisher_data_urls(research.doi) if data else ())
    for group, urls, requested in (("supplements", research.supplementary_urls, supplements),
                                   ("data", dict.fromkeys(data_urls), data)):
        for i, url in enumerate(urls, 1):
            item = {"group": group, "url": url, "status": "not_requested"}
            attachments.append(item)
            if not requested:
                continue
            folder = sources / group
            folder.mkdir(exist_ok=True)
            path = folder / f"{i:02d}.{'pdf' if group == 'supplements' else 'bin'}"
            try:
                names = []
                saved = transfer(url, path, pdf=group == "supplements", limit=remaining if group == "data" else None,
                                 filenames=names if group == "data" else None)
                if not saved:
                    raise ValueError("URL did not return the requested file type")
                if group == "data":
                    suffix = next((Path(name).suffix.lower() for name in names
                                   if Path(name).suffix.lower() in PUBLIC_ASSET_TYPES), None)
                    if suffix is None:
                        raise ValueError("Source data response has no supported attachment format")
                    dest = path.with_suffix(suffix)
                    path.rename(dest)
                    path = dest
                size = path.stat().st_size
                item.update(status="included", file=str(path.relative_to(sources)), bytes=size)
                if group == "data":
                    remaining -= size
            except (HTTPException, OSError, ValueError) as error:
                path.unlink(missing_ok=True)
                item.update(status="over_budget" if isinstance(error, AttachmentTooLarge) else "unavailable",
                            detail=str(error))
                print(f"Optional {group} item {i} unavailable: {error}", file=sys.stderr)
    if attachments:
        write_json(sources / "attachments.json", attachments)


def stage_local_materials(directory: Path, sources: Path) -> None:
    """Include locally available artifacts before the constructor reads the source."""
    manifest = sources / "attachments.json"
    attachments = read_json(manifest) if manifest.is_file() else []
    included = {item["file"]: item["bytes"] for item in attachments
                if item["group"] == "data" and item["status"] == "included"}
    remaining = DATA_LIMIT - sum(included.values())
    by_digest = {(size, sha(sources / path)): path for path, size in included.items()}
    for file in files_in(directory):
        suffix = file.suffix.lower()
        if suffix not in PUBLIC_ASSET_TYPES | {".pdf"}:
            continue
        rel = file.relative_to(directory)
        group = "supplements" if suffix == ".pdf" else "data"
        entry = {"group": group, "local_file": rel.as_posix()}
        size = file.stat().st_size
        identity = (size, sha(file)) if group == "data" and 0 < size <= DATA_LIMIT else None
        if identity in by_digest:
            entry.update(status="duplicate", file=by_digest[identity], bytes=size)
        elif size == 0 or size > remaining:
            entry.update(status="empty" if size == 0 else "over_budget")
        else:
            path = Path(group) / "local" / rel
            target = sources / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)
            entry.update(status="included", file=path.as_posix(), bytes=size)
            if identity is not None:
                by_digest[identity] = path.as_posix()
            remaining -= size
        attachments.append(entry)
    if attachments:
        write_json(manifest, attachments)
