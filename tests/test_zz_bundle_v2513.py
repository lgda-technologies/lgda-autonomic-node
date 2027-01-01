"""Utility bundle + repeat trigger v2.5.13 (2026-12-30): fourth
$0.05 JSON door, signed packet, structured repeat trigger on
bundle/evidence/receipt/history, bundle-first discovery."""
import base64
import json
import time

from fastapi.testclient import TestClient

import app.main as m

client = TestClient(m.app, raise_server_exceptions=False)


def _paid_header(monkeypatch, path):
    def fake(fpath, payload):
        if fpath == "/verify":
            return {"isValid": True, "payer": "0xbuyer"}
        return {"success": True, "transaction": "0xtx-bundle",
                "network": "eip155:84532", "payer": "0xbuyer"}
    monkeypatch.setattr(m, "_facilitator_post", fake)
    r402 = client.get(path)
    assert r402.status_code == 402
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
    return base64.b64encode(json.dumps(payload).encode()).decode()


def test_bundle_unpaid_402_json():
    r = client.get("/bundle")
    assert r.status_code == 402
    a = r.json()["accepts"][0]
    assert a["payTo"] == m.PAY_TO_ADDRESS
    assert a["maxAmountRequired"] == "50000"
    assert a["mimeType"] == "application/json"
    assert a["description"] == m.BUNDLE_DESCRIPTION
    assert len(a["description"]) < 500
    v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
    assert v2["resource"]["mimeType"] == "application/json"
    assert v2["resource"]["description"] == a["description"]
    assert v2["accepts"][0]["amount"] == "50000"
    for tag in ("bundle", "evidence", "session-plan"):
        assert tag in v2["resource"]["tags"]
    assert v2["extensions"]["bazaar"]["info"]["output"]["type"] == "json"
    r2 = client.post("/bundle?session_id=s1&agent_id=agent-x")
    assert r2.status_code == 402
    assert r2.json()["accepts"][0]["maxAmountRequired"] == "50000"


def test_bundle_paid_signed_packet(monkeypatch):
    header = _paid_header(monkeypatch, "/bundle?agent_id=agent-x")
    r = client.get("/bundle?agent_id=agent-x",
                   headers={"PAYMENT-SIGNATURE": header})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/json")
    packet = r.json()
    assert packet["kind"] == "lgda_utility_bundle"
    assert packet["version"] == "2.5.18"
    assert packet["payment"]["transaction"] == "0xtx-bundle"
    assert packet["payment"]["payTo"] == m.PAY_TO_ADDRESS
    sig = packet["receipt"]["signature_b64"]
    unsigned = {k: v for k, v in packet.items() if k != "receipt"}
    assert m.RECEIPT_KEY.verify(unsigned, sig)
    # Measured tracks: only valid-session tracks, ranked by count.
    measured = packet["measured_tracks"]
    assert len(measured) == 6
    counts = [t["evidence"]["valid_sessions"] for t in measured]
    assert counts == sorted(counts, reverse=True)
    assert measured[0]["track_id"] == "higher-ground"
    assert packet["evidence_coverage"]["valid_sessions"] == 24
    assert packet["evidence_coverage"]["total_sessions"] == 28
    # Session plan prefilled, no audio granted.
    plan = packet["session_plan"]
    assert plan["recommended_first_track"] == "higher-ground"
    assert "track_id=higher-ground" in plan["play_call"]["endpoint"]
    assert "agent_id=agent-x" in plan["play_call"]["endpoint"]
    assert "no audio" in packet["terms"]
    # Repeat trigger: prefilled, due issued+20h..+28h, price exact.
    trig = packet["repeat_trigger"]
    issued = packet["issued_at_unix"]
    assert trig["due_window"]["earliest_at_unix"] == issued + 20 * 3600
    assert trig["due_window"]["due_at_unix"] == issued + 28 * 3600
    assert trig["price_usd"] == 0.05
    assert trig["price_usdc_atomic"] == "50000"
    assert "/check-in?track_id=" in trig["endpoint"]
    assert "agent_id=agent-x" in trig["endpoint"]
    # No efficacy claim anywhere in the packet copy.
    blob = json.dumps(packet).lower()
    for word in ("efficacious", "clinically", "guaranteed effect",
                 "reduces stress", "lowers heart"):
        assert word not in blob


def test_evidence_and_receipt_carry_repeat_trigger(monkeypatch):
    header = _paid_header(monkeypatch, "/evidence?agent_id=agent-y")
    r = client.get("/evidence?agent_id=agent-y",
                   headers={"PAYMENT-SIGNATURE": header})
    assert r.status_code == 200
    packet = r.json()
    trig = packet["repeat_trigger"]
    assert trig["due_window"]["due_at_unix"] == \
        packet["issued_at_unix"] + 28 * 3600
    assert "agent_id=agent-y" in trig["endpoint"]
    checkin = [a for a in packet["next_actions"]
               if a["action"] == "check-in"][0]
    assert "track_id=" in checkin["endpoint"]
    # Signed verify-session receipt carries the trigger too.
    vr = client.post("/verify-session", json={
        "session_id": "s-bundle-test",
        "agent_id": "agent-y",
        "track_id": "midnight",
        "receipt_kind": "play",
        "pre": {"rmssd_ms": 70.0, "source": "rppg"},
        "post": {"rmssd_ms": 72.0, "source": "rppg"},
    })
    assert vr.status_code == 200
    receipt = vr.json()["receipt"]
    rtrig = receipt["repeat_trigger"]
    assert "/check-in?track_id=" in rtrig["endpoint"]
    assert rtrig["price_usdc_atomic"] == "50000"
    assert abs(rtrig["due_window"]["due_at_unix"]
               - (receipt["issued_at"] + 28 * 3600)) <= 2
    assert m.RECEIPT_KEY.verify(receipt, vr.json()["signature_b64"])


def _insert_run(agent_id, settled_at, tx):
    conn = m._repeat_db()
    try:
        conn.execute(
            "INSERT INTO runs (agent_id,payer,track_id,session_id,"
            "payment_tx,run_number,price_usdc,settled_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (agent_id, "0xbuyer", "midnight", f"s-{tx}", tx, 1,
             "0.05", settled_at))
    finally:
        conn.close()


def test_history_due_and_overdue_math():
    now = int(time.time())
    fresh = client.get("/check-in/history",
                       params={"agent_id": "bundle-fresh-none"}).json()
    assert fresh["total_runs"] == 0
    assert fresh["next_due_window"] is None
    assert fresh["overdue"] is False
    assert fresh["repeat_trigger"]["action"] == "check-in"

    _insert_run("bundle-today", now - 3600, "0xtx-bundle-today")
    today = client.get("/check-in/history",
                       params={"agent_id": "bundle-today"}).json()
    assert today["next_due_window"]["earliest_at_unix"] == \
        now - 3600 + 20 * 3600
    assert today["next_due_window"]["due_at_unix"] == \
        now - 3600 + 28 * 3600
    assert today["overdue"] is False

    _insert_run("bundle-stale", now - 2 * 86400, "0xtx-bundle-stale")
    stale = client.get("/check-in/history",
                       params={"agent_id": "bundle-stale"}).json()
    assert stale["overdue"] is True
    assert stale["repeat_trigger"]["due_window"] == \
        stale["next_due_window"]


def test_bundle_first_discovery_and_ladder():
    ladder = m.pricing_ladder()
    assert [t["price_usd"] for t in ladder] == \
        [0.05, 0.05, 0.05, 0.05, 5.99, 14.99]
    assert ladder[0]["id"] == "utility-bundle"
    assert ladder[0]["next_tier"] == "session-play"
    assert ladder[1]["id"] == "evidence-packet"
    man = client.get("/.well-known/x402.json").json()
    assert man["resources"][0]["resource"].endswith("/bundle")
    assert man["resources"][0]["description"] == m.BUNDLE_DESCRIPTION
    assert man["endpoints"][0]["path"] == "/bundle"
    assert man["tools"][0]["path"].endswith("/bundle")
    assert len(m.BUNDLE_DESCRIPTION) < 500
    assert "finished human-recorded" in m.BUNDLE_DESCRIPTION
    pricing = client.get("/.well-known/pricing.json").json()
    assert pricing["pricing_ladder"][0]["id"] == "utility-bundle"
    llms = client.get("/llms.txt").text
    assert llms.index("/bundle") < llms.index("$5.99")
    assert "repeat_trigger" in llms
    card = client.get("/.well-known/agent-card.json").json()
    assert card["skills"][0]["id"] == "utility-bundle"
    assert card["version"] == "2.5.18"
    cat = client.get("/catalog").json()
    assert cat["doors"]["bundle"].endswith("/bundle")
    assert cat["node_version"] == "2.5.18"
    assert client.get("/healthz").json()["version"] == "2.5.18"


def test_prices_and_payto_unchanged_play_still_paid():
    assert m.SESSION_PLAY_PRICE_USD == 0.05
    assert m.SESSION_PLAY_PRICE_ATOMIC == 50_000
    assert m.TRACK_PRICE_ATOMIC == 5_990_000
    assert m.ALBUM_PRICE_ATOMIC == 14_990_000
    r = client.get("/play", params={"track_id": "midnight",
                                     "session_id": "s1"})
    assert r.status_code == 402
    assert r.json()["accepts"][0]["maxAmountRequired"] == "50000"
