"""Signed agent card v2.5.14 (2026-12-30): signatures[] + proof on
/.well-known/agent.json and agent-card.json, Ed25519 over canonical
JSON of the card without signatures/proof, verifiable against the
published receipt key. Dennery ownership-proof txt route.
v2.5.16: agent.json is dual-format (agent.json spec version "1.4",
node version in x-lgda-node-version); agent-card.json keeps
version=node version. Both stay signed."""
import base64
import json

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi.testclient import TestClient

import app.main as m

client = TestClient(m.app, raise_server_exceptions=False)


def _verify(card):
    sig = card["signatures"][0]
    assert sig["algorithm"] == "Ed25519"
    assert card["proof"]["signature_b64"] == sig["signature_b64"]
    payload = {k: v for k, v in card.items()
               if k not in ("signatures", "proof")}
    pub = Ed25519PublicKey.from_public_bytes(
        base64.b64decode(sig["public_key_b64"]))
    pub.verify(base64.b64decode(sig["signature_b64"]),
               m.canonical_json(payload))  # raises if invalid
    return sig


def test_agent_card_signed_and_verifies():
    for path in ("/.well-known/agent.json",
                 "/.well-known/agent-card.json"):
        r = client.get(path)
        assert r.status_code == 200
        card = r.json()
        if path.endswith("agent.json"):
            assert card["version"] == "1.4"
            assert card["x-lgda-node-version"] == "2.5.17"
        else:
            assert card["version"] == "2.5.17"
        assert card["proof"]["created_for_version"] == "2.5.17"
        assert card["skills"][0]["id"] == "utility-bundle"
        sig = _verify(card)
        key = client.get("/.well-known/receipt-key").json()
        assert sig["key_id"] == key["key_id"]
        assert sig["public_key_b64"] == key["public_key_b64"]


def test_card_signature_detects_tamper():
    card = client.get("/.well-known/agent.json").json()
    card["description"] = "tampered"
    try:
        _verify(card)
        raise AssertionError("tampered card verified")
    except Exception as e:
        assert not isinstance(e, AssertionError)


def test_dennery_proof_route():
    r = client.get("/.well-known/dennery-tools-verification.txt")
    assert r.status_code == 200
    assert r.text.strip() == m.DENNERY_PROOF_TOKEN
    assert r.text.strip().startswith("dtd-")


def test_doors_unchanged_402():
    for path in ("/bundle", "/evidence", "/play", "/check-in"):
        r = client.get(path)
        assert r.status_code == 402
        a = r.json()["accepts"][0]
        assert a["maxAmountRequired"] == "50000"
        assert a["payTo"] == m.PAY_TO_ADDRESS
    assert client.get("/healthz").json()["version"] == "2.5.17"
