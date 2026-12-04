"""Paths, provenance and the local source catalogue (standard library only)."""
import calendar
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing, contextmanager
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "pipeline"
TASKS = ROOT / "benchmark" / "tasks"
RUNS = ROOT / "benchmark" / "runs"
PKG = Path(__file__).resolve().parent
DOMAINS = {
    "D1": "凝聚态与量子材料", "D2": "AMO 与量子信息", "D3": "粒子与核物理",
    "D4": "天体与宇宙学", "D5": "等离子体与聚变", "D6": "统计与非平衡物理",
    "D7": "流体与湍流", "D8": "光学与超快物理", "D9": "软物质与生物物理",
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def three_months_before(day):
    month = (day.month - 4) % 12 + 1
    year = day.year - (day.month <= 3)
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def slug(value):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,80}", value):
        raise ValueError(f"Invalid identifier: {value!r}")
    return value


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_file(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf-8") as f:
        try:
            f.write(content)
            f.close()
            os.replace(f.name, path)
        finally:
            Path(f.name).unlink(missing_ok=True)


def write_json(path, obj):
    write_file(path, json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


@contextmanager
def database(directory=DATA):
    directory.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(directory / "catalog.sqlite", timeout=30)) as db:
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE IF NOT EXISTS candidates (
              id TEXT PRIMARY KEY, source TEXT NOT NULL, body TEXT NOT NULL, seen TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS fetches (
              id INTEGER PRIMARY KEY, source TEXT, fetched TEXT, as_of TEXT, count INTEGER, error TEXT);
        """)
        if "active" not in {r["name"] for r in db.execute("PRAGMA table_info(candidates)")}:
            db.execute("ALTER TABLE candidates ADD COLUMN active INTEGER NOT NULL DEFAULT 1")
        with db:
            yield db


def save_records(db, records):
    for record in records:
        existing = db.execute("SELECT body FROM candidates WHERE id=?", (record["id"],)).fetchone()
        body = dict(record)
        if existing:
            old = json.loads(existing[0])
            if "triage" in old and all(old.get(k) == body.get(k) for k in ("url", "summary", "date")):
                body.setdefault("triage", old["triage"])
        db.execute("""INSERT INTO candidates(id,source,body,seen,active) VALUES(?,?,?,?,1)
                      ON CONFLICT(id) DO UPDATE SET body=excluded.body,seen=excluded.seen,active=1""",
                   (body["id"], body["source"], json.dumps(body, ensure_ascii=False), now()))


def catalogue(db, archived=False):
    where = "" if archived else "WHERE active=1"
    return [json.loads(r[0]) for r in db.execute(f"SELECT body FROM candidates {where} ORDER BY id")]


def lookup(db, key):
    row = db.execute("SELECT body FROM candidates WHERE id=?", (key,)).fetchone()
    if row is None:
        raise ValueError(f"Unknown candidate {key!r}. Run collect or ingest first.")
    return json.loads(row[0])
