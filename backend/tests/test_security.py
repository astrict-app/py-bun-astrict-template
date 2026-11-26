import httpx
from fastapi.testclient import TestClient
from app.main import app

USER = 'a48d119f-8825-44b7-9a25-f8da083d48a5'
HEADERS = {'X-Astrict-Auth-Type': 'session', 'X-Astrict-User-Id': USER}


def test_gateway_identity_and_health(monkeypatch):
    monkeypatch.delenv('ASTRICT_API_URL', raising=False)
    monkeypatch.delenv('ASTRICT_WORKLOAD_TOKEN', raising=False)
    with TestClient(app) as client:
        assert client.get('/api/health').json() == {'ok': True}
        assert client.get('/api/me').status_code == 401
        response = client.get('/api/me', headers=HEADERS)
        assert response.json() == {'user_id': USER, 'name': None, 'avatar_ink': None, 'avatar_subject': None, 'profile_status': 'unavailable'}
        assert response.headers['cache-control'] == 'no-store'
        assert client.get('/api/me', headers={**HEADERS, 'X-Astrict-User-Id': 'invalid'}).status_code == 401


def test_me_returns_only_current_user_across_directory_pages(monkeypatch):
    monkeypatch.setenv('ASTRICT_API_URL', 'https://workload.example')
    monkeypatch.setenv('ASTRICT_WORKLOAD_TOKEN', 'server-token')
    calls = []

    async def get(self, url, **kwargs):
        calls.append((url, kwargs))
        member = {'user_id': USER, 'name': 'Example User', 'avatar_ink': '#335f9b', 'avatar_subject': 'opaque'}
        other = {'user_id': 'c78d119f-8825-44b7-9a25-f8da083d48a5', 'name': 'Another User', 'avatar_ink': '#123456', 'avatar_subject': 'other'}
        page = {'members': [other], 'next_offset': 100} if kwargs['params']['offset'] == 0 else {'members': [member], 'next_offset': None}
        return httpx.Response(200, json=page, request=httpx.Request('GET', url))

    monkeypatch.setattr(httpx.AsyncClient, 'get', get)
    with TestClient(app) as client:
        response = client.get('/api/me', headers=HEADERS)
    assert response.json() == {'user_id': USER, 'name': 'Example User', 'avatar_ink': '#335f9b', 'avatar_subject': 'opaque', 'profile_status': 'available'}
    assert [call[1]['params']['offset'] for call in calls] == [0, 100]
    assert calls[0][1]['headers']['Authorization'] == 'Bearer server-token'
    assert 'server-token' not in response.text
    assert 'Another User' not in response.text


def test_me_handles_missing_member_and_directory_failure(monkeypatch):
    monkeypatch.setenv('ASTRICT_API_URL', 'https://workload.example')
    monkeypatch.setenv('ASTRICT_WORKLOAD_TOKEN', 'server-token')

    async def empty(self, url, **kwargs):
        return httpx.Response(200, json={'members': [], 'next_offset': None}, request=httpx.Request('GET', url))

    monkeypatch.setattr(httpx.AsyncClient, 'get', empty)
    with TestClient(app) as client:
        assert client.get('/api/me', headers=HEADERS).json()['profile_status'] == 'not_found'

    async def unavailable(self, url, **kwargs):
        raise httpx.ConnectError('unavailable')

    monkeypatch.setattr(httpx.AsyncClient, 'get', unavailable)
    with TestClient(app) as client:
        result = client.get('/api/me', headers=HEADERS).json()
    assert result['user_id'] == USER
    assert result['profile_status'] == 'unavailable'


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
