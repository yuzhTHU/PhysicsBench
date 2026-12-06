"""Compatibility entry points for the persisted candidate catalogue."""
import json
import shutil
import subprocess
from xml.etree import ElementTree as ET

from .core.article import ArticleMetadata
from .fetchers import ArxivFetcher, LeftToSolveFetcher, ManualDocumentFetcher, UnsolvedScienceFetcher
from .fetchers._http import get
from .fetchers.arxiv import CATEGORIES
from .store import DATA, database, now, save_records, three_months_before

SOLUTION_FETCHERS = {"lefttosolve": LeftToSolveFetcher, "unsolved": UnsolvedScienceFetcher}


def _catalogue_record(article: ArticleMetadata) -> dict:
    record = dict(
        id=article.id, source=article.source, title=article.title, date=article.published_on.isoformat(),
        url=article.url, summary=article.summary, tags=list(article.tags), domain=article.domain,
        status=article.status, visibility=article.visibility,
    )
    if article.version is not None:
        record["version"] = article.version
    if article.problem_id is not None:
        record.update(problem_id=article.problem_id, proof_url=article.proof_url or "")
    return record


def arxiv(start, end, limit, categories):
    fetcher = ArxivFetcher(start=start, as_of=end, limit=limit, categories=categories, read=get)
    return [_catalogue_record(article) for article in fetcher.fetch()]


def solutions(source, payload, start, end, limit):
    fetcher = SOLUTION_FETCHERS[source](start=start, as_of=end, limit=limit)
    return [_catalogue_record(article) for article in fetcher.parse(payload)]


def collect(sources, end, limit, categories):
    if limit <= 0:
        raise ValueError("limit must be positive")
    start = three_months_before(end)
    errors = []
    for source in dict.fromkeys(sources):
        error = None
        records = []
        try:
            if source == "arxiv":
                records = arxiv(start, end, limit, categories)
            else:
                fetcher = SOLUTION_FETCHERS[source](start=start, as_of=end, limit=limit, read=get)
                records = [_catalogue_record(article) for article in fetcher.fetch()]
        except (OSError, ValueError, KeyError, TypeError, ET.ParseError) as exc:
            error = str(exc)
            errors.append(source)
        with database() as db:
            if error is None:
                db.execute("UPDATE candidates SET active=0 WHERE source=?", (source,))
            save_records(db, records)
            db.execute("INSERT INTO fetches(source,fetched,as_of,count,error) VALUES(?,?,?,?,?)",
                       (source, now(), end.isoformat(), len(records), error))
        print(f"{source}: {error or str(len(records)) + ' candidates'}")
    return errors


def ingest(path, title, day, public=False):
    article, = ManualDocumentFetcher(files=[path], published_on=day, title=title, public=public).fetch()
    target = DATA / "documents" / (article.sha256 + article.local_path.suffix.lower())
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        shutil.copyfile(article.local_path, target)
    rec = _catalogue_record(article)
    rec.update(document=target.name, sha256=article.sha256)
    with database() as db:
        existing = db.execute("SELECT body FROM candidates WHERE id=?", (rec["id"],)).fetchone()
        if existing and json.loads(existing[0])["visibility"] != rec["visibility"]:
            raise ValueError("This document already has a different visibility")
        save_records(db, [rec])
    return rec["id"]


def document_excerpt(path):
    if path.suffix.lower() == ".pdf":
        if not shutil.which("pdftotext"):
            raise ValueError("pdftotext is required to screen a PDF")
        result = subprocess.run(["pdftotext", "-f", "1", "-l", "4", str(path), "-"],
                                stdout=subprocess.PIPE, timeout=45, check=True)
        return result.stdout.decode("utf-8", errors="replace")[:16000]
    with path.open(encoding="utf-8", errors="replace") as f:
        return f.read(16000)
