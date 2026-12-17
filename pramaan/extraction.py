"""Shared chunks and extraction metadata, without invented dates or provenance."""

from dataclasses import dataclass, field
import json
import re
import sqlite3

from . import effective_date, ledger, versions


@dataclass
class Chunk:
    """A section-attributed passage with offsets and optional PDF word geometry."""

    section: str | None
    ordinal: int
    text: str
    char_start: int | None
    page: int | None = None
    words: list[dict] = field(default_factory=list)
    citation: dict | None = None


def pack_chunks(chunks: list[Chunk], limit: int = 900) -> list[Chunk]:
    """Group neighboring paragraphs without merging tables or crossing sections."""
    packed: list[Chunk] = []
    for chunk in chunks:
        if (packed and chunk.citation is None and packed[-1].citation is None and not chunk.text.startswith('|') and not packed[-1].text.startswith('|')
                and packed[-1].section == chunk.section and packed[-1].page == chunk.page
                and len(packed[-1].text) + len(chunk.text) + 2 <= limit):
            packed[-1].text += '\n\n' + chunk.text
            packed[-1].words.extend(chunk.words)
        else:
            chunk.ordinal = len(packed)
            packed.append(chunk)
    return packed


def split_paragraph(text: str, limit: int = 900) -> list[str]:
    """Split long paragraphs at sentence boundaries, retaining oversized sentences."""
    separators = list(re.finditer(r"(?<=[.!?])\s+(?=[A-Z0-9])", text))
    starts = [0] + [match.end() for match in separators]
    ends = [match.start() for match in separators] + [len(text)]
    parts: list[str] = []
    current_start = starts[0]
    current_end = current_start
    for start, end in zip(starts, ends):
        if current_end > current_start and end - current_start > limit:
            parts.append(text[current_start:current_end])
            current_start = start
        current_end = end
    if current_end > current_start:
        parts.append(text[current_start:current_end])
    return parts


def record_date(conn: sqlite3.Connection, document_id: int, first_page: str,
                url: str) -> effective_date.DateGuess:
    """Store the printed or filename date and its separate date confidence.

    Preserve extraction notes and text/table confidence during date-only reruns.
    """
    guess = effective_date.best(first_page, url)
    if not ledger.record_effective_date(conn, document_id,
                                        guess.value.isoformat() if guess.value else None,
                                        guess.raw):
        raise ValueError(f"Unknown document ID: {document_id}")
    conn.execute("CREATE TABLE IF NOT EXISTS extraction_notes (document_id INTEGER PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE, date_reason TEXT NOT NULL, note TEXT)")
    columns = {row[1] for row in conn.execute('PRAGMA table_info(extraction_notes)')}
    if 'date_confidence' not in columns:
        conn.execute('ALTER TABLE extraction_notes ADD COLUMN date_confidence REAL')
    conn.execute("INSERT INTO extraction_notes (document_id,date_reason,date_confidence) VALUES (?,?,?) ON CONFLICT(document_id) DO UPDATE SET date_reason=excluded.date_reason,date_confidence=excluded.date_confidence",
                 (document_id, guess.reason, guess.confidence))
    return guess


def record_title(conn: sqlite3.Connection, document_id: int, first_page: str,
                 printed_title: str | None = None) -> str | None:
    """Record the document's title and retain the reason it was chosen.

    `printed_title` is a title the format states about itself, such as an HTML
    <title> element. It is trusted over scanning body text, which is a PDF
    heuristic and mislabels pages whose content opens with a table.
    """
    title = printed_title or versions.document_title(first_page)
    if not ledger.record_title(conn, document_id, title):
        raise ValueError(f"Unknown document ID: {document_id}")
    conn.execute("CREATE TABLE IF NOT EXISTS title_notes (document_id INTEGER PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE, reason TEXT NOT NULL)")
    reason = ('Title declared by the document itself' if printed_title else
              'Printed title selected from the first 12 nonempty lines' if title else
              'No eligible printed title in the first 12 nonempty lines')
    conn.execute('INSERT OR REPLACE INTO title_notes VALUES (?,?)', (document_id, reason))
    return title


def record_metadata(conn: sqlite3.Connection, document_id: int, first_page: str,
                    confidence: float, note: str | None = None, *, url: str,
                    printed_title: str | None = None) -> None:
    """Store printed title, date evidence and text/table extraction confidence."""
    record_date(conn, document_id, first_page, url)
    record_title(conn, document_id, first_page, printed_title)
    conn.execute("UPDATE documents SET extraction_confidence=? WHERE id=?",
                 (confidence, document_id))
    conn.execute("UPDATE extraction_notes SET note=? WHERE document_id=?", (note, document_id))


def insert_chunks(conn: sqlite3.Connection, document_id: int, chunks: list[Chunk]) -> None:
    """Replace extracted chunks, preserving page numbers and word coordinates."""
    conn.execute("CREATE TABLE IF NOT EXISTS chunk_layout (chunk_id INTEGER PRIMARY KEY REFERENCES chunks(id) ON DELETE CASCADE, page INTEGER, words_json TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS chunk_citations (chunk_id INTEGER PRIMARY KEY REFERENCES chunks(id) ON DELETE CASCADE, evidence_json TEXT NOT NULL)")
    # Reuse vectors for exactly unchanged text, even within a changed document.
    previous={row['text']:row['embedding'] for row in conn.execute('SELECT text,embedding FROM chunks WHERE document_id=?',(document_id,)) if row['embedding'] is not None}
    conn.execute("DELETE FROM chunks WHERE document_id=?", (document_id,))
    for chunk in chunks:
        cur = conn.execute("INSERT INTO chunks (document_id, section, ordinal, text, char_start) VALUES (?, ?, ?, ?, ?)",
                           (document_id, chunk.section, chunk.ordinal, chunk.text, chunk.char_start))
        if chunk.text in previous:
            conn.execute('UPDATE chunks SET embedding=? WHERE id=?',(previous[chunk.text],cur.lastrowid))
        if chunk.citation is not None:
            conn.execute('INSERT INTO chunk_citations VALUES (?,?)',(cur.lastrowid,json.dumps(chunk.citation)))
        if chunk.page is not None:
            conn.execute("INSERT INTO chunk_layout VALUES (?, ?, ?)",
                         (cur.lastrowid, chunk.page, json.dumps(chunk.words)))


def markdown_table(rows: list[list[str | None]]) -> str:
    """Preserve table cells as pipe-delimited Markdown, padding ragged rows."""
    width = max((len(row) for row in rows), default=0)
    if not width:
        return ""
    lines = []
    for row in rows:
        cells = [(cell or "").replace("|", r"\|").replace("\n", "<br>") for cell in row]
        cells.extend([""] * (width - len(cells)))
        lines.append("| " + " | ".join(cells) + " |")
    lines.insert(1, "| " + " | ".join(["---"] * width) + " |")
    return "\n".join(lines)
