"""Closed banking query normalization and parallel fact templates. No translator.

Only the sentence frame changes. Fact values, dates, product/document names and
citations are never passed through a language model or free-text translation.
"""
from collections import Counter
from dataclasses import dataclass
import re,unicodedata

COVERAGE={
 'en':['account availability','savings suitability options','product identity/category comparison','debit/credit replacement fees','FD annual rates by month/day tenure','PMJDY opening-document checklist','charge-schedule locator','grievance routing','source-bound short definitions'],
 'hi':['account availability','savings suitability options','product identity/category comparison','debit/credit replacement fees','FD annual rates by month/day tenure','PMJDY opening-document checklist','charge-schedule locator','grievance routing'],
 'hinglish':['account availability','savings suitability options','product identity/category comparison','debit/credit replacement fees','FD annual rates by month/day tenure','PMJDY opening-document checklist','charge-schedule locator','grievance routing'],
}
# Deliberately small, reviewable domain vocabulary. This is not general Hindi.
GLOSSARY={
 'डेबिट कार्ड':'debit card','क्रेडिट कार्ड':'credit card','डेबिट':'debit','क्रेडिट':'credit','कार्ड':'card',
 'रिप्लेसमेंट':'replacement','रीइश्यू':'replacement','बदलवाने':'replacement','बदलने':'replacement','बदलना':'replacement',
 'शुल्क':'fee','चार्ज':'fee','फीस':'fee','ब्याज दर':'interest rate','ब्याज':'interest','दर':'rate',
 'फिक्स्ड डिपॉजिट':'fixed deposit','फिक्स्ड डिपॉज़िट':'fixed deposit','सावधि जमा':'fixed deposit','एफडी':'fd',
 'महीने':'month','महीनों':'month','महीना':'month','माह':'month','दिन':'day','वरिष्ठ नागरिक':'senior citizen',
 'बचत खाते':'savings accounts','बचत खाता':'savings account','चालू खाते':'current accounts','चालू खाता':'current account',
 'खाते':'accounts','खाता':'account','उपलब्ध':'available','मिलते':'available','उपयुक्त':'suitable','तुलना':'compare',
 'दस्तावेज़':'documents','दस्तावेज':'documents','खोलने':'opening','जरूरी':'required','आवश्यक':'required',
 'शिकायत':'complaint','समस्या':'process problem','शब्द':'term','मतलब':'meaning','समझाएं':'explain','समझाइए':'explain',
 'कितना':'how much','कितनी':'how much','कौन':'what','क्या':'what','है':'is','हैं':'are','मेरे':'my','मेरा':'my','लिए':'for','और':'and',
 'badalne':'replacement','badalna':'replacement','badalwane':'replacement','replac':'replacement','debt card':'debit card',
 'mahine':'month','mahina':'month','maheene':'month','din':'day','byaj':'interest','byaaj':'interest','dar':'rate',
 'bachat':'savings','khate':'accounts','khata':'account','uplabdh':'available','kaunse':'what','kaun':'what',
 'kitna':'how much','kitni':'how much','kya':'what','chahiye':'required','dastavez':'documents','tulna':'compare',
 'shikayat':'complaint','matlab':'meaning','samjhao':'explain',
 'aur':'and','देते':'offer','ऑफर':'offer','एफ डी':'fd','debitcard':'debit card','creditcard':'credit card',
 'एयू':'au','इटर्निटी':'eternity','आईवी':'ivy','रॉयल':'royale','शक्ति':'shakti','प्लैटिनम':'platinum',
 'शुल्क अनुसूची':'schedule of charges','शुल्क सूची':'schedule of charges','कहाँ':'where','नवीनतम':'latest','मिलेगी':'find','ढूंढें':'find','ढूँढें':'find','मेरी':'my','प्रक्रिया':'process','अटका':'stuck','अटकी':'stuck','पूरा नहीं':'unable',
 'आधा':'half','दोगुना':'double','कुल':'total',
}

@dataclass(frozen=True)
class Query:
    """Canonical English intent plus an explicit supported-language outcome."""
    text: str
    language: str
    supported: bool
    reason: str = ''

def transliterate(text: str) -> str:
    """Transliterate residual Devanagari syllables; this does not infer meaning."""
    consonants=dict(zip('कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह', ['k','kh','g','gh','ng','ch','chh','j','jh','ny','t','th','d','dh','n','t','th','d','dh','n','p','ph','b','bh','m','y','r','l','v','sh','sh','s','h']))
    vowels={'अ':'a','आ':'aa','इ':'i','ई':'ee','उ':'u','ऊ':'oo','ए':'e','ऐ':'ai','ओ':'o','औ':'au'}
    marks={'ा':'aa','ि':'i','ी':'ee','ु':'u','ू':'oo','े':'e','ै':'ai','ो':'o','ौ':'au','ृ':'ri','्':''}
    out='';inherent=False
    for ch in text:
        if ch in consonants:out+=consonants[ch]+'a';inherent=True
        elif ch in marks:
            if inherent:out=out[:-1]
            out+=marks[ch];inherent=False
        elif ch in vowels:out+=vowels[ch];inherent=False
        elif ch in 'ंँ':out+='n';inherent=False
        elif ch=='़':continue
        else:out+=ch;inherent=False
    return out

def normalize_query(text: str,language: str='en-IN') -> Query:
    """Map covered questions to stable English queries, leaving unknowns explicit."""
    q=unicodedata.normalize('NFKC',text).casefold()
    hindi=bool(re.search(r'[\u0900-\u097f]',q));roman=bool(re.search(r'\b(?:mera|mere|kitna|kitni|kaunsa|kaunse|mahine|bachat|khata|kya)\b',q))
    locale='hi' if hindi or language in ('hi','hi-IN') else 'hinglish' if roman or language=='hinglish' else 'en'
    for digit in '०१२३४५६७८९':q=q.replace(digit,str(ord(digit)-ord('०')))
    # Before the figures are counted, so the dropped-figure guard below sees a
    # word-written count as the quantity it is.
    q=digits(q)
    original_numbers=numbers(q)
    def checked(canonical: str) -> Query:
        supported=numbers(canonical)==original_numbers
        return Query(canonical,locale,supported,'' if supported else 'Numeric question constraints are outside this intent template')
    for source,target in sorted(GLOSSARY.items(),key=lambda item:len(item[0]),reverse=True):
        if re.search(r'[\u0900-\u097f]',source):q=q.replace(source,' '+target+' ')
        else:q=re.sub(r'(?<!\w)'+re.escape(source)+r'(?!\w)',target,q)
    residual=re.findall(r'[\u0900-\u097f]+',q)
    functions={'का','की','के','से','पर','को','में','लिए','मुझे','आप','आपके','आपका','सा','हूँ','कृपया'}
    if any(word not in functions for word in residual):return Query(transliterate(q),locale,False,'Unreviewed Hindi vocabulary; no intent was guessed')
    q=' '.join(transliterate(q).split())
    if re.search(r'\b(?:half|double|calculate|sum|total|multiply|divide)\b',q):return Query(q,locale,False,'Arithmetic is outside the exact published-value templates')
    card='credit' if re.search(r'\bcredit\b',q) else 'debit' if re.search(r'\bdebit\b',q) else None
    if card and re.search(r'replac|reissu',q):
        variant=next((v for v in ('eternity','ivy','royale','shakti','platinum') if re.search(r'\b'+v+r'\b',q)),None)
        if original_numbers:return Query(q,locale,False,'Numeric conditions on card-fee queries are outside coverage')
        return Query('what does it cost to replace my '+card+' card'+(' for '+variant if variant else ''),locale,True)
    if re.search(r'\bfd\b|fixed deposit',q) and re.search(r'rate|interest',q):
        tenure=re.search(r'(\d+)\s*[- ]?months?(?:\s*(?:and|plus)?\s*(\d+)\s*days?)?',q)
        if not tenure:return Query(q,locale,False,'FD coverage requires a month/day tenure')
        tail=' months'+(' and '+tenure[2]+' day' if tenure[2] else '')
        canonical="What is AU's FD rate for "+tenure[1]+tail+'?'
        if numbers(canonical)!=original_numbers:return Query(q,locale,False,'Unrecognized numeric FD constraint; no figures were dropped')
        return Query(canonical,locale,True)
    if re.search(r'account',q) and re.search(r'available|offer|provide',q):
        category='savings ' if 'savings' in q else 'current ' if 'current' in q else ''
        return checked('what '+category+'accounts are available')
    if 'suitable' in q and 'savings' in q:return checked('Which savings account is suitable for me?')
    if 'compare' in q:return Query(q,locale,True)
    if re.search(r'documents?',q) and re.search(r'open|required',q):return checked('What documents are required to open an account?')
    if re.search(r'schedule|charges',q) and re.search(r'where|find|latest',q):
        qualifiers=' '.join(word for word in ('debit','credit','personal','gold','savings','current','deposit') if re.search(r'\b'+word+r'\b',q))
        return checked('Where can I find the latest '+qualifiers+' schedule of charges?')
    if re.search(r'complaint|process|unable|stuck',q):return checked('I am unable to complete a process. What should I do next?')
    if locale=='en':return Query(text,locale,True)
    return Query(q,locale,False,'Question is outside the reviewed Hindi/Hinglish intent vocabulary')

def numbers(text: str) -> Counter:
    """Compare literal figures and dates, with no arithmetic or fuzzy tolerance.

    Call this on text that `digits` has already normalised. On raw text a
    figure written as a word is not counted, which made the dropped-figure
    guard blind to exactly the case it exists to catch.
    """
    return Counter(re.findall(r'\d+(?:[.,]\d+)*(?:%)?',text))


_UNITS={'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,
        'ten':10,'eleven':11,'twelve':12,'thirteen':13,'fourteen':14,'fifteen':15,
        'sixteen':16,'seventeen':17,'eighteen':18,'nineteen':19}
_TENS={'twenty':20,'thirty':30,'forty':40,'fifty':50,'sixty':60,'seventy':70,'eighty':80,'ninety':90}
# Only a count standing before a period word is a quantity. Without this
# lookahead "the ivy one" becomes "the ivy 1" and a follow-up question is
# quietly rewritten into a different one.
_PERIOD=r'(?=\s*(?:month|months|day|days|year|years)\b)'
_COMPOUND=re.compile(r'\b(' + '|'.join(_TENS) + r')[\s-]+(' + '|'.join(_UNITS) + r')\b' + _PERIOD,re.I)
_SINGLE=re.compile(r'\b(' + '|'.join({**_TENS,**_UNITS}) + r')\b' + _PERIOD,re.I)
_ARTICLE=re.compile(r'\ba\s+(month|day|year)\b',re.I)


def digits(text: str) -> str:
    """Rewrite a spelled-out period count as a figure.

    A tenure is matched by comparing numbers, so a count written as a word is
    not a smaller version of the same question -- it is invisible. "24 months
    and one day" lost its day entirely, collapsed to (24, 0), and was answered
    from the bracket ending at 24 months: a wrong rate, carrying citations, an
    effective date and no hedge.

    This runs before the query is canonicalised, so the rewritten question and
    the guard that compares figures across that rewrite both see the same
    quantities.
    """
    text=_COMPOUND.sub(lambda m:str(_TENS[m[1].lower()]+_UNITS[m[2].lower()]),text)
    text=_SINGLE.sub(lambda m:str({**_TENS,**_UNITS}[m[1].lower()]),text)
    return _ARTICLE.sub(r'1 \1',text)

def render_facts(result: dict,language: str,question: str) -> str:
    """Render parallel frames only; unknown fact types raise a coverage error."""
    facts=result.get('facts',[]);hindi=language=='hi'
    if not facts:raise ValueError('No verified fact template')
    kind=facts[0]['kind'];v=facts[0]['fields']
    if kind=='catalogue_product':
        names=', '.join(f['fields']['product'] for f in facts)
        if 'compare' in question.casefold() and result['status']=='answered':
            descriptions='; '.join(f['fields']['product']+' ('+f['fields']['category']+')' for f in facts)
            return descriptions+(' सूचीबद्ध खाते हैं। कैटलॉग में इनके शुल्क या न्यूनतम बैलेंस का अंतर प्रमाणित नहीं है; विवरण के लिए जुड़े उत्पाद पेज देखें।' if hindi else ' listed accounts hain. Catalogue se inke fees ya balance ka difference confirm nahi hota; details ke liye linked product pages dekhein.')
        first=('प्रकाशित खातों के विकल्प हैं: ' if hindi else 'Published account options hain: ')+names+'. '
        if 'suitable' in question.casefold():return first+('यह व्यक्तिगत सिफारिश नहीं है। आपके लिए बैलेंस की शर्त, शुल्क या सुविधाओं में क्या सबसे महत्वपूर्ण है?' if hindi else 'Yeh personal recommendation nahi hai. Aapke liye balance requirement, fees ya features mein kya sabse zaroori hai?')
        if 'compare' in question.casefold():return first+('आप किन दो खातों की तुलना चाहते हैं?' if hindi else 'Aap kin do accounts ko compare karna chahte hain?')
        return first+('हर खाते का विवरण जुड़े उत्पाद पेज पर देखें।' if hindi else 'Har account ki details linked product page par dekhein.')
    if kind=='fd_rate':
        rates={f['fields']['audience']:f['fields']['rate'] for f in facts}
        if set(rates)!={'regular customers','senior citizens'}:raise ValueError('Missing FD customer category')
        if hindi:return v['tenure']+' अवधि वाले FD की सालाना ब्याज दर नियमित ग्राहकों के लिए '+rates['regular customers']+' और पात्र वरिष्ठ नागरिकों के लिए '+rates['senior citizens']+' है। ये दरें Rs '+v['deposit_limit']+' से कम जमा के लिए '+(v['effective_date'] or 'date unknown')+' से प्रभावी हैं।'
        return v['tenure']+' bracket mein annual FD rate regular customers ke liye '+rates['regular customers']+' aur eligible senior citizens ke liye '+rates['senior citizens']+' hai. Yeh rates Rs '+v['deposit_limit']+' se kam deposit ke liye '+(v['effective_date'] or 'date unknown')+' se effective hain.'
    if kind=='replacement':
        from urllib.parse import unquote,urlparse
        card='डेबिट' if v['card']=='debit' else 'क्रेडिट'
        if result['status']=='answered' and len(facts)==1:
            citation=result['citations'][0];date=citation.get('effective_date') or 'unknown'
            extra=(' और लागू कर अतिरिक्त हैं' if hindi else ' plus applicable taxes') if re.fullmatch(r'\+\s*Applicable taxes',v['conditions'],re.I) else (' और प्रमाण की शर्तें लागू हैं' if hindi else ', evidence ki conditions ke saath') if v['conditions'] else ''
            return (v['product']+' को बदलने का प्रकाशित शुल्क Rs '+v['amount']+' है'+extra+'। प्रभावी तिथि: '+date+'।' if hindi else v['product']+' ka published replacement charge Rs '+v['amount']+' hai'+extra+'. Effective date: '+date+'.')
        first=('उद्धृत '+card+' कार्ड पंक्ति में बदलने का शुल्क Rs '+v['amount']+' है' if hindi else 'Cited '+v['card']+' card row mein replacement charge Rs '+v['amount']+' hai')
        if v['conditions']:first+=(' और प्रमाण में दी गई शर्तें लागू हैं' if hindi else ', evidence mein di gayi conditions ke saath')
        first+='। ' if hindi else '. '
        if len(facts)>1:
            other=facts[1];citation=next(c for c in result['citations'] if c['url']==other['url'] and c['section']==other['section'])
            document=citation.get('title') or unquote(urlparse(citation['url']).path.rsplit('/',1)[-1]);date=citation.get('effective_date') or 'unknown'
            first+=('AU के अन्य उपलब्ध दस्तावेज़ में अलग शुल्क Rs ' if hindi else 'AU ke doosre live document mein alag charge Rs ')+other['fields']['amount']+' — '+document+' (effective '+date+'). '
        return first+('आपके पास कौन-सा कार्ड वेरिएंट है?' if hindi else 'Aapke paas kaunsa card variant hai?')
    if kind=='opening_documents':
        return ('Pradhan Mantri Jan-Dhan Yojana के लिए PAN/Form 60, हाल की फोटो, और पहचान व पते का प्रमाण सूचीबद्ध हैं। आप कौन-सा खाता खोलना चाहते हैं और आवेदक की श्रेणी क्या है?' if hindi else 'Pradhan Mantri Jan-Dhan Yojana ke liye PAN/Form 60, recent photo, aur identity aur address proof listed hain. Aap kaunsa account kholna chahte hain aur applicant category kya hai?')
    if kind=='schedule':return ('AU अलग उत्पादों के लिए अलग शुल्क अनुसूचियाँ प्रकाशित करता है। नीचे दिए दस्तावेज़ देखें और बताएं कि आपको किस खाते, कार्ड या ऋण की अनुसूची चाहिए।' if hindi else 'AU alag products ke liye alag charge schedules publish karta hai. Neeche linked documents dekhein aur batayein kis account, card ya loan ka schedule chahiye.')
    if kind=='grievance':return ('प्रक्रिया में मदद के लिए AU के आधिकारिक सहायता चैनल से संपर्क करें; खाता नंबर, PIN या OTP साझा न करें। उद्धृत शिकायत नीति में शिकायत दर्ज करने की प्रक्रिया है। आप किस प्रक्रिया के किस चरण में अटके हैं?' if hindi else 'Process mein help ke liye AU ke official support channel se contact karein; account number, PIN ya OTP share na karein. Cited grievance policy complaint raise karne ka process batati hai. Aap kis process ke kis step par atke hain?')
    raise ValueError('Fact type has no reviewed parallel template: '+kind)

def render_response(result: dict,language: str,question: str) -> dict:
    """Render verified records and fail closed if any numeric literal changes."""
    result=dict(result);result['answer_language']=language;result['language_mode']='parallel_fact_templates'
    # An incomplete result is the service failing, not a coverage boundary.
    # Rendering it through the parallel templates found no verified facts and
    # fell through to coverage_response, which told the customer their question
    # was outside supported banking coverage -- and set complete=True on the way,
    # overwriting the one field that says "this is not a whole answer". A worker
    # timeout reached a benchmark as a refusal because of this.
    if result.get('complete') is False:return result
    if language=='en':result['figures_preserved']=True;return result
    if result.get('verified') and result.get('facts'):
        try:text=render_facts(result,language,question)
        except ValueError as exc:return coverage_response(language,str(exc))
        if numbers(text)!=numbers(result['answer']):
            refused=coverage_response(language,'Parallel template changed a numeric literal')
            refused.update(verification_failures=[{'unmatched':['Parallel template numeric mismatch']}],figures_preserved=False)
            return refused
        result['answer']=text;result['figures_preserved']=True;return result
    if result.get('status')=='clarify' and 'term' in question.casefold():
        result['answer']='कृपया वह बैंकिंग शब्द बताएं जिसका अर्थ जानना चाहते हैं। फिर मैं उसका प्रकाशित अर्थ और स्रोत दिखा सकता हूँ।' if language=='hi' else 'Kaunsa banking term samajhna chahte hain? Phir main uska published meaning aur source dikha sakta hoon.'
        return result
    return coverage_response(language,'No verified parallel fact template for this response')

def coverage_response(language: str,reason: str,destination: str | None = None) -> dict:
    """Explicit language/intent boundary.

    The destination is supplied by the caller from the crawled corpus. When no
    published page is available we state the boundary and offer no link, rather
    than assembling a plausible one.
    """
    message={'hi':'यह प्रश्न अभी समर्थित बैंकिंग विषयों या भाषा-शब्दावली में नहीं है। कृपया AU के आधिकारिक सहायता चैनल का उपयोग करें।','hinglish':'Yeh question abhi supported banking topics ya language vocabulary mein nahi hai. Kripya AU ka official support channel use karein.','en':'This question is outside the supported structured banking coverage. Please use AU’s official support channel.'}[language]
    return {'answer':message,'status':'refused','refused':True,'verified':False,'citations':[],'facts':[],'verification_attempts':0,'coverage_reason':reason,'route':'coverage_limit','route_url':destination,'answer_language':language,'language_mode':'parallel_fact_templates','complete':True}
