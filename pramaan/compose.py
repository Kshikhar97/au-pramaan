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


def _citation(e: Evidence) -> dict:
    return dict(url=e.url,section=e.section,effective_date=e.effective_date,
                last_checked=e.last_checked,title=e.title,quote=e.text,chunk_id=e.chunk_id,row=e.row)


def _draft(question: str,evidence: list[Evidence],forbidden: list[str]) -> list[Claim]:
    return [Claim(e.text,e.url,e.section) for e in evidence if e.text not in forbidden]


def compose(question: str,evidence: list[Evidence],*,product: str | None = None,
            product_dependent: bool = False,score: float | None = None,threshold: float = REFUSAL_THRESHOLD,
            recompose: Callable[[str,list[Evidence],list[str]],list[Claim]] = _draft) -> Answer:
    """Compose supplied evidence with scoped arbitration and at most one retry.

    Callers must supply product/subject/value metadata for like-for-like conflict
    comparison. Missing identifiers never imply that different products conflict.
    An injected composer receives forbidden claims after a failed first draft.
    """
    if not evidence or (max(e.fused_score for e in evidence) if score is None else score)<threshold:
        return Answer('I cannot confirm an answer from the published evidence.','refused')
    products={e.product for e in evidence if e.product}
    needs_clarification=product is None and (product_dependent or len(products)>1)
    selected=[e for e in evidence if product is None or e.product==product]
    if not selected:
        return Answer('I cannot confirm an answer for that product.','refused')
    groups={};unscoped=[]
    for e in selected:
        if e.product and e.subject and e.section and e.value is not None:
            groups.setdefault((e.product,e.subject),[]).append(e)
        else: unscoped.append(e)
    ordered=list(unscoped);conflicts=[]
    for members in groups.values():
        candidates=[Candidate(i,e.url,date.fromisoformat(e.effective_date) if e.effective_date else None,
                              section=e.section,value=e.value,subject=e.subject) for i,e in enumerate(members)]
        ruling=arbitrate(candidates)
        ordered.extend(members[c.document_id] for c in ruling.ranked)
        if ruling.conflicts:
            if not all(e.live is True for e in members):
                return Answer('I cannot confirm which conflicting documents are live. Please check the official page: '+members[0].url,'cannot_confirm')
            conflicts.append((members[ruling.winner.document_id],members))
    forbidden=[];failures=[];checked=struck=0
    for attempt in range(1,3):
        claims=recompose(question,ordered,forbidden)
        check=verify(claims,ordered,question)
        checked+=len(claims);struck+=len(check.unmatched)
        # A retry cannot escape checking by returning an empty draft, dropping
        # conflicting sources, or asserting a figure from a different section.
        required={(e.url,e.section,e.text) for _,members in conflicts for e in members}
        present={(c.url,c.section,c.text) for c in claims}
        if claims and check.passed and required<=present:
            used=[]
            for claim in claims:
                matches=[e for e in ordered if e.url==claim.url and e.section==claim.section and e.text==claim.text]
                if not matches: break
                used.append((claim,matches[0]))
            else:
                lines=[]
                for winner,members in conflicts:
                    current='The most recent dated source states' if winner.effective_date else 'The preferred source states; its effective date is unknown'
                    lines.append(current+': '+winner.text)
                    lines.append('Other live AU documents state a different figure:')
                    lines.extend((e.title or e.url)+' (effective '+(e.effective_date or 'unknown')+'): '+e.text for e in members if e is not winner and e.value!=winner.value)
                if not conflicts: lines=list(dict.fromkeys(claim.text for claim,_ in used))
                # Metadata comes only from the evidence object, never the model.
                text='\n\n'.join(lines)
                if needs_clarification: text+='\n\nWhich product or card variant do you hold?'
                return Answer(text,'clarify' if needs_clarification else 'answered',[_citation(e) for _,e in used],True,attempt,failures,claims_checked=checked,claims_struck=struck)
        forbidden=check.unmatched or [c.text for c in claims]
        failures.append({'attempt':attempt,'unmatched':forbidden})
    official=selected[0].url
    return Answer('I cannot confirm the current answer. Please check the official page: '+official,'cannot_confirm',attempts=2,verification_failures=failures,claims_checked=checked,claims_struck=struck)
