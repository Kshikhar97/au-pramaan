"""Fixture-first extractive composition and a bounded verification retry.

This module imports neither retrieval nor the index and performs no I/O.
"""
from __future__ import annotations
from collections.abc import Callable
from dataclasses import dataclass,field
from datetime import date
from .arbitrate import Candidate,arbitrate
from .verify import Evidence,Claim,verify

# Phase 2 observed boundary: OOC 0.0266, concrete in-domain 0.03062.
# This calibration applies to the measured retrieval configuration, not all RRF
# variant counts or a probabilistic interpretation of the score.
REFUSAL_THRESHOLD=0.0286


@dataclass
class Answer:
    """An indivisible verified answer, clarification, or honest refusal."""
    text: str
    status: str
    citations: list[dict] = field(default_factory=list)
    verified: bool = False
    attempts: int = 0
    verification_failures: list[dict] = field(default_factory=list)
    chips: list[str] = field(default_factory=list)
    claims_checked: int = 0
    claims_struck: int = 0
    facts: list = field(default_factory=list)


def _citation(e: Evidence) -> dict:
    return dict(url=e.url,section=e.section,effective_date=e.effective_date,
                last_checked=e.last_checked,title=e.title,document=e.title,quote=e.text,confidence=e.extraction_confidence,chunk_id=e.chunk_id,row=e.row)


def _draft(question: str,evidence: list[Evidence],forbidden: list[str]) -> list:
    from .statements import draft
    return draft(question,evidence,forbidden)


def compose(question: str,evidence: list[Evidence],*,product: str | None = None,
            product_dependent: bool = False,score: float | None = None,threshold: float = REFUSAL_THRESHOLD,
            recompose: Callable = _draft) -> Answer:
    """Render only registered, exactly verified typed facts with one bounded retry."""
    from .statements import Fact,render
    from .verify import verify_facts
    from .answering import intent
    kind=intent(question)
    if kind=='comparison':
        return Answer('Please name the two AU products you want to compare. I can then compare their published features and fees.', 'clarify')
    if kind=='definition' and 'this banking term' in question.casefold():
        return Answer('Please tell me the banking term you want explained. I can then show its published meaning and source.', 'clarify')
    if not evidence or (max(e.fused_score for e in evidence) if score is None else score)<threshold:
        return Answer('I cannot confirm an answer from the published evidence. Please ask about a supported banking topic.', 'refused')
    selected=[e for e in evidence if product is None or e.product==product]
    forbidden=[];failures=[];checked=struck=0
    for attempt in range(1,3):
        facts=recompose(question,selected,forbidden)
        check=verify_facts(facts,selected)
        checked+=len(facts);struck+=len(check.unmatched)
        if check.passed:
            used=[]
            for fact in facts:
                source=next(e for e in selected if e.url==fact.url and e.section==fact.section and e.chunk_id==fact.chunk_id)
                if source not in used:used.append(source)
            if len({f.fields.get('amount') for f in facts if isinstance(f,Fact) and f.kind=='replacement'})>1 and not all(e.live is True for e in used):
                return Answer('I cannot confirm which conflicting documents are live. Please check the official page: '+used[0].url,'cannot_confirm')
            text,status=render(facts,used,question)
            answer=Answer(text,status,[_citation(e) for e in used],True,attempt,failures,claims_checked=checked,claims_struck=struck)
            answer.facts=facts
            return answer
        forbidden=check.unmatched
        failures.append({'attempt':attempt,'unmatched':check.unmatched or ['No registered fact structure for this question']})
    official=selected[0].url if selected else 'https://www.au.bank.in'
    return Answer('I cannot confirm this from the supported structured evidence. Please check the official page: '+official,'cannot_confirm',attempts=2,verification_failures=failures,claims_checked=checked,claims_struck=struck)
