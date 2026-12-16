"""Question intent and relevant, substantive evidence before clarification."""
from dataclasses import replace
import re
from .compose import Answer,compose
from .verify import Evidence


def intent(question: str) -> str:
    """Classify a question by the answer it requests, not its uncertainty alone."""
    q=question.casefold()
    if re.search(r'where.*(?:find|schedule)|which document covers|is there a page|schedule of charges',q):return 'locator'
    if re.search(r'\bdocument|\bkyc|identity proof|address proof',q):return 'documents'
    if 'suitable' in q:return 'suitability'
    if 'compare' in q:return 'comparison'
    if re.search(r'unable|stuck|not working|cannot complete|complaint|dispute',q):return 'process'
    if re.search(r'explain|what (?:is|does).*mean|definition',q):return 'definition'
    return 'information'


def retrieval_question(question: str) -> str:
    """Expand only the requested task; preserve the original question for verification."""
    kind=intent(question)
    if kind=='documents':return question+' KYC identity address proof account opening'
    if kind=='suitability':return 'savings account features minimum balance eligibility'
    if kind=='process':return 'contact customer support complaint grievance assistance'
    if kind=='definition':return re.sub(r'\bexplain\b|in simple language|this banking term','',question,flags=re.I).strip()+' definition means'
    return question


def respond(question: str,evidence: list[Evidence],*,threshold: float | None = None) -> Answer:
    """Answer the common case; genuinely missing choices get evidence plus one question."""
    kind=intent(question)
    patterns={'documents':r'kyc|identity|address proof|documents? required|passport|pan card',
              'process':r'contact|support|complaint|grievance|customer care',
              'locator':r'schedule|charges|tariff',
              'definition':r'\bmeans\b|\bdefined\b|refers to|definition|glossary'}
    selected=evidence
    if kind in patterns:
        selected=[e for e in evidence if re.search(patterns[kind],e.text+' '+(e.title or ''),re.I)]
    if not selected:return Answer('I cannot confirm an answer from the available published evidence.','cannot_confirm')
    # Ranking is unchanged. The composer may show several published options;
    # an unconditional product recommendation is never manufactured.
    options=list(dict.fromkeys(e.product for e in selected if e.product))
    neutral=[replace(e,product=None) for e in selected] if kind in ('suitability','comparison','documents','definition','locator','process') else selected
    answer=compose(question,neutral,**({'threshold':threshold} if threshold is not None else {}))
    if not answer.verified:return answer
    follow=None
    if kind=='comparison' and not re.search(r'\b(?:and|versus|vs|with)\b',question,re.I):follow='Which two products would you like to compare?'
    if kind=='definition' and 'this banking term' in question.casefold():follow='Which banking term would you like explained?'
    if follow:
        answer.text+='\n\n'+follow;answer.status='clarify'
    elif kind=='suitability':answer.text+='\n\nThese are published features, not a personal recommendation. I can narrow the comparison to your priorities.'
    elif kind=='documents':answer.text+='\n\nRequirements can depend on the account and applicant category; I can narrow this to yours.'
    elif kind=='locator':answer.text+='\n\nPublished documents:\n'+'\n'.join(dict.fromkeys(e.url for e in selected))
    return answer
