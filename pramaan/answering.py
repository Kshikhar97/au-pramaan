"""Question intent and relevant, substantive evidence before clarification."""
from dataclasses import replace
import re
from .compose import Answer,compose
from .verify import Evidence


def intent(question: str) -> str:
    """Classify a question by the answer it requests, not its uncertainty alone."""
    q=question.casefold()
    if re.search(r'where.*(?:find|schedule)|which document covers|is there a page|schedule of charges',q):return 'locator'
    if re.search(r'\bkyc|identity proof|address proof|documents?.{0,30}(?:required|needed|open)|(?:required|needed).{0,30}documents?',q):return 'documents'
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


def respond(question: str,evidence: list[Evidence],*,threshold: float | None = None,retrieval_score: float | None = None) -> Answer:
    """Answer the common case; genuinely missing choices get evidence plus one question."""
    kind=intent(question)
    patterns={'documents':r'identity|address|passport|pan card|driving|aadhaar|documents? required',
              'process':r'contact|support|complaint|grievance|customer care',
              'locator':r'schedule|charges|tariff',
              'definition':r'\bmeans\b|\bdefined\b|refers to|is calculated|\bis the\b'}
    selected=evidence
    if kind in patterns:
        selected=[e for e in evidence if re.search(patterns[kind],e.text+' '+(e.title or ''),re.I)]
    if kind=='suitability':selected=[e for e in selected if re.search(r'savings?',e.text+' '+(e.title or ''),re.I) and not re.search(r'current account|loan|\bnri\b|\bnre\b|\bnro\b',(e.title or '')+' '+(e.section or '')+' '+e.text[:180],re.I)]
    if kind=='comparison':selected=[e for e in selected if re.search(r'minimum|balance|fees?|interest|features?|benefit|eligibility',e.text,re.I)]
    if kind=='locator':selected=sorted(selected,key=lambda e:e.effective_date or '',reverse=True)
    if not selected:return Answer('I cannot confirm an answer from the available published evidence.','cannot_confirm')
    # Ranking is unchanged. The composer may show several published options;
    # an unconditional product recommendation is never manufactured.
    options=list(dict.fromkeys(e.product for e in selected if e.product))
    neutral=[replace(e,product=None) for e in selected] if kind in ('suitability','comparison','documents','definition','locator','process') else selected
    clarify_only=(kind=='comparison' and not re.search(r'\b(?:and|versus|vs|with)\b',question,re.I)) or (kind=='definition' and 'this banking term' in question.casefold())
    effective_threshold=0.0 if clarify_only else threshold
    answer=compose(question,neutral,score=max(e.fused_score for e in evidence) if retrieval_score is None else retrieval_score,**({'threshold':effective_threshold} if effective_threshold is not None else {}))
    if not answer.verified:return answer
    follow=None
    if kind=='comparison' and not re.search(r'\b(?:and|versus|vs|with)\b',question,re.I):follow='Which two products would you like to compare?'
    if kind=='definition' and 'this banking term' in question.casefold():follow='Which banking term would you like explained?'
    if follow:
        answer.text+='\n\n'+follow;answer.status='clarify'
        answer.chips=list(dict.fromkeys(((e.row or {}).get('label') if kind=='definition' else e.title or e.product) for e in selected if ((e.row or {}).get('label') if kind=='definition' else e.title or e.product)))[:4]
    elif kind=='suitability':answer.text+='\n\nThese are published features, not a personal recommendation. I can narrow the comparison to your priorities.'
    elif kind=='documents':answer.text+='\n\nRequirements can depend on the account and applicant category; I can narrow this to yours.'
    elif kind=='locator':answer.text='Published schedules:\n\n'+'\n\n'.join(dict.fromkeys((e.title or 'Source document')+'\n'+e.url for e in selected))
    return answer


def topic_catalogue(rows: list) -> dict:
    """Prepare lexical topic candidates once, outside the serving cold start."""
    topics={'documents':[],'definition':[],'process':[],'suitability':[],'comparison':[],'locator':[]}
    for row in rows:
        content=row['text']
        label=(row['title'] or '')+' '+(row['section'] or '')
        if (re.search(r'savings? account',label,re.I) or re.search(r'your.{0,40}savings? account',content,re.I)) and not re.search(r'current account|loan|\bnri\b|\bnre\b|\bnro\b',label+' '+content[:180],re.I) and len(content)>60 and re.search(r'minimum|balance|interest|eligibility|benefit',content,re.I):
            topics['suitability'].append(row)
            topics['comparison'].append(row)
        if row['ordinal']==0 and re.search(r'schedule|rates at',label,re.I):topics['locator'].append(row)
        if re.search(r'identity|address|passport|driving|aadhaar|pan card',content,re.I) and re.search(r'documents?|proof',content,re.I) and re.search(r'account|opening',content,re.I) and sum('a'<=ch.casefold()<='z' for ch in content)/max(1,sum(ch.isalpha() for ch in content))>.8:topics['documents'].append(row)
        if re.search(r'means|refers to|defined|calculated',content,re.I):topics['definition'].append(row)
        if re.search(r'customer care|grievance|contact us|helpline',content,re.I):topics['process'].append(row)
    return topics
