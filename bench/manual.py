"""Read a scored packet back, and report only what a person actually scored.

The automatic metrics and the judged ones belong in the same report, or the
judged ones quietly become a separate document nobody reads. This parses the
scores table from a filled packet and emits the three judged metrics in the
shape `score.py` uses.

It never extrapolates. Thirty-one rows scored of forty-four is reported as
thirty-one of forty-four, not as a rate over the whole benchmark, because a
mean over the rows someone had time for is a mean over the rows someone had
time for.

    python -m bench.manual --packet bench/results/<run>.packet.md
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
from pathlib import Path

AXES = ('faithfulness', 'completeness', 'usefulness', 'relevance')
METRIC_OF = {'faithfulness': 'faithfulness_to_cited_evidence',
             'completeness': 'completeness',
             'usefulness': 'human_usefulness',
             'relevance': 'retrieval_relevance'}
# Each metric states what it measured. The last time a metric in this project
# carried a name broader than its implementation, it reported 100% on a check
# that only tested whether a URL was present.
MEASURES = {
    'faithfulness': 'whether the answer represented the passage it cited truthfully; '
                    'not whether that passage states AU\'s current published figure',
    'completeness': 'whether the conditions governing a figure travelled with it, '
                    'and whether every requested part was answered',
    'usefulness': 'whether a customer could act on the answer without opening the source',
    'relevance': 'whether the cited passage bears on the question asked',
}
ROW = re.compile(r'^\|\s*([\w-]+)\s*\|([^|]*)\|(.*)\|\s*$')


class NothingScored(ValueError):
    """Raised rather than reporting an empty table as a measured result."""


def parse(text: str) -> list[dict]:
    """Rows of the scores table, with blank cells left as None."""
    rows = []
    for line in text.splitlines():
        match = ROW.match(line.strip())
        if not match:
            continue
        qid, category, rest = match.group(1), match.group(2).strip(), match.group(3)
        if qid in ('id', '---') or set(category) <= {'-'}:
            continue
        cells = [c.strip() for c in rest.split('|')]
        if len(cells) < len(AXES):
            continue
        scores = {}
        for axis, cell in zip(AXES, cells):
            if cell == '':
                scores[axis] = None
            elif cell in ('0', '1', '2'):
                scores[axis] = int(cell)
            else:
                raise ValueError(f'{qid}: {axis} is {cell!r}; scores are 0, 1 or 2 or blank')
        rows.append({'id': qid, 'category': category, 'scores': scores,
                     'note': cells[len(AXES)].strip() if len(cells) > len(AXES) else ''})
    return rows


def _axis(rows: list[dict], axis: str) -> dict:
    scored = [r['scores'][axis] for r in rows if r['scores'][axis] is not None]
    if not scored:
        return {'measured': False,
                'reason': f'manual: no row was scored for {axis}'}
    return {'measured': True, 'measures': MEASURES[axis],
            'scored': len(scored), 'of': len(rows),
            'mean': round(statistics.mean(scored), 2),
            'full_marks': sum(1 for s in scored if s == 2),
            'zero': sum(1 for s in scored if s == 0),
            'graders': 1, 'inter_rater_agreement': None}


GRADERS = {
    'human': ('', 'one person, scoring each answer against the passage printed beside it'),
    'automated': ('automated_', 'a language-model agent, not a person; this is an automated '
                  'faithfulness pass and is not human evaluation. The agent that scored this '
                  'also helped build the system it is scoring.'),
}


def metrics(rows: list[dict], grader: str = 'human') -> dict:
    if not rows:
        raise NothingScored('the packet has no scores table')
    if all(v is None for r in rows for v in r['scores'].values()):
        raise NothingScored('no row has been scored; the table is still empty')
    prefix, who = GRADERS[grader]
    result = {prefix + METRIC_OF[axis]: _axis(rows, axis) for axis in AXES}
    for key in result:
        result[key]['graded_by'] = who
    # Only a person produces human evaluation. An automated pass is reported
    # under its own names and leaves this unmeasured, so a number cannot drift
    # into the required result by being in the same file as it.
    result['human_evaluation'] = {'measured': False,
                                  'reason': 'manual: scored by ' + who} if grader == 'automated' else {
        'measured': any(result[prefix + METRIC_OF[a]]['measured'] for a in AXES),
        'rows_in_packet': len(rows),
        'axes': {a: result[prefix + METRIC_OF[a]].get('scored', 0) for a in AXES},
        'graders': 1,
        'inter_rater_agreement': None,
        'selection': 'every answerable question in the run; none sampled or set aside',
        'establishes': 'faithfulness to cited evidence, judged against the passage in '
                       'the packet; not ground truth against AU\'s live publications',
    }
    worst = sorted((r for r in rows if any(v == 0 for v in r['scores'].values() if v is not None)),
                   key=lambda r: r['id'])
    result['human_evaluation']['rows_scoring_zero_on_any_axis'] = [r['id'] for r in worst]
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--packet', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--grader', choices=tuple(GRADERS), default='human',
                        help="who scored it; 'automated' is not human evaluation")
    args = parser.parse_args()

    rows = parse(args.packet.read_text(encoding='utf-8'))
    result = metrics(rows, args.grader)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(text + '\n', encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
