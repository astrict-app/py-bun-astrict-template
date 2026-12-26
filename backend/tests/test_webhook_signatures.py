"""Signature checks and refusals; nothing here needs a database."""

import base64
import hashlib
import hmac
import json
import time

import pytest
from fastapi.testclient import TestClient

from app.services.webhooks import Malformed, Rejected, github, standard, stripe
from app.webhooks import app

BODY = json.dumps({"id": "evt_1", "type": "invoice.paid"}).encode()
KEY = base64.b64encode(b"a-standard-secret").decode()


def sign(secret, message):
    return hmac.new(secret, message, hashlib.sha256)


def github_headers(body=BODY, secret="secret", **changes):
    return {
        "x-hub-signature-256": f"sha256={sign(secret.encode(), body).hexdigest()}",
        "x-github-event": "push",
        "x-github-delivery": "delivery-1",
        **changes,
    }


def stripe_headers(body=BODY, at=None):
    at = int(at or time.time())
    digest = sign(b"secret", f"{at}.".encode() + body).hexdigest()
    return {"stripe-signature": f"t={at},v1={'0' * 64},v1={digest},v0=x"}


def standard_headers(body=BODY, at=None):
    at = int(at or time.time())
    digest = sign(b"a-standard-secret", f"msg_1.{at}.".encode() + body).digest()
    return {
        "webhook-id": "msg_1",
        "webhook-timestamp": str(at),
        "webhook-signature": f"v1,AAAA v1,{base64.b64encode(digest).decode()}",
    }


def test_github_documented_example():
    # From GitHub's "Validating webhook deliveries". The signature passes; the
    # body is then refused because it is not JSON.
    headers = {"x-hub-signature-256": "sha256=757107ea0eb2509fc211221cce984b8a37570b6d7586c22c46f4379c8b043e17"}
    with pytest.raises(Malformed):
        github("It's a Secret to Everybody", headers, b"Hello, World!")


def test_standard_documented_example(monkeypatch):
    # From the Standard Webhooks reference libraries.
    monkeypatch.setattr(time, "time", lambda: 1614265330)
    headers = {
        "webhook-id": "msg_p5jXN8AQM9LWM0D4loKWxJek",
        "webhook-timestamp": "1614265330",
        "webhook-signature": "v1,g0hM9SsE+OTPJTGt/tmIKtSyZlE3uFJELVlNIOLJ1OE=",
    }
    with pytest.raises(Malformed, match="type"):
        standard("whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw", headers, b'{"test": 2432232314}')


def test_accepts_signed_deliveries():
    delivery = github("secret", github_headers(), BODY)
    assert (delivery.type, delivery.key) == ("push", "delivery-1")
    delivery = stripe("secret", stripe_headers(), BODY)
    assert (delivery.type, delivery.key) == ("invoice.paid", "evt_1")
    delivery = standard(f"whsec_{KEY}", standard_headers(), BODY)
    assert (delivery.type, delivery.key) == ("invoice.paid", "msg_1")


@pytest.mark.parametrize(
    "verify, secret, headers",
    [
        (github, "secret", {}),
        (github, "secret", github_headers(secret="other")),
        (github, "secret", github_headers(**{"x-hub-signature-256": "sha256=\xe9"})),
        (stripe, "secret", {}),
        (stripe, "secret", {"stripe-signature": "t=\u0661,v1=x"}),
        (stripe, "secret", stripe_headers(at=time.time() - 3600)),
        (stripe, "other", stripe_headers()),
        (standard, KEY, {}),
        (standard, KEY, standard_headers(at=time.time() + 3600)),
        (standard, "bm90LXRoZS1rZXk=", standard_headers()),
        (standard, "not base64!", standard_headers()),
    ],
)
def test_refuses_missing_wrong_and_old_signatures(verify, secret, headers):
    with pytest.raises(Rejected):
        verify(secret, headers, BODY)


@pytest.mark.parametrize(
    "verify, secret, headers",
    [
        (github, "secret", github_headers),
        (stripe, "secret", stripe_headers),
        (standard, KEY, standard_headers),
    ],
)
def test_refuses_a_changed_body(verify, secret, headers):
    with pytest.raises(Rejected):
        verify(secret, headers(), BODY + b" ")


def test_refusals_over_http(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_POOLED_URL", raising=False)
    monkeypatch.delenv("WEBHOOK_SECRET_STRIPE", raising=False)
    monkeypatch.setenv("WEBHOOK_SECRET_GITHUB", "secret")
    with TestClient(app) as client:
        assert client.get("/hooks/health").json() == {"ok": True}
        assert client.post("/hooks/unknown", content=BODY).status_code == 404
        assert client.post("/hooks/stripe", content=BODY).status_code == 503
        assert client.post("/hooks/github", content=BODY).status_code == 401
        for body in (b"no json", b"[]"):
            response = client.post("/hooks/github", content=body, headers=github_headers(body))
            assert response.status_code == 400
        big = b"x" * (5 * 1024 * 1024 + 1)
        assert client.post("/hooks/github", content=big).status_code == 413
        # Correct, but there is nowhere to store it: the sender must retry.
        assert client.post("/hooks/github", content=BODY, headers=github_headers()).status_code == 503


def test_private_routes_are_not_public():
    # app.main trusts gateway headers, so none of its routes may appear here.
    assert {route.path for route in app.routes} == {"/hooks/health", "/hooks/{source}"}
