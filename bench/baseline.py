"""What a sitemap-only system could not have answered.

The problem statement proposes the sitemap as the starting point for discovery.
Our crawl found 732 PDFs reachable only by following links, and every schedule
of charges is among them. This script turns that architectural claim into a
number, by asking of each answer: could a system that crawled only the sitemap
have produced it?

It needs no second index and no second run. Every citation names a document,
and the ledger records how each document was discovered, so a completed
benchmark report already contains the answer.

    python -m bench.baseline --report bench/results/<run>.json

Two figures are reported, and the difference between them matters.

  depends_on_link_only   the answer cites at least one link-only document, so a
                         sitemap-only system would have answered with less
                         evidence, or with a different document.

  impossible_without_links   every citation is link-only, so a sitemap-only
                         system had no supporting document at all and could not
                         have produced this answer by any route.

The second is the honest headline: it is a claim about what was not reachable,
not a guess about what a different system might have found instead.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import yaml

from pramaan import ledger

SITEMAP_SOURCES = {'sitemap', 'llms_txt'}


def discovery_map(conn) -> dict[str, str]:
    """url -> how it was discovered, for every fetched document."""
    return {row['url']: row['discovered_via']
            for row in conn.execute('SELECT url,discovered_via FROM documents')}


def corpus_shape(conn) -> dict:
    """The corpus split by discovery route, which is the claim's foundation."""
    counts = Counter()
    pdf_counts = Counter()
    for row in conn.execute(
            'SELECT discovered_via,kind,COUNT(*) n FROM documents '
            'WHERE http_status BETWEEN 200 AND 299 GROUP BY discovered_via,kind'):
        counts[row['discovered_via']] += row['n']
        if row['kind'] == 'pdf':
            pdf_counts[row['discovered_via']] += row['n']
    return {
        'documents_by_source': dict(counts),
        'pdfs_by_source': dict(pdf_counts),
        'documents_total': sum(counts.values()),
        'documents_sitemap_reachable': sum(counts[s] for s in SITEMAP_SOURCES),
        'documents_link_only': counts.get('link', 0),
        'pdfs_total': sum(pdf_counts.values()),
        'pdfs_link_only': pdf_counts.get('link', 0),
    }


def compare(report: dict, discovery: dict[str, str], questions: list[dict]) -> dict:
    spec = {str(q['id']): q for q in questions}
    rows = []

    for result in report.get('results', []):
        qid = str(result.get('question', {}).get('id'))
        response = result.get('response') or {}
        citations = response.get('citations') or []
        if not citations or response.get('status') not in ('answered', 'clarify'):
            continue

        sources = []
        for citation in citations:
            url = citation.get('url') or ''
            # A URL absent from the ledger is reported as unknown rather than
            # assumed reachable; assuming would flatter the baseline.
            sources.append(discovery.get(url, 'unknown'))

        reachable = [s for s in sources if s in SITEMAP_SOURCES]
        rows.append({
            'id': qid,
            'category': spec.get(qid, {}).get('category'),
            'citations': len(citations),
            'link_only_citations': sum(1 for s in sources if s == 'link'),
            'sitemap_citations': len(reachable),
            'unknown_citations': sum(1 for s in sources if s == 'unknown'),
            'depends_on_link_only': any(s == 'link' for s in sources),
            'impossible_without_links': not reachable,
            'urls': [c.get('url') for c in citations],
        })

    answered = len(rows)
    depends = [r for r in rows if r['depends_on_link_only']]
    impossible = [r for r in rows if r['impossible_without_links']]

    by_category = {}
    for category in sorted({r['category'] for r in rows if r['category']}):
        subset = [r for r in rows if r['category'] == category]
        by_category[category] = {
            'answered': len(subset),
            'impossible_without_links': sum(r['impossible_without_links'] for r in subset),
        }

    return {
        'answered_with_citations': answered,
        'depends_on_link_only': len(depends),
        'impossible_without_links': len(impossible),
        'share_impossible': round(len(impossible) / answered, 4) if answered else None,
        'by_category': by_category,
        'impossible_questions': [r['id'] for r in impossible],
        'rows': rows,
    }


def summarise(shape: dict, comparison: dict) -> str:
    lines = [
        '# Sitemap-only baseline', '',
        '## The corpus', '',
        f"Documents fetched: {shape['documents_total']}",
        f"  reachable from sitemap or llms.txt: {shape['documents_sitemap_reachable']}",
        f"  reachable only by following links: {shape['documents_link_only']}",
        f"PDFs fetched: {shape['pdfs_total']}, of which link-only: {shape['pdfs_link_only']}",
        '', '## The answers', '',
        f"Questions answered with citations: {comparison['answered_with_citations']}",
        f"  citing at least one link-only document: {comparison['depends_on_link_only']}",
        f"  with no sitemap-reachable citation at all: {comparison['impossible_without_links']}",
    ]
    if comparison['share_impossible'] is not None:
        lines.append(f"  share impossible without link-following: "
                     f"{comparison['share_impossible']:.0%}")
    lines += ['', '## By category', '',
              '| category | answered | impossible without links |',
              '| --- | ---: | ---: |']
    for category, counts in comparison['by_category'].items():
        lines.append(f"| {category} | {counts['answered']} | "
                     f"{counts['impossible_without_links']} |")
    lines += ['', 'A question counts as impossible without link-following only when',
              'every document it cites was unreachable from the sitemap. Questions',
              'whose evidence was partly reachable are counted in the first figure',
              'but not the second.']
    return '\n'.join(lines) + '\n'


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--questions', type=Path,
                        default=Path(__file__).resolve().parent / 'benchmark.yaml')
    parser.add_argument('--db', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()

    report = json.loads(args.report.read_text(encoding='utf-8'))
    questions = yaml.safe_load(args.questions.read_text(encoding='utf-8'))
    conn = ledger.connect(args.db) if args.db else ledger.connect()
    try:
        shape = corpus_shape(conn)
        comparison = compare(report, discovery_map(conn), questions)
    finally:
        conn.close()

    output = args.output or args.report.with_suffix('.baseline.json')
    output.write_text(json.dumps({'corpus': shape, 'comparison': comparison},
                                 indent=2, ensure_ascii=False), encoding='utf-8')
    output.with_suffix('.md').write_text(summarise(shape, comparison), encoding='utf-8')
    print(summarise(shape, comparison))
    print(f"Written: {output} and {output.with_suffix('.md')}")


if __name__ == '__main__':
    main()
