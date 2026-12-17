"""Deterministic, section-aware checks over explicitly supplied evidence only.

Unrestricted paraphrases are rejected conservatively: lexical checks cannot prove
semantic entailment. Production composition uses exact source excerpts.
"""
from __future__ import annotations
from dataclasses import dataclass,field
import re
import unicodedata


@dataclass(frozen=True)
class Evidence:
    """One supplied passage with provenance; unknown metadata stays None."""
    text: str
    url: str
    section: str | None
    effective_date: str | None = None
    last_checked: str | None = None
    title: str | None = None
    product: str | None = None
    subject: str | None = None
    value: str | None = None
    fused_score: float = 0.0
    live: bool | None = None
    chunk_id: int | None = None
    row: dict | None = None
    extraction_confidence: float | None = None


@dataclass(frozen=True)
class Claim:
    """A draft claim bound to one source and its exact section."""
    text: str
    url: str | None = None
    section: str | None = None


@dataclass
class Verification:
    """All-or-nothing verification with explicit unsupported claims."""
    passed: bool
    unmatched: list[str] = field(default_factory=list)


def verify_facts(facts: list,evidence: list[Evidence]) -> Verification:
    """Re-derive typed facts and compare every field, source and section exactly.

    This is not a token-bag paraphrase allowance. The existing prose verifier
    remains unchanged; only registered deterministic extraction rules qualify.
    """
    from .statements import extract
    expected=[f for e in evidence for f in extract(e)]
    unmatched=[repr(f) for f in facts if f not in expected]
    return Verification(bool(facts) and not unmatched,unmatched)


def normalize(text: str) -> str:
    """Normalize currency spellings and numeric formatting without arithmetic."""
    text=unicodedata.normalize('NFKC',text).casefold()
    text=re.sub(r'%|\bper\s+cent\b',' percent ',text)
    text=re.sub(r'(?<=\d),(?=\d)','',text)
    text=re.sub(r'\b(?:rs\.?|inr|rupees)\s*|[\u20b9$\u20ac\u00a3]',' ',text)
    return ' '.join(re.findall(r'[+-]?\d+(?:\.\d+)?|[^\W\d_]+',text))


def _scope(text: str) -> str | None:
    debit=bool(re.search(r'\bdebit\s+cards?\b',text,re.I))
    credit=bool(re.search(r'\bcredit\s+cards?\b',text,re.I))
    return 'debit card' if debit and not credit else 'credit card' if credit and not debit else None


def _echo_free(text: str,question: str) -> str:
    # Only an explicitly marked user quotation is exempt. Mere numeric overlap
    # never licenses a new assertion about a bank fee or eligibility.
    for match in re.finditer(r'\b(?:you said|you wrote|your question)\s*:\s*["\u201c](.*?)["\u201d]',text,re.I):
        if normalize(match.group(1)) in normalize(question): text=text.replace(match.group(0),' ')
    if normalize(text).startswith(('i have ','you have ')):
        suffix=re.sub(r'^you have\b','I have',text,flags=re.I).strip(' .')
        if normalize(suffix)==normalize(question.strip(' .')): return ''
    return text


def verify(draft: str | list[Claim],evidence: list[Evidence],question: str = '') -> Verification:
    """Check each claim in its cited section; never search outside given evidence.

    Dates, timelines, numbers, names and eligibility prose are checked together
    using exact normalized excerpts. A narrow factual template permits the
    common 'debit card replacement is Rs 200' form without general paraphrasing.
    """
    claims=[Claim(draft)] if isinstance(draft,str) else draft
    unmatched=[]
    for claim in claims:
        text=_echo_free(claim.text,question).strip()
        if not text: continue
        if re.fullmatch(r'I cannot confirm(?: the current fee)?[.!]?',text,re.I): continue
        scope=_scope(text)
        eligible=[e for e in evidence if (claim.url is None or e.url==claim.url)
                  and (claim.section is None or e.section==claim.section)
                  and (scope is None or scope in normalize(e.section or '')
                       or (claim.url is not None and claim.section==e.section and normalize(text)==normalize(e.text)))]
        n=normalize(text)
        supported=False
        for e in eligible:
            source=normalize(e.text)
            excerpts=[normalize(part) for part in re.split(r'[\n;]+',e.text)]
            if n and (n==source or n in excerpts):
                supported=True;break
            # Product scope must be explicit in the source section. No generic
            # token bag can validate timelines, eligibility or negated prose.
            simple=re.fullmatch(r'(debit card|credit card) replacement (?:is|costs) (\d+(?:\.\d+)?)',n)
            if simple and scope and re.search(r'\breplacement\b',source) and re.search(r'(?<![\d.])'+re.escape(simple[2])+r'(?![\d.])',source):
                # Require the amount beside its replacement label, not another
                # price elsewhere in the same passage.
                template=r'(?:debit card |credit card )?replacement(?: charges?| fee)?(?: is| costs)? '+re.escape(simple[2])
                supported=any(re.fullmatch(template,part) for part in excerpts)
                if supported: break
        if not supported: unmatched.append(text)
    return Verification(not unmatched,unmatched)
