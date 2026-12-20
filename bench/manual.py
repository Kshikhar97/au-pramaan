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
RATER = re.compile(r'^#\s*Ratings by:\s*(.+?)\s*$', re.I)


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


def parse_raters(text: str) -> dict[str, list[dict]]:
    """Split a file of pasted-together rating blocks by who wrote each one.

    Each block the rating page produces opens with "# Ratings by: <name>".
    Several people's blocks concatenated into one file stay separable, which is
    what makes agreement between them measurable rather than averaged away.
    A file with no such heading is one unnamed grader.
    """
    blocks, name = {}, None
    for line in text.splitlines():
        heading = RATER.match(line.strip())
        if heading:
            name = heading.group(1)
            blocks.setdefault(name, [])
            continue
        blocks.setdefault(name or '(unnamed)', []).extend(parse(line))
    return {who: rows for who, rows in blocks.items() if rows}


def agreement(by_rater: dict[str, list[dict]]) -> dict:
    """How often raters who judged the same thing said the same thing.

    Exact and within-one are both reported. Two people scoring 1 and 2 have not
    disagreed in any way that matters; scoring 0 and 2 have.
    """
    if len(by_rater) < 2:
        return {'measured': False,
                'reason': 'needs two or more raters who scored the same rows'}
    judgements: dict[tuple, list[int]] = {}
    for rows in by_rater.values():
        for row in rows:
            for axis, score in row['scores'].items():
                if score is not None:
                    judgements.setdefault((row['id'], axis), []).append(score)
    shared = {key: scores for key, scores in judgements.items() if len(scores) > 1}
    if not shared:
        return {'measured': False, 'reason': 'no row and axis was scored by more than one rater'}
    exact = sum(1 for scores in shared.values() if len(set(scores)) == 1)
    close = sum(1 for scores in shared.values() if max(scores) - min(scores) <= 1)
    return {'measured': True, 'compared': len(shared),
            'exact': exact, 'exact_rate': round(exact / len(shared), 2),
            'within_one': close, 'within_one_rate': round(close / len(shared), 2),
            'raters': sorted(by_rater)}


def _axis(rows: list[dict], axis: str, total: int) -> dict:
    """`total` is how many answers could have been scored, not how many were.

    When raters submit their own blocks, the rows that reach here are only the
    ones somebody touched, so counting them would make the denominator equal the
    numerator and report every partial set as complete coverage.
    """
    scored = [r['scores'][axis] for r in rows if r['scores'][axis] is not None]
    if not scored:
        return {'measured': False,
                'reason': f'manual: no row was scored for {axis}'}
    # Two different counts, which several raters pull apart. Three people
    # scoring the same answer make three judgements of one answer, so reporting
    # the judgement count against the packet size printed "68 of 44".
    answers = {r['id'] for r in rows if r['scores'][axis] is not None}
    return {'measured': True, 'measures': MEASURES[axis],
            'scored': len(answers), 'of': total, 'judgements': len(scored),
            'mean': round(statistics.mean(scored), 2),
            'mean_is_over': 'every judgement, so a more-rated answer counts more than once',
            'full_marks': sum(1 for s in scored if s == 2),
            'zero': sum(1 for s in scored if s == 0),
            'graders': 1, 'inter_rater_agreement': None}


GRADERS = {
    'human': ('', 'one person, scoring each answer against the passage printed beside it'),
    'automated': ('automated_', 'a language-model agent, not a person; this is an automated '
                  'faithfulness pass and is not human evaluation. The agent that scored this '
                  'also helped build the system it is scoring.'),
}


def metrics(rows: list[dict], grader: str = 'human', total: int | None = None) -> dict:
    if not rows:
        raise NothingScored('the packet has no scores table')
    if all(v is None for r in rows for v in r['scores'].values()):
        raise NothingScored('no row has been scored; the table is still empty')
    prefix, who = GRADERS[grader]
    total = len(rows) if total is None else total
    result = {prefix + METRIC_OF[axis]: _axis(rows, axis, total) for axis in AXES}
    for key in result:
        result[key]['graded_by'] = who
    # Only a person produces human evaluation. An automated pass is reported
    # under its own names and leaves this unmeasured, so a number cannot drift
    # into the required result by being in the same file as it.
    result['human_evaluation'] = {'measured': False,
                                  'reason': 'manual: scored by ' + who} if grader == 'automated' else {
        'measured': any(result[prefix + METRIC_OF[a]]['measured'] for a in AXES),
        'rows_in_packet': total,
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
    parser.add_argument('--ratings', type=Path, nargs='*', default=[],
                        help='rating blocks returned by independent raters')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--grader', choices=tuple(GRADERS), default='human',
                        help="who scored it; 'automated' is not human evaluation")
    args = parser.parse_args()

    if args.ratings:
        text = '\n'.join(path.read_text(encoding='utf-8') for path in args.ratings)
        by_rater = parse_raters(text)
        rows = [row for rated in by_rater.values() for row in rated]
        # The packet decides the denominator. A rating block holds only the rows
        # a rater filled in, so counting those would report eight of eight.
        result = metrics(rows, args.grader,
                         total=len(parse(args.packet.read_text(encoding='utf-8'))))
        result['human_evaluation']['graders'] = sorted(by_rater)
        result['human_evaluation']['rows_rated_by_anyone'] = len({r['id'] for r in rows})
        result['human_evaluation']['inter_rater_agreement'] = agreement(by_rater)
        result['human_evaluation']['selection'] = (
            'independent raters, none of whom built the system; each scored what they '
            'had time for and partial sets are reported as partial')
    else:
        rows = parse(args.packet.read_text(encoding='utf-8'))
        result = metrics(rows, args.grader)
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if args.output:
        args.output.write_text(text + '\n', encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
