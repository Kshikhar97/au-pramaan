"""Record what discovery found into the ledger."""

import json
import sys

from . import ledger
from .discover import discover, summarise, kind_of


def main():
    conn = ledger.connect()
    started = ledger.now()
    cur = conn.execute(
        "INSERT INTO crawl_log (started_at, note) VALUES (?, ?)",
        (started, "discovery"),
    )
    log_id = cur.lastrowid

    data = discover()
    routes = data["routes"]

    for url, via in routes.items():
        ledger.upsert_document(conn, url=url, kind=kind_of(url), discovered_via=via)

    conn.execute(
        "UPDATE crawl_log SET finished_at = ?, found = ? WHERE id = ?",
        (ledger.now(), len(routes), log_id),
    )
    conn.commit()

    stats = ledger.discovery_stats(conn)
    print(json.dumps({"ledger": stats, "summary": summarise(data)}, indent=2))

    # The three numbers the deck rests on.
    only_link_pdf = conn.execute(
        "SELECT COUNT(*) n FROM documents WHERE discovered_via='link' AND kind='pdf'"
    ).fetchone()["n"]
    archived = conn.execute(
        "SELECT COUNT(*) n FROM documents WHERE path_class != 'current'"
    ).fetchone()["n"]
    print(f"\nPDFs reachable only by link-following: {only_link_pdf}", file=sys.stderr)
    print(f"Documents on archived or legacy paths:  {archived}", file=sys.stderr)


if __name__ == "__main__":
    main()
