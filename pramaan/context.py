"""Bounded, expiring, redacted in-memory conversation context."""
from dataclasses import dataclass,field
import secrets,time,re,threading
from . import guard

@dataclass
class Session:
    """Recent safe turns and the last unresolved question, never account data.

    `clarifications` counts consecutive turns that ended in a question back.
    A customer who has narrowed their question three times and still has no
    answer is not helped by a fourth question; they need a person.
    """
    turns: list[str] = field(default_factory=list)
    pending: str | None = None
    clarifications: int = 0
    updated: float = field(default_factory=time.monotonic)


class Conversations:
    """Keep context per opaque session, with TTL, bounded history and isolation."""
    def __init__(self,ttl: float = 1800,max_sessions: int = 500) -> None:
        self.ttl=ttl;self.maximum=max_sessions;self.sessions={};self.lock=threading.Lock()

    def prepare(self,session_id: str | None,question: str) -> tuple[str,str,guard.Decision]:
        """Guard the accumulated context before resolving a follow-up for retrieval."""
        with self.lock:
            now=time.monotonic()
            self.sessions={key:s for key,s in self.sessions.items() if now-s.updated<self.ttl}
            if session_id not in self.sessions:
                session_id=secrets.token_urlsafe(24)
                if len(self.sessions)>=self.maximum:self.sessions.pop(min(self.sessions,key=lambda key:self.sessions[key].updated))
                self.sessions[session_id]=Session()
            s=self.sessions[session_id]
            context='\n'.join(s.turns+[question])
            verdict=guard.question(context)
            if not verdict.allowed:return session_id,question,verdict
            resolved=question
            if s.pending:
                if 'this banking term' in s.pending.casefold():resolved='Explain '+question+' in simple language'
                elif 'compare' in s.pending.casefold():resolved=('Compare '+question if re.search(r'compare two|compare.*relevant',s.pending,re.I) else s.pending+' and '+question)
                else:resolved=s.pending+'\nCustomer clarification: '+question
            elif s.turns and (len(question.split())<8 or re.search(r'what about|and for|और|uske|iske',question,re.I)):
                resolved=s.turns[-1]+'\nFollow-up: '+question
            s.updated=now
            return session_id,resolved,verdict

    def clarification_rounds(self,session_id: str | None) -> int:
        """How many times in a row this conversation has asked a question back.

        Reset by any turn that produced an answer, an escalation or a refusal,
        so a customer who gets one answer and then asks something new starts
        over rather than inheriting an old count.
        """
        with self.lock:
            s=self.sessions.get(session_id)
            return s.clarifications if s else 0

    def finish(self,session_id: str,question: str,result: dict,resolved: str | None = None) -> None:
        """Retain redacted user context; never store raw rejected input or secrets."""
        with self.lock:
            s=self.sessions.get(session_id)
            if s is None:return
            s.turns=(s.turns+[guard.redact(question)])[-6:]
            clarifying=result.get('status')=='clarify'
            s.pending=guard.redact(resolved or question) if clarifying else None
            s.clarifications=s.clarifications+1 if clarifying else 0
            s.updated=time.monotonic()
