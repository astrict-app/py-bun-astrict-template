"""The starter keeps delegation, retry keys and browser protections server-side."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.test_security import HEADERS


@pytest.fixture
def platform(monkeypatch):
    monkeypatch.setenv("ASTRICT_API_URL", "https://workload.example")
    monkeypatch.setenv("ASTRICT_WORKLOAD_TOKEN", "server-token")
    calls = []

    async def permission(self, url, **kwargs):
        return httpx.Response(
            200, json={"allowed": True}, request=httpx.Request("POST", url)
        )

    async def request(self, method, url, **kwargs):
        calls.append((method, url, kwargs))
        data = {
            "result": "invited",
            "user_id": None,
            "email": "new@example.test",
            "invitation_id": "d96314f9-1143-49b8-ab88-955c0f2cf17f",
        }
        return httpx.Response(201, json=data, request=httpx.Request(method, url))

    monkeypatch.setattr(httpx.AsyncClient, "post", permission)
    monkeypatch.setattr(httpx.AsyncClient, "request", request)
    return calls


def test_invite_forwards_assertion_and_retry_key_only_on_server(platform):
    with TestClient(app) as client:
        response = client.post(
            "/api/users/members",
            json={"email": "new@example.test"},
            headers={
                **HEADERS,
                "X-Astrict-User-Assertion": "verified-assertion",
                "Idempotency-Key": "retry-1",
            },
        )
    assert response.status_code == 201
    method, url, call = platform[0]
    assert (method, url) == ("POST", "https://workload.example/members")
    assert call["headers"] == {
        "Authorization": "Bearer server-token",
        "X-Astrict-Acting-User": "verified-assertion",
        "Idempotency-Key": "retry-1",
    }
    assert (
        "server-token" not in response.text
        and "verified-assertion" not in response.text
    )
    assert response.headers["cache-control"] == "no-store"


def test_rejects_cross_origin_missing_key_and_spoofed_scope(platform):
    with TestClient(app) as client:
        body = {"email": "new@example.test"}
        assert client.post("/api/users/members", json=body).status_code == 401
        assert (
            client.post(
                "/api/users/members",
                json=body,
                headers={**HEADERS, "Origin": "https://evil.example"},
            ).status_code
            == 403
        )
        assert (
            client.post("/api/users/members", json=body, headers=HEADERS).status_code
            == 422
        )
        assert (
            client.post(
                "/api/users/members",
                json={**body, "project_id": "another-project"},
                headers={**HEADERS, "Idempotency-Key": "key"},
            ).status_code
            == 422
        )
    assert platform == []


def test_internal_invitation_uses_separate_endpoint(platform):
    with TestClient(app) as client:
        response = client.post(
            "/api/users/organization-invitations",
            json={"email": "new@example.test"},
            headers={**HEADERS, "Idempotency-Key": "key"},
        )
    assert response.status_code == 201
    assert platform[0][1].endswith("/organization-invitations")


@pytest.mark.parametrize("status", [403, 409, 503])
def test_platform_denial_and_failure_are_preserved(platform, monkeypatch, status):
    async def request(self, method, url, **kwargs):
        return httpx.Response(
            status,
            json={"detail": "private platform error"},
            request=httpx.Request(method, url),
        )

    monkeypatch.setattr(httpx.AsyncClient, "request", request)
    with TestClient(app) as client:
        response = client.post(
            "/api/users/members",
            json={"email": "new@example.test"},
            headers={**HEADERS, "Idempotency-Key": "key"},
        )
    assert response.status_code == status
    assert "private platform error" not in response.text


def test_offline_capabilities_fail_closed(monkeypatch):
    monkeypatch.delenv("ASTRICT_API_URL", raising=False)
    monkeypatch.delenv("ASTRICT_WORKLOAD_TOKEN", raising=False)
    with TestClient(app) as client:
        assert client.get("/api/users/capabilities", headers=HEADERS).status_code == 503
