"""State Market Engine property tests: Receipt Relay + citizen bounties."""
import random

from fastapi.testclient import TestClient

from app.main import app, receipt_next_action, CITIZEN_BOUNTIES, CITIZEN_WORK_TYPES

client = TestClient(app)
KINDS = ["purchase", "play", "cohort"]


def _receipt(kind, track="midnight", pre=40.0, post=45.0):
    r = client.post("/verify-session", json={
        "session_id": f"s-{kind}", "agent_id": "prop-agent",
        "track_id": track, "receipt_kind": kind,
        "pre": {"rmssd_ms": pre, "source": "rppg"},
        "post": {"rmssd_ms": post, "source": "rppg"},
    })
    assert r.status_code == 200
    return r.json()["receipt"]


def test_prop_relay_present_and_kind_safe():
    rng = random.Random(7)
    for _ in range(30):
        kind = rng.choice(KINDS)
        rec = _receipt(kind, pre=rng.uniform(20, 80), post=rng.uniform(20, 80))
        relay = rec["next_action"]
        assert relay["relay"] == "receipt-relay-v1"
        actions = [s["action"] for s in relay["steps"]]
        assert "repeat_session" in actions and "pilot_scope" in actions
        assert "proof_index" in actions
        if kind in ("play", "cohort"):
            # Relay must never grant rights the kind does not grant.
            assert "no license" in rec["license"] or "none" in rec["license"]
            for step in relay["steps"]:
                assert "license granted" not in step.get("note", "").lower()
        if kind == "purchase":
            assert "proof of license" in rec["license"]
            assert "ownership_upgrade" not in actions


def test_prop_relay_calls_are_concrete():
    # Relay calls must be concrete absolute calls. "POST https://" is
    # allowed since 2026-12-08: the play relay carries a prefer_track
    # step (POST /prefer), which is a write and cannot be a GET.
    for kind in KINDS:
        relay = receipt_next_action(kind, ["midnight"])
        for step in relay["steps"]:
            assert step["call"].startswith(("GET https://", "POST https://", "https://", "mailto:"))
            assert step["note"]


def test_prop_bounties_match_work_types_and_caps():
    r = client.get("/citizens/bounties")
    assert r.status_code == 200
    body = r.json()
    assert body["rules"]["daily_cap"] == 5
    assert body["rules"]["balance_cap"] == 20
    assert "never counted as an external sale" in body["rules"]["honesty"]
    for b in body["bounties"]:
        assert b["work_type"] in CITIZEN_WORK_TYPES
        assert b["credits"] == 1
        assert b["evidence"] and b["external_value"]
    assert {b["work_type"] for b in CITIZEN_BOUNTIES} == CITIZEN_WORK_TYPES
