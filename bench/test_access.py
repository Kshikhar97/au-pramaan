"""Operations refusals and client throttling; no corpus, model or network."""
import logging
import math
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from pramaan import ledger
from pramaan.access import ClientLimiter
from pramaan.api import create_app


TOKEN = 'fixture-token-not-a-secret'
AUTH = {'Authorization': 'Bearer ' + TOKEN}
PROTECTED = ['/admin', '/web/admin.html', '/v1/crawl/status', '/v1/conflicts', '/v1/operations/health', '/v1/refresh']


class StubRefresh:
    """A route-only stub: triggering can never call refresh_corpus."""
    def __init__(self, *args, **kwargs):
        self.calls = []

    def start(self): pass
    async def close(self): pass
    def status(self): return {'status': 'fixture', 'active': False}
    async def trigger(self, origin):
        self.calls.append(origin)
        return {'job_id': 1, 'status': 'fixture'}


class StubEngine:
    chunk_count = 1
    def answer(self, question, k=12):
        return {'answer': 'Fixture answer', 'citations': [], 'status': 'answered', 'verified': True}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv('PRAMAAN_ADMIN_TOKEN', TOKEN)
    monkeypatch.setenv('PRAMAAN_MANUAL_REFRESH_ENABLED', '0')
    monkeypatch.setenv('PRAMAAN_SCHEDULE_REFRESH', '0')
    monkeypatch.setenv('PRAMAAN_ASK_BURST', '240')
    monkeypatch.setenv('PRAMAAN_ASK_RATE_PER_SECOND', '2')
    connect = ledger.connect
    monkeypatch.setattr(ledger, 'connect', lambda: connect(tmp_path / 'test.db'))
    monkeypatch.setattr('pramaan.refresh.RefreshService', StubRefresh)
    monkeypatch.setattr('pramaan.api.crawl_status', lambda: {'indexed_documents': 7})
    monkeypatch.setattr('pramaan.api.conflict_queue', lambda: {'families': []})
    with TestClient(create_app(StubEngine)) as c:
        yield c


def operations(client, path, headers=None):
    return client.request('POST' if path == '/v1/refresh' else 'GET', path, headers=headers or {})


@pytest.mark.parametrize('path', PROTECTED)
@pytest.mark.parametrize('mode', ['missing', 'wrong', 'unset'])
def test_operations_refuse_uniformly(client, monkeypatch, path, mode, caplog):
    headers = {} if mode == 'missing' else {'Authorization': 'Bearer wrong-fixture-value'}
    if mode == 'unset':
        monkeypatch.delenv('PRAMAAN_ADMIN_TOKEN')
        headers = AUTH
    with caplog.at_level(logging.INFO):
        response = operations(client, path, headers)
    assert response.status_code == 401
    assert response.json() == {'detail': 'Unauthorized'}
    assert response.headers['www-authenticate'] == 'Bearer'
    assert TOKEN not in response.text + caplog.text
    assert 'wrong-fixture-value' not in response.text + caplog.text
    assert not client.app.state.refresh_service.calls


@pytest.mark.parametrize('path', [p for p in PROTECTED if p != '/v1/refresh'])
def test_authorized_reads(client, path):
    response = operations(client, path, AUTH)
    assert response.status_code == 200
    assert TOKEN not in response.text


def test_empty_token_fails_closed(client, monkeypatch):
    monkeypatch.setenv('PRAMAAN_ADMIN_TOKEN', '')
    assert client.get('/admin', headers=AUTH).status_code == 401


@pytest.mark.parametrize('path', ['/web/ADMIN.HTML','/web/Admin.html','/web/%61dmin.html','/web/admin.html.','/web/admin.html::$DATA'])
def test_static_path_variants_cannot_bypass_auth(client, path):
    response=client.get(path)
    assert response.status_code == 401
    assert response.json() == {'detail': 'Unauthorized'}


def test_wrong_scheme_refused(client):
    assert client.get('/admin', headers={'Authorization': 'Basic ' + TOKEN}).status_code == 401


def test_manual_flag_default_off_and_authenticated_off(client, monkeypatch):
    monkeypatch.delenv('PRAMAAN_MANUAL_REFRESH_ENABLED')
    assert client.post('/v1/refresh', headers=AUTH).status_code == 403
    monkeypatch.setenv('PRAMAAN_MANUAL_REFRESH_ENABLED', '0')
    assert client.post('/v1/refresh', headers=AUTH).status_code == 403
    assert not client.app.state.refresh_service.calls
    assert client.get('/v1/crawl/status', headers=AUTH).json()['manual_refresh_enabled'] is False


def test_enabled_flag_still_needs_auth_and_calls_only_stub(client, monkeypatch):
    monkeypatch.setenv('PRAMAAN_MANUAL_REFRESH_ENABLED', '1')
    assert client.post('/v1/refresh').status_code == 401
    assert not client.app.state.refresh_service.calls
    assert client.post('/v1/refresh', headers=AUTH).status_code == 202
    assert client.app.state.refresh_service.calls == ['manual']


def test_public_health_and_ask_without_admin_token(client, monkeypatch):
    monkeypatch.delenv('PRAMAAN_ADMIN_TOKEN')
    assert set(client.get('/v1/health').json()) == {'status', 'ready', 'encoder_ready', 'encoder_error'}
    assert client.post('/v1/ask', json={'question': 'Fixture question'}).status_code == 200
    assert client.get('/admin/login').status_code == 200


def test_token_never_accepted_from_query_or_cookie(client):
    assert client.get('/admin?token=' + TOKEN).status_code == 401
    assert client.get('/admin', headers={'Cookie': 'token=' + TOKEN}).status_code == 401


def test_constant_time_credential_comparison(client):
    with patch('pramaan.access.secrets.compare_digest', return_value=False) as compare:
        assert client.get('/admin', headers=AUTH).status_code == 401
    compare.assert_called_once_with(TOKEN.encode(), TOKEN.encode())


def test_limiter_exceeded_retry_and_refill(client):
    now = [0.0]
    client.app.state.client_limiter = ClientLimiter(burst=1, rate=.5, clock=lambda: now[0])
    payload = {'question': 'Fixture question'}
    assert client.post('/v1/ask', json=payload).status_code == 200
    response = client.post('/v1/ask', json=payload)
    assert response.status_code == 429
    assert response.headers['retry-after'] == '2'
    assert response.headers['x-ratelimit-limit'] == '1'
    assert response.json()['detail']['refill_per_second'] == .5
    now[0] = 2.0
    assert client.post('/v1/ask', json=payload).status_code == 200


def test_forwarded_header_cannot_reset_bucket(client):
    client.app.state.client_limiter = ClientLimiter(burst=1, rate=.001)
    payload = {'question': 'Fixture question'}
    assert client.post('/v1/ask', json=payload, headers={'X-Forwarded-For': '192.0.2.1'}).status_code == 200
    assert client.post('/v1/ask', json=payload, headers={'X-Forwarded-For': '192.0.2.2'}).status_code == 429
    assert client.get('/v1/health').status_code == 200


def test_distinct_clients_and_idle_cleanup():
    now = [0.0]
    limiter = ClientLimiter(1, 1, clock=lambda: now[0], max_clients=2)
    assert limiter.take('a') == limiter.take('b') == 0
    assert limiter.take('c') == 1
    now[0] = 2
    assert limiter.take('c') == 0
    assert len(limiter.clients) == 1


def test_defaults_leave_benchmark_and_entire_burst_curve_unthrottled():
    limiter = ClientLimiter(clock=lambda: 0)
    assert all(limiter.take('same-client') == 0 for _ in range(60 + 5 + 10 + 20 + 40))


def test_environment_configures_live_bucket(client, monkeypatch):
    monkeypatch.setenv('PRAMAAN_ASK_BURST', '2')
    monkeypatch.setenv('PRAMAAN_ASK_RATE_PER_SECOND', '.001')
    with TestClient(create_app(StubEngine)) as configured:
        assert configured.app.state.client_limiter.burst == 2
        assert configured.app.state.client_limiter.rate == .001
        for _ in range(2):
            assert configured.post('/v1/ask', json={'question': 'Fixture question'}).status_code == 200
        assert configured.post('/v1/ask', json={'question': 'Fixture question'}).status_code == 429


@pytest.mark.parametrize('burst,rate', [(0, 2), (1, 0), (1, -1), (1, math.nan), (1, math.inf)])
def test_invalid_limit_configuration_fails(burst, rate):
    with pytest.raises(ValueError): ClientLimiter(burst, rate)


def test_operations_security_documented_in_openapi(client):
    paths = client.get('/openapi.json').json()['paths']
    assert paths['/v1/refresh']['post']['security'] == [{'OperationsBearer': []}]
    assert 'security' not in paths['/v1/ask']['post']
