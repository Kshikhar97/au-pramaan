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
from collections import defaultdict

from . import ledger
from .arbitrate import Candidate, arbitrate
from datetime import date

# Masthead boilerplate that appears above the real title.
_BOILERPLATE = re.compile(
    r"^(name of the bank|au small finance bank limited|au small finance bank|"
    r"small finance bank|au bank|bank|annexure|page \d+|cin[: ]|regd\.? office)",
    re.I)

# Lines that are the date itself, or the phrase introducing it.
_DATEISH = re.compile(
    r"^(effective|w\.?e\.?f\.?|applicable|valid|updated|revised|dated)\b|"
    r"^\d{1,2}(st|nd|rd|th)?\s+[A-Za-z]{3,9},?\s+\d{2,4}$|^\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}$",
    re.I)

_MIN_TITLE = 8
_MAX_TITLE = 90


def document_title(text: str, *, scan_lines: int = 12) -> str | None:
    """The document's own title, read off the top of page one.

    Deliberately conservative: a wrong title merges two unrelated documents
    into one version family, and arbitration would then declare one of them
    superseded by the other. Returning None is safe; guessing is not.
    """
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    for line in lines[:scan_lines]:
        collapsed = " ".join(line.split())
        if len(collapsed) < _MIN_TITLE or len(collapsed) > _MAX_TITLE:
            continue
        if _BOILERPLATE.match(collapsed) or _DATEISH.match(collapsed):
            continue
        # A row of column headers is not a title.
        if collapsed.count("  ") > 2:
            continue
        return collapsed
    return None


def version_key(title: str | None) -> str | None:
    """Normalise a title so spelling and punctuation differences collapse."""
    if not title:
        return None
    k = title.lower()
    k = re.sub(r"[^a-z0-9 ]+", " ", k)
    k = re.sub(r"\b(the|a|an|of|at|for|and|in|to)\b", " ", k)
    k = re.sub(r"\s+", " ", k).strip()
    return k or None


def _as_candidate(row) -> Candidate:
    d = None
    if row["effective_date"]:
        try:
            d = date.fromisoformat(row["effective_date"])
        except ValueError:
            d = None
    return Candidate(
        document_id=row["id"],
        url=row["url"],
        effective_date=d,
        date_confidence=row["date_confidence"] if "date_confidence" in row.keys() else 0.0,
        path_class=row["path_class"] or "current",
        discovered_via=row["discovered_via"] or "link",
        extraction_confidence=row["extraction_confidence"] or 0.0,
    )


def families(conn, *, min_members: int = 2) -> dict[str, list]:
    """Cluster documents by their printed title. Only families with versions."""
    rows = conn.execute(
        "SELECT * FROM documents WHERE title IS NOT NULL AND title != ''"
    ).fetchall()

    groups: dict[str, list] = defaultdict(list)
    for r in rows:
        key = version_key(r["title"])
        if key:
            groups[key].append(r)

    return {k: v for k, v in groups.items() if len(v) >= min_members}


def detect(conn, *, write: bool = True) -> list[dict]:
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

        superseded = [c for c in dated[1:]]
        entry = {
            "version_key": key,
            "title": live[0]["title"],
            "current_url": ruling.winner.url,
            "current_date": ruling.winner.effective_date.isoformat()
            if ruling.winner.effective_date else None,
            "superseded": [
                {"url": c.url,
                 "date": c.effective_date.isoformat() if c.effective_date else None,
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
