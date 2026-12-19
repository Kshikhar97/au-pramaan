"""Fetch and extract every discovered document the ledger has not fetched yet.

Discovery (``pramaan.ingest``) records a row per URL it finds. Nothing in the
package then walks that list and fetches it, so a ledger can report thousands
of documents while holding the bytes of only a few hundred. This command is
that missing step.

It is additive and resumable. Each document is fetched, extracted and
committed on its own, inside its own try block, so stopping the run -- or a
page that fails -- costs that page and nothing else. Re-running picks up where
it stopped, because an already fetched document no longer matches the
selection. Nothing is ever deleted: re-extraction replaces a document's own
chunks and carries unchanged text's embeddings across, so it costs no
re-embedding.

Fetching goes through ``pramaan.fetch``, which honours robots.txt on every
request and paces each host to one request per 400 ms on a single thread.

    python -m bench.harvest --limit 5        # smoke test against five pages
    python -m bench.harvest                  # fetch everything unfetched
    python -m bench.harvest --kind html      # web pages only
    python -m bench.harvest --reextract      # re-extract what is already here

Embedding is deliberately *not* part of this command. It is the long pole and
it should be a decision of its own:

    python -m pramaan.index --build
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from pramaan import extract_html, extract_pdf, html_chrome, ledger
from pramaan.extraction import insert_chunks
from pramaan.fetch import fetch

UNFETCHED = "http_status IS NULL"

# Below this many cached pages the repeated-block filter cannot tell a site's
# furniture from its content, and marks headings and labels as boilerplate.
MINIMUM_TRAINING_PAGES = 25


def pending(conn, *, kind: str | None = None, limit: int | None = None) -> list[dict]:
    """Documents discovered but never fetched, oldest discovery first."""
    query = f"SELECT id,url,kind FROM documents WHERE {UNFETCHED}"
    params: list = []
    if kind:
        query += " AND kind=?"
        params.append(kind)
    query += " ORDER BY id"
    if limit:
        query += " LIMIT ?"
        params.append(limit)
    return [dict(row) for row in conn.execute(query, params)]


def extractable(conn, *, kind: str | None = None, reextract: bool = False) -> list[dict]:
    """Fetched documents whose bytes are on disk and whose chunks are missing.

    With ``reextract`` the chunks need not be missing: a document extracted by
    an older version of the extractor is re-read from the bytes already held,
    which needs no network access.
    """
    query = ("SELECT d.id,d.url,d.kind,d.raw_path FROM documents d WHERE d.raw_path IS NOT NULL "
             "AND d.http_status BETWEEN 200 AND 299 AND d.fetch_error IS NULL")
    params: list = []
    if kind:
        query += " AND d.kind=?"
        params.append(kind)
    if not reextract:
        query += " AND NOT EXISTS (SELECT 1 FROM chunks c WHERE c.document_id=d.id)"
    return [dict(row) for row in conn.execute(query + " ORDER BY d.url", params)]


def harvest(conn, documents: list[dict], *, report_every: int = 25) -> dict:
    """Fetch each document on its own, committing as it goes.

    One failure is recorded against its own document and the run continues;
    ``fetch`` has already written the error to the ledger.
    """
    counts = {"fetched": 0, "failed": 0, "attempted": len(documents)}
    failures: list[dict] = []
    started = time.monotonic()
    for index, document in enumerate(documents, 1):
        try:
            result = fetch(document["url"], conn=conn)
            if result.error:
                counts["failed"] += 1
                if len(failures) < 25:
                    failures.append({"url": document["url"], "error": result.error})
            else:
                counts["fetched"] += 1
            conn.commit()
        except Exception as exc:  # a crawl must not die on one page
            conn.rollback()
            counts["failed"] += 1
            if len(failures) < 25:
                failures.append({"url": document["url"], "error": f"{type(exc).__name__}: {exc}"})
        if index % report_every == 0 or index == len(documents):
            rate = index / max(time.monotonic() - started, 1e-6)
            left = (len(documents) - index) / rate if rate else 0
            print(f"  fetched {index}/{len(documents)}  "
                  f"({counts['failed']} failed, ~{left / 60:.0f} min left)", file=sys.stderr)
    counts["failures"] = failures
    counts["seconds"] = round(time.monotonic() - started, 1)
    return counts


def learn_chrome(conn) -> dict:
    """Retrain the repeated-block filter on every cached page.

    The filter needs a block to appear on a majority of pages before it counts
    as chrome. Trained on two pages that threshold is two, so anything the two
    share is discarded: the heading "Fixed Deposits" and the label "Apply now"
    were both being deleted from pages as boilerplate. A sample this small does
    not distinguish a site's furniture from its content, so below the floor the
    filter is left untrained rather than trained badly.
    """
    paths = [Path(row["raw_path"]) for row in conn.execute(
        "SELECT raw_path FROM documents WHERE kind='html' AND raw_path IS NOT NULL")]
    pages = [p.read_bytes() for p in paths if p.is_file()]
    if len(pages) < MINIMUM_TRAINING_PAGES:
        return {"trained": False, "pages": len(pages),
                "reason": f"fewer than {MINIMUM_TRAINING_PAGES} cached pages; a filter "
                          "trained on this few deletes real content as boilerplate",
                "existing_filter_left_in_place": html_chrome.PATH.exists()}
    training = html_chrome.learn(pages)
    html_chrome.PATH.parent.mkdir(parents=True, exist_ok=True)
    html_chrome.PATH.write_text(json.dumps(training, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"trained": True, "pages": training["pages"],
            "minimum_pages": training["minimum_pages"], "repeated_blocks": len(training["blocks"])}


def extract_all(conn, documents: list[dict], *, report_every: int = 50) -> dict:
    """Extract chunks from bytes already held; never touches the network."""
    counts = {"extracted": 0, "empty": 0, "failed": 0, "chunks": 0, "attempted": len(documents)}
    failures: list[dict] = []
    for index, document in enumerate(documents, 1):
        try:
            raw = Path(document["raw_path"]).read_bytes()
            extractor = extract_pdf.extract if document["kind"] == "pdf" else extract_html.extract
            chunks = extractor(document["id"], raw, document["url"], conn=conn)
            if chunks:
                insert_chunks(conn, document["id"], chunks)
                counts["extracted"] += 1
                counts["chunks"] += len(chunks)
            else:
                counts["empty"] += 1
            conn.commit()
        except Exception as exc:
            conn.rollback()
            counts["failed"] += 1
            if len(failures) < 25:
                failures.append({"url": document["url"], "error": f"{type(exc).__name__}: {exc}"})
        if index % report_every == 0 or index == len(documents):
            print(f"  extracted {index}/{len(documents)}", file=sys.stderr)
    counts["failures"] = failures
    return counts


def corpus(conn) -> dict:
    """What the ledger holds now, by discovery route and by what is indexed."""
    rows = conn.execute(
        "SELECT discovered_via,kind,COUNT(*) n FROM documents "
        "WHERE http_status BETWEEN 200 AND 299 GROUP BY discovered_via,kind ORDER BY n DESC")
    totals = conn.execute(
        "SELECT COUNT(*) documents, SUM(http_status IS NULL) unfetched FROM documents").fetchone()
    chunks = conn.execute(
        "SELECT COUNT(*) chunks, SUM(embedding IS NULL) unembedded FROM chunks").fetchone()
    return {"fetched": {f"{r['discovered_via']}/{r['kind']}": r["n"] for r in rows},
            "documents": totals["documents"], "still_unfetched": totals["unfetched"],
            "chunks": chunks["chunks"], "awaiting_embedding": chunks["unembedded"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, help="fetch at most this many documents")
    parser.add_argument("--kind", choices=("html", "pdf"), help="restrict to one kind")
    parser.add_argument("--reextract", action="store_true",
                        help="also re-extract documents already fetched (no network)")
    parser.add_argument("--fetch-only", action="store_true", help="skip extraction")
    parser.add_argument("--extract-only", action="store_true", help="skip fetching")
    args = parser.parse_args()

    conn = ledger.connect()
    try:
        print("=== before ===", file=sys.stderr)
        print(json.dumps(corpus(conn), indent=2), file=sys.stderr)

        report: dict = {}
        if not args.extract_only:
            documents = pending(conn, kind=args.kind, limit=args.limit)
            print(f"\n=== fetching {len(documents)} discovered but unfetched documents ===",
                  file=sys.stderr)
            report["fetch"] = harvest(conn, documents) if documents else {"attempted": 0}

        if not args.fetch_only:
            print("\n=== learning repeated page blocks ===", file=sys.stderr)
            report["chrome"] = learn_chrome(conn)
            documents = extractable(conn, kind=args.kind, reextract=args.reextract)
            print(f"\n=== extracting {len(documents)} documents ===", file=sys.stderr)
            report["extract"] = extract_all(conn, documents) if documents else {"attempted": 0}

        report["corpus"] = corpus(conn)
        # Escaped, not raw: a Windows console is cp1252, several AU documents
        # carry Devanagari titles, and a UnicodeEncodeError here would throw
        # away the report for a run that had already succeeded.
        print(json.dumps(report, indent=2))
        awaiting = report["corpus"]["awaiting_embedding"] or 0
        if awaiting:
            print(f"\n{awaiting} chunks await embedding. Next:\n"
                  f"    python -m pramaan.index --build", file=sys.stderr)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
