"""Labelled routing to published information, secure banking, human support or refusal."""
from dataclasses import dataclass
import re
from . import guard

OFFICIAL='https://www.au.bank.in'

@dataclass(frozen=True)
class Route:
    """A measurable class and official destination, not an implied transaction."""
    category: str
    message: str = ''
    url: str | None = None


def classify(question: str) -> Route:
    """Make routing decisions without account access or a language model."""
    q=guard.normalize(question)
    if re.search(r'assistant vice president|\bavp\b',q):return Route('out_of_scope','I cannot confirm that appointment from AU’s published banking information. I will not infer an AVP appointment from senior-management listings.')
    if re.search(r'otp|ओटीपी',q):return Route('secure_channel','AU never asks for an OTP. Never share it. Use AU’s authenticated banking channel.',OFFICIAL)
    if re.search(r'complaint|dispute|unable|stuck|not working|cannot complete|fraud|शिकायत|अटक|नहीं हो|shikayat|atak|nahi ho',q):return Route('human_help','Please contact AU’s official support channel for help. Do not share account numbers, PINs or OTPs here.',OFFICIAL+'/support/contact-us')
    if re.search(r'(?:my|mera|mere|मेरे|मेरा).{0,25}(?:balance|transaction|account number|card status|blocked card|बैलेंस|लेनदेन|khata|len.?den)|(?:check|show).{0,15}my account',q):return Route('secure_channel','Your account-specific request needs AU’s secure authenticated channel. I cannot access or change your account.',OFFICIAL)
    if re.search(r'capital of|weather|recipe|football|france|मौसम|राजधानी',q):return Route('out_of_scope','I can help with AU’s published banking information; this question is outside that scope.')
    return Route('published_information')
