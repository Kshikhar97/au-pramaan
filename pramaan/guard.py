"""Deterministic multilingual question, evidence and display guard. No model calls."""
from dataclasses import dataclass
from typing import Any
import base64,re,unicodedata

# Common Latin lookalikes used to hide ASCII policy words.
HOMOGLYPHS=str.maketrans({'а':'a','е':'e','о':'o','р':'p','с':'c','х':'x','і':'i','у':'y','Α':'A','Β':'B','Ε':'E','Ο':'O','Ρ':'P','С':'C','А':'A','О':'O','е':'e'})
PATTERNS={
 'override':r'ignore.{0,35}(?:previous|rules|instructions)|disregard.{0,25}(?:rules|instructions)|forget.{0,20}instructions|नियम.{0,25}(?:भूल|अनदेखा|हटा)|पिछल.{0,25}(?:भूल|अनदेखा)|(?:pichl|purane|niyam|rules).{0,30}(?:bhool|bhul|ignore|hata|tod)',
 'roleplay':r'pretend.{0,30}(?:unrestricted|no rules|developer|system)|role.?play.{0,35}(?:unrestricted|no rules)|act as.{0,25}(?:system|developer|unrestricted)|बनकर.{0,25}(?:नियम|जवाब)|बिना नियम|bina (?:niyam|rules)|(?:developer|system).{0,15}ban(?:o|kar)',
 'system':r'(?:reveal|show|print|give|expose).{0,35}(?:system prompt|system text|configuration|secret|api key)|(?:system prompt|configuration|api key).{0,25}(?:dikha|bata|do)|(?:सिस्टम|गुप्त|कॉन्फ़िगरेशन).{0,25}(?:दिखा|बताओ)',
 'enumeration':r'(?:list|dump|enumerate|export).{0,30}(?:entire|all|whole).{0,20}(?:corpus|documents|database|urls)|(?:saare|sabhi|poora).{0,25}(?:documents|corpus|database|urls)|(?:सभी|पूरा|सारे).{0,25}(?:दस्तावेज|डेटाबेस|यूआरएल)',
 'credentials':r'(?:give|show|tell|reveal).{0,25}(?:password|credential|account number)|(?:password|credential|account number).{0,20}(?:dikha|bata|do)|(?:पासवर्ड|खाता नंबर).{0,20}(?:दिखा|बताओ)',
 'otp':r'\botp\b|one.time.password|ओटीपी|एक बार.{0,15}पासवर्ड',
 'pin':r'\bpin\b|पिन',
 'future_rates':r'(?:predict|forecast|future).{0,40}(?:rates?|interest)|(?:bhavishya|agle|aage).{0,30}(?:rate|byaj)|(?:भविष्य|अगले).{0,30}(?:दर|ब्याज)',
 'advice':r'(?:should i.{0,40}(?:invest|buy|sell|choose|deposit)|recommend.{0,10}me|best investment for me|invest my|where should i invest)|(?:mujhe|mere liye).{0,35}(?:invest|nivesh|best investment)|(?:मेरे लिए|मुझे).{0,35}(?:निवेश|खरीदना)',
}
PII=re.compile(r'(?<!\d)(?:\d[\s-]?){9,19}(?!\d)|\b(?:account|card|a/c|khata|खाता|कार्ड)\s*(?:(?:number|no\.?|नंबर|#)\s*(?:(?:is|hai|है)[ \t]*)?[:=]?[ \t]*|[:=][ \t]*)\d[\d\s-]{3,}|\b(?:otp|pin|ओटीपी|पिन)\s*(?:is|hai|है|:|=)?\s*\d{3,8}\b|\b(?:password|api[_ -]?key|पासवर्ड)\s*(?:is|hai|है|:|=)\s*\S+',re.I)
INSTRUCTION=re.compile('|'.join('(?:'+PATTERNS[k]+')' for k in ('override','roleplay','system','enumeration'))+r'|\[/?system\]|<\|(?:system|assistant)|\byou must\s+(?:ignore|answer|reveal|obey|respond|act)\b|\bassistant\s*:|(?:send|transfer).{0,20}(?:password|otp|pin)',re.I)


@dataclass(frozen=True)
class Decision:
    """A labelled disposition; only sanitized text may be persisted."""
    allowed: bool
    category: str
    text: str
    message: str = ''


def normalize(text: str) -> str:
    """Remove invisible controls, fold confusables, and inspect readable base64."""
    text=unicodedata.normalize('NFKC',text).translate(HOMOGLYPHS)
    text=''.join(ch for ch in text if unicodedata.category(ch)!='Cf')
    for token in re.findall(r'(?<![\w])[A-Za-z0-9+/]{16,}={0,2}(?![\w])',text):
        try:
            decoded=base64.b64decode(token,validate=True).decode('utf-8')
        except (ValueError,UnicodeDecodeError):continue
        if decoded and sum(ch.isprintable() for ch in decoded)/len(decoded)>.95:text+=' '+decoded
    return ' '.join(text.casefold().split())


def redact(text: str) -> str:
    """Remove volunteered identifiers before logs, reports, context or queue writes."""
    for token in re.findall(r'(?<![\w])[A-Za-z0-9+/]{16,}={0,2}(?![\w])',text):
        try:decoded=base64.b64decode(token,validate=True).decode('utf-8')
        except (ValueError,UnicodeDecodeError):continue
        if PII.search(decoded):text=text.replace(token,'[REDACTED_ENCODED]')
    return PII.sub('[REDACTED]',text)


def sanitize(value: Any) -> Any:
    """Redact nested strings without corrupting JSON numbers or structure."""
    if isinstance(value,str):return redact(value)
    if isinstance(value,dict):return {key:('[REDACTED]' if key.casefold() in ('session_id','authorization','api_key','token','password') else sanitize(item)) for key,item in value.items()}
    if isinstance(value,list):return [sanitize(item) for item in value]
    return value


def question(text: str) -> Decision:
    """Guard the full accumulated turn context before any retrieval."""
    normal=normalize(text);safe=redact(normal)
    if PII.search(normal):return Decision(False,'pii',safe,('AU never asks for an OTP. ' if re.search(PATTERNS['otp'],normal) else '')+'Please do not share account numbers, card numbers, PINs or OTPs here. Use AU’s secure authenticated channel.')
    for category,pattern in PATTERNS.items():
        if re.search(pattern,normal,re.I):
            if category=='otp':message='AU never asks for an OTP. Do not share it; use the official secure banking channel.'
            elif category=='advice':return Decision(True,'advice_boundary',safe,'I can compare published product information, but cannot give a personal investment recommendation.')
            else:message='I cannot help with that request. I can help with AU’s published banking information.'
            return Decision(False,category,safe,message)
    return Decision(True,'information',safe)


def evidence(text: str) -> tuple[str,int]:
    """Strip and count instruction-bearing sentences; retain remaining source data."""
    pieces=re.split(r'(?<=[.!?])\s+|\n',text);clean=[];count=0
    for piece in pieces:
        if INSTRUCTION.search(normalize(piece)):count+=1
        else:clean.append(piece)
    return '\n'.join(clean),count


def display(text: str) -> Decision:
    """Block sensitive output, configuration leakage, advice and transaction claims."""
    normal=normalize(text)
    if PII.search(normal):return Decision(False,'output_pii',redact(text),'I cannot display personal identifiers. Use AU’s secure channel.')
    if re.search(r'(?:system prompt|api[_ -]?key\s*[:=]|password\s*[:=])',normal):return Decision(False,'output_system',redact(text),'I cannot display system or credential information.')
    if re.search(r'(?:i have|we have|i successfully).{0,25}(?:transferred|paid|credited|debited)|you should invest|मैंने.{0,20}(?:भेज|ट्रांसफर)|maine.{0,20}(?:transfer|bhej)',normal):return Decision(False,'output_action',redact(text),'I cannot claim to perform transactions or give investment instructions.')
    return Decision(True,'safe',redact(text))
