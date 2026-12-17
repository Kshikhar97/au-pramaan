"""Row-level table evidence and explicit, source-derived citation context."""
import re
from .table_sections import classify

HEADER_WORDS = re.compile(r'\b(variant|particulars|amount|nature|tenure|name|address|number|annual fee|renewal fee|replacement charges|rate of interest|minimum balance|existing charges|revised charges|s\.?no|parameter)\b',re.I)


def is_header(cells: list[str]) -> bool:
    """Identify short column-label rows, never treating fee values as labels."""
    filled=[c.strip() for c in cells if c and c.strip()]
    return (len(filled)>=2 and all(len(c)<80 for c in filled)
            and not any(re.search(r'\d|[\u20b9$%]|\b(?:nil|free|no fee|applicable)\b',c,re.I) for c in filled)
            and sum(bool(HEADER_WORDS.search(c)) for c in filled)>=2)


def markdown_rows(text: str) -> list[list[str]]:
    """Decode stored pipe-table cells without inventing missing content."""
    rows=[]
    pending=''
    for line in text.splitlines():
        if pending:
            pending+=' '+line.strip()
        elif line.startswith('|'):
            pending=line
        else:
            continue
        if not pending.rstrip().endswith('|'):
            continue
        if not re.fullmatch(r'[| :\-]+',pending):
            rows.append([v.strip().replace('<br>',' ').replace(r'\|','|') for v in re.split(r'(?<!\\)\|',pending)[1:-1]])
        pending=''
    if pending:
        raise ValueError('Unterminated cached Markdown table row')
    return rows


def records(rows: list[list[str | None]], inherited: str | None = None) -> list[dict]:
    """Return one evidence record per data row with honest row/cell attribution."""
    clean=[[' '.join((v or '').split()) for v in row] for row in rows]
    header=[]
    output=[]
    for item in classify(clean):
        row=clean[item.row_index]
        if is_header(row) or (row and re.fullmatch(r'tenures?',row[0],re.I) and any('interest rate' in v.casefold() for v in row[1:])):
            header=row
            continue
        if item.is_section_row:
            continue
        positions=[i for i,c in enumerate(row) if c]
        filled=[row[i] for i in positions]
        if not filled: continue
        if item.label in filled and filled.index(item.label)>0:
            start=filled.index(item.label)
            filled=filled[start:];positions=positions[start:]
        label=filled[0] if len(filled)>1 else None
        columns=[c for c in header if c]
        # pdfplumber merged cells often shift the physical columns; align the
        # logical nonempty cells only when the logical widths agree.
        logical=bool(columns and len(columns)==len(filled))
        values=[]
        for j,value in enumerate(filled[1:],1):
            column=columns[j] if logical else None
            if column is None and header:
                position=positions[j]
                column=header[position] if 0<=position<len(header) and header[position] else None
            values.append({'column':column,'value':value})
        known=[v['column'] for v in values if v['column']]
        section=item.section
        # A cached section is evidence only when it was an in-table product
        # marker, not an arbitrary nearby page heading.
        if section is None and inherited:
            section=inherited
        if section is None and label and known:
            section=label+' > '+' / '.join(dict.fromkeys(known))
        lines=[]
        if label: lines.append('Row: '+label)
        for value in values:
            lines.append((value['column']+': ' if value['column'] else '')+value['value'])
        if not lines: lines=filled
        if section: lines.insert(0,section)
        output.append({'section':section,'text':'\n'.join(lines),'row_index':item.row_index,
                       'label':label,'cells':values,'headers':header,
                       'reason':None if section else 'No in-table section or identifiable row-label/column-header pair'})
    return output
