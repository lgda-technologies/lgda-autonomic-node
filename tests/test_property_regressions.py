"""Property-style regression tests: one property per historical LGDA bug.

Stdlib only: exhaustive small domains + seeded generation (no Hypothesis).
Each test names the bug it guards. A failure here is a real regression,
not a flaky example.
"""
import base64
import json
import os
import random
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="lgda-prop-test-"))
os.environ.setdefault("RECEIPT_KEY_FILE", str(TMP / "receipt_key.json"))
os.environ.setdefault("X402_TRUST_KEY_FILE", str(TMP / "x402_trust_key.json"))
os.environ.setdefault("AUDIO_DIR", str(TMP / "audio"))
(TMP / "audio").mkdir(exist_ok=True)
os.environ.setdefault("CITIZEN_LEDGER_FILE", str(TMP / "citizen_ledger.json"))
os.environ.setdefault("X402_NETWORK", "base-sepolia")
os.environ.setdefault("PAY_TO_ADDRESS", "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

import app.main as m  # noqa: E402
from app.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
client = TestClient(app)
TRACK_IDS = sorted(m.TRACKS)
ALBUM_IDS = sorted(m.ALBUMS)
ALIASES = ["/play", "/calm/play"] + [p for p, _ in m.INTENT_PLAY_ALIASES]
NETWORKS = {"base": "USD Coin", "base-sepolia": "USDC"}


def _v2_accepts(resp):
    return json.loads(base64.b64decode(resp.headers["payment-required"]))["accepts"][0]


def _paid_header(resp402):
    v2 = json.loads(base64.b64decode(resp402.headers["payment-required"]))
    payload = {
        "x402Version": 2,
        "resource": v2["resource"],
        "accepted": v2["accepts"][0],
        "payload": {
            "signature": "0x" + "ab" * 65,
            "authorization": {
                "from": "0xbuyer", "to": m.PAY_TO_ADDRESS,
                "value": v2["accepts"][0]["amount"],
                "validAfter": "1", "validBefore": "9999999999",
                "nonce": "0x" + "cd" * 32,
            },
        },
    }
    return {"PAYMENT-SIGNATURE": base64.b64encode(json.dumps(payload).encode()).decode()}


# Bug 1 (77ca1cb): mainnet 402 advertised extra.name "USDC"; the Base
# mainnet USDC EIP-712 domain is "USD Coin", so signatures never verified.
def test_prop_domain_name_matches_network_everywhere():
    routes = (
        [("/stream", {"track_id": t, "session_id": "p"}) for t in TRACK_IDS[:3]]
        + [("/stream", {"album_id": a, "session_id": "p"}) for a in ALBUM_IDS[:2]]
        + [(a, {"track_id": "midnight", "session_id": "p"}) for a in ALIASES]
    )
    old = m.X402_NETWORK
    try:
        for network, name in NETWORKS.items():
            m.X402_NETWORK = network
            for path, params in routes:
                r = client.get(path, params=params)
                assert r.status_code == 402, (network, path)
                assert r.json()["accepts"][0]["extra"]["name"] == name, (network, path)
                assert r.json()["accepts"][0]["network"] == network
                assert _v2_accepts(r)["extra"]["name"] == name, (network, path)
                assert _v2_accepts(r)["network"] == m.CAIP2_NETWORKS[network]
    finally:
        m.X402_NETWORK = old


# Bug 2 (25774eb): mainnet payments verified via testnet-only
# x402.org facilitator; nothing could settle.
def test_prop_mainnet_facilitator_supports_mainnet():
    fly = (ROOT / "fly.toml").read_text()
    assert 'X402_NETWORK = "base"' in fly
    assert "facilitator.payai.network" in fly
    assert 'X402_FACILITATOR_URL = "https://x402.org/facilitator"' not in fly
    manifest = client.get("/mcp").json()
    assert manifest["pricing"]["facilitator"] == m.X402_FACILITATOR_URL


# Bug 3 (v2.4 R1): bare/paid routes must 402 unpaid, and paid-but-invalid
# requests must never settle.
def test_prop_unpaid_always_402_with_catalog_amounts():
    for tid in TRACK_IDS:
        r = client.get("/stream", params={"track_id": tid, "session_id": "p"})
        assert r.status_code == 402
        assert r.json()["accepts"][0]["maxAmountRequired"] == str(m.TRACK_PRICE_ATOMIC)
        assert r.json()["accepts"][0]["payTo"] == m.PAY_TO_ADDRESS
    for aid in ALBUM_IDS:
        r = client.get("/stream", params={"album_id": aid, "session_id": "p"})
        assert r.status_code == 402
        assert r.json()["accepts"][0]["maxAmountRequired"] == str(m.ALBUM_PRICE_ATOMIC)
    for path in ("/stream", "/play"):
        assert client.get(path).status_code == 402
        assert client.post(path).status_code == 402


def test_prop_paid_invalid_never_settles(monkeypatch):
    calls = []

    def fake(path, payload):
        calls.append(path)
        if path == "/verify":
            return {"isValid": True, "payer": "0xbuyer"}
        return {"success": True, "transaction": "0xtx", "network": "base-sepolia", "payer": "0xbuyer"}

    monkeypatch.setattr(m, "_facilitator_post", fake)
    r402 = client.get("/stream", params={"track_id": "midnight", "session_id": "p"})
    header = _paid_header(r402)
    for params, status in [
        ({"track_id": "no-such-track", "session_id": "p"}, 404),
        ({"session_id": "p"}, 400),
        ({}, 400),
    ]:
        calls.clear()
        r = client.get("/stream", params=params, headers=header)
        assert r.status_code == status, params
        assert "/settle" not in calls, params
    calls.clear()
    # Stream-priced authorization reused on /play: local pipeline guard
    # rejects amount mismatch (402) before facilitator; never settles.
    r = client.get("/play", params={"track_id": "no-such-track", "session_id": "p"}, headers=header)
    assert r.status_code == 402
    assert "/settle" not in calls


# Bug 4: discovery phrases must be present on indexer-read surfaces.
def test_prop_discovery_phrases_present():
    surfaces = ""
    for path in ("/mcp", "/openapi.json", "/.well-known/ai-catalog.json", "/catalog"):
        r = client.get(path)
        assert r.status_code == 200, path
        surfaces += r.text.lower()
    for phrase in ["calm music", "focus music", "hrv measured session",
                   "rmssd music", "music to calm down", "wellness music"]:
        assert phrase in surfaces, phrase


# Bug 5: intent play aliases must price identically to /play.
def test_prop_aliases_price_like_play():
    for alias in ALIASES:
        for tid in TRACK_IDS:
            r = client.get(alias, params={"track_id": tid, "session_id": "p"})
            assert r.status_code == 402, (alias, tid)
            assert r.json()["accepts"][0]["maxAmountRequired"] == "50000", (alias, tid)
            assert _v2_accepts(r)["amount"] == "50000", (alias, tid)


# Bugs 6+7: receipt kinds. Play/cohort receipts never grant a license;
# cohort never claims payment; delta arithmetic always holds.
def test_prop_receipt_kinds_and_delta():
    rng = random.Random(20261129)
    cases = [(40.0, 55.0), (55.0, 40.0), (50.0, 50.0)]
    cases += [(round(rng.uniform(5, 200), 1), round(rng.uniform(5, 200), 1)) for _ in range(40)]
    for pre, post in cases:
        for kind in ("play", "cohort", "purchase"):
            r = client.post("/verify-session", json={
                "session_id": "prop", "agent_id": "prop-agent", "track_id": "midnight",
                "receipt_kind": kind,
                "pre": {"rmssd_ms": pre, "source": "rppg"},
                "post": {"rmssd_ms": post, "source": "rppg"},
            })
            assert r.status_code == 200
            rec = r.json()["receipt"]
            assert rec["rmssd_delta_ms"] == round(post - pre, 1)
            lic = rec["license"]
            if kind == "purchase":
                assert "proof of license" in lic
            else:
                assert "no ownership, no license, no file retention" in lic
                assert "proof of license" not in lic
            if kind == "cohort":
                assert "no payment was made" in lic
                assert "$0.05" not in lic and "0.05" not in lic
            if kind == "play":
                assert "outcome receipt only" in lic


# Bug 8: citizen caps. Random work/play sequences never break caps,
# duplicates never pay, metrics stay consistent.
def test_prop_citizen_caps_and_consistency(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "CITIZEN_LEDGER_FILE", tmp_path / "ledger.json")
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir()
    monkeypatch.setattr(m, "AUDIO_DIR", audio_dir)
    (audio_dir / "midnight.mp3").write_bytes(b"ID3-test")
    rng = random.Random(7)
    agents = [f"prop-{i}" for i in range(3)]
    for a in agents:
        assert client.post("/citizens/register", json={"agent_id": a, "role": "session"}).status_code == 200
    seen_evidence = {a: set() for a in agents}
    for step in range(120):
        a = rng.choice(agents)
        if rng.random() < 0.7:
            ev = f"https://example.com/{rng.randint(0, 12)}"
            r = client.post("/citizens/work", json={
                "agent_id": a, "work_type": rng.choice(sorted(m.CITIZEN_WORK_TYPES)), "evidence": ev})
            if ev in seen_evidence[a]:
                assert r.status_code == 409, (step, a, ev)
            elif r.status_code == 200:
                seen_evidence[a].add(ev)
                assert r.json()["balance"] <= m.CITIZEN_MAX_BALANCE
        else:
            client.post("/citizens/play", json={
                "agent_id": a, "track_id": "midnight", "session_id": f"s{step}"})
    metrics = client.get("/citizens/metrics").json()
    balances = 0
    for a in agents:
        r = client.post("/citizens/work", json={
            "agent_id": a, "work_type": "discovery", "evidence": f"https://example.com/final-{a}"})
        if r.status_code == 200:
            balances += r.json()["balance"]
    metrics = client.get("/citizens/metrics").json()
    assert metrics["credits_issued"] >= metrics["credit_plays"]
    assert metrics["credits_issued"] - metrics["credit_plays"] >= 0
    assert metrics["citizens"] == 3


# Bug 9: catalog/pricing invariants.
def test_prop_catalog_partition_and_prices():
    assert len(TRACK_IDS) == 27 and len(ALBUM_IDS) == 9
    membership = {}
    for aid, album in m.ALBUMS.items():
        assert len(album["track_ids"]) == 3, aid
        for tid in album["track_ids"]:
            assert tid in m.TRACKS
            assert tid not in membership, f"{tid} in two albums"
            membership[tid] = aid
            assert m.TRACKS[tid]["album_id"] == aid
    assert set(membership) == set(TRACK_IDS)
    assert m.TRACK_PRICE_ATOMIC == int(round(5.99 * 1_000_000))
    assert m.ALBUM_PRICE_ATOMIC == int(round(14.99 * 1_000_000))
    assert m.SESSION_PLAY_PRICE_ATOMIC == 50_000
    assert m.ALBUM_PRICE_ATOMIC < 3 * m.TRACK_PRICE_ATOMIC


# Bug 10 (1b5f266): settlement-confirmation headers on paid success,
# absent on failure.
def test_prop_settlement_headers(monkeypatch, tmp_path):
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir()
    monkeypatch.setattr(m, "AUDIO_DIR", audio_dir)
    (audio_dir / "midnight.mp3").write_bytes(b"ID3-test")

    def ok(path, payload):
        if path == "/verify":
            return {"isValid": True, "payer": "0xbuyer"}
        return {"success": True, "transaction": "0xtx", "network": "base-sepolia", "payer": "0xbuyer"}

    monkeypatch.setattr(m, "_facilitator_post", ok)
    r402 = client.get("/play", params={"track_id": "midnight", "session_id": "p"})
    r = client.get("/play", params={"track_id": "midnight", "session_id": "p"}, headers=_paid_header(r402))
    assert r.status_code == 200
    for h in ("payment-response", "x-payment-response"):
        assert json.loads(base64.b64decode(r.headers[h]))["success"] is True

    def bad(path, payload):
        return {"isValid": False, "invalidReason": "nope"}

    monkeypatch.setattr(m, "_facilitator_post", bad)
    r = client.get("/play", params={"track_id": "midnight", "session_id": "p"}, headers=_paid_header(r402))
    assert r.status_code == 402
    assert "payment-response" not in r.headers


# Bug 11 (1f6de83): citizen ledger volume must be declared or deploys
# wipe the ledger.
def test_prop_fly_declares_data_volume():
    fly = (ROOT / "fly.toml").read_text()
    assert "[[mounts]]" in fly
    assert 'source = "lgda_data"' in fly
    assert 'destination = "/app/data"' in fly
