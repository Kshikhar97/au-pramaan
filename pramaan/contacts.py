"""Escalation destinations resolved from the crawled corpus, never invented.

Routing a customer to a support channel is an assertion like any other: if we
cannot cite a published AU page for it, we must not state it. This module looks
up real, fetched documents in the ledger and returns their URLs. It never
constructs a path, because a constructed path is a guess that happens to look
authoritative.

A destination is only offered when a document with HTTP 200 exists for it.
"""
from __future__ import annotations

import sqlite3

# Ordered preference per escalation category. Each entry is a SQL LIKE pattern
# matched against the document URL. Earlier patterns win. These describe what we
# hope to find; nothing is returned unless the crawl actually fetched it.
_PATTERNS: dict[str, tuple[str, ...]] = {
    'human_help': (
        '%grievance-redress%',
        '%customer-grievance%',
        '%grievance%',
        '%citizen-charter%',
        '%customer-compensation%',
    ),
    'secure_channel': (
        '%citizen-charter%',
        '%customer-grievance%',
    ),
    'coverage_limit': (
        '%citizen-charter%',
        '%customer-grievance%',
    ),
    'person_identity': (
        '%senior-managerial-personnel%',
        '%board-of-director%',
        '%about-us%',
    ),
}

# The one URL we may fall back to without a pattern match, because it is the
# crawl's own origin and is present in the ledger by construction.
ORIGIN = 'https://www.au.bank.in'


def resolve(conn: sqlite3.Connection, category: str) -> dict | None:
    """Return a cited destination for an escalation category, or None.

    None is a valid and expected outcome: the caller must then route without a
    link rather than inventing one.
    """
    for pattern in _PATTERNS.get(category, ()):
        row = conn.execute(
            'SELECT url,title FROM documents '
            'WHERE http_status=200 AND (url LIKE ? OR title LIKE ?) '
            "ORDER BY CASE path_class WHEN 'current' THEN 0 ELSE 1 END, length(url) "
            'LIMIT 1',
            (pattern, pattern.replace('-', ' ')),
        ).fetchone()
        if row:
            return {'url': row['url'], 'title': row['title'], 'matched': pattern}
    return None


def diagnose(conn: sqlite3.Connection) -> dict:
    """What the corpus actually holds for each category, for when nothing matches.

    A lookup that returns None tells you nothing about why. This reports the
    candidate documents the corpus does contain, so a failed pattern can be
    corrected against real URLs instead of replaced with a guessed one.
    """
    report: dict = {'resolved': {}, 'candidates': []}
    for category in _PATTERNS:
        found = resolve(conn, category)
        report['resolved'][category] = found['url'] if found else None
    for word in ('grievance', 'charter', 'nodal', 'ombudsman', 'contact',
                 'support', 'complaint', 'care', 'helpline', 'compensation'):
        for row in conn.execute(
            'SELECT url,title FROM documents '
            'WHERE http_status=200 AND (url LIKE ? OR title LIKE ?) LIMIT 5',
            (f'%{word}%', f'%{word}%'),
        ):
            report['candidates'].append({'word': word, 'url': row['url'],
                                         'title': row['title']})
    report['origin'] = origin(conn)
    return report


def origin(conn: sqlite3.Connection) -> str | None:
    """The bank's own site, but only if we actually fetched it."""
    row = conn.execute(
        'SELECT url FROM documents WHERE http_status=200 AND (url=? OR url=?) LIMIT 1',
        (ORIGIN, ORIGIN + '/'),
    ).fetchone()
    return row['url'] if row else None
