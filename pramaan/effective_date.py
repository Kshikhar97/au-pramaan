"""Find the date a document took effect -- or honestly return nothing.

This module decides which of several live versions of the same document is
current. AU keeps superseded documents online, and not only under /old/: the
Service Fees copy of "Rates at a Quick Glance" is on an ordinary current path
and is nearly nine months behind the copy in the Notice Board library. URL
position cannot rank them. Only the date printed inside can.

So the bar here is deliberately high. A wrong date is worse than no date: a
missing date makes the assistant say "I cannot confirm which version is
current", while a wrong one makes it state a superseded fee with confidence.
Every ambiguous case returns None.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], start=1)}
MONTHS.update({m[:3]: i for m, i in list(MONTHS.items())})
MONTHS["sept"] = 9

# "1st October 2026", "12th January, 2026", "10 June 2026"
_DMY_WORD = re.compile(
    r"\b(\d{1,2})\s*(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})\b")
# "October 1, 2026"
_MDY_WORD = re.compile(
    r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})\s*(?:st|nd|rd|th)?,?\s+(\d{4})\b")
# "27/04/2026", "1-3-2026", "01.10.2026" -- day first, as used in India
_NUMERIC = re.compile(r"\b(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})\b")

# Phrases that introduce an effective date.
_TRIGGER = re.compile(
    r"(effective\s+(?:from|date|w\.?e\.?f\.?)?|w\.?e\.?f\.?|"
    r"applicable\s+(?:from|w\.?e\.?f\.?)|revised\s+w\.?e\.?f\.?|"
    r"valid\s+from|with\s+effect\s+from)", re.I)

# A weaker signal: a bare "Date :" header near the top of a document.
_BARE_DATE_LABEL = re.compile(r"^\s*date\s*[:\-]", re.I)

# Phrases that mean this date belongs to something else -- a cited statute, an
# amendment history, a copyright line. p3 of our sample reads
# "Subs. by Act 52 of 1973, Sec. 2, w.e.f. 1-3-1975": a naive w.e.f. match
# dates the document to 1975.
_CITATION = re.compile(
    r"(subs\.?\s+by|ins\.?\s+by|omitted\s+by|vide\s+notification|"
    r"\bact\s+\d+\s+of\s+\d{4}|s\.?o\.?\s*\d+|sec(?:tion)?\.?\s*\d+|"
    r"gazette|amendment\s+act|repealed|\bclause\s+\(|rule\s+\d+)", re.I)

EARLIEST = date(2015, 1, 1)   # AU became a small finance bank in 2017


@dataclass(frozen=True)
class DateGuess:
    """A parsed effective date, the text it came from, and how sure we are."""
    value: date | None
    raw: str | None
    confidence: float
    reason: str


def _build(day: int, month: int, year: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _parse_candidates(line: str) -> list[tuple[date, str]]:
    """Every date-shaped string in a line, parsed. Order preserved."""
    out: list[tuple[date, str]] = []

    for m in _DMY_WORD.finditer(line):
        mon = MONTHS.get(m.group(2).lower().rstrip("."))
        if mon:
            d = _build(int(m.group(1)), mon, int(m.group(3)))
            if d:
                out.append((d, m.group(0)))

    for m in _MDY_WORD.finditer(line):
        mon = MONTHS.get(m.group(1).lower().rstrip("."))
        if mon:
            d = _build(int(m.group(2)), mon, int(m.group(3)))
            if d:
                out.append((d, m.group(0)))

    for m in _NUMERIC.finditer(line):
        a, b, year = int(m.group(1)), int(m.group(2)), int(m.group(3))
        # Day-first unless that is impossible. If both are <= 12 the string is
        # genuinely ambiguous (03/04/2026), so we do not guess -- we skip it.
        if a > 12 and b <= 12:
            d = _build(a, b, year)
        elif b > 12 and a <= 12:
            d = _build(b, a, year)
        else:
            continue
        if d:
            out.append((d, m.group(0)))

    return out


def find(text: str, *, today: date | None = None) -> DateGuess:
    """Find the document's effective date.

    `text` should be the first page, with line breaks preserved: these documents
    print their effective date in the masthead, and position is most of the
    signal.
    """
    today = today or date.today()
    latest = today + timedelta(days=400)   # a rate sheet may be dated ahead

    lines = [l.strip() for l in text.splitlines()]
    if not any(lines):
        return DateGuess(None, None, 0.0, "no extractable text")

    non_empty = [(i, l) for i, l in enumerate(lines) if l]
    best: tuple[float, date, str, str] | None = None

    for position, (idx, line) in enumerate(non_empty):
        if _CITATION.search(line):
            continue                                  # a cited statute, not us

        triggered = bool(_TRIGGER.search(line))
        labelled = bool(_BARE_DATE_LABEL.match(line))

        candidates = _parse_candidates(line)
        # "Effective from" often sits on its own line above the date, which is
        # how all three Rates at a Quick Glance sheets are laid out.
        if triggered and not candidates:
            for nxt in non_empty[position + 1: position + 3]:
                if _CITATION.search(nxt[1]):
                    continue
                candidates = _parse_candidates(nxt[1])
                if candidates:
                    break

        for value, raw in candidates:
            if not (EARLIEST <= value <= latest):
                continue                              # 1975, or a typo'd year

            if triggered:
                score = 0.95
                reason = "effective-date phrase"
            elif labelled:
                score = 0.6
                reason = "date label in masthead"
            else:
                score = 0.25
                reason = "bare date near top"

            # Position decays the score: these documents put the effective date
            # in the masthead. A date deep in the body is a transaction date, a
            # maturity example, or a footnote.
            if position > 25:
                score -= 0.35
            elif position > 12:
                score -= 0.15

            if best is None or score > best[0]:
                best = (score, value, raw, reason)

    if best is None:
        return DateGuess(None, None, 0.0, "no plausible date found")

    score, value, raw, reason = best
    # Below this we do not claim to know. The assistant will say so, which is
    # the correct behaviour -- see the module docstring.
    if score < 0.5:
        return DateGuess(None, raw, round(max(score, 0.0), 2),
                         f"rejected: {reason}, too weak")

    return DateGuess(value, raw, round(min(score, 1.0), 2), reason)


def find_in_pdf(path: str, *, pages: int = 2) -> DateGuess:
    """Convenience wrapper: read the first pages of a PDF and parse them."""
    import pdfplumber

    try:
        with pdfplumber.open(path) as pdf:
            text = "\n".join(
                (p.extract_text(layout=True) or "") for p in pdf.pages[:pages]
            )
    except Exception as exc:
        return DateGuess(None, None, 0.0, f"unreadable pdf: {type(exc).__name__}")

    if len(text.strip()) < 50:
        # Scanned image, no text layer. Roughly a quarter of AU's PDF estate.
        return DateGuess(None, None, 0.0, "scanned pdf, no text layer")

    return find(text)
