"""Extract HTML sections, paragraphs, tables and document effective dates."""

import sqlite3
import re

from selectolax.lexbor import LexborHTMLParser

from . import ledger
from .table_rows import records
from .extraction import Chunk, insert_chunks, markdown_table, pack_chunks, record_metadata, split_paragraph


def extract(document_id: int, html: bytes, url: str, *,
            conn: sqlite3.Connection | None = None) -> list[Chunk]:
    """Extract a page's visible content; HTML is treated as one logical page.

    char_start indexes the cleaned text stream, not the original HTML bytes.
    A supplied connection is committed by its caller.
    """
    if conn is None:
        connection = ledger.connect()
        try:
            with connection:
                return extract(document_id, html, url, conn=connection)
        finally:
            connection.close()
    chunks, text = _parse(html, url)
    record_metadata(conn, document_id, text, 1.0, url=url,
                    printed_title=page_title(html))
    return chunks


# A web page states its own title in <head>. Reading the title off the first
# lines of body text, as a PDF requires, picks up whatever heading or table row
# happens to come first — which is how an FD rate page came to be titled
# "7 Days to 1 Month 15 Days > Interest Rates (per annum)".
_TITLE_SUFFIX = re.compile(r'\s*[|\u2013\u2014-]\s*(?:au\s+small\s+finance\s+bank|au\s+bank|aubank)\s*$', re.I)


def page_title(html: bytes) -> str | None:
    """The page's own declared title, cleaned of the site-name suffix."""
    tree = LexborHTMLParser(html)
    for selector in ('title', 'h1'):
        node = tree.css_first(selector)
        if node is None:
            continue
        text = ' '.join(node.text(separator=' ', strip=True).split())
        text = _TITLE_SUFFIX.sub('', text).strip(' -|\u2013\u2014')
        if 3 <= len(text) <= 120:
            return text
    return None


def first_page_text(html: bytes, url: str) -> str:
    """Return the same cleaned logical-page text used by HTML extraction."""
    return _parse(html, url)[1]


def _nests_block(node) -> bool:
    """True when a paragraph-like node has another paragraph or table inside it.

    A node that merely *contains* blocks is a container: its text belongs to
    its children, and emitting it too would duplicate them. A node that nests
    nothing is a passage and must be emitted.

    This cannot be asked as ``node.css('p,table')``, because selectolax matches
    the node against its own selector: every ``<p>`` reports a nested ``<p>``,
    the guard never holds, and every HTML paragraph is treated as a container
    and dropped from the chunk stream. Descendants are walked explicitly.
    """
    child = node.child
    while child is not None:
        if child.tag in ('p', 'table') or _nests_block(child):
            return True
        child = child.next
    return False


def _parse(html: bytes, url: str) -> tuple[list[Chunk], str]:
    from .html_chrome import load,normalize
    chrome=load()
    tree = LexborHTMLParser(html)
    def prune(node) -> None:
        # Each child is tested and removed by its parent, so decompose() is
        # never reached on the node pruning starts from. lexbor refuses to
        # decompose the root, and a page whose whole text matches a learned
        # block -- which a filter trained on too few pages will produce -- used
        # to raise there and lose the page outright. walk() applies the same
        # test per node, so such a page still yields nothing; it just does so
        # by extracting nothing rather than by throwing.
        child=node.child
        while child is not None:
            following=child.next
            if child.tag != '-text':
                if normalize(child.text(separator=' ',strip=True)) in chrome:
                    child.decompose()
                else:
                    prune(child)
            child=following
    if tree.root is not None:prune(tree.root)
    for node in tree.css('script,style,nav,footer,header,aside,form,button,[role="navigation"],[role="menu"],[role="button"],[aria-roledescription="carousel"],[data-calculator-config],[id*="cookie"],[class*="cookie"],[id*="Cookie"],[class*="Cookie"]'):
        node.decompose()
    root = tree.body or tree.root
    if root is None:
        raise ValueError(f"No HTML content: {url}")
    chunks: list[Chunk] = []
    headings: list[tuple[int, str]] = []
    offset = 0
    first_page: list[str] = []

    def walk(node) -> None:
        nonlocal offset
        if normalize(node.text(separator=' ',strip=True)) in chrome:
            return
        # Links and interactive controls are navigation, not passage claims.
        if node.tag=='a' or 'onclick' in node.attributes:return
        tag = node.tag
        if tag in ('h1', 'h2', 'h3', 'h4'):
            text = node.text(separator=' ', strip=True)
            level = int(tag[1])
            while headings and headings[-1][0] >= level:
                headings.pop()
            headings.append((level, text))
            first_page.append(text)
            offset += len(text) + 2
            return
        if tag == 'table':
            rows = [[cell.text(separator=' ', strip=True) for cell in row.css('th,td')] for row in node.css('tr')]
            captions=[line for line in first_page if re.search(r'Domestic.*Fixed Deposits?|Senior Citizen Fixed Deposit|Non.callable',line,re.I) and 'Row:' not in line]
            caption=captions[-1] if captions else None
            for record in records(rows):
                record['table_context']=caption
                if record['section'] and caption:
                    record['section']=caption+' > '+record['section']
                    record['text']=caption+'\n'+record['text']
                chunks.append(Chunk(record['section'],len(chunks),record['text'],offset,citation=record))
                first_page.append(record['text'])
                offset+=len(record['text'])+2
            return
        elif tag in ('p', 'li', 'blockquote') and not _nests_block(node):
            text = node.text(separator=' ', strip=True)
        else:
            child = node.child
            while child is not None:
                if child.tag == '-text':
                    # Loose DOM labels are UI fragments, not narrative blocks.
                    # Retain them for date/title analysis, never as passages.
                    text = child.text(strip=True)
                    if text:first_page.append(text)
                else:
                    walk(child)
                child = child.next
            return
        if text:
            emit(text, table=tag == 'table')

    def emit(text: str, *, table: bool = False) -> None:
        nonlocal offset
        if normalize(text) in chrome:return
        first_page.append(text)
        # Complete narrative paragraphs and table records are content. Short
        # standalone labels cannot inherit an unrelated preceding product title.
        if not table and (len(text)<80 or not text.rstrip().endswith(('.',':','?','!'))):return
        section = ' > '.join(label for _, label in headings) or None
        for part in [text] if table else split_paragraph(text):
            chunks.append(Chunk(section, len(chunks), part, offset + text.index(part)))
        offset += len(text) + 2

    walk(root)
    return pack_chunks(chunks), '\n\n'.join(first_page)
