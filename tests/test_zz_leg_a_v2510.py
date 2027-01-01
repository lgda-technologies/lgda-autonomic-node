"""v2.5.13 leg A (2026-12-30): $0.05-first manifest + baseUrl,
/llms.txt, agents-only agent-card, receipt repeat trigger.
No price/payTo/payment change."""
from fastapi.testclient import TestClient

import app.main as m

client = TestClient(m.app, raise_server_exceptions=False)


def test_manifest_005_first_with_base_url():
    man = client.get("/.well-known/x402.json").json()
    assert man["baseUrl"] == m.BASE_URL
    assert man["payTo"] == "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666"
    first3 = [r["resource"].rsplit("/", 1)[-1] for r in man["resources"][:4]]
    assert first3 == ["bundle", "evidence", "play", "check-in"]
    amounts = [r["accepts"][0]["amount"] for r in man["resources"]]
    assert amounts[:4] == ["50000"] * 4
    assert set(amounts[4:]) == {"5990000", "14990000"}
    assert [e["path"] for e in man["endpoints"]] == [
        "/bundle", "/evidence", "/play", "/check-in", "/stream", "/stream"]
    assert len(man["description"]) < 500
    assert man["description"].index("$0.05") < man["description"].index("$5.99")
    assert all(len(r["description"]) < 500 for r in man["resources"])
    assert [t["name"] for t in man["tools"][:4]] == ["bundle", "evidence", "play", "check-in"]
    assert all(t["paid"] and t["currency"] == "USDC" for t in man["tools"])
    assert man["tools"][0]["price"] == "0.05"
    assert man["tools"][0]["amount"] == "50000"
    assert man["tools"][0]["path"].startswith("https://")


def test_llms_txt():
    r = client.get("/llms.txt")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    t = r.text
    assert t.index("/evidence") < t.index("$5.99") < t.index("$14.99")
    for needle in ["$0.05", "50000", "20%", "?ref=", "/attributions",
                   "$0.35", "0 organic", "second session tomorrow",
                   "/terms", "/privacy", "/support", "agent-card",
                   "receipt-key", "eip155:8453"]:
        assert needle in t, needle


def test_agent_card_agents_only():
    card = client.get("/.well-known/agent-card.json").json()
    assert card["version"] == "2.5.18"
    assert card["protocolVersion"] == "0.3.0"
    assert card["tags"]
    ids = [sk["id"] for sk in card["skills"]]
    assert ids[:4] == ["utility-bundle", "evidence-packet", "state-session", "daily-check-in"]
    assert "pilot-scope" not in ids and "cohort-proof" not in ids
    blob = str(card).lower()
    assert "b2b" not in blob and "pilot" not in blob
    assert len(card["description"]) < 500
    assert card["description"].index("$0.05") < card["description"].index("$5.99")
    assert all(len(sk["description"]) < 500 for sk in card["skills"])


def test_receipt_repeat_trigger():
    relay = m.receipt_next_action("play", ["midnight"])
    repeat = next(s for s in relay["steps"] if s["action"] == "repeat_session")
    assert "Second session tomorrow" in repeat["note"]
    assert "$0.05" in repeat["note"] and "signed receipt" in repeat["note"]
    assert repeat["price_usdc"] == "0.05"
