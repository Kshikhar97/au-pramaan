"""Cached robots rules with longest-match allow/disallow and explicit failure policy."""
from dataclasses import dataclass
import re,threading,time
from urllib.parse import urlsplit
import httpx
from typing import Any

AGENT='PramaanBot'
CACHE={};LOCK=threading.Lock()

class RobotsDenied(RuntimeError):
    """A crawler policy decision, distinct from a source HTTP check."""

@dataclass
class Rules:
    """Applicable path rules; equal-length Allow wins over Disallow."""
    paths: list[tuple[str,bool]]
    error: str | None = None

    def allowed(self,url: str) -> bool:
        if self.error:return False
        parsed=urlsplit(url);path=parsed.path+('?' +parsed.query if parsed.query else '')
        matches=[]
        for pattern,allow in self.paths:
            if not pattern:continue
            regex=re.escape(pattern).replace(r'\*','.*')
            if regex.endswith(r'\$'):regex=regex[:-2]+'$'
            if re.match(regex,path):matches.append((len(pattern.replace('*','').rstrip('$')),allow))
        return max(matches,default=(0,True))[1]


def parse(text: str,agent: str = AGENT) -> Rules:
    """Select the most specific matching user-agent group and merge ties."""
    groups=[];agents=[];paths=[];has_rules=False
    for line in text.splitlines()+['User-agent: __END__']:
        line=line.split('#',1)[0].strip()
        if ':' not in line:continue
        key,value=(part.strip() for part in line.split(':',1));key=key.lower()
        if key=='user-agent':
            if has_rules:groups.append((agents,paths));agents=[];paths=[];has_rules=False
            agents.append(value.casefold())
        elif key in ('allow','disallow') and agents:
            has_rules=True;paths.append((value,key=='allow'))
    applicable=[]
    for names,paths in groups:
        lengths=[0 if name=='*' else len(name) for name in names if name=='*' or name in agent.casefold()]
        if lengths:applicable.append((max(lengths),paths))
    best=max((length for length,paths in applicable),default=-1)
    return Rules([rule for length,paths in applicable if length==best for rule in paths])


def check(url: str,client: httpx.Client | None = None) -> Rules:
    """Refresh per-origin policy every 24h; server/network failures fail closed."""
    parts=urlsplit(url);origin=f'{parts.scheme}://{parts.netloc}'
    with LOCK:
        cached=CACHE.get(origin)
        if cached and time.monotonic()-cached[0]<86400:return cached[1]
        own=client is None
        client=client or httpx.Client(timeout=20,follow_redirects=True,headers={'User-Agent':AGENT})
        try:
            response=client.get(origin+'/robots.txt')
            if response.status_code==404:rules=Rules([])
            elif response.status_code>=400:rules=Rules([],f'robots.txt HTTP {response.status_code}')
            else:rules=parse(response.text)
        except httpx.HTTPError as exc:rules=Rules([],f'robots.txt unavailable: {type(exc).__name__}')
        finally:
            if own:client.close()
        CACHE[origin]=(time.monotonic(),rules);return rules


def require(url: str) -> None:
    """Reject excluded paths before any document request or browser fallback."""
    rules=check(url)
    if not rules.allowed(url):raise RobotsDenied(rules.error or 'Excluded by robots.txt')


async def attach(page: Any) -> None:
    """Guard browser document redirects as well as their initial navigation."""
    import asyncio
    async def intercept(route):
        if route.request.is_navigation_request():
            try:await asyncio.to_thread(require,route.request.url)
            except RobotsDenied:
                await route.abort('blockedbyclient');return
        await route.continue_()
    await page.route('**/*',intercept)
