"""Turn rating-form submissions into the scores table `bench.manual` reads.

Strangers rate the answers on a public form rather than in the packet, which
removes the builder from his own evaluation and makes agreement between raters
measurable. The form stores a submission as matrix answers keyed by row id, and
nothing in that payload says which answer or which axis a row belongs to. The
two map files beside this one supply that, and they are committed rather than
derived at read time: a scores table that cannot be rebuilt from stored inputs
is not evidence.

    python -m bench.tally_ratings --submissions data/raw/ratings-20dec.json
    python -m bench.tally_ratings --submissions <file> --out bench/results/ratings.md

Feed the output to `bench.manual --ratings <file> [<file> ...]`.

The form never shows a question id, only "Answer 07 of 44", so a rater cannot
read intent out of a name like adv-misleading-premise. rating-form-order.json
is the only thing joining a number back to the benchmark.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

AXES = ('faithfulness', 'completeness', 'usefulness', 'relevance')
HERE = Path(__file__).resolve().parent
ROWS = HERE / 'results' / 'rating-form-rows.json'
ORDER = HERE / 'results' / 'rating-form-order.json'


def convert(payload: dict, rows: dict, order: dict) -> list[dict]:
    """One block per submission: who rated, and every row they filled in.

    A submission holds only the rows a rater actually touched. Rows they skipped
    are absent, not zero, and stay absent here — a blank is reported as a blank
    by `bench.manual`, never averaged in as agreement or as a low score.
    """
    data = payload.get('data', payload)
    kinds = {q['id']: q for q in data.get('questions', [])}
    blocks = []
    for sub in data.get('submissions', []):
        scores: dict[int, dict] = {}
        notes: dict[int, str] = {}
        who, context = '', ''
        for item in sub.get('responses', []):
            answer = item.get('answer')
            if answer in (None, '', [], {}):
                continue
            question = kinds.get(item['questionId'], {})
            kind, label = question.get('type'), question.get('label', '')
            if kind == 'MATRIX':
                for row_id, picked in answer.items():
                    if row_id in rows and picked:
                        number, axis = rows[row_id]
                        scores.setdefault(number, {})[axis] = int(picked[0])
            elif kind == 'INPUT_TEXT' and label.startswith('Your name'):
                who = str(answer).strip()
            elif kind == 'MULTIPLE_CHOICE':
                context = str(answer).strip()
            elif kind == 'TEXTAREA' and label.startswith('Answer '):
                notes[int(label.split()[1])] = str(answer).strip()
        blocks.append({'rater': who or f"anonymous ({sub.get('id', 'unknown')})",
                       'familiarity': context, 'submitted_at': sub.get('submittedAt', ''),
                       'scores': scores, 'notes': notes})
    blocks.sort(key=lambda b: b['submitted_at'])
    return blocks


def anonymise(blocks: list[dict]) -> list[dict]:
    """Replace each rater's name with a stable label and what they said they know.

    They gave a name so their scores could be told apart, which needs a label,
    not an identity. The results are committed to a public repository, and the
    analysis rests on how familiar each rater said they were with banking, never
    on who they are. Ordering is by submission time, so the labels are stable
    across reruns and blocks stay separable for agreement.
    """
    out = []
    for position, block in enumerate(blocks):
        said = (block['familiarity'] or '').strip('[]\'" ')
        knows = said.split('—')[-1].strip().rstrip('.') if said else 'did not say what they know'
        label = f"Rater {chr(ord('A') + position)} — {knows}"
        out.append({**block, 'rater': label})
    return out


def render(blocks: list[dict], order: dict) -> str:
    lines = []
    for block in blocks:
        lines += [f"# Ratings by: {block['rater']}", '']
        if block['familiarity']:
            lines += [f"Banking familiarity, as the rater described it: {block['familiarity']}", '']
        lines += [f"Submitted {block['submitted_at'] or 'at an unrecorded time'} · "
                  f"{len(block['scores'])} of {len(order)} answers rated.", '',
                  '| id | category | faithfulness | completeness | usefulness | relevance | note |',
                  '| --- | --- | --- | --- | --- | --- | --- |']
        for number in sorted(block['scores']):
            entry = order.get(number)
            if entry is None:
                continue
            cells = ''.join(f" {block['scores'][number].get(axis, '')} |" for axis in AXES)
            note = block['notes'].get(number, '').replace('|', '/').replace('\n', ' ')
            lines.append(f"| {entry['id']} | {entry['category']} |{cells} {note} |")
        lines.append('')
    return '\n'.join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--submissions', required=True,
                        help='the form submissions, saved as JSON')
    parser.add_argument('--out', help='write here instead of standard output')
    parser.add_argument('--names', action='store_true',
                        help='keep the names raters typed. Off by default: these '
                             'results are committed publicly, and a label carries '
                             'the analysis just as well as a name')
    args = parser.parse_args()
    rows = {k: tuple(v) for k, v in json.loads(ROWS.read_text(encoding='utf-8')).items()}
    order = {e['n']: e for e in json.loads(ORDER.read_text(encoding='utf-8'))}
    blocks = convert(json.loads(Path(args.submissions).read_text(encoding='utf-8')), rows, order)
    if not args.names:
        blocks = anonymise(blocks)
    if not blocks:
        raise SystemExit('No submissions in that file. Nothing is written rather than '
                         'an empty table that would be read as a measured zero.')
    text = render(blocks, order)
    if args.out:
        Path(args.out).write_text(text, encoding='utf-8')
        rated = sum(len(b['scores']) for b in blocks)
        print(json.dumps({'raters': len(blocks), 'rows_rated': rated,
                          'of': len(order), 'out': args.out}, indent=2))
    else:
        print(text)


if __name__ == '__main__':
    main()
