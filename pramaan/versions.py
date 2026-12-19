"""Group documents that are versions of one another.

Arbitration can only rank candidates once something knows they are candidates.
Nothing in the URL tells us that these three are the same document:

    /notice-board-language/rates-at-a-quick-glance/English.pdf
    /content-fragmnets/pdf/service-fees/Rates-at-a-Glance.pdf
    /content-fragmnets/pdf/service-fees/old/Rates-at-a-Glance.pdf

The filenames disagree ("rates-at-a-quick-glance" against "Rates-at-a-Glance")
and two of them are simply called English.pdf. What identifies them is the
title printed inside: all three read "Rates at a Quick Glance" on page one,
above three different effective dates.

So the version key comes from the document's own text, not its address.
"""

from __future__ import annotations

import re
import argparse
import json
import logging
from pathlib import Path
import sqlite3
import sys
import unicodedata
from collections import defaultdict

from . import ledger
from .arbitrate import Candidate, arbitrate
from datetime import date

# Masthead boilerplate that appears above the real title.
_BOILERPLATE = re.compile(
    r"^(name of the bank|au small finance bank limited|au small finance bank|"
    r"small finance bank|au bank|bank|annexure\b|page \d+|cin[: ]|regd\.? office)",
    re.I)

# Lines that are the date itself, or the phrase introducing it.
_DATEISH = re.compile(
    r"^(effective|w\.?e\.?f\.?|applicable|valid|updated|revised|dated)\b|"
    r"^\d{1,2}(st|nd|rd|th)?\s+[A-Za-z]{3,9},?\s+\d{2,4}$|^\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}$",
    re.I)

_MIN_TITLE = 8
_MAX_TITLE = 90

_SENTENCE_LIKE = re.compile(
    r"\b(?:is|are|was|were|will|shall|may|can|has|have|please|available|kindly|note\s+that)\b",
    re.I,
)
_DOCUMENT_TYPE = re.compile(
    r"\b(?:schedule|charges|rates|tariff|policy|charter|terms|notice|guidelines|"
    r"agreement|declaration|loan|account|deposit|card)\b", re.I,
)

# These printed headings identify a document type, not one version family.
# The cached corpus uses them across unrelated accounts and loan products.
_GENERIC_TITLES = {'attention', 'schedule', 'schedule of', 'schedule of charges',
                   'service fee reckoner'}

# Bank mastheads observed across unrelated cached notices. Whitespace in these
# text layers is irregular, so compare compact forms without translating titles.
_BANK_MASTHEAD_PREFIXES = (
    'एयूस्मॉल', 'এইউস্মল', 'ಎಯುಸ್ಮಾ', 'ଏୟୁସ୍ମଲ',
    'એયુસ્મોલ', 'ఏయూస్మా', 'ਏਯੂਸਮਾਲ', 'സ്മോൾഫിനോൻസ',
)


def document_title(text: str, *, scan_lines: int = 12) -> str | None:
    """The document's own title, read off the top of page one.

    Reject boilerplate first and absolutely, then sentence-like notices.
    Prefer the first surviving eligible line with
    a document-type word among the first scan_lines nonempty lines, falling
    back to the first eligible substantive line only when none match. Once a
    notice sentence starts, its wrapped body is not a substantive fallback;
    a later explicit document-type heading can still identify the document.
    """
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    fallback = None
    notice_body = False
    for line in lines[:scan_lines]:
        collapsed = " ".join(line.split())
        # Preference and fallback may only see lines that survive rejection.
        # Rejected mastheads must not affect notice-body state either.
        if _BOILERPLATE.match(collapsed) or _DATEISH.match(collapsed):
            continue
        if _SENTENCE_LIKE.search(collapsed):
            notice_body = True
            continue
        if len(collapsed) < _MIN_TITLE or len(collapsed) > _MAX_TITLE:
            continue
        # Column labels can appear flattened in PDF text (no pipe delimiters).
        from .table_rows import HEADER_WORDS
        if len(HEADER_WORDS.findall(collapsed))>=2:
            # Subsequent row labels belong to this table, not the masthead.
            break
        if re.search(r'no fee|not applicable|\b(?:rs|inr)\.?\s*\d|[\u20b9$]\s*\d|\d\s*%',collapsed,re.I):
            continue
        # A row of column headers is not a title.
        if collapsed.count("  ") > 2:
            continue
        if _DOCUMENT_TYPE.search(collapsed):
            return collapsed
        if fallback is None and not notice_body:
            fallback = collapsed
    return fallback


def version_key(title: str | None) -> str | None:
    """Normalise a printed title without merging generic or non-Latin headings."""
    if not title:
        return None
    k = unicodedata.normalize('NFKC', title).casefold()
    k = ''.join(char if unicodedata.category(char)[0] in {'L', 'N', 'M'} else ' ' for char in k)
    k = ' '.join(k.split())
    compact = k.replace(' ', '')
    if (compact in {value.replace(' ', '') for value in _GENERIC_TITLES}
            or compact.startswith(_BANK_MASTHEAD_PREFIXES)
            or re.match(r'^(corporate office|version|संस्करण)\b', k)
            or '\ufffd' in title
            or not any(char.isalpha() for char in k)):
        return None
    k = re.sub(r"\b(the|a|an|of|at|for|and|in|to)\b", " ", k)
    k = re.sub(r"\s+", " ", k).strip()
    return k or None


def _as_candidate(row: sqlite3.Row) -> Candidate:
    d = None
    if row["effective_date"]:
        try:
            d = date.fromisoformat(row["effective_date"])
        except ValueError as exc:
            raise ValueError(f"Invalid ledger effective date for {row['url']}: {row['effective_date']!r}") from exc
    return Candidate(
        document_id=row["id"],
        url=row["url"],
        effective_date=d,
        date_confidence=row["date_confidence"] if row["date_confidence"] is not None else 0.0,
        path_class=row["path_class"],
        discovered_via=row["discovered_via"],
        extraction_confidence=row["extraction_confidence"] or 0.0,
    )


def families(conn: sqlite3.Connection, *, min_members: int = 2) -> dict[str, list[sqlite3.Row]]:
    """Cluster documents by their printed title. Only families with versions."""
    columns = {row[1] for row in conn.execute('PRAGMA table_info(extraction_notes)')}
    if 'date_confidence' in columns:
        query = "SELECT d.*, n.date_confidence FROM documents d LEFT JOIN extraction_notes n ON n.document_id=d.id"
    else:
        # Missing evidence is explicitly unknown, never a printed-date claim.
        query = "SELECT d.*, NULL AS date_confidence FROM documents d"
    rows = conn.execute(query + " WHERE d.title IS NOT NULL AND d.title != '' ORDER BY d.url").fetchall()

    groups: dict[str, list] = defaultdict(list)
    for r in rows:
        key = version_key(r["title"])
        if key:
            groups[key].append(r)

    return {k: v for k, v in groups.items() if len(v) >= min_members}


def detect(conn: sqlite3.Connection, *, write: bool = True) -> list[dict]:
    """Find version families where more than one member is live, and record them.

    A family is only interesting if its members disagree about currency: two
    live documents with different effective dates means a customer can reach a
    superseded answer. That is precisely what the conflict queue is for.
    """
    found: list[dict] = []

    for key, rows in families(conn).items():
        live = [r for r in rows if (r["http_status"] or 0) == 200]
        if len(live) < 2:
            continue

        cands = [_as_candidate(r) for r in live]
        ruling = arbitrate(cands)
        dated = [c for c in ruling.ranked if c.effective_date]
        if len(dated) < 2:
            continue
        if dated[0].effective_date == dated[-1].effective_date:
            continue

        superseded = [c for c in dated if c.effective_date < dated[0].effective_date]
        entry = {
            "version_key": key,
            "title": live[0]["title"],
            "current_url": ruling.winner.url,
            "current_date": ruling.winner.effective_date.isoformat()
            if ruling.winner.effective_date else None,
            "current_date_confidence": ruling.winner.date_confidence,
            "superseded": [
                {"url": c.url,
                 "date": c.effective_date.isoformat() if c.effective_date else None,
                 "date_confidence": c.date_confidence,
                 "path_class": c.path_class}
                for c in superseded
            ],
            "live_superseded_on_current_path": [
                c.url for c in superseded if c.path_class == "current"
            ],
        }
        found.append(entry)

        if write:
            reason = (
                f"{len(superseded)} superseded version(s) of {live[0]['title']!r} "
                f"still live; current is {entry['current_date']}"
            )
            exists = conn.execute(
                "SELECT id FROM conflicts WHERE reason = ?", (reason,)
            ).fetchone()
            if not exists:
                conn.execute(
                    "INSERT INTO conflicts (reason, detected_at) VALUES (?, ?)",
                    (reason, ledger.now()),
                )

    if write:
        conn.commit()
    return found


def backfill_titles(conn: sqlite3.Connection) -> dict:
    """Read cached first pages and update titles only; never fetch or rechunk.

    Unreadable or untitled documents retain NULL with an explicit reason. Dates,
    fetch provenance, extraction confidence and chunks are left untouched.
    """
    import pdfplumber
    from .extraction import record_title
    from .extract_html import first_page_text, page_title

    logging.getLogger('pdfminer').setLevel(logging.ERROR)
    # fetch_error describes the most recent attempt, not the stored bytes: a
    # failed refresh leaves a good cached copy in place and populates it. The
    # bytes are usable whenever raw_path and a 2xx status survive.
    rows = conn.execute("SELECT id,url,kind,raw_path FROM documents WHERE raw_path IS NOT NULL AND http_status BETWEEN 200 AND 299 ORDER BY url").fetchall()
    titled = 0
    failures = []
    for index, row in enumerate(rows, 1):
        try:
            declared = None
            if row['kind'] == 'pdf':
                with pdfplumber.open(row['raw_path'], pages=[1]) as pdf:
                    if not pdf.pages:
                        raise ValueError('PDF has no first page')
                    extracted = pdf.pages[0].extract_text(layout=True)
                    text = extracted if extracted is not None else ''
            else:
                raw = Path(row['raw_path']).read_bytes()
                text = first_page_text(raw, row['url'])
                declared = page_title(raw)
            with conn:
                title = record_title(conn, row['id'], text,
                                     declared if row['kind'] != 'pdf' else None)
            titled += int(title is not None)
        except Exception as exc:
            reason = f'{type(exc).__name__}: {exc}'
            failures.append({'url': row['url'], 'error': reason})
            with conn:
                record_title(conn, row['id'], '')
                conn.execute('UPDATE title_notes SET reason=? WHERE document_id=?', (reason, row['id']))
            print(f"Title backfill failed: {row['url']}: {reason}", file=sys.stderr, flush=True)
        if index % 50 == 0 or index == len(rows):
            print(f'Titles processed: {index}/{len(rows)}', file=sys.stderr, flush=True)
    return {'processed': len(rows), 'titled': titled, 'untitled': len(rows) - titled,
            'failures': failures}


def report(conn: sqlite3.Connection, *, write: bool = True) -> dict:
    """Report live families and strictly older dated copies, including path counts.

    Live means the ledger's last HTTP status is 200, without another network
    check. Undated members cannot be labelled superseded. Date ranges cover
    known dates only; all-undated families have a NULL date range.
    """
    live_groups = {
        key: live for key, rows in families(conn).items()
        if len(live := [row for row in rows if row['http_status'] == 200]) >= 2
    }
    detections = detect(conn, write=write)
    superseded = [member for detection in detections for member in detection['superseded']]
    largest = []
    for key, rows in sorted(live_groups.items(), key=lambda item: (-len(item[1]), item[0]))[:10]:
        dates = [row['effective_date'] for row in rows if row['effective_date'] is not None]
        largest.append({'version_key': key, 'title': rows[0]['title'],
                        'member_count': len(rows), 'dated_members': len(dates),
                        'date_min': min(dates) if dates else None,
                        'date_max': max(dates) if dates else None})
    return {
        'live_definition': 'Last recorded HTTP status is 200; no network recheck',
        'live_families_2_plus': len(live_groups),
        'families_with_live_superseded_different_dates': len(detections),
        'live_superseded_versions': len(superseded),
        'live_superseded_on_current_path': sum(member['path_class'] == 'current' for member in superseded),
        'families_with_superseded_on_current_path': sum(bool(entry['live_superseded_on_current_path']) for entry in detections),
        'live_documents_with_unusable_family_title': sum(
            version_key(row['title']) is None
            for row in conn.execute("SELECT title FROM documents WHERE http_status=200 AND title IS NOT NULL")
        ),
        'largest_families': largest,
        'detections': detections,
    }


def main() -> None:
    """Run cached title backfill and/or print the full version-family report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', action='store_true', help='Detect live versions and print a JSON report')
    parser.add_argument('--backfill-titles', action='store_true', help='Populate titles from cached first pages without fetching')
    args = parser.parse_args()
    if not (args.report or args.backfill_titles):
        parser.error('Choose --report and/or --backfill-titles')
    conn = ledger.connect()
    try:
        result = {}
        if args.backfill_titles:
            result['title_backfill'] = backfill_titles(conn)
        if args.report:
            result.update(report(conn))
        print(json.dumps(result, indent=2))
    finally:
        conn.close()


if __name__ == '__main__':
    main()
