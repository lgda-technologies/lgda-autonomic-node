"""Tests for human card checkout via Stripe Checkout Sessions (Route B).

Run:  python -m pytest tests/test_pay_stripe.py -v

Route A was ruled out 2026-12-08: the Base44 Vault bundle contains no code
that reads a ?track= / ?album= query param, so per-track Vault URLs would
land on the generic Vault with nothing pre-selected. Route B makes the node
own the checkout: POST /pay/stripe creates a Stripe Checkout Session for
one track ($5.99) / album ($14.99), GET /pay/card redirects the buyer to
it, GET /pay/success verifies the payment. Until STRIPE_SECRET_KEY is set
(Fly secret, owner-entered), /pay/stripe returns {enabled: false} and
/pay/card falls back to the Vault homepage — nothing breaks while the key
is missing. All Stripe calls here are faked; no real key, no network.
"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="lgda-test-stripe-"))
os.environ["RECEIPT_KEY_FILE"] = str(TMP / "receipt_key.json")
os.environ["X402_TRUST_KEY_FILE"] = str(TMP / "x402_trust_key.json")
os.environ["AUDIO_DIR"] = str(TMP / "audio")
(TMP / "audio").mkdir(exist_ok=True)
os.environ.setdefault("X402_NETWORK", "base-sepolia")
os.environ.setdefault("PAY_TO_ADDRESS", "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666")
# Make sure the key is unset unless a test sets it.
os.environ.pop("STRIPE_SECRET_KEY", None)

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

import app.main as main_module  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app, follow_redirects=False)

VAULT = "https://lgda-technologies.base44.app/vault"


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self._body = body

    @property
    def is_success(self):
        return 200 <= self.status_code < 300

    def json(self):
        return self._body


class FakeStripeClient:
    """Stands in for httpx.Client; records the call and returns canned
    Stripe Checkout Session payloads. No network."""

    calls = []

    def __init__(self, *args, **kwargs):
        self.kwargs = kwargs

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def post(self, url, data=None, **kwargs):
        FakeStripeClient.calls.append(("POST", url, data))
        assert url == "https://api.stripe.com/v1/checkout/sessions"
        assert data["mode"] == "payment"
        assert data["line_items[0][price_data][currency]"] == "usd"
        assert data["cancel_url"] == (
            "https://lgda-technologies.github.io/lgda-room/#catalog")
        return FakeResponse(200, {
            "id": "cs_test_123",
            "url": "https://checkout.stripe.com/c/pay/cs_test_123",
            "payment_status": "unpaid",
        })

    def get(self, url, **kwargs):
        FakeStripeClient.calls.append(("GET", url, None))
        assert url == (
            "https://api.stripe.com/v1/checkout/sessions/cs_test_123")
        return FakeResponse(200, {
            "id": "cs_test_123",
            "payment_status": "paid",
            "amount_total": 599,
            "currency": "usd",
            "metadata": {"kind": "track", "track_id": "midnight",
                         "album_id": ""},
        })


def _enable_stripe(monkeypatch):
    monkeypatch.setattr(main_module, "STRIPE_SECRET_KEY", "sk_test_fake")
    monkeypatch.setattr(main_module.httpx, "Client", FakeStripeClient)
    FakeStripeClient.calls.clear()


def test_pay_stripe_disabled_without_key():
    r = client.post("/pay/stripe", json={"track_id": "midnight"})
    assert r.status_code == 200
    assert r.json()["enabled"] is False
    assert r.json()["card_checkout_url"] == VAULT


def test_pay_card_falls_back_to_vault_without_key():
    r = client.get("/pay/card", params={"track_id": "midnight"})
    assert r.status_code == 307
    assert r.headers["location"] == VAULT


def test_pay_card_bare_falls_back_to_vault_without_key():
    r = client.get("/pay/card")
    assert r.status_code == 307
    assert r.headers["location"] == VAULT


def test_pay_card_unknown_track_404():
    r = client.get("/pay/card", params={"track_id": "no-such-track"})
    assert r.status_code == 404


def test_pay_card_unknown_album_404():
    r = client.get("/pay/card", params={"album_id": "no-such-album"})
    assert r.status_code == 404


def test_pay_stripe_creates_track_session(monkeypatch):
    _enable_stripe(monkeypatch)
    r = client.post("/pay/stripe", json={"track_id": "midnight"})
    assert r.status_code == 200
    body = r.json()
    assert body["enabled"] is True
    assert body["checkout_url"] == "https://checkout.stripe.com/c/pay/cs_test_123"
    assert body["checkout_session_id"] == "cs_test_123"
    assert body["amount_usd"] == 5.99
    assert body["track_id"] == "midnight"
    method, _url, data = FakeStripeClient.calls[0]
    assert method == "POST"
    assert data["line_items[0][price_data][unit_amount]"] == "599"
    assert "midnight" in data["success_url"]


def test_pay_stripe_creates_album_session(monkeypatch):
    _enable_stripe(monkeypatch)
    r = client.post("/pay/stripe", json={"album_id": "porter-ave"})
    assert r.status_code == 200
    body = r.json()
    assert body["enabled"] is True
    assert body["amount_usd"] == 14.99
    assert body["album_id"] == "porter-ave"
    _method, _url, data = FakeStripeClient.calls[0]
    assert data["line_items[0][price_data][unit_amount]"] == "1499"


def test_pay_stripe_requires_exactly_one_item(monkeypatch):
    _enable_stripe(monkeypatch)
    assert client.post("/pay/stripe", json={}).status_code == 400
    r = client.post("/pay/stripe", json={"track_id": "midnight",
                                         "album_id": "porter-ave"})
    assert r.status_code == 400


def test_pay_stripe_unknown_track_404(monkeypatch):
    _enable_stripe(monkeypatch)
    r = client.post("/pay/stripe", json={"track_id": "no-such-track"})
    assert r.status_code == 404


def test_pay_card_redirects_to_checkout_with_key(monkeypatch):
    _enable_stripe(monkeypatch)
    r = client.get("/pay/card", params={"track_id": "midnight"})
    assert r.status_code == 303
    assert r.headers["location"] == "https://checkout.stripe.com/c/pay/cs_test_123"


def test_pay_card_album_redirects_to_checkout_with_key(monkeypatch):
    _enable_stripe(monkeypatch)
    r = client.get("/pay/card", params={"album_id": "black-foot-ronin"})
    assert r.status_code == 303
    assert r.headers["location"] == "https://checkout.stripe.com/c/pay/cs_test_123"


def test_pay_success_paid_session(monkeypatch):
    _enable_stripe(monkeypatch)
    r = client.get("/pay/success", params={"session_id": "cs_test_123",
                                           "track_id": "midnight"})
    assert r.status_code == 200
    body = r.json()
    assert body["paid"] is True
    assert body["checkout_session_id"] == "cs_test_123"
    assert body["payment_tx"] == "cs_test_123"
    assert body["payment_network"] == "stripe"
    assert body["payment_rail"] == "stripe-checkout"
    assert body["track_id"] == "midnight"


def test_pay_success_requires_key():
    r = client.get("/pay/success", params={"session_id": "cs_test_123"})
    assert r.status_code == 503
    assert r.json()["paid"] is False
