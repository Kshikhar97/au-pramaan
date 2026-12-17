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
    if label and re.search(r'\bmeans\b|refers to',text,re.I):
        match=re.search(r'(?:means|refers to)\s+(.+)',text,re.I)
        if match and len(match[1])<220:add('definition',term=label,meaning=match[1].rstrip('.'))
    return facts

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

def tenure_matches(label: str,question: str) -> bool:
    """Compare month/day boundaries as tuples; never calculate an interest rate."""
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
