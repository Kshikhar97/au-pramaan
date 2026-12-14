"""Resolve which product a table row describes.

AU's rate sheets do not put product names in headings above their tables. They
put them in rows *inside* the table, and the rows beneath belong to whichever
such row came last:

    "2" | "Credit Cards"  | ""                          <- section row
    ""  | "Other Charges" | "Card replacement fee - .."  <- a Credit Card fee
    ""  | "Debit Cards"   | ""                          <- section changes here
    ""  | "Other Charges" | "Card replacement fee - .."  <- a Debit Card fee

The label "Other Charges / Card replacement fee" therefore appears twice in one
table, under two products, with two different amounts. Attribute by position in
the document and both answers are wrong; attribute by the preceding section row
and both are right. Getting this backwards produced a real error in this
project's earlier analysis, which is why it is a module with its own tests
rather than a heuristic buried in the extractor.
"""

from __future__ import annotations

from dataclasses import dataclass

# A leading column that just numbers the sections ("1", "2", "3.", "iv")
_INDEX_MAX_LEN = 4


@dataclass(frozen=True)
class TableRow:
    """One data row, with the product section that governs it."""
    section: str | None       # "Debit Cards"
    label: str | None         # "Other Charges"
    values: list[str]         # everything else in the row
    row_index: int
    is_section_row: bool


def _clean(cell: str | None) -> str:
    return " ".join((cell or "").split())


def _is_index(cell: str) -> bool:
    """A short numbering cell, not content."""
    c = cell.rstrip(".)")
    return len(c) <= _INDEX_MAX_LEN and (c.isdigit() or (c.isalpha() and c.islower() and len(c) <= 3))


def classify(rows: list[list[str | None]]) -> list[TableRow]:
    """Annotate each row with the section heading that governs it.

    A *section row* is one where, ignoring a short numbering cell, exactly one
    cell carries text and every other cell is empty. That is how these sheets
    mark a change of product, and it is distinguishable from a data row, which
    always carries a label plus at least one value.
    """
    out: list[TableRow] = []
    section: str | None = None

    for i, raw in enumerate(rows):
        cells = [_clean(c) for c in raw]
        # Drop a leading index cell so it does not count as content.
        body = cells[1:] if cells and _is_index(cells[0]) else cells
        filled = [c for c in body if c]

        if not filled:
            continue                                    # spacer row

        if len(filled) == 1 and len(body) > 1:
            # One cell of text, the rest of the row empty: a section marker.
            section = filled[0]
            out.append(TableRow(section, None, [], i, True))
            continue

        label = filled[0]
        values = filled[1:]
        out.append(TableRow(section, label, values, i, False))

    return out


def to_facts(rows: list[TableRow], *, header: list[str] | None = None) -> list[dict]:
    """Flatten classified rows into fact-shaped dicts for the ledger.

    `subject` is what makes a fee findable and unambiguous: the product section
    and the row label together, because neither alone identifies it.
    """
    facts: list[dict] = []
    for r in rows:
        if r.is_section_row or not r.values:
            continue
        subject = f"{r.section} / {r.label}" if r.section else r.label
        for col, value in enumerate(r.values):
            if not value:
                continue
            condition = None
            if header and col + 1 < len(header) and header[col + 1]:
                condition = header[col + 1]
            facts.append({
                "subject": subject,
                "value": value,
                "section": r.section,
                "label": r.label,
                "conditions": condition,
            })
    return facts


def section_of(rows: list[TableRow], needle: str) -> str | None:
    """Which product section mentions `needle`. Used by the tests and the verifier."""
    for r in rows:
        if r.is_section_row:
            continue
        if any(needle.lower() in v.lower() for v in r.values) or (
            r.label and needle.lower() in r.label.lower()
        ):
            return r.section
    return None
