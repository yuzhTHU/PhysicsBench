"""Materialize the primary paper and optional direct attachments inside a task."""
import shutil
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen

from ..collector.utils import arxiv_links, arxiv_reference, find_pdf, web_url
from ..core.research import ResearchMetadata
from ..store import write_json

DATA_LIMIT = 100_000_000


class AttachmentTooLarge(ValueError):
    pass


def transfer(url: str, path: Path, *, pdf: bool, limit: int | None = None) -> bool:
    request = Request(web_url(url), headers={"User-Agent": "PhysicsBench/0.1"})
    with urlopen(request, timeout=60) as response:
        length = response.headers.get("Content-Length", "")
        if limit is not None and length.isdecimal() and int(length) >= limit:
            raise AttachmentTooLarge(f"{length} bytes declared, {limit} bytes of data budget available")
        prefix = response.read(1024)
        if limit is not None and len(prefix) >= limit:
            raise AttachmentTooLarge(f"at least {len(prefix)} bytes, {limit} bytes of data budget available")
        if not prefix or (pdf and b"%PDF-" not in prefix):
            return False
        if not pdf and (response.headers.get_content_type() == "text/html"
                        or prefix.lstrip().lower().startswith((b"<!doctype html", b"<html"))):
            return False
        with path.open("wb") as out:
            out.write(prefix)
            while chunk := response.read(65536):
                if limit is not None and out.tell() + len(chunk) >= limit:
                    raise AttachmentTooLarge(f"at least {out.tell() + len(chunk)} bytes, {limit} bytes of data budget available")
                out.write(chunk)
            if length.isdecimal() and out.tell() != int(length):
                raise OSError("Incomplete HTTP response for source attachment")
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
        except (OSError, ValueError) as error:
            failure = str(error)
    raise ValueError(f"{research.id}: {failure}; supply a readable pdf_path or a full-text pdf_url")


def materialize(research: ResearchMetadata, sources: Path, *, supplements: bool, data: bool) -> None:
    write_json(sources / "metadata.json", research.to_dict())
    copy_paper(research, sources / "reference.pdf")
    attachments = []
    remaining = DATA_LIMIT
    for group, urls, requested in (("supplements", research.supplementary_urls, supplements),
                                   ("data", research.data_urls, data)):
        for i, url in enumerate(urls, 1):
            item = {"group": group, "url": url, "status": "not_requested"}
            attachments.append(item)
            if not requested:
                continue
            folder = sources / group
            folder.mkdir(exist_ok=True)
            suffix = Path(unquote(urlsplit(url).path)).suffix
            name = f"{i:02d}" + (".pdf" if group == "supplements" else
                                  (suffix if suffix.isascii() and suffix[1:].isalnum() else ".bin"))
            path = folder / name
            try:
                saved = transfer(url, path, pdf=group == "supplements", limit=remaining if group == "data" else None)
                if not saved:
                    raise ValueError("URL did not return the requested file type")
                size = path.stat().st_size
                item.update(status="included", file=str(path.relative_to(sources)), bytes=size)
                if group == "data":
                    remaining -= size
            except (URLError, TimeoutError, OSError, ValueError) as error:
                path.unlink(missing_ok=True)
                item.update(status="over_budget" if isinstance(error, AttachmentTooLarge) else "unavailable",
                            detail=str(error))
                print(f"Optional {group} item {i} unavailable: {error}", file=sys.stderr)
    if attachments:
        write_json(sources / "attachments.json", attachments)
