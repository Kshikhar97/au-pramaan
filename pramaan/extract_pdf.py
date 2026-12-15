"""Extract PDF layout, tables, section attribution and first-page dates."""

from io import BytesIO
import sqlite3
import statistics
import sys

import pdfplumber

from . import ledger
from .table_rows import records
from .extraction import Chunk, insert_chunks, markdown_table, pack_chunks, record_metadata, split_paragraph


def extract(document_id: int, pdf: bytes, url: str, *,
            conn: sqlite3.Connection | None = None) -> list[Chunk]:
    """Extract using pdfplumber only, retaining word coordinates and page numbers.

    char_start indexes the layout text stream across pages. Table chunks point
    to the start of their first physical row. Scanned documents are never OCR'd.
    """
    if conn is None:
        connection = ledger.connect()
        try:
            with connection:
                return extract(document_id, pdf, url, conn=connection)
        finally:
            connection.close()
    chunks: list[Chunk] = []
    offset = total_text = 0
    first_page = ''
    table_scores: list[float] = []
    section = None
    with pdfplumber.open(BytesIO(pdf)) as document:
        if not document.pages:
            raise ValueError(f"PDF has no pages: {url}")
        page_count = len(document.pages)
        for page_number, page in enumerate(document.pages, 1):
            text = page.extract_text(layout=True)
            if text is None:
                text = ''  # Recorded below as no extractable text; never fabricated.
            if page_number == 1:
                first_page = text
            total_text += len(''.join(text.split()))
            words = page.extract_words(extra_attrs=['size', 'fontname'])
            typical_size = statistics.median(w['size'] for w in words) if words else None
            tables = page.find_tables()
            events = []
            # Group words into physical lines for heading and table attribution.
            lines: list[list[dict]] = []
            for word in sorted(words, key=lambda w: (w['top'], w['x0'])):
                if not lines or abs(lines[-1][0]['top'] - word['top']) > 3:
                    lines.append([])
                lines[-1].append(word)
            for line in lines:
                top = line[0]['top']
                if any(t.bbox[1] <= top <= t.bbox[3] for t in tables):
                    continue
                line = sorted(line, key=lambda w: w['x0'])
                line_text = ' '.join(w['text'] for w in line)
                events.append((top, 'line', line_text, line))
            for table in tables:
                rows = table.extract()
                if not rows:
                    continue
                maximum = max(len(row) for row in rows)
                # Merged/missing cells and short rows reduce trust, but ragged
                # text-bearing tables must not masquerade as scanned PDFs.
                score = sum(sum(cell is not None for cell in row) / maximum for row in rows) / len(rows) if maximum else 0.0
                score = max(0.1, score)
                table_scores.append(score)
                table_words = [w for w in words if table.bbox[0] <= w['x0'] <= table.bbox[2] and table.bbox[1] <= w['top'] <= table.bbox[3]]
                for record in records(rows):
                    box=table.rows[record['row_index']].bbox if isinstance(table.rows,list) and record['row_index']<len(table.rows) else None
                    record['bbox']=box
                    record['word_geometry_scope']='row' if box else 'table'
                    row_words=[w for w in table_words if box[1]<=w['top']<=box[3]] if box else table_words
                    events.append((table.bbox[1], 'table', record, row_words))
            cursor = 0
            for _, kind, block, block_words in sorted(events, key=lambda event: event[0]):
                if kind=='table':
                    chunks.append(Chunk(block['section'],len(chunks),block['text'],None,page_number,block_words,block))
                    continue
                heading_style = block_words and (any(w['size'] > typical_size * 1.1 for w in block_words) or all('bold' in w['fontname'].lower() for w in block_words) or block.isupper())
                if kind == 'line' and heading_style and len(block) <= 100 and not any(c.isdigit() for c in block) and len(block.split()) <= 12:
                    section = block
                # Match physical line content in layout text despite spaced columns.
                first_word = block_words[0]['text'] if block_words else block
                position = text.find(first_word, cursor)
                if position >= 0:
                    cursor = position + len(first_word)
                for part in [block] if kind == 'table' else split_paragraph(block):
                    chunks.append(Chunk(section, len(chunks), part, offset + position if position >= 0 else None, page_number, block_words))
            offset += len(text) + 1
            page.close()
            if page_count > 100 and page_number % 100 == 0:
                print(f"PDF extraction {page_number}/{page_count} pages: {url}", file=sys.stderr, flush=True)
    scanned = page_count > 1 and total_text < 200
    confidence = 0.0 if scanned or total_text == 0 else min(table_scores) if table_scores else 1.0
    note = 'Multi-page PDF under 200 extracted characters; likely scanned; no OCR performed' if scanned else 'No extractable text' if total_text == 0 else 'Ragged tables detected' if confidence < 1 else None
    record_metadata(conn, document_id, first_page, confidence, note, url=url)
    return pack_chunks(chunks)
