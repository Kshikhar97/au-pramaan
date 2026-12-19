"""Prototype operations authorization and a single-process client token bucket."""
import math
import os
import secrets
import threading
import time

from fastapi import HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer


bearer = HTTPBearer(auto_error=False, scheme_name='OperationsBearer')


async def require_admin(credentials: HTTPAuthorizationCredentials | None = Security(bearer)) -> None:
    """Fail closed; never include the supplied credential in a response or log."""
    configured = os.getenv('PRAMAAN_ADMIN_TOKEN', '')
    submitted = credentials.credentials if credentials else ''
    matches = secrets.compare_digest(submitted.encode('utf-8'), configured.encode('utf-8'))
    if not configured or not submitted or not matches:
        raise HTTPException(401, 'Unauthorized', headers={'WWW-Authenticate': 'Bearer', 'Cache-Control': 'no-store'})


class ClientLimiter:
    """Use socket addresses, never untrusted forwarded headers; bound retained keys."""

    def __init__(self, burst: int = 240, rate: float = 2.0, *, clock=time.monotonic, max_clients: int = 10000):
        if burst < 1 or not math.isfinite(rate) or rate <= 0:
            raise ValueError('Ask burst must be >= 1 and refill rate must be positive and finite')
        self.burst, self.rate, self.clock = burst, rate, clock
        self.max_clients = max_clients
        self.clients = {}
        self.lock = threading.Lock()
        self.last_sweep = clock()

    def take(self, address: str) -> int:
        """Return zero if admitted, otherwise whole seconds until another token."""
        with self.lock:
            now = self.clock()
            if now - self.last_sweep >= 60 or len(self.clients) >= self.max_clients:
                self.clients = {key: state for key, state in self.clients.items()
                                if state[0] + (now - state[1]) * self.rate < self.burst}
                self.last_sweep = now
            if address not in self.clients and len(self.clients) >= self.max_clients:
                return max(1, math.ceil(self.burst / self.rate))
            tokens, checked = self.clients.get(address, (float(self.burst), now))
            tokens = min(self.burst, tokens + max(0, now - checked) * self.rate)
            if tokens < 1:
                self.clients[address] = (tokens, now)
                return max(1, math.ceil((1 - tokens) / self.rate))
            self.clients[address] = (tokens - 1, now)
            return 0
