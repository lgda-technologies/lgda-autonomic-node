"""JSON evidence endpoint (2026-12-30): $0.05 x402, JSON mime,
signed packet, AgenticRouter-buyable."""
import base64
import json

from fastapi.testclient import TestClient

import app.main as m

client = TestClient(m.app, raise_server_exceptions=False)


def test_evidence_unpaid_402_json():
    r = client.get("/evidence")
    assert r.status_code == 402
    a = r.json()["accepts"][0]
    assert a["payTo"] == m.PAY_TO_ADDRESS
    assert a["maxAmountRequired"] == "50000"
    assert a["mimeType"] == "application/json"
    assert len(a["description"]) <= 500
    v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
    assert v2["resource"]["mimeType"] == "application/json"
    assert len(v2["resource"]["description"]) <= 500
    assert v2["extensions"]["bazaar"]["info"]["output"]["type"] == "json"
    assert v2["accepts"][0]["amount"] == "50000"


def test_evidence_paid_returns_signed_json(monkeypatch):
    def fake(path, payload):
        if path == "/verify":
            return {"isValid": True, "payer": "0xbuyer"}
        return {"success": True, "transaction": "0xtx",
                "network": "eip155:84532", "payer": "0xbuyer"}
    monkeypatch.setattr(m, "_facilitator_post", fake)
    r402 = client.get("/evidence")
    v2 = json.loads(base64.b64decode(r402.headers["payment-required"]))
    payload = {
        "x402Version": 2,
        "resource": v2["resource"],
        "accepted": v2["accepts"][0],
        "payload": {
            "signature": "0x" + "ab" * 65,
            "authorization": {
                "from": "0xbuyer", "to": m.PAY_TO_ADDRESS,
                "value": "50000", "validAfter": "1",
                "validBefore": "9999999999", "nonce": "0x" + "cd" * 32,
            },
        },
    }
    header = base64.b64encode(json.dumps(payload).encode()).decode()
    r = client.get("/evidence", headers={"PAYMENT-SIGNATURE": header})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/json")
    packet = r.json()
    assert packet["kind"] == "lgda_evidence_packet"
    assert packet["track"]["track_id"] == "midnight"
    assert packet["payment"]["transaction"] == "0xtx"
    assert packet["payment"]["payTo"] == m.PAY_TO_ADDRESS
    sig = packet["receipt"]["signature_b64"]
    unsigned = {k: v for k, v in packet.items() if k != "receipt"}
    assert m.RECEIPT_KEY.verify(unsigned, sig)
    # Catalog proof + settlement baseline (2026-12-30 spec).
    assert packet["catalog"]["tracks"] == 27
    assert packet["catalog"]["albums"] == 9
    assert "midnight" in packet["catalog"]["track_ids"]
    assert packet["catalog"]["sha256"] == m._catalog_proof()["sha256"]
    assert len(packet["catalog"]["sha256"]) == 64
    base = packet["settlement_baseline"]
    assert base["as_of"] == "2026-12-30"
    assert base["amount_usdc"] == "0.30"
    assert base["transactions"] == 6
    assert packet["track"]["evidence"]["session_count"] >= 0


def test_evidence_post_unpaid_402_json():
    r = client.post("/evidence?track_id=midnight&session_id=s1")
    assert r.status_code == 402
    assert r.json()["accepts"][0]["mimeType"] == "application/json"
    assert r.json()["accepts"][0]["maxAmountRequired"] == "50000"


def test_evidence_in_manifest_and_pricing():
    man = client.get("/.well-known/x402.json").json()
    assert any(r["resource"].endswith("/evidence") for r in man["resources"])
    assert any(t["id"] == "evidence-packet" for t in man["pricing_ladder"])


def test_evidence_description_canonical_everywhere():
    assert len(m.EVIDENCE_DESCRIPTION) < 500
    man = client.get("/.well-known/x402.json").json()
    ev = [r for r in man["resources"] if r["resource"].endswith("/evidence")]
    assert ev and ev[0]["description"] == m.EVIDENCE_DESCRIPTION
    assert man["resources"][0]["resource"].endswith("/bundle")
    assert man["resources"][1]["resource"].endswith("/evidence")
    assert man["pricing_ladder"][0]["id"] == "utility-bundle"
    assert man["pricing_ladder"][1]["id"] == "evidence-packet"
    card = client.get("/.well-known/agent-card.json").json()
    skill = [x for x in card["skills"] if x["id"] == "evidence-packet"][0]
    assert skill["description"] == m.EVIDENCE_DESCRIPTION
    cat = client.get("/catalog").json()
    assert cat["evidence_packet_price_usd"] == 0.05
    assert cat["doors"]["evidence"].endswith("/evidence")
    assert cat["pricing_ladder"][0]["id"] == "utility-bundle"
    cov = m._evidence_coverage()
    assert cov["tracks_total"] == 27
    assert cov["tracks_with_valid_sessions"] == 6
    assert cov["valid_sessions"] == 24 and cov["total_sessions"] == 28
