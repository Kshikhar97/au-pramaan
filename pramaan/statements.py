"""Closed, source-bound fact types and deterministic customer-facing sentences.

No arbitrary passage can be rendered. Every supported fact is independently
re-derived by the verifier from the cited evidence, including its scope.
"""
from dataclasses import dataclass
import re
from .verify import Evidence,normalize

@dataclass(frozen=True)
class Fact:
    """A typed statement with exact fields and one source/section binding."""
    kind: str
    fields: dict[str,str]
    url: str
    section: str | None
    chunk_id: int | None = None

def extract(e: Evidence) -> list[Fact]:
    """Recognize only explicit supported source structures; never infer products."""
    text=' '.join(e.text.split());context=(e.section or '')+' '+text
    facts=[]
    def contains(value: str) -> bool:
        return bool(value) and ' '+normalize(value)+' ' in ' '+normalize(e.text)+' '
    def add(kind: str,**fields: str) -> None:
        facts.append(Fact(kind,fields,e.url,e.section,e.chunk_id))
    row=e.row or {};scope=row.get('table_context') or ''
    entry=row.get('catalogue_entry')
    if entry:
        from .profile import category_of
        if e.text==entry['name'] and category_of(entry['name'],entry['page_url'])==entry['category']:
            add('catalogue_product',product=entry['name'],category=entry['category'],page_url=entry['page_url'])
    if 'fixed deposit' in scope.casefold() and contains(scope) and contains(row.get('label','')) and not re.search(r'non.callable',scope,re.I):
        limit=re.search(r'less than\s+(?:INR\s*)?([\d.]+)\s*Crore',scope,re.I)
        audience='senior citizens' if re.search(r'^2\.\s*Senior Citizen',scope,re.I) else 'regular customers' if re.search(r'^1\.a\)',scope,re.I) else None
        for cell in row.get('cells',[]):
            if audience and limit and contains(cell['value']) and contains(cell.get('column') or '') and re.fullmatch(r'Interest Rates \(per annum\)',cell.get('column') or '',re.I) and re.fullmatch(r'\d+(?:\.\d+)?%',cell['value']):
                add('fd_rate',product='Fixed Deposit',audience=audience,tenure=row['label'],rate=cell['value'],scope=scope,deposit_limit=limit[1]+' crore',effective_date=e.effective_date or '')
    if re.search(r'debit card|credit card',context,re.I):
        card='debit' if re.search(r'debit card',context,re.I) else 'credit'
        product=(e.section or '').split('>')[0].strip()
        if not product or len(product)>100:product=card+' card'
        # Prefer a column-bound replacement cell, never another fee on the row.
        cells=(e.row or {}).get('cells',[])
        values=[v['value'] for v in cells if re.search(r'replacement',v.get('column') or '',re.I) and contains(v['value']) and contains(v['column'])]
        if values:
            for value in values:
                match=re.search(r'(?:Rs\.?\s*|INR\s*|₹\s*)([\d,]+(?:\.\d+)?)(.*)',value,re.I) or re.fullmatch(r'([\d,]+(?:\.\d+)?)(.*)',value,re.I)
                if match:add('replacement',product=product,card=card,amount=match[1].replace(',',''),conditions=match[2].strip())
        else:
            for line in e.text.splitlines():
                match=re.search(r'(?:replacement|reissuance)[^\n\d₹]{0,100}?(?:Rs\.?|INR|₹)\s*([\d,]+(?:\.\d+)?)(.*)',line,re.I)
                if match:add('replacement',product=product,card=card,amount=match[1].replace(',',''),conditions=match[2].strip())
    if re.search(r'Pradhan Mantri Jan[ -]Dhan Yojana',text,re.I) and all(re.search(p,text,re.I) for p in [r'PAN\s*/\s*Form 60',r'recent photograph',r'Proof of Identity\s*&\s*Address']):
        add('opening_documents',product='Pradhan Mantri Jan-Dhan Yojana',documents='PAN/Form 60;recent photograph;proof of identity and address')
    if 'BSBD' in text and re.search(r'without imposing any requirement for maintaining a minimum balance',text,re.I):
        add('basic_balance',product='Basic Savings Bank Deposit (BSBD) Account',requirement='no minimum balance')
    if e.title and re.search(r'schedule.*charges|rates at',e.title,re.I):
        add('schedule',document=e.title,effective_date=e.effective_date or '')
    if re.search(r'customer grievance redressal policy|grievance redressal',text,re.I):
        add('grievance',subject='complaint procedure')
    label=(e.row or {}).get('label')
    if label:
        match=_DEFINES.search(text)
        if match and len(match[2])<220:add('definition',term=label,meaning=match[2].rstrip('. '))
    return facts


# The selector in answering.py treats 'defined' and 'calculated' as definitional
# signals, so passages using them are retrieved as relevant. Extraction matched
# only 'means' and 'refers to', which is why a question like "what is minimum
# balance" retrieved the right passage and then produced no fact at all.
_DEFINES=re.compile(
    r'(\b(?:means|refers to|is defined as|are defined as|shall mean|is calculated as|'
    r'is computed as|stands for))\s+(.+)',re.I)

_QUESTION_NOISE=re.compile(
    r'\b(?:what|whats|what\u2019s|is|are|does|do|the|a|an|explain|define|definition|'
    r'meaning|means|mean|in|simple|language|me|please|tell|about|banking|term)\b',re.I)


def term_asked(question: str) -> str:
    """The phrase whose meaning was asked for, stripped of question scaffolding."""
    cleaned=_QUESTION_NOISE.sub(' ',question)
    return ' '.join(cleaned.replace('?',' ').split()).strip()


def prose_definition(term: str,evidence: list[Evidence]) -> Fact | None:
    """A definition stated in prose rather than in a glossary row.

    Most definitions in a citizen charter or policy are sentences, not table
    rows, and the row-label path could never reach them. The term must appear
    in the defining sentence itself, so this cannot attach an unrelated
    definition to the question that was asked.
    """
    if len(term)<3:return None
    pattern=re.compile(r'[^.]*\b'+re.escape(term)+r'\b[^.]*',re.I)
    for e in evidence:
        for sentence in pattern.findall(e.text or ''):
            match=_DEFINES.search(sentence)
            if match and 10<len(match[2])<220:
                return Fact('definition',{'term':term,'meaning':match[2].rstrip('. ')},
                            e.url,e.section,e.chunk_id)
    return None

def draft(question: str,evidence: list[Evidence],forbidden: list[str]) -> list[Fact]:
    """Select typed facts for one known intent; absence is a coverage result."""
    from .answering import intent
    kind=intent(question)
    wanted={'suitability':'basic_balance','documents':'opening_documents','locator':'schedule','process':'grievance','definition':'definition','fd_rate':'fd_rate'}.get(kind)
    if kind=='definition' and 'this banking term' in question.casefold():return []
    if kind=='comparison':return []
    if wanted is None:
        if re.search(r'replac|reissu',question,re.I):wanted='replacement'
        else:return []
    if kind=='definition':
        found=[f for e in evidence for f in extract(e) if f.kind=='definition']
        if found:return found[:1]
        term=term_asked(question)
        prose=prose_definition(term,evidence)
        if prose:return [prose]
        # AU does not define every term it uses. Saying so, and showing where the
        # term does appear, is more use to a customer than a bare refusal — and
        # it keeps the claim honest, because we are not inventing a definition.
        for e in evidence:
            if term and re.search(r'\b'+re.escape(term)+r'\b',e.text or '',re.I):
                return [Fact('definition_absent',{'term':term},e.url,e.section,e.chunk_id)]
        return []
    result=[];seen=set()
    for e in evidence:
        for fact in extract(e):
            key=(fact.kind,tuple(sorted(fact.fields.items())),fact.url,fact.section)
            if fact.kind==wanted and key not in seen and repr(fact) not in forbidden:
                seen.add(key);result.append(fact)
    if wanted=='replacement':
        card='credit' if re.search(r'credit',question,re.I) else 'debit'
        result=[f for f in result if f.fields['card']==card]
        variant=next((v for v in ('eternity','ivy','royale','shakti','platinum') if re.search(r'\b'+v+r'\b',question,re.I)),None)
        if variant:result=[f for f in result if re.search(r'\b'+variant+r'\b',f.fields['product'],re.I)]
        dates={(e.url,e.section):e.effective_date or '' for e in evidence}
        result.sort(key=lambda f:dates[(f.url,f.section)],reverse=True)
        distinct=result[:1]
        sources={(e.url,e.section):e for e in evidence}
        # Prefer an explicitly labelled replacement column for the comparison,
        # rather than an unrelated account's prose fee with the same subject.
        rest=sorted(result[1:],key=lambda f:any('replacement' in (v.get('column') or '').casefold() for v in (sources[(f.url,f.section)].row or {}).get('cells',[])),reverse=True)
        for f in rest:
            if f.fields['amount'] not in {v.fields['amount'] for v in distinct}:distinct.append(f)
        return distinct[:2]
    if wanted=='fd_rate':
        selected=[]
        for f in result:
            if tenure_matches(f.fields['tenure'],question) and f.fields['audience'] not in {v.fields['audience'] for v in selected}:selected.append(f)
        return selected
    return result[:3] if wanted=='schedule' else result[:1]

_UNITS={'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,
        'ten':10,'eleven':11,'twelve':12,'thirteen':13,'fourteen':14,'fifteen':15,
        'sixteen':16,'seventeen':17,'eighteen':18,'nineteen':19}
_TENS={'twenty':20,'thirty':30,'forty':40,'fifty':50,'sixty':60,'seventy':70,'eighty':80,'ninety':90}
_COMPOUND=re.compile(r'\b(' + '|'.join(_TENS) + r')[\s-]+(' + '|'.join(_UNITS) + r')\b',re.I)
_SINGLE=re.compile(r'\b(' + '|'.join({**_TENS,**_UNITS}) + r')\b',re.I)
_ARTICLE=re.compile(r'\ba\s+(month|day)\b',re.I)


def digits(text: str) -> str:
    """Rewrite spelled-out counts as digits.

    A tenure is matched by comparing numbers, so a count written as a word is
    not a smaller version of the same question -- it is invisible. "24 months
    and one day" lost its day entirely, collapsed to (24, 0), and was answered
    from the bracket ending at 24 months: a wrong rate, stated with citations
    and no hedge. Numbers are normalised before any boundary is compared.
    """
    text=_COMPOUND.sub(lambda m:str(_TENS[m[1].lower()]+_UNITS[m[2].lower()]),text)
    text=_SINGLE.sub(lambda m:str({**_TENS,**_UNITS}[m[1].lower()]),text)
    return _ARTICLE.sub(r'1 \1',text)


def tenure_matches(label: str,question: str) -> bool:
    """Compare month/day boundaries as tuples; never calculate an interest rate."""
    question=digits(question)
    query=re.search(r'(\d+)\s*[- ]?months?(?:\s*(?:and|plus)?\s*(\d+)\s*days?)?',question,re.I)
    parts=re.split(r'\s+to\s+',label,flags=re.I)
    if not query or len(parts)!=2:return False
    def boundary(value: str) -> tuple[int,int] | None:
        m=re.search(r'(\d+)\s*months?(?:\s*(\d+)\s*days?)?',value,re.I)
        return (int(m[1]),int(m[2] or 0)) if m else None
    low,high=map(boundary,parts);point=(int(query[1]),int(query[2] or 0))
    return low is not None and high is not None and low<=point<=high

def render(facts: list[Fact],evidence: list[Evidence],question: str='') -> tuple[str,str]:
    """Render verified fields through fixed frames, never free-text completion."""
    f=facts[0];v=f.fields
    if f.kind=='fd_rate':
        rates={f.fields['audience']:f.fields['rate'] for f in facts}
        if set(rates)!={'regular customers','senior citizens'}:raise ValueError('Both requested customer-category rates need evidence')
        return ('For the '+v['tenure']+' bracket, the annual FD rates are '+rates['regular customers']+' for regular customers and '+rates['senior citizens']+' for eligible senior citizens. These rates are for deposits below Rs '+v['deposit_limit']+', effective '+(v['effective_date'] or 'date unknown')+'.','answered')
    if f.kind=='opening_documents':return ('For Pradhan Mantri Jan-Dhan Yojana, the listed documents are PAN/Form 60, a recent photograph, and proof of identity and address. Which account and applicant category should I check for you?','clarify')
    if f.kind=='basic_balance':return ('The cited basic savings account rules specify no minimum balance. Which matters most to you when choosing an AU account: the balance requirement, fees or features?','clarify')
    if f.kind=='schedule':return ('AU publishes separate fee schedules for different products. Use the linked schedules below, and tell me the account, card or loan you need.','answered')
    if f.kind=='grievance':return ('The cited grievance policy explains how to raise a complaint. Which process and step are you having trouble with?','clarify')
    if f.kind=='definition':return (v['term']+' means '+v['meaning']+'. Which part would you like explained further?','answered')
    if f.kind=='definition_absent':
        return ('AU does not publish a definition of \u201c'+v['term']+'\u201d that I can quote. '
                'The cited document is where the term appears in their published content \u2014 '
                'tell me which account or product you mean and I can show what it states there.','clarify')
    if f.kind=='replacement':
        from urllib.parse import urlparse,unquote
        dates={(e.url,e.section):e.effective_date for e in evidence}
        named=any(re.search(r'\b'+name+r'\b',question,re.I) for name in ('eternity','ivy','royale','shakti','platinum'))
        if named and len(facts)==1:
            extra=' plus applicable taxes' if re.fullmatch(r'\+\s*Applicable taxes',v['conditions'],re.I) else ', subject to the conditions in the evidence' if v['conditions'] else ''
            return 'The cited source lists a replacement charge of Rs '+v['amount']+' for '+v['product']+extra+'. '+('Its effective date is '+dates[(f.url,f.section)]+'.' if dates[(f.url,f.section)] else 'Its effective date is unknown.'),'answered'
        first='The cited '+v['card']+' card row lists a replacement charge of Rs '+v['amount']+'.'
        if v['conditions']:first='The cited '+v['card']+' card row lists a replacement charge of Rs '+v['amount']+', subject to the conditions shown in the evidence.'
        if len(facts)>1:
            other=facts[1];first+=' Other live AU documents state a different figure: Rs '+other.fields['amount']+' in '+next((e.title or unquote(urlparse(e.url).path.rsplit('/',1)[-1]) for e in evidence if e.url==other.url),other.url)+' (effective '+(dates[(other.url,other.section)] or 'unknown')+').'
        return first+' Which card variant do you hold?','clarify'
    raise ValueError('No sentence template for '+f.kind)
