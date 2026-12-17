"""Collect physics research as independent JSON files or a live JSON Lines stream."""
import argparse
import fcntl
import hashlib
import json
import os
import shutil
import sys
import tempfile
from collections.abc import Sequence
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from urllib.request import Request, urlopen

from ..collector import COLLECTORS, BaseCollector, LocalCollector, ResearchMetadata
from ..collector.utils import find_pdf, temporary_url
from ..store import sha, write_json


def cache_pdf(local: Path | None, download: str | None, papers: Path, digest: str | None) -> Path:
    papers.mkdir(parents=True, exist_ok=True)
    if local and digest and (papers / (digest + ".pdf")).is_file():
        return (papers / (digest + ".pdf")).resolve()
    with tempfile.NamedTemporaryFile(dir=papers, prefix=".paper-", delete=False) as output:
        temporary = Path(output.name)
    try:
        source = local.open("rb") if local else urlopen(Request(download, headers={"User-Agent": "PhysicsBench/0.1"}), timeout=45)
        with source, temporary.open("wb") as dest:
            prefix = source.read(1024)
            if b"%PDF-" not in prefix:
                raise ValueError("full-text download did not contain a PDF")
            dest.write(prefix)
            shutil.copyfileobj(source, dest)
        fingerprint = sha(temporary)
        if local and digest and fingerprint != digest:
            raise ValueError(f"source PDF changed during metadata extraction: {local}")
        target = papers / (fingerprint + ".pdf")
        try:
            os.link(temporary, target)
        except FileExistsError:
            pass
        return target.resolve()
    finally:
        temporary.unlink(missing_ok=True)


def resolve_pdf(record: ResearchMetadata, papers: Path) -> ResearchMetadata:
    pdf = record.pdf_url
    if not pdf and record.url and record.source in {"local", "codex"}:
        pdf = find_pdf(record.url)
    if pdf and not temporary_url(pdf):
        # Local model suggestions can point at an abstract or an unavailable publisher PDF.
        if record.pdf_path:
            pdf = find_pdf(pdf)
        if pdf and not temporary_url(pdf):
            return replace(record, pdf_url=pdf, pdf_path=None)
    if record.pdf_path or pdf:
        path = cache_pdf(record.pdf_path, pdf, papers, record.sha256)
        primary = None if record.url and temporary_url(record.url) else record.url
        return replace(record, pdf_url=None, pdf_path=path, url=primary)
    return record


@contextmanager
def locked_directory(directory: Path):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def has_stored_tags(row: dict) -> bool:
    return bool(row.get("task_types") and row.get("physics_domains"))


def save_record(record: ResearchMetadata, output: Path, papers: Path, collector: BaseCollector | None = None) -> None:
    tag = collector.tag_candidate if collector is not None else BaseCollector.tag
    key = hashlib.sha256(record.id.encode()).hexdigest()
    path = output / f"research-{key}.json"
    with locked_directory(output):
        if path.exists():
            old = json.loads(path.read_text(encoding="utf-8"))
            newer = record.id.startswith("arxiv:") and (record.version or 0) > (old.get("version") or 0)
            if not newer:
                if not has_stored_tags(old):
                    # Tag the saved version, which may be newer than the incoming one.
                    tagged = tag(ResearchMetadata.from_dict(old))
                    write_json(path, tagged.to_dict())
                return
        if not (record.task_types and record.physics_domains):
            record = tag(record)
        write_json(path, resolve_pdf(record, papers).to_dict())


def run(source: str, output: Path | None, options: dict) -> None:
    if output == Path("-"):
        output = None
    papers = Path("data/papers")
    if output is not None:
        output.mkdir(parents=True, exist_ok=True)
    cls = COLLECTORS[source]
    if cls is LocalCollector:
        options["exclude_dirs"] = [papers] + ([output] if output else [])
        if output:
            known = set()
            cached = {}
            for path in output.glob("research-*.json"):
                row = json.loads(path.read_text(encoding="utf-8"))
                digest = row.get("sha256")
                if digest:
                    if has_stored_tags(row):
                        known.add(digest)
                    else:
                        cached[digest] = ResearchMetadata.from_dict(row)
            options.update(known_hashes=known, cached_metadata=cached)
    collector = cls(**options)
    if output is not None:
        for record in collector.iter_candidates():
            save_record(record, output, papers, collector)
    else:
        for record in collector.iter_collect():
            result = resolve_pdf(record, papers)
            print(json.dumps(result.to_dict(), ensure_ascii=False, allow_nan=False), flush=True)


def register(commands):
    collect = commands.add_parser("collect", help=__doc__)
    sources = collect.add_subparsers(dest="source", required=True)
    for key, cls in COLLECTORS.items():
        sub = sources.add_parser(key, parents=[cls.get_parser()])
        sub.add_argument("-o", "--output", type=Path, metavar="DIR", help="One JSON per result (default: JSON Lines on stdout)")


def main(argv: Sequence[str] | None = None) -> int:
    from .main import main as dispatch
    return dispatch(argv)


if __name__ == "__main__":
    raise SystemExit(main())
