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


def screen_articles(output, input, priority):
    from ..api.gateways import GatewayAPI
    from ..collector.readiness import screen
    from ..constructor.sources import copy_paper
    from ._jsonl import open_input, read_articles

    if output == Path("-"):
        raise ValueError("Screening requires a private report directory")
    api = GatewayAPI()
    with open_input(input) as stream:
        for record in read_articles(stream):
            if input and input != Path("-"):
                record = replace(record, **{
                    name: input.resolve().parent / path for name in ("source_path", "pdf_path")
                    if (path := getattr(record, name))})
            with tempfile.TemporaryDirectory() as tmp:
                pdf = Path(tmp) / "reference.pdf"
                copy_paper(record, pdf)
                report = screen(record, pdf, api)
            key = hashlib.sha256(record.id.encode()).hexdigest()
            write_json(output / f"screen-{key}.json", report)
            if not priority or report["priority"] in priority:
                print(json.dumps(record.to_dict(), ensure_ascii=False, allow_nan=False), flush=True)


def run(source: str, output: Path | None, options: dict) -> None:
    if source == "screen":
        return screen_articles(output, **options)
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
    triage = sources.add_parser("screen", help="Assess rediscovery inputs and stream metadata")
    triage.add_argument("-i", "--input", type=Path)
    triage.add_argument("-o", "--output", required=True, type=Path, help="Private report directory")
    triage.add_argument("--priority", action="append", choices=("first", "fetch", "review", "blocked"),
                        help="Emit only matching records (repeatable, default all)")
    for key, cls in COLLECTORS.items():
        sub = sources.add_parser(key, parents=[cls.get_parser()])
        sub.add_argument("-o", "--output", type=Path, metavar="DIR", help="One JSON per result (default: JSON Lines on stdout)")


def main(argv: Sequence[str] | None = None) -> int:
    from .main import main as dispatch
    return dispatch(argv)


if __name__ == "__main__":
    raise SystemExit(main())
