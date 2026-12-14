"""Decide which of several live documents is the current authority.

AU keeps superseded documents online and reachable. Tonight's corpus contains
three live copies of "Rates at a Quick Glance":

    /notice-board-language/rates-at-a-quick-glance/English.pdf   1 Oct 2026
    /content-fragmnets/pdf/service-fees/Rates-at-a-Glance.pdf   12 Jan 2026
    /content-fragmnets/pdf/service-fees/old/Rates-at-a-Glance.pdf 12 Dec 2025

Note what that means. Only the third is on an /old/ path. The second sits on an
ordinary current path -- the one a customer browsing Schedule of Charges reaches
-- and is nearly nine months behind. So URL position cannot rank these, and a
system that trusts paths will confidently quote a superseded fee.

The ordering here is therefore: the printed effective date decides, and
everything else only breaks ties.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

# Lower is better. Only consulted when dates cannot separate two candidates.
PATH_RANK = {"current": 0, "fincare": 1, "old": 2, "legacy": 3}

# Below this, a date came from a filename rather than the document body.
PRINTED_DATE = 0.6


@dataclass
class Candidate:
    """One document offered as the source for an answer."""
    document_id: int
    url: str
    effective_date: date | None
    date_confidence: float = 0.0
    path_class: str = "current"
    discovered_via: str = "link"
    section: str | None = None
    value: str | None = None
    subject: str | None = None
    extraction_confidence: float = 1.0


@dataclass
class Ruling:
    """Which candidate wins, why, and what disagreed with it."""
    winner: Candidate | None
    ranked: list[Candidate] = field(default_factory=list)
    conflicts: list[dict] = field(default_factory=list)
    basis: str = ""
    date_is_printed: bool = False


def _sort_key(c: Candidate):
    """Dated beats undated; later beats earlier; printed beats inferred."""
    return (
        0 if c.effective_date else 1,                    # dated documents first
        -(c.effective_date.toordinal() if c.effective_date else 0),
        0 if c.date_confidence >= PRINTED_DATE else 1,   # printed before filename
        PATH_RANK.get(c.path_class, 9),                  # only now does path matter
        -c.extraction_confidence,
        c.url,                                           # stable, so runs reproduce
    )


def arbitrate(candidates: list[Candidate], *, conflict_window_days: int = 400) -> Ruling:
    """Rank candidates and surface disagreements rather than hiding them."""
    if not candidates:
        return Ruling(None, [], [], "no candidates")

    ranked = sorted(candidates, key=_sort_key)
    winner = ranked[0]

    if winner.effective_date is None:
        basis = "no candidate carries a date; ranked by path and extraction quality"
    elif winner.date_confidence >= PRINTED_DATE:
        basis = f"effective {winner.effective_date.isoformat()}, printed in the document"
    else:
        basis = f"dated {winner.effective_date.isoformat()} from the filename, not printed"

    conflicts: list[dict] = []
    for other in ranked[1:]:
        if other.value is None or winner.value is None:
            continue
        if _same_value(other.value, winner.value):
            continue
        # Only disagreements that a user could plausibly have reached matter.
        # A three-year-old archived sheet disagreeing is expected, not a conflict.
        if (winner.effective_date and other.effective_date
                and (winner.effective_date - other.effective_date).days > conflict_window_days):
            continue
        conflicts.append({
            "subject": winner.subject or other.subject,
            "winner_value": winner.value,
            "winner_url": winner.url,
            "winner_date": winner.effective_date.isoformat() if winner.effective_date else None,
            "other_value": other.value,
            "other_url": other.url,
            "other_date": other.effective_date.isoformat() if other.effective_date else None,
            "reason": "two live documents give different values for the same subject",
        })

    return Ruling(winner, ranked, conflicts, basis,
                  winner.effective_date is not None
                  and winner.date_confidence >= PRINTED_DATE)


def _same_value(a: str, b: str) -> bool:
    norm = lambda s: "".join(ch for ch in s.lower() if ch.isalnum())
    return norm(a) == norm(b)


def describe(ruling: Ruling) -> str:
    """One line a customer can read, stating how current the answer is.

    A filename-derived date is deliberately worded differently. We know when the
    file appears to have been published; we do not know that AU says its contents
    take effect then, and the wording should not imply we do.
    """
    w = ruling.winner
    if w is None:
        return "No source available."
    if w.effective_date is None:
        return f"From {w.url}. This document carries no effective date, so we cannot confirm it is the current version."
    if ruling.date_is_printed:
        return f"Effective {w.effective_date.strftime('%-d %B %Y')}, per {w.url}."
    return f"Published around {w.effective_date.strftime('%B %Y')} (inferred from the file name, not stated in the document), per {w.url}."
