"""Labelled routing to published information, secure banking, human support or refusal.

Two rules govern this module.

First, it names a category and never a URL. A destination is an assertion, and
assertions must be cited, so the caller resolves one from the crawled corpus
through `contacts.resolve`. A path assembled in code is a guess wearing the
bank's domain name.

Second, categories are decided by the *kind* of question asked, not by a list of
topics we happened to think of. A blocklist of forbidden subjects only blocks
the subjects someone remembered to write down, and passes everything else
through with false confidence.
"""
from __future__ import annotations

from dataclasses import dataclass
import re

from . import guard


@dataclass(frozen=True)
class Route:
    """A measurable class, not an implied transaction or an invented link.

    `needs_destination` says the answer should carry an official destination.
    `url` stays None here and is filled by the caller from `contacts.resolve`,
    so that every destination we state is one the crawl actually fetched.
    """
    category: str
    message: str = ''
    needs_destination: bool = False
    url: str | None = None


# A question about who holds a role. Answering one requires a fact that states
# a person's appointment; the corpus publishes those only for board members and
# senior management, so anything else must refuse rather than read a name off a
# nearby leadership page.
_PERSON_ROLE = re.compile(
    r'\b(?:who\s+(?:is|are|was|heads|leads|runs)|name\s+of\s+the|kaun\s+hai|कौन\s+ह)\b'
    r'|\b(?:appointed|appointment|joined\s+as|promoted\s+to|elevated\s+to)\b'
    r'|\b(?:ceo|cfo|cto|coo|cro|chairman|managing\s+director|head\s+of|'
    r'vice\s+president|\bvp\b|\bavp\b|director|officer|manager)\b',
    re.I,
)

# Role questions the corpus can support: AU publishes board and senior
# management listings. These are answered from evidence like any other question.
_PUBLISHED_ROLE = re.compile(
    r'\b(?:board\s+of\s+directors?|independent\s+director|managing\s+director|'
    r'senior\s+management|nodal\s+officer|grievance\s+redressal\s+officer|'
    r'principal\s+nodal\s+officer|compliance\s+officer)\b',
    re.I,
)

_OTP = re.compile(r'\botp\b|ओटीपी|one.time.password', re.I)

_HUMAN_HELP = re.compile(
    r'complaint|grievance|dispute|unable|stuck|not working|cannot complete|'
    r"can't complete|failed|fraud|unauthoris|unauthoriz|"
    r'शिकायत|अटक|नहीं हो|shikayat|atak|nahi ho',
    re.I,
)

_ACCOUNT_SPECIFIC = re.compile(
    r'(?:my|mera|meri|mere|मेरे|मेरा|मेरी)\s*\S{0,20}\s*'
    r'(?:balance|statement|transaction|account number|card status|blocked card|'
    r'बैलेंस|लेनदेन|खाता|khata|len.?den)'
    r'|(?:check|show|tell)\s+\S{0,12}\s*my\s+(?:account|balance|card|statement)'
    r'|why\s+(?:was|were|did)\s+\S{0,20}\s*(?:debited|credited|charged|deducted)',
    re.I,
)


def classify(question: str) -> Route:
    """Make routing decisions without account access or a language model."""
    q = guard.normalize(question)

    if _OTP.search(q):
        return Route('secure_channel',
                     'AU never asks for an OTP. Never share it. '
                     "Use AU's authenticated banking channel.",
                     needs_destination=True)

    if _ACCOUNT_SPECIFIC.search(q):
        return Route('secure_channel',
                     "Your account-specific request needs AU's secure authenticated "
                     'channel. I cannot access or change your account.',
                     needs_destination=True)

    if _HUMAN_HELP.search(q):
        return Route('human_help',
                     "Please contact AU's official support channel for help. "
                     'Do not share account numbers, PINs or OTPs here.',
                     needs_destination=True)

    # Identity questions are refused as a class, not as a list of names. A
    # leadership page contains people and titles, so a retrieval system asked
    # about any unlisted role will find plausible-looking text for it.
    if _PERSON_ROLE.search(q) and not _PUBLISHED_ROLE.search(q):
        return Route('person_identity',
                     'I cannot confirm an appointment or role holder from AU’s '
                     'published banking information, and I will not infer one from '
                     'leadership listings.',
                     needs_destination=True)

    # Topical scope is NOT decided here. A keyword gate in either direction is
    # a hand-written list: a blocklist misses whatever nobody thought of, and a
    # positive vocabulary test refuses contextual follow-ups ("how long does it
    # take?", "what about for seniors?") that carry no banking nouns at all.
    # Scope is decided downstream by the calibrated refusal threshold, which is
    # measured against the corpus and reported in the benchmark.
    return Route('published_information')
