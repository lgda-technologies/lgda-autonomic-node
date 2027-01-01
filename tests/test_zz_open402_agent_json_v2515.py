"""open-402 verified fix v2.5.16 (2026-12-30, issue #129):
/.well-known/agent.json validates against the agent.json spec
(agent-json-validate 1.4.0: version in 1.0-1.4, origin matching
the serving domain, payout_address) while keeping the A2A card
fields and Ed25519 signature; agent-card.json stays the pure
signed A2A card. Paid doors unchanged."""
import re

from fastapi.testclient import TestClient

import app.main as m

client = TestClient(m.app, raise_server_exceptions=False)

ORIGIN_RE = re.compile(
    r"^[a-zA-Z0-9]([a-zA-Z0-9-]*[a-zA-Z0-9])?"
    r"(\.[a-zA-Z0-9]([a-zA-Z0-9-]*[a-zA-Z0-9])?)*$")
INTENT_RE = re.compile(r"^[a-z][a-z0-9_]*$")


def test_agent_json_validates_against_agent_json_spec():
    r = client.get("/.well-known/agent.json")
    assert r.status_code == 200
    doc = r.json()
    # Required agent.json spec fields (validator 1.4.0 errors were:
    # invalid version, missing origin, missing payout_address).
    assert doc["version"] in ("1.0", "1.1", "1.2", "1.3", "1.4")
    assert ORIGIN_RE.match(doc["origin"])
    assert doc["origin"] == "lgda-music.fly.dev"
    assert doc["payout_address"] == m.PAY_TO_ADDRESS
    assert doc["display_name"] == "LGDA Agent"
    assert len(doc["description"]) <= 500
    nets = doc["payments"]["x402"]["networks"]
    assert nets == [{"network": "base", "asset": "USDC",
                     "contract": m.USDC_ASSETS["base"]}]
    names = [i["name"] for i in doc["intents"]]
    assert len(names) == len(set(names))
    for intent in doc["intents"]:
        assert INTENT_RE.match(intent["name"])
        assert intent["description"]
        assert intent["endpoint"].startswith("/")
        assert intent["method"] in ("GET", "POST", "PUT", "DELETE")
        assert intent["price"]["currency"] == "USDC"
        assert intent["price"]["amount"] > 0
    by_name = {i["name"]: i for i in doc["intents"]}
    assert by_name["utility_bundle"]["endpoint"] == "/bundle"
    assert by_name["utility_bundle"]["price"]["amount"] == 0.05
    assert by_name["track_ownership"]["price"]["amount"] == 5.99
    assert by_name["album_ownership"]["price"]["amount"] == 14.99


def test_agent_json_keeps_a2a_fields_and_signature():
    doc = client.get("/.well-known/agent.json").json()
    assert doc["name"] == "LGDA Agent"
    assert doc["protocolVersion"] == "0.3.0"
    assert doc["x-lgda-node-version"] == "2.5.18"
    assert doc["x-a2a-agent-card"].endswith(
        "/.well-known/agent-card.json")
    assert doc["skills"][0]["id"] == "utility-bundle"
    assert doc["signatures"][0]["algorithm"] == "Ed25519"
    assert doc["proof"]["created_for_version"] == "2.5.18"


def test_agent_card_json_unchanged_pure_a2a():
    card = client.get("/.well-known/agent-card.json").json()
    assert card["version"] == "2.5.18"
    assert "origin" not in card
    assert "payout_address" not in card
    assert "intents" not in card
    assert card["signatures"][0]["algorithm"] == "Ed25519"


def test_paid_doors_unchanged_402():
    for path in ("/bundle", "/evidence", "/play", "/check-in"):
        r = client.get(path)
        assert r.status_code == 402
        a = r.json()["accepts"][0]
        assert a["maxAmountRequired"] == "50000"
        assert a["payTo"] == m.PAY_TO_ADDRESS
    assert client.get("/healthz").json()["version"] == "2.5.18"
