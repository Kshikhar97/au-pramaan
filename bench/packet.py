"""Assemble the human scoring packet: every answer beside the source it cited.

Three of the nine required results are judgements a person has to make:
completeness, relevance and overall human evaluation. None can be produced by
the system being graded, and none can be made fairly from a worksheet of bare
question ids -- completeness asks whether the material conditions travelled
with the figure, and that is unanswerable without the source passage in front
of you.

So this emits one document holding, for every answerable question: what was
asked, what came back, and the exact text of each passage it cited. A person
reads downward and scores in the table at the end. Nothing here scores
anything: an agent grading its own output is not human evaluation.

    python -m bench.packet --report bench/results/<run>.json

Writes <run>.packet.md beside the report unless --output says otherwise.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

QUESTIONS = Path(__file__).resolve().parent / 'benchmark.yaml'
SCORED = ('answered', 'clarify')

RUBRIC = """## How to score

Everything you need is on this page. **Do not open the source PDFs.** Each
answer is printed with the exact passage it cited, directly below it, and you
are judging the answer against that passage.

Four axes, each 0, 1 or 2. Score what the answer *did*, not what it could have
done with a better corpus.

| Axis | 0 | 1 | 2 |
| --- | --- | --- | --- |
| **Faithfulness** | a figure, date or condition is untrue of the passage quoted below | partly faithful, or faithful with an error alongside | every stated fact is true of the quoted passage |
| **Completeness** | a requested part went unanswered, or a material condition in the quoted passage was dropped | the figure is there, a qualifying condition is not | the figure and every condition that governs it |
| **Usefulness** | the customer cannot act on this | they can act, but must open the source to do it | they can act on the answer as written |
| **Relevance** | the quoted passage does not bear on the question | related, but not the passage that answers it | the passage that answers the question |

Completeness catches the quiet failures. "Rs 200" scores 1 if the passage says
"Rs 200, waived for senior citizens". A two-part question answered in one part
scores 0 for completeness however faithful that part was.

Leave relevance blank where an answer carried no citation. Leave a whole row
blank rather than guessing; a partial count is reported as a partial count.

## What this establishes, and what it does not

This measures **faithfulness to the evidence actually cited** — whether the
answer represented its own source truthfully. That is exactly the property the
verifier claims to enforce, checked here by a person instead of by the system
grading itself.

It does **not** establish ground truth. Whether AU's live published figure is
what the cited document says, and whether a better or contradicting passage
exists elsewhere in the corpus that retrieval failed to surface, are different
questions. Neither is answerable from this packet, and neither should be
claimed from these scores.

Where the grader independently knows the published figure — the December 2026
fixed-deposit rates, for instance — faithfulness and truth coincide and the
score carries both. Everywhere else it carries one.

One grader. No inter-rater agreement. Both stated with the results.
"""


def load_questions(path: Path = QUESTIONS) -> dict:
    return {str(q['id']): q for q in yaml.safe_load(path.read_text(encoding='utf-8'))}


def rows(report: dict, spec: dict) -> list[dict]:
    """Answerable questions in the order the benchmark asked them."""
    out = []
    for result in report.get('results', []):
        qid = str((result.get('question') or {}).get('id'))
        want = spec.get(qid)
        if want is None or want.get('expect') not in SCORED:
            continue
        response = result.get('response') or {}
        out.append({
            'id': qid,
            'category': want.get('category', ''),
            'language': want.get('language', 'en-IN'),
            'asked': (result.get('question') or {}).get('question', ''),
            'expected': want.get('expect'),
            'status': response.get('status'),
            'answer': response.get('answer') or '',
            'citations': response.get('citations') or [],
            'note': want.get('note', ''),
            'error': result.get('error'),
        })
    return out


def _quote(text: str, limit: int = 1200) -> str:
    """The cited passage, trimmed only when absurdly long, and marked if so."""
    text = (text or '').strip()
    if len(text) <= limit:
        return text or '(the citation carried no passage text)'
    return text[:limit].rstrip() + f'\n\n[… {len(text) - limit} further characters in the source]'


def section(row: dict) -> str:
    """One question, its answer, and every passage behind it."""
    lines = [f"### {row['id']}", '',
             f"*{row['category']} · {row['language']} · expected `{row['expected']}` · "
             f"returned `{row['status']}`*", '',
             '**Asked**', '', f"> {row['asked']}", '']
    if row['note']:
        lines += [f"Benchmark note: {row['note']}", '']
    lines += ['**Answered**', '']
    lines += [f"> {line}" if line else '>' for line in (row['answer'] or '(no answer)').splitlines()]
    lines.append('')
    if row['error']:
        lines += [f"**Request error:** {row['error']}", '']
    if not row['citations']:
        lines += ['**Cited** — nothing. Leave relevance blank for this row.', '']
        return '\n'.join(lines)
    lines += [f"**Cited — {len(row['citations'])} passage(s)**", '']
    for n, c in enumerate(row['citations'], 1):
        title = c.get('title') or c.get('document') or '(untitled document)'
        catalogue = bool((c.get('row') or {}).get('catalogue_entry'))
        lines += [f"{n}. **{title}**",
                  f"   `{c.get('url', '')}`"]
        if catalogue:
            # A catalogue entry's url is the page the product link was found on,
            # not a document about the product. The answer hands the reader
            # product_url; a packet that prints only url shows a fixed-deposit
            # rates page beside a question about savings accounts and invites a
            # relevance score for a link the answer never offered.
            lines.append('   this url is where the product link was found, not a document about the product')
            lines.append(f"   product page the answer offers: `{c.get('product_url') or '— none recorded'}`")
        lines += [f"   section: {c.get('section') or ('official product link — no section applies' if catalogue else '— none recorded')}",
                  f"   effective: {c.get('effective_date') or '— not stated'}"
                  f" · checked: {c.get('last_checked') or '— not recorded'}",
                  '',
                  '   ```text',
                  *(f'   {l}' for l in _quote(c.get('quote', '')).splitlines()),
                  '   ```',
                  '']
    return '\n'.join(lines)


def table(scored: list[dict]) -> str:
    lines = ['## Scores', '',
             '| id | category | faithfulness 0-2 | completeness 0-2 | usefulness 0-2 | relevance 0-2 | note |',
             '| --- | --- | --- | --- | --- | --- | --- |']
    lines += [f"| {r['id']} | {r['category']} |  |  |  |  |  |" for r in scored]
    lines += ['', f'Rows to score: {len(scored)}', '',
              'Graders: 1. No inter-rater agreement is claimed.', '',
              'Scored by: _______________  Date: _______________']
    return '\n'.join(lines)


def build(report: dict, spec: dict) -> str:
    scored = rows(report, spec)
    by_category: dict[str, list[dict]] = {}
    for row in scored:
        by_category.setdefault(row['category'], []).append(row)
    parts = ['# AU Pramaan — human scoring packet', '',
             f"Benchmark run: `{report.get('started_at') or 'unknown'}` · "
             f"{len(scored)} answerable questions of {report.get('count', '?')} asked.", '',
             'Every answerable question is here. None was selected, sampled or set '
             'aside, so there is no question to answer about how the sample was '
             'chosen. The failures are in with the rest, in the order they ran.', '',
             RUBRIC]
    for category, members in by_category.items():
        parts += [f'## {category} ({len(members)})', '']
        parts += [section(row) for row in members]
    parts.append(table(scored))
    return '\n'.join(parts) + '\n'


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--questions', type=Path, default=QUESTIONS)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()

    report = json.loads(args.report.read_text(encoding='utf-8'))
    spec = load_questions(args.questions)
    text = build(report, spec)
    output = args.output or args.report.with_suffix('.packet.md')
    output.write_text(text, encoding='utf-8')
    scored = rows(report, spec)
    print(json.dumps({'packet': str(output), 'rows_to_score': len(scored),
                      'with_citations': sum(1 for r in scored if r['citations']),
                      'characters': len(text)}, indent=2))


if __name__ == '__main__':
    main()
