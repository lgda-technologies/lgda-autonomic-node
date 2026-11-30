"""Clean-second accounting property tests (State Market Engine)."""
import random

from fastapi.testclient import TestClient

from app.main import app, phase_quality, Segment

client = TestClient(app)


def test_prop_gate_boundary_grid():
    for clean in (0, 54, 55, 56, 120):
        for beats in (0, 39, 40, 41, 90):
            for agree in (0, 9.9, 10, 10.1, 40):
                q = phase_quality(Segment(clean_seconds=clean, usable_beats=beats, agreement_bpm=agree))
                expected = clean >= 55 and beats >= 40 and agree <= 10
                assert q["pass"] is expected
                assert q["billable_clean_seconds"] == (clean if expected else 0)
                assert (q["fail_reasons"] == []) is expected


def test_prop_receipt_bills_only_gated_seconds():
    rng = random.Random(11)
    for _ in range(40):
        pre = {"rmssd_ms": 40.0, "clean_seconds": rng.choice([30, 55, 80]),
               "usable_beats": rng.choice([20, 40, 60]), "agreement_bpm": rng.choice([5, 10, 15])}
        post = {"rmssd_ms": 45.0, "clean_seconds": rng.choice([30, 55, 80]),
                "usable_beats": rng.choice([20, 40, 60]), "agreement_bpm": rng.choice([5, 10, 15])}
        r = client.post("/verify-session", json={
            "session_id": "cs", "agent_id": "a", "track_id": "midnight",
            "receipt_kind": "cohort", "pre": pre, "post": post})
        assert r.status_code == 200
        rec = r.json()["receipt"]
        expect = sum(
            s["clean_seconds"] for s in (pre, post)
            if s["clean_seconds"] >= 55 and s["usable_beats"] >= 40 and s["agreement_bpm"] <= 10
        )
        assert rec["billable_clean_seconds"] == expect
        assert "no physiological effect" in rec["earning_basis"]
        assert rec["quality_gate"] == {"clean_seconds_min": 55, "usable_beats_min": 40, "agreement_max_bpm": 10}
