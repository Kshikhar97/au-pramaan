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
# "effective from 1st December 21" -- AU writes two-digit years in older notices.
# Only accepted directly after an effective-date phrase, never on a bare date,
# because "21" is otherwise indistinguishable from a day or a quantity.
_DMY_SHORT = re.compile(
    r"\b(\d{1,2})\s*(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?,?\s+'?(\d{2})\b(?!\d)")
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


def _parse_short_year(line: str) -> list[tuple[date, str]]:
    """Two-digit years, only ever used behind an explicit effective-date phrase."""
    out: list[tuple[date, str]] = []
    for m in _DMY_SHORT.finditer(line):
        mon = MONTHS.get(m.group(2).lower().rstrip("."))
        if not mon:
            continue
        yy = int(m.group(3))
        d = _build(int(m.group(1)), mon, 2000 + yy)
        if d:
            out.append((d, m.group(0)))
    return out


def from_filename(url: str) -> DateGuess:
    """Many AU documents carry their date in the filename, not the body.

    `home-loan-soc-june24.pdf`, `soc-01102026.pdf`, `charges_Dec-2025.pdf`.
    This is a weaker signal than a printed effective date -- a filename can
    record when a file was uploaded rather than when its contents take effect --
    so it is capped below a printed date and never overrides one. But for the
    Schedule of Charges documents, which routinely print no date at all, it is
    the only thing distinguishing one version from another.
    """
    name = url.rsplit("/", 1)[-1]
    stem = re.sub(r"\.(pdf|html?)$", "", name, flags=re.I)

    # month-name forms: june24, Dec-2025, oct_2026
    m = re.search(r"([A-Za-z]{3,9})[\-_ ]?'?(\d{2}|\d{4})(?!\d)", stem)
    if m:
        mon = MONTHS.get(m.group(1).lower())
        if mon:
            y = int(m.group(2))
            year = y if y > 100 else 2000 + y
            if 2015 <= year <= date.today().year + 1:
                d = _build(1, mon, year)
                if d:
                    return DateGuess(d, m.group(0), 0.45, "month and year in filename")

    # all-numeric forms: 01102026, 12-12-2025
    m = re.search(r"(?<!\d)(\d{2})[\-_]?(\d{2})[\-_]?(\d{4})(?!\d)", stem)
    if m:
        d = _build(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d and EARLIEST <= d <= date.today() + timedelta(days=400):
            return DateGuess(d, m.group(0), 0.45, "date in filename")

    return DateGuess(None, None, 0.0, "no date in filename")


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

    # HTML superscript ordinals can be split into separate text nodes/lines.
    text = re.sub(r'(\b\d{1,2})\s*\n\s*(st|nd|rd|th)\s*\n\s*(?=[A-Za-z])', r'\1\2 ', text, flags=re.I)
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
            candidates = _parse_short_year(line)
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


def best(text: str, url: str | None = None, *, today: date | None = None) -> DateGuess:
    """The printed date if there is one, otherwise the filename's, otherwise none.

    A printed effective date always wins: it states when the content applies,
    while a filename only hints at it.
    """
    printed = find(text, today=today)
    if printed.value is not None:
        return printed
    if url:
        guessed = from_filename(url)
        if guessed.value is not None:
            return guessed
    return printed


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
