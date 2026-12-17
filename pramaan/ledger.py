"""The content ledger.

Every claim the assistant is allowed to make must trace back to a row in here.
That is the whole idea: the ledger is not a cache of web pages, it is the record
of *what AU published, where, and when it took effect*.
"""

import sqlite3
import hashlib
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "ledger.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id                    INTEGER PRIMARY KEY,
    url                   TEXT UNIQUE NOT NULL,
    title                 TEXT,
    kind                  TEXT NOT NULL,              -- 'html' | 'pdf'
    -- How we found it. This column is the headline finding of the project.
    discovered_via        TEXT NOT NULL,              -- 'sitemap' | 'llms_txt' | 'link'
    -- Authority ranking input. 'current' beats 'old' beats 'fincare' beats 'legacy'.
    path_class            TEXT NOT NULL DEFAULT 'current',
    -- The date AU says the content takes effect. NULL means undated, never "today".
    effective_date        TEXT,
    effective_date_raw    TEXT,                       -- the literal string we parsed
    http_status           INTEGER,
    content_hash          TEXT,                       -- detects change without re-reading
    extraction_confidence REAL,                       -- 0..1, how much to trust parsed values
    fetched_at            TEXT,
    last_checked          TEXT,
    raw_path              TEXT,
    -- Redirect provenance. Task 1 requires correct handling of redirects and
    -- duplicates, so the pair is kept per document, not in the run log.
    final_url             TEXT,
    fetch_error           TEXT
);

CREATE TABLE IF NOT EXISTS chunks (
    id          INTEGER PRIMARY KEY,
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    section     TEXT,                                 -- what gets cited, not just the URL
    ordinal     INTEGER NOT NULL,
    text        TEXT NOT NULL,
    char_start  INTEGER,
    embedding   BLOB
);

CREATE TABLE IF NOT EXISTS facts (
    id          INTEGER PRIMARY KEY,
    chunk_id    INTEGER NOT NULL REFERENCES chunks(id) ON DELETE CASCADE,
    kind        TEXT NOT NULL,     -- fee | rate | eligibility | timeline | document
    subject     TEXT NOT NULL,
    value       TEXT NOT NULL,
    unit        TEXT,
    conditions  TEXT
);

CREATE TABLE IF NOT EXISTS products (
    id       INTEGER PRIMARY KEY,
    name     TEXT NOT NULL,
    category TEXT NOT NULL,        -- savings | current | deposit | card | loan
    page_url TEXT,
    UNIQUE(name, category)
);

CREATE TABLE IF NOT EXISTS conflicts (
    id          INTEGER PRIMARY KEY,
    fact_a      INTEGER REFERENCES facts(id),
    fact_b      INTEGER REFERENCES facts(id),
    reason      TEXT NOT NULL,
    resolved_to INTEGER REFERENCES facts(id),
    detected_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    id          INTEGER PRIMARY KEY,
    started_at  TEXT NOT NULL,
    question_id TEXT NOT NULL,
    language    TEXT NOT NULL,
    answer      TEXT,
    citations   TEXT,
    verified    INTEGER,
    latency_ms  INTEGER
);

CREATE TABLE IF NOT EXISTS crawl_log (
    id          INTEGER PRIMARY KEY,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    found       INTEGER DEFAULT 0,
    fetched     INTEGER DEFAULT 0,
    failed      INTEGER DEFAULT 0,
    note        TEXT
);

CREATE INDEX IF NOT EXISTS idx_chunks_doc  ON chunks(document_id);
CREATE INDEX IF NOT EXISTS idx_docs_via    ON documents(discovered_via);
CREATE INDEX IF NOT EXISTS idx_docs_class  ON documents(path_class);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: Path | str = DB_PATH) -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    columns={row[1] for row in conn.execute('PRAGMA table_info(documents)')}
    for name,kind in [('etag','TEXT'),('last_modified','TEXT'),('last_http_status','INTEGER'),('transferred_bytes','INTEGER'),('representation_bytes','INTEGER'),('saved_bytes','INTEGER')]:
        if name not in columns:conn.execute(f'ALTER TABLE documents ADD COLUMN {name} {kind}')
    return conn


def content_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def classify_path(url: str) -> str:
    """Rank a URL's authority by where it sits.

    AU keeps superseded documents live. A naive crawler treats an archived
    rate sheet as equal to the current one; this is the first line of defence.
    """
    u = url.lower()
    if "aubank.in" in u and "au.bank.in" not in u:
        return "legacy"
    if "/fincare/" in u:
        return "fincare"
    if "/old/" in u:
        return "old"
    return "current"


def upsert_document(conn, url, kind, discovered_via, **kw) -> int:
    """Insert a document, or update it without losing how we first found it.

    discovered_via is deliberately *not* overwritten on update: if link-following
    found a PDF the sitemap never listed, that stays true even after a re-crawl.
    """
    row = conn.execute("SELECT id FROM documents WHERE url = ?", (url,)).fetchone()
    fields = {
        "title": kw.get("title"),
        "path_class": kw.get("path_class") or classify_path(url),
        "effective_date": kw.get("effective_date"),
        "effective_date_raw": kw.get("effective_date_raw"),
        "http_status": kw.get("http_status"),
        "content_hash": kw.get("content_hash"),
        "extraction_confidence": kw.get("extraction_confidence"),
        "fetched_at": kw.get("fetched_at"),
        "last_checked": kw.get("last_checked") or now(),
        "raw_path": kw.get("raw_path"),
    }
    if row:
        sets = ", ".join(f"{k} = COALESCE(?, {k})" for k in fields)
        conn.execute(
            f"UPDATE documents SET {sets} WHERE id = ?",
            (*fields.values(), row["id"]),
        )
        return row["id"]

    cols = ["url", "kind", "discovered_via", *fields.keys()]
    cur = conn.execute(
        f"INSERT INTO documents ({', '.join(cols)}) "
        f"VALUES ({', '.join('?' * len(cols))})",
        (url, kind, discovered_via, *fields.values()),
    )
    return cur.lastrowid


def record_title(conn: sqlite3.Connection, document_id: int, title: str | None) -> bool:
    """Set only an existing document's title, including an unknown title as NULL.

    Never inserts a document or changes discovery, date or fetch evidence.
    The caller owns transaction control.
    """
    cur = conn.execute("UPDATE documents SET title = ? WHERE id = ?", (title, document_id))
    return cur.rowcount == 1


def record_effective_date(
    conn: sqlite3.Connection, document_id: int,
    effective_date: str | None, effective_date_raw: str | None,
) -> bool:
    """Replace an existing document's date, including clearing a stale date to NULL.

    Unlike discovery's COALESCE upsert, extraction must retain an unknown result
    as NULL even when an earlier extraction found a date. Never inserts a row.
    """
    cur = conn.execute(
        "UPDATE documents SET effective_date = ?, effective_date_raw = ? WHERE id = ?",
        (effective_date, effective_date_raw, document_id),
    )
    return cur.rowcount == 1


def record_fetch(conn, url: str, **kw) -> bool:
    """Record the result of fetching a URL. Never invents provenance.

    This is the ONLY way the fetcher should touch the ledger. It updates an
    existing document and returns True; for a URL that discovery never found it
    writes nothing and returns False.

    The distinction matters: discovered_via is the column the project's headline
    statistic is computed from (how many documents only link-following reached).
    If the fetcher could insert rows, every ad-hoc or test fetch would silently
    inflate that number, and the finding would stop being true.
    """
    row = conn.execute("SELECT id FROM documents WHERE url = ?", (url,)).fetchone()
    if row is None:
        return False

    fields = {
        "http_status": kw.get("http_status"),
        "content_hash": kw.get("content_hash"),
        "fetched_at": kw.get("fetched_at"),
        "last_checked": kw.get("last_checked") or now(),
        "raw_path": kw.get("raw_path"),
        "final_url": kw.get("final_url"),
        "fetch_error": kw.get("fetch_error"),
        "etag":kw.get("etag"),"last_modified":kw.get("last_modified"),
        "last_http_status":kw.get("last_http_status",kw.get("http_status")),
        "transferred_bytes":kw.get("transferred_bytes"),"representation_bytes":kw.get("representation_bytes"),"saved_bytes":kw.get("saved_bytes",0),
    }
    # Assigned outright, not COALESCEd: a failed fetch must clear bytes that a
    # previous successful fetch left behind, or stale content survives an error.
    sets = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE documents SET {sets} WHERE id = ?",
                 (*fields.values(), row["id"]))
    return True


def start_crawl(conn, note: str) -> int:
    """Open one crawl_log row per RUN, not per URL."""
    cur = conn.execute(
        "INSERT INTO crawl_log (started_at, note) VALUES (?, ?)", (now(), note)
    )
    return cur.lastrowid


def finish_crawl(conn, log_id: int, *, found=0, fetched=0, failed=0) -> None:
    conn.execute(
        "UPDATE crawl_log SET finished_at = ?, found = ?, fetched = ?, failed = ? "
        "WHERE id = ?",
        (now(), found, fetched, failed, log_id),
    )


def crawl_status(conn) -> dict:
    """What the admin backend reports. Task 1 requires exactly these."""
    last = conn.execute(
        "SELECT * FROM crawl_log WHERE finished_at IS NOT NULL "
        "ORDER BY id DESC LIMIT 1"
    ).fetchone()
    failures = conn.execute(
        "SELECT url, http_status, fetch_error FROM documents "
        "WHERE fetch_error IS NOT NULL ORDER BY last_checked DESC LIMIT 50"
    ).fetchall()
    return {
        "last_successful_update": last["finished_at"] if last else None,
        "last_run": dict(last) if last else None,
        "failures": [dict(f) for f in failures],
        "documents": conn.execute("SELECT COUNT(*) n FROM documents").fetchone()["n"],
    }


def discovery_stats(conn) -> dict:
    """The number the whole submission rests on."""
    q = """
    SELECT discovered_via, kind, COUNT(*) n
    FROM documents GROUP BY discovered_via, kind
    """
    out = {}
    for r in conn.execute(q):
        out.setdefault(r["discovered_via"], {})[r["kind"]] = r["n"]
    return out
