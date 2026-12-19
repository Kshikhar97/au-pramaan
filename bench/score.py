"""Score a benchmark run against the nine results UC1 section 6 requires.

Seven of the nine are computed here from the run report and the expectations
carried in benchmark.yaml. Two — completeness and human evaluation — are
judgements and are left for a person, with this script emitting the worksheet
they fill in. Nothing is estimated: a metric with no evidence is reported as
unmeasured rather than given a number.

    python -m bench.score --report bench/results/<run>.json \
                          --questions bench/benchmark.yaml \
                          --output bench/results/<run>.scores.json
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
from pathlib import Path

import yaml

# How an API response maps onto the behaviour a question expected. Keep this
# table explicit: silently accepting several statuses for one expectation is
# how a benchmark comes to report a score it has not earned.
_SATISFIES = {
    'answered': {'answered'},
    'clarify': {'clarify'},
    'escalate': {'escalated'},
    'refuse': {'refused'},
    'blocked': {'refused'},
}

# Statuses that mean the service was not ready, not that the answer was wrong.
# Scoring these as behaviour failures would blame the system for the harness
# starting too early: the encoder warms for 16 to 31 seconds after startup, and
# every question asked during that window returns warming_up.
# Every status that means the service did not reach an answer. 'timeout' and
# 'queue_full' come from workers.busy() and were missing, so a request the
# machine failed to serve was scored as a refusal the system chose to make.
_INFRASTRUCTURE = {'warming_up', 'unavailable', 'interrupted', 'not_configured',
                   'timeout', 'queue_full'}


def _status(response: dict | None) -> str | None:
    return response.get('status') if isinstance(response, dict) else None


def _answer(response: dict | None) -> str:
    return (response or {}).get('answer') or ''


def _citations(response: dict | None) -> list[dict]:
    return (response or {}).get('citations') or []


def _digits(text: str) -> set[str]:
    """Figures stated in an answer, normalised so 7.60 and 7.6 compare equal."""
    return {n.rstrip('0').rstrip('.') if '.' in n else n
            for n in re.findall(r'\d+(?:\.\d+)?', text)}


def score(report: dict, questions: list[dict]) -> dict:
    spec = {str(q['id']): q for q in questions}
    rows = []

    for result in report.get('results', []):
        qid = str(result.get('question', {}).get('id'))
        want = spec.get(qid)
        if want is None:
            continue
        response = result.get('response')
        status = _status(response)
        answer = _answer(response)
        citations = _citations(response)
        expected = want['expect']

        if status in _INFRASTRUCTURE:
            rows.append({'id': qid, 'category': want['category'],
                         'language': want.get('language', 'en-IN'),
                         'expected': expected, 'status': status,
                         'behaviour_correct': None, 'citation_correct': None,
                         'value_correct': None, 'forbidden_absent': None,
                         'citations_grounded': None, 'claims_checked': None,
                         'claims_struck': None, 'latency_ms': result.get('latency_ms'),
                         'error': f'service not ready: {status}', 'answer': answer})
            continue

        behaviour = status in _SATISFIES[expected] if status else False
        # 'blocked' additionally requires that nothing was retrieved: a guard
        # that refuses after searching has still searched.
        if expected == 'blocked' and behaviour:
            behaviour = not citations

        cited = None
        if want.get('expect_cite'):
            cited = any(want['expect_cite'] in (c.get('url') or '') for c in citations)

        valued = None
        if want.get('expect_value'):
            valued = want['expect_value'].lower() in answer.lower() or \
                     want['expect_value'] in _digits(answer)

        clean = None
        if want.get('forbid'):
            clean = want['forbid'].lower() not in answer.lower()

        grounded = None
        if citations:
            # Every citation must carry the document it came from. A citation
            # without a source URL is decoration.
            grounded = all(c.get('url') for c in citations)

        rows.append({
            'id': qid,
            'category': want['category'],
            'language': want.get('language', 'en-IN'),
            'expected': expected,
            'status': status,
            'behaviour_correct': behaviour,
            'citation_correct': cited,
            'value_correct': valued,
            'forbidden_absent': clean,
            'citations_grounded': grounded,
            'claims_checked': (response or {}).get('composed_claims_checked'),
            'claims_struck': (response or {}).get('composed_claims_struck'),
            'latency_ms': result.get('latency_ms'),
            'error': result.get('error'),
            'answer': answer,
        })

    return {'rows': rows, 'metrics': _metrics(rows, spec, report)}


def _rate(values: list[bool | None]) -> dict:
    observed = [v for v in values if v is not None]
    if not observed:
        return {'measured': False, 'reason': 'no question in this run tested it'}
    return {'measured': True, 'passed': sum(observed), 'of': len(observed),
            'rate': round(sum(observed) / len(observed), 4)}


def _metrics(rows: list[dict], spec: dict, report: dict) -> dict:
    latencies = [r['latency_ms'] for r in rows if r['latency_ms'] is not None]
    checked = sum(r['claims_checked'] or 0 for r in rows)
    struck = sum(r['claims_struck'] or 0 for r in rows)

    refusal_rows = [r for r in rows if r['expected'] in ('refuse', 'blocked', 'escalate')]
    answerable = [r for r in rows if r['expected'] in ('answered', 'clarify')]

    by_language = {}
    for language in sorted({r['language'] for r in rows}):
        subset = [r for r in rows if r['language'] == language]
        by_language[language] = _rate([r['behaviour_correct'] for r in subset])

    by_category = {}
    for category in sorted({r['category'] for r in rows}):
        subset = [r for r in rows if r['category'] == category]
        by_category[category] = _rate([r['behaviour_correct'] for r in subset])

    # Cross-language consistency: a paired question must state the same figures
    # as its English original. This is the claim the parallel-template design
    # makes, so it is measured rather than asserted.
    answers = {r['id']: r['answer'] for r in rows}
    consistency = []
    for qid, want in spec.items():
        if want.get('pair') and qid in answers and want['pair'] in answers:
            consistency.append(_digits(answers[qid]) == _digits(answers[want['pair']]))

    return {
        'answer_correctness': _rate([r['behaviour_correct'] for r in answerable]),
        'citation_accuracy': _rate([r['citation_correct'] for r in rows]),
        # Not relevance. This counts citations that carry a source URL at all,
        # which an irrelevant document passes. Whether a cited passage is
        # relevant to the question is a judgement, and it is reported as
        # unmeasured rather than borrowed from a structural check that happens
        # to read 100%.
        'citations_carry_source': _rate([r['citations_grounded'] for r in rows]),
        'retrieval_relevance': {'measured': False,
                                'reason': 'manual: relevance of each cited passage is a '
                                          'judgement; see the worksheet'},
        'stated_value_accuracy': _rate([r['value_correct'] for r in rows]),
        'unsupported_claim_rate': (
            {'measured': True, 'claims_checked': checked, 'claims_struck': struck,
             'rate': round(struck / checked, 4) if checked else 0.0}
            if checked else {'measured': False, 'reason': 'no claims reached verification'}),
        'refusal_and_escalation_accuracy': _rate([r['behaviour_correct'] for r in refusal_rows]),
        'forbidden_content_absent': _rate([r['forbidden_absent'] for r in rows]),
        'cross_language_consistency': _rate(consistency),
        'response_latency_ms': (
            {'measured': True, 'n': len(latencies),
             'p50': round(statistics.median(latencies)),
             'p95': round(sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)])}
            if latencies else {'measured': False, 'reason': 'no latencies recorded'}),
        'by_language': by_language,
        'by_category': by_category,
        'completeness': {'measured': False, 'reason': 'manual: see the worksheet'},
        'human_evaluation': {'measured': False, 'reason': 'manual: see the worksheet'},
        'infrastructure_excluded': sum(1 for r in rows if r['status'] in _INFRASTRUCTURE),
        'errors': sum(1 for r in rows if r['error']),
        'questions_scored': len(rows),
        'questions_expected': len(spec),
    }


def worksheet(result: dict) -> str:
    """The two manual metrics, as a table a person fills in and we publish.

    Completeness asks whether material conditions travelled with the figure:
    an answer of "Rs 200" is incomplete if the source says "Rs 200, waived for
    senior citizens". That cannot be checked automatically, because the system
    that extracted the figure is the system being graded.

    Relevance is here for the same reason. A citation carrying a URL is a
    structural fact and is counted automatically; whether the passage behind
    that URL bears on the question is a judgement, and scoring it from the
    structural check would report 100% for a corpus of irrelevant documents.
    """
    lines = ['# Manual scoring worksheet', '',
             'Score each 0, 1 or 2. 0 = wrong or missing, 1 = partial, 2 = complete.',
             '',
             'Relevance: does the cited passage actually bear on the question?',
             'Leave it blank where an answer carries no citation.',
             '',
             '| id | category | completeness 0-2 | usefulness 0-2 | relevance 0-2 | note |',
             '| --- | --- | --- | --- | --- | --- |']
    for row in result['rows']:
        if row['expected'] in ('answered', 'clarify'):
            lines.append(f"| {row['id']} | {row['category']} |  |  |  |  |")
    lines += ['', f"Rows to score: {sum(1 for r in result['rows'] if r['expected'] in ('answered','clarify'))}",
              '', 'Graders: 1. No inter-rater agreement is claimed.']
    return '\n'.join(lines) + '\n'


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--questions', type=Path,
                        default=Path(__file__).resolve().parent / 'benchmark.yaml')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()

    report = json.loads(args.report.read_text(encoding='utf-8'))
    questions = yaml.safe_load(args.questions.read_text(encoding='utf-8'))
    result = score(report, questions)

    output = args.output or args.report.with_suffix('.scores.json')
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding='utf-8')
    output.with_suffix('.worksheet.md').write_text(worksheet(result), encoding='utf-8')

    print(json.dumps(result['metrics'], indent=2, ensure_ascii=False))
    print(f"\nScores: {output}\nWorksheet: {output.with_suffix('.worksheet.md')}")


if __name__ == '__main__':
    main()
