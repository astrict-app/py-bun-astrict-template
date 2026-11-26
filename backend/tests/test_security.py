import httpx
from fastapi.testclient import TestClient
from app.main import app

USER = 'a48d119f-8825-44b7-9a25-f8da083d48a5'
HEADERS = {'X-Astrict-Auth-Type': 'session', 'X-Astrict-User-Id': USER}


def test_gateway_identity_and_health():
    with TestClient(app) as client:
        assert client.get('/api/health').json() == {'ok': True}
        assert client.get('/api/me').status_code == 401
        assert client.get('/api/me', headers=HEADERS).json() == {'user_id': USER}
        assert client.get('/api/me', headers={**HEADERS, 'X-Astrict-User-Id': 'invalid'}).status_code == 401


def test_write_requires_same_origin_and_auth():
    with TestClient(app) as client:
        body = {'user_id': USER, 'role': 'app-member'}
        assert client.post('/api/users/roles', json=body).status_code == 401
        assert client.post('/api/users/roles', headers={**HEADERS, 'Origin': 'https://evil.example'}, json=body).status_code == 403


def test_permission_fail_closed(monkeypatch):
    from app.services.access import check
    import asyncio
    from app.domain.identity import Identity
    from fastapi import HTTPException
    from uuid import UUID
    import pytest

    monkeypatch.setenv('ASTRICT_API_URL', 'https://invalid.example')
    monkeypatch.setenv('ASTRICT_WORKLOAD_TOKEN', 'test')
    async def unavailable(*args, **kwargs):
        raise httpx.ConnectError('unavailable')
    monkeypatch.setattr(httpx.AsyncClient, 'post', unavailable)
    with pytest.raises(HTTPException) as error:
        asyncio.run(check(Identity(UUID(USER)), 'app.users.manage'))
    assert error.value.status_code == 503


def test_role_assignment_forwards_verified_actor(monkeypatch):
    monkeypatch.setenv('ASTRICT_API_URL', 'https://workload.example')
    monkeypatch.setenv('ASTRICT_WORKLOAD_TOKEN', 'server-token')
    calls = []

    async def post(self, url, **kwargs):
        calls.append((url, kwargs))
        payload = {'allowed': True} if url.endswith('/permission-checks') else {'role': 'app-member'}
        return httpx.Response(200, json=payload, request=httpx.Request('POST', url))

    monkeypatch.setattr(httpx.AsyncClient, 'post', post)
    with TestClient(app) as client:
        response = client.post('/api/users/roles',
            headers={**HEADERS, 'X-Astrict-User-Assertion': 'verified-assertion'},
            json={'user_id': USER, 'role': 'app-member'})
    assert response.status_code == 200
    assert calls[0][1]['json']['permissions'] == ['app.users.manage']
    assert calls[1][1]['headers']['X-Astrict-Acting-User'] == 'verified-assertion'
    assert calls[1][1]['json'] == {'user_id': USER, 'role': 'app-member'}
