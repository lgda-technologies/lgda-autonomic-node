"""Tests for the agent preference signal (POST /prefer, GET /preferences).

Run:  python -m pytest tests/test_preference.py -v

Design: ~/workspace/lgda-slator-blacc-campaign/agent-stream-preference.md
(at the current $0.05 play price: faking 100 preferences costs $5.00
paid to LGDA). A preference is a node-signed record that the wallet
that paid for a settled $0.05 play liked that track. One like per
payer per track; counts are derived from the ledger, never asserted.
No preferences are seeded anywhere — the ledger starts empty, and
every test below seeds its own settled plays in a temp file.
"""
import base64
import json
import os
import random
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="lgda-test-prefer-"))
os.environ["RECEIPT_KEY_FILE"] = str(TMP / "receipt_key.json")
os.environ["X402_TRUST_KEY_FILE"] = str(TMP / "x402_trust_key.json")
os.environ["AUDIO_DIR"] = str(TMP / "audio")
(TMP / "audio").mkdir(exist_ok=True)
os.environ["SETTLED_PLAYS_FILE"] = str(TMP / "settled_plays.json")
os.environ["PREFERENCE_LEDGER_FILE"] = str(TMP / "preference_ledger.json")
os.environ.setdefault("X402_NETWORK", "base-sepolia")
os.environ.setdefault("PAY_TO_ADDRESS", "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

import app.main as main_module  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app, follow_redirects=False)

PAYER_A = "0x1111111111111111111111111111111111111111"
PAYER_B = "0x2222222222222222222222222222222222222222"
TX_A = "0xaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
TX_B = "0xbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"


def _b64url_decode(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _seed(payer, track_id, session_id, payment_tx):
    main_module._record_settled_play(
        payer=payer, track_id=track_id, session_id=session_id, payment_tx=payment_tx
    )


def _prefer(agent_id="agent-7f3a", track_id="midnight", session_id="sess-001",
            payment_tx=TX_A, play_receipt=None):
    body = {
        "agent_id": agent_id,
        "track_id": track_id,
        "session_id": session_id,
        "payment_tx": payment_tx,
    }
    if play_receipt is not None:
        body["play_receipt"] = play_receipt
    return client.post("/prefer", json=body)


def _clear_ledgers():
    for f in (main_module.SETTLED_PLAYS_FILE, main_module.PREFERENCE_LEDGER_FILE):
        for suffix in (".json", ".sqlite3", ".sqlite3-wal", ".sqlite3-shm"):
            try:
                f.with_suffix(suffix).unlink()
            except FileNotFoundError:
                pass


# Fresh ledgers for every test (module-level files, not fixtures on
# the app — the endpoints read the same files the tests seed).
import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _fresh_ledgers():
    _clear_ledgers()
    yield
    _clear_ledgers()


def test_preferences_empty_state():
    r = client.get("/preferences")
    assert r.status_code == 200
    body = r.json()
    assert body["total_preferences"] == 0
    assert body["most_liked"] == []
    assert body["midnight"] == 0
    assert body["the-southside"] == 0
    r = client.get("/preferences/midnight")
    assert r.status_code == 200
    assert r.json() == {
        "track_id": "midnight", "preferences": 0, "payers": [], "most_liked": False,
    }


def test_settled_play_preference_accepted_and_signed():
    _seed(PAYER_A, "midnight", "sess-001", TX_A)
    r = _prefer()
    assert r.status_code == 201
    body = r.json()
    pref = body["preference"]
    assert pref["receipt_type"] == "preference"
    assert pref["payer"] == PAYER_A
    assert pref["track_id"] == "midnight"
    assert pref["session_id"] == "sess-001"
    assert pref["payment_tx"] == TX_A
    assert pref["signal"] == "like"
    assert body["key_id"].startswith("ed25519:")
    # Signature verifies against the published key, end to end.
    key = client.get("/.well-known/receipt-key").json()
    assert key["key_id"] == body["key_id"]
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PublicKey,
    )
    pub = Ed25519PublicKey.from_public_bytes(_b64url_decode(key["jwk"]["x"]))
    pub.verify(
        base64.b64decode(body["signature_b64"]),
        main_module.canonical_json(pref),
    )
    assert client.get("/preferences").json()["midnight"] == 1
    assert client.get("/preferences").json()["total_preferences"] == 1
    assert client.get("/preferences/midnight").json()["payers"] == [PAYER_A]


def test_duplicate_preference_409_count_stays_one():
    _seed(PAYER_A, "midnight", "sess-001", TX_A)
    assert _prefer().status_code == 201
    r = _prefer(session_id="sess-001")
    assert r.status_code == 409
    assert client.get("/preferences").json()["midnight"] == 1


def test_unknown_payment_tx_422_count_stays_zero():
    r = _prefer(payment_tx="0xdeadbeef")
    assert r.status_code == 422
    assert client.get("/preferences").json()["total_preferences"] == 0


def test_credit_play_cannot_prefer():
    # A citizen credit play produces no settled-play record (no
    # payment_tx, no payer), so preferring with its would-be tx fails.
    r = _prefer(payment_tx="credit-play-no-tx")
    assert r.status_code == 422
    assert client.get("/preferences").json()["total_preferences"] == 0


def test_track_or_session_mismatch_422():
    _seed(PAYER_A, "midnight", "sess-001", TX_A)
    assert _prefer(track_id="noir").status_code == 422
    assert _prefer(session_id="sess-other").status_code == 422
    assert client.get("/preferences").json()["total_preferences"] == 0


def test_unknown_track_404():
    _seed(PAYER_A, "midnight", "sess-001", TX_A)
    assert _prefer(track_id="no-such-track").status_code == 404
    assert client.get("/preferences/no-such-track").status_code == 404


def test_second_payer_same_track_count_two():
    _seed(PAYER_A, "midnight", "sess-001", TX_A)
    _seed(PAYER_B, "midnight", "sess-002", TX_B)
    assert _prefer(agent_id="agent-a").status_code == 201
    assert _prefer(agent_id="agent-b", session_id="sess-002",
                   payment_tx=TX_B).status_code == 201
    assert client.get("/preferences").json()["midnight"] == 2


def test_most_liked_only_at_five():
    for i in range(5):
        payer = f"0x{i + 1:040x}"
        tx = f"0x{i + 1:064x}"
        _seed(payer, "midnight", f"sess-{i}", tx)
        assert _prefer(agent_id=f"agent-{i}", session_id=f"sess-{i}",
                       payment_tx=tx).status_code == 201
        most = client.get("/preferences").json()["most_liked"]
        if i < 4:
            assert most == []
        else:
            assert most == ["midnight"]
    assert client.get("/preferences/midnight").json()["most_liked"] is True


def test_rate_limit_ten_attempts_per_payer_per_day():
    _seed(PAYER_A, "midnight", "sess-001", TX_A)
    for _ in range(10):
        assert _prefer(session_id="sess-wrong").status_code == 422
    assert _prefer(session_id="sess-wrong").status_code == 429
    # The cap counts rejected attempts: the payer still has not
    # preferred, and the count is still 0.
    assert client.get("/preferences").json()["midnight"] == 0


def test_play_receipt_verification():
    _seed(PAYER_A, "midnight", "sess-001", TX_A)
    receipt = {
        "node": "lgda-autonomic-node",
        "version": "2.5.0",
        "session_id": "sess-001",
        "agent_id": "agent-7f3a",
        "track_ids": ["midnight"],
        "payment_tx": TX_A,
        "receipt_kind": "play",
        "issued_at": 1765220000,
    }
    good = {
        "receipt": receipt,
        "signature_b64": main_module.RECEIPT_KEY.sign(receipt),
    }
    assert _prefer(play_receipt=good).status_code == 201
    _clear_ledgers()
    _seed(PAYER_A, "midnight", "sess-001", TX_A)
    tampered = {
        "receipt": {**receipt, "track_ids": ["noir"]},
        "signature_b64": good["signature_b64"],
    }
    assert _prefer(play_receipt=tampered).status_code == 422
    assert client.get("/preferences").json()["total_preferences"] == 0


def test_count_never_exceeds_distinct_settled_payers():
    """Property: for any sequence of prefer attempts,
    count(track) == distinct payers with a settled play for that
    track who preferred it."""
    rng = random.Random(20261208)
    tracks = ["midnight", "noir", "the-southside"]
    payers = [f"0x{i + 1:040x}" for i in range(6)]
    settled = {}  # (payer, track) -> (session_id, payment_tx)
    expected = {t: set() for t in tracks}
    for step in range(60):
        payer = rng.choice(payers)
        track = rng.choice(tracks)
        tx = f"0x{rng.getrandbits(256):064x}"
        session_id = f"sess-{step}"
        if (payer, track) not in settled and rng.random() < 0.7:
            _seed(payer, track, session_id, tx)
            settled[(payer, track)] = (session_id, tx)
        if (payer, track) in settled:
            sess, tx = settled[(payer, track)]
            r = _prefer(agent_id=f"agent-{payer[-4:]}", track_id=track,
                        session_id=sess, payment_tx=tx)
            if r.status_code == 201:
                expected[track].add(payer)
        else:
            r = _prefer(agent_id="agent-x", track_id=track,
                        session_id=session_id, payment_tx=tx)
            assert r.status_code == 422
        counts = client.get("/preferences").json()
        for t in tracks:
            assert counts[t] == len(expected[t]), (t, step)


def test_play_relay_points_at_prefer():
    relay = main_module.receipt_next_action("play", ["midnight"])
    actions = [s["action"] for s in relay["steps"]]
    assert actions.index("prefer_track") == actions.index("repeat_session") + 1
    prefer = relay["steps"][actions.index("prefer_track")]
    assert prefer["call"] == "POST https://lgda-music.fly.dev/prefer"
    assert prefer["price_usdc"] == "0.00"
