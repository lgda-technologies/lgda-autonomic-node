"""Smoke tests for the LGDA node v2.

Run:  pip install -r requirements-dev.txt && python -m pytest tests/ -v
"""
import base64
import json
import os
import statistics
import sys
import tempfile
from pathlib import Path

# Isolate the receipt key + audio dir BEFORE importing the app (the app
# generates/loads its key at import time).
TMP = Path(tempfile.mkdtemp(prefix="lgda-test-"))
os.environ["RECEIPT_KEY_FILE"] = str(TMP / "receipt_key.json")
os.environ["X402_TRUST_KEY_FILE"] = str(TMP / "x402_trust_key.json")
os.environ["AUDIO_DIR"] = str(TMP / "audio")
os.environ["REPEAT_LEDGER_FILE"] = str(TMP / "repeat_ledger.json")
os.environ["SETTLED_PLAYS_FILE"] = str(TMP / "settled_plays.json")
(TMP / "audio").mkdir(exist_ok=True)
os.environ.setdefault("X402_NETWORK", "base-sepolia")
os.environ.setdefault("PAY_TO_ADDRESS", "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app, issue_session_token
import app.main as main_module  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CATALOG = json.loads((ROOT / "catalog.json").read_text())
SESSIONS = json.loads((ROOT / "sessions.json").read_text())

client = TestClient(app)


def test_catalog_loads_27_tracks_9_albums():
    r = client.get("/catalog")
    assert r.status_code == 200
    data = r.json()
    assert len(data["tracks"]) == 27
    assert len(data["albums"]) == 9
    assert len({t["track_id"] for t in data["tracks"]}) == 27
    assert sum(len(a["track_ids"]) for a in data["albums"]) == 27
    for track in data["tracks"]:
        assert track["album_id"] in {a["album_id"] for a in data["albums"]}


def test_pricing_math():
    # $5.99/track and $14.99/album, 6-decimal USDC atomic units.
    assert CATALOG["track_price_usdc_atomic"] == 5_990_000
    assert CATALOG["album_price_usdc_atomic"] == 14_990_000
    assert CATALOG["track_price_usdc_atomic"] == int(round(5.99 * 1_000_000))
    assert CATALOG["album_price_usdc_atomic"] == int(round(14.99 * 1_000_000))
    # v2.5.0: $0.05 session play (no ownership).
    assert CATALOG["session_play_price_usd"] == 0.05
    assert CATALOG["session_play_price_usdc_atomic"] == 50_000
    assert CATALOG["session_play_price_usdc_atomic"] == int(round(0.05 * 1_000_000))
    for track in CATALOG["tracks"]:
        assert track["price_usd"] == 5.99
        assert track["price_usdc_atomic"] == 5_990_000
    for album in CATALOG["albums"]:
        assert album["price_usd"] == 14.99
        assert album["price_usdc_atomic"] == 14_990_000


def test_manifest_tools_exist():
    r = client.get("/mcp")
    assert r.status_code == 200
    m = r.json()
    assert m["schema_version"] == "lgda-mcp-manifest/1"
    assert m["name"] == "lgda-autonomic-node"
    assert m["version"] == "2.5.19"
    names = {t["name"] for t in m["tools"]}
    assert names == {
        "get_utility_bundle",
        "get_evidence_packet",
        "list_catalog",
        "get_track_evidence",
        "purchase_track",
        "purchase_album",
        "play_track_session",
        "daily_check_in",
        "verify_session",
    }
    # v1's synthetic-tone tool must be gone.
    assert "stream_autonomic_frequency" not in names
    assert m["pricing"]["tracks"]["amount_atomic"] == "5990000"
    assert m["pricing"]["albums"]["amount_atomic"] == "14990000"
    for accept in m["pricing"]["accepts"]:
        assert "music to calm down" in accept["description"]
    for tool_name in ["purchase_track", "purchase_album", "play_track_session"]:
        tool = next(t for t in m["tools"] if t["name"] == tool_name)
        assert "music to calm down" in tool["description"]
    assert m["pricing"]["session_plays"]["amount_atomic"] == "50000"
    assert m["endpoints"]["play"]["url"] == "https://lgda-music.fly.dev/play"


def test_evidence_aggregates_match_sessions():
    """Recompute every per-track aggregate from sessions.json and compare."""
    sessions = SESSIONS["sessions"]
    assert len(sessions) == 28
    assert SESSIONS["valid_sessions"] == 24
    assert SESSIONS["excluded_sessions"] == 4
    for track in CATALOG["tracks"]:
        tid = track["track_id"]
        rows = [s for s in sessions if s["track_id"] == tid]
        valid = [s for s in rows if s["valid"]]
        ev = track["evidence"]
        assert ev["session_count"] == len(rows), tid
        assert ev["valid_sessions"] == len(valid), tid
        if not valid:
            assert ev["mean_rmssd_ms"] is None, tid
            assert ev["mean_heart_rate_bpm"] is None, tid
            continue
        rmssd = [s["rmssd_ms"] for s in valid]
        hr = [s["heart_rate_bpm"] for s in valid if s["heart_rate_bpm"] is not None]
        assert ev["mean_rmssd_ms"] == round(statistics.mean(rmssd), 1), tid
        assert ev["median_rmssd_ms"] == round(statistics.median(rmssd), 1), tid
        assert ev["min_rmssd_ms"] == min(rmssd), tid
        assert ev["max_rmssd_ms"] == max(rmssd), tid
        assert ev["mean_heart_rate_bpm"] == round(statistics.mean(hr), 1), tid
    # Spot-check the headline numbers (see EVIDENCE.md for working).
    by_id = {t["track_id"]: t["evidence"] for t in CATALOG["tracks"]}
    assert by_id["midnight"]["valid_sessions"] == 4
    assert by_id["midnight"]["mean_rmssd_ms"] == 140.5
    assert by_id["higher-ground"]["valid_sessions"] == 9
    assert by_id["higher-ground"]["mean_rmssd_ms"] == 520.8
    assert by_id["the-golden-child"]["mean_rmssd_ms"] == 429.8
    # 21 tracks have no sessions at all.
    assert sum(1 for t in CATALOG["tracks"] if t["evidence"]["session_count"] == 0) == 21


def test_homepage_is_real():
    r = client.get("/")
    assert r.status_code == 200
    assert "not the API" in r.text
    # v1 returned exactly {"detail": "Not Found"} here; v2 serves HTML.
    assert r.text.strip() != '{"detail": "Not Found"}'
    assert "<html" in r.text
    assert "/catalog" in r.text and "/mcp" in r.text


def test_healthz():
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["version"] == "2.5.19"
    assert r.json()["x402_versions"] == [1, 2]
    assert r.json()["tracks"] == 27
    assert r.json()["audio_files_loaded"] == 0  # test audio dir is empty


def test_stream_missing_audio_unpaid_is_402_not_503():
    """v2.4.0: the 402 comes BEFORE validation. An unpaid request for
    a track whose audio is not loaded gets the payment challenge, not
    a 503 — probes and crawlers must see a 402. The 503 still applies
    once payment is presented (see test_paid_missing_audio_is_503_
    without_settlement): the node never settles for audio it cannot
    deliver."""
    r = client.get("/stream", params={"track_id": "midnight", "session_id": "t1"})
    assert r.status_code == 402
    assert r.json()["x402Version"] == 1


def test_stream_unknown_track_unpaid_is_402_not_404():
    """v2.4.0: same ordering as above — an unpaid request for an
    unknown track gets the 402, not a 404. The 404 still applies once
    payment is presented (see test_paid_unknown_track_is_404_without_
    settlement)."""
    r = client.get("/stream", params={"track_id": "nope", "session_id": "t1"})
    assert r.status_code == 402


def test_stream_paywall_402_then_token_serves_file(tmp_path=None):
    # Drop a fake MP3 into the test audio dir so the paywall path is reachable.
    audio = TMP / "audio" / "midnight.mp3"
    audio.write_bytes(b"ID3fake-mp3-bytes")
    try:
        r = client.get("/stream", params={"track_id": "midnight", "session_id": "t1"})
        assert r.status_code == 402
        body = r.json()
        assert body["x402Version"] == 1
        assert body["error"] == "X-PAYMENT header is required"
        assert body["accepts"][0]["maxAmountRequired"] == "5990000"
        assert body["accepts"][0]["payTo"] == "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666"
        # A signed session token (as issued after a verified payment)
        # grants the file.
        token = issue_session_token("t1", ["midnight"], "0xtx")
        r2 = client.get(
            "/stream",
            params={"track_id": "midnight", "session_id": "t1"},
            headers={"X-LGDA-Session": token},
        )
        assert r2.status_code == 200
        assert r2.headers["content-type"].startswith("audio/mpeg")
        assert r2.content == b"ID3fake-mp3-bytes"
    finally:
        audio.unlink(missing_ok=True)


def test_verify_session_receipt_signature_verifies():
    key = client.get("/.well-known/receipt-key").json()
    assert key["key_id"].startswith("ed25519:")
    payload = {
        "session_id": "s1",
        "agent_id": "agent-1",
        "track_id": "midnight",
        "pre": {"rmssd_ms": 70.0, "source": "rppg"},
        "post": {"rmssd_ms": 90.0, "source": "rppg"},
    }
    r = client.post("/verify-session", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["receipt"]["rmssd_delta_ms"] == 20.0
    assert body["receipt"]["track_ids"] == ["midnight"]
    assert body["key_id"] == key["key_id"]
    # Verify the Ed25519 signature against the published public key.
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(key["public_key_b64"]))
    canonical = json.dumps(body["receipt"], sort_keys=True, separators=(",", ":")).encode()
    pub.verify(base64.b64decode(body["signature_b64"]), canonical)  # raises if bad
    # Default receipt_kind is a purchase: the proof of license.
    assert body["receipt"]["receipt_kind"] == "purchase"
    assert "proof of license" in body["receipt"]["license"]


def test_verify_session_play_receipt_is_outcome_only_not_license():
    payload = {
        "session_id": "s-play",
        "agent_id": "agent-1",
        "track_id": "midnight",
        "receipt_kind": "play",
        "pre": {"rmssd_ms": 70.0, "source": "rppg"},
        "post": {"rmssd_ms": 65.0, "source": "rppg"},
    }
    r = client.post("/verify-session", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["receipt"]["receipt_kind"] == "play"
    assert body["receipt"]["rmssd_delta_ms"] == -5.0
    assert "no ownership, no license" in body["receipt"]["license"]
    # The play receipt is still Ed25519-signed and verifiable.
    key = client.get("/.well-known/receipt-key").json()
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(key["public_key_b64"]))
    canonical = json.dumps(body["receipt"], sort_keys=True, separators=(",", ":")).encode()
    pub.verify(base64.b64decode(body["signature_b64"]), canonical)  # raises if bad
    # An unknown receipt_kind is rejected, never silently signed.
    bad = client.post("/verify-session", json={**payload, "receipt_kind": "free"})
    assert bad.status_code == 422


def test_verify_session_cohort_receipt_states_no_payment():
    payload = {
        "session_id": "s-cohort",
        "agent_id": "lgda-room-cohort",
        "track_id": "midnight",
        "receipt_kind": "cohort",
        "pre": {"rmssd_ms": 70.0, "source": "rppg"},
        "post": {"rmssd_ms": 72.5, "source": "rppg"},
    }
    r = client.post("/verify-session", json=payload)
    assert r.status_code == 200
    body = r.json()
    assert body["receipt"]["receipt_kind"] == "cohort"
    assert body["receipt"]["rmssd_delta_ms"] == 2.5
    # The cohort receipt must never claim a paid session play.
    assert "no payment was made" in body["receipt"]["license"]
    assert "$0.05" not in body["receipt"]["license"]
    assert "no ownership, no license" in body["receipt"]["license"]
    # The cohort receipt is still Ed25519-signed and verifiable.
    key = client.get("/.well-known/receipt-key").json()
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

    pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(key["public_key_b64"]))
    canonical = json.dumps(body["receipt"], sort_keys=True, separators=(",", ":")).encode()
    pub.verify(base64.b64decode(body["signature_b64"]), canonical)  # raises if bad


def test_mcp_jsonrpc_tools_list_and_call():
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 200
    assert len(r.json()["result"]["tools"]) == 9
    r = client.post("/mcp", json={
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "get_track_evidence", "arguments": {"track_id": "midnight"}},
    })
    text = r.json()["result"]["content"][0]["text"]
    assert json.loads(text)["evidence"]["valid_sessions"] == 4
    r = client.post("/mcp", json={
        "jsonrpc": "2.0", "id": 3, "method": "tools/call",
        "params": {"name": "purchase_album", "arguments": {"album_id": "porter-ave", "session_id": "s1"}},
    })
    purchase = json.loads(r.json()["result"]["content"][0]["text"])
    assert purchase["price_usdc_atomic"] == 14_990_000
    assert purchase["track_ids"] == ["blue-beamer", "higher-ground", "tripper"]
    assert len(purchase["stream_urls"]) == 3


def test_stripe_stub_disabled():
    r = client.post("/pay/stripe", json={"session_id": "s1", "track_id": "midnight"})
    assert r.status_code == 200
    assert r.json()["enabled"] is False


def test_wording_never_clinical():
    # "clinically calibrated" and diagnose/treat claims must not appear
    # in any agent-facing surface.
    for url in ["/", "/catalog", "/mcp", "/healthz"]:
        body = client.get(url).text.lower()
        assert "clinically calibrated" not in body, url
        assert "diagnose" not in body, url
    assert "wellness music" in client.get("/mcp").text.lower()


def test_402_dual_serve_v1_body_v2_header():
    """Unpaid /stream returns the v1 object in the body AND the
    canonical v2 PaymentRequired in the PAYMENT-REQUIRED header."""
    audio = TMP / "audio" / "midnight.mp3"
    audio.write_bytes(b"ID3fake-mp3-bytes")
    try:
        r = client.get("/stream", params={"track_id": "midnight", "session_id": "t1"})
        assert r.status_code == 402
        # v1 body (unchanged).
        body = r.json()
        assert body["x402Version"] == 1
        assert body["accepts"][0]["maxAmountRequired"] == "5990000"
        assert body["accepts"][0]["network"] == "base-sepolia"
        # v2 header.
        assert "payment-required" in r.headers
        v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
        assert v2["x402Version"] == 2
        assert v2["error"] == "PAYMENT-SIGNATURE header is required"
        assert v2["resource"]["mimeType"] == "audio/mpeg"
        assert v2["resource"]["serviceName"] == "LGDA Music"
        assert v2["resource"]["iconUrl"].endswith("/favicon.ico")
        acc = v2["accepts"][0]
        assert acc["scheme"] == "exact"
        assert acc["network"] == "eip155:84532"  # CAIP-2, not "base-sepolia"
        assert acc["amount"] == "5990000"  # v2 field name
        assert acc["maxAmountRequired"] == "5990000"  # additive registry-verifier mirror
        assert acc["asset"] == "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
        assert acc["payTo"] == "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666"
        assert acc["extra"] == {"name": "USDC", "version": "2"}
    finally:
        audio.unlink(missing_ok=True)


# ---------------------------------------------------------------- v2.5.4 CORS
def test_options_preflight_returns_204_with_cors():
    """v2.5.4: a browser agent's OPTIONS preflight is answered 204
    with CORS headers, so it can proceed to the cross-origin call."""
    r = client.options(
        "/play",
        headers={
            "Origin": "https://example.com",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "X-PAYMENT",
        },
    )
    assert r.status_code == 204
    assert r.headers["access-control-allow-origin"] == "*"
    assert "GET" in r.headers["access-control-allow-methods"]
    assert "POST" in r.headers["access-control-allow-methods"]
    assert "OPTIONS" in r.headers["access-control-allow-methods"]
    assert "X-PAYMENT" in r.headers["access-control-allow-headers"]
    assert "PAYMENT-SIGNATURE" in r.headers["access-control-allow-headers"]


def test_402_carries_cors_headers():
    """v2.5.4: every 402 carries Access-Control-Allow-Origin: * and
    exposes PAYMENT-REQUIRED, so a browser agent can read the
    payment challenge. The 402 body/header themselves are unchanged."""
    for path, params in [
        ("/play", {"track_id": "midnight", "session_id": "cors1"}),
        ("/check-in", {"track_id": "midnight", "session_id": "cors2", "agent_id": "cors-agent"}),
        ("/stream", {"track_id": "midnight", "session_id": "cors3"}),
    ]:
        r = client.get(path, params=params, headers={"Origin": "https://example.com"})
        assert r.status_code == 402, path
        assert r.headers["access-control-allow-origin"] == "*", path
        assert "PAYMENT-REQUIRED" in r.headers["access-control-expose-headers"], path
        assert "payment-required" in r.headers, path


def test_receipt_key_carries_cors():
    """v2.5.4: the public receipt key is fetchable cross-origin, so
    the public receipt verifier page (GitHub Pages) can verify a
    receipt in the browser."""
    r = client.get("/.well-known/receipt-key", headers={"Origin": "https://example.com"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "*"


def test_non_402_responses_untouched_by_cors():
    """v2.5.4: CORS is scoped to OPTIONS + 402s + the receipt key;
    a plain 200 does not gain an Access-Control-Allow-Origin header."""
    r = client.get("/healthz")
    assert r.status_code == 200
    assert "access-control-allow-origin" not in r.headers


def test_402_extra_name_per_network():
    """The 402's EIP-712 domain name follows the network: mainnet
    USDC's domain is "USD Coin", the base-sepolia test token's is
    "USDC" (both verified against the on-chain DOMAIN_SEPARATOR).
    v2.2.0 served "USDC" on both, which would have failed mainnet
    settlement. Applies to the v1 body AND the v2 header."""
    audio = TMP / "audio" / "midnight.mp3"
    audio.write_bytes(b"ID3fake-mp3-bytes")
    old_network = main_module.X402_NETWORK
    try:
        for network, name, asset, caip2 in [
            ("base-sepolia", "USDC",
             "0x036CbD53842c5426634e7929541eC2318f3dCF7e", "eip155:84532"),
            ("base", "USD Coin",
             "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", "eip155:8453"),
        ]:
            main_module.X402_NETWORK = network
            r = client.get("/stream", params={"track_id": "midnight", "session_id": "t1"})
            assert r.status_code == 402
            assert r.json()["accepts"][0]["extra"] == {"name": name, "version": "2"}
            assert r.json()["accepts"][0]["asset"] == asset
            assert r.json()["accepts"][0]["network"] == network
            v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
            acc = v2["accepts"][0]
            assert acc["extra"] == {"name": name, "version": "2"}
            assert acc["asset"] == asset
            assert acc["network"] == caip2
    finally:
        main_module.X402_NETWORK = old_network
        audio.unlink(missing_ok=True)


def test_favicon_and_openapi_contact():
    r = client.get("/favicon.ico")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/png")
    assert r.content[:8] == b"\x89PNG\r\n\x1a\n"
    spec = client.get("/openapi.json").json()
    assert spec["info"]["contact"]["email"] == "lgda.technologies31@gmail.com"
    assert "/bundle" in spec["paths"]
    assert "GET /bundle" in spec["info"]["x-guidance"]


def _fake_facilitator(calls, version):
    """Stand-in for _facilitator_post: records calls, always approves."""
    def fake(path, payload):
        calls.append((path, payload))
        assert payload["x402Version"] == version
        if path == "/verify":
            return {"isValid": True, "payer": "0xbuyer"}
        return {"success": True, "transaction": "0xfake-tx", "network": payload["paymentRequirements"]["network"], "payer": "0xbuyer"}
    return fake


def test_v2_payment_accepted(monkeypatch):
    """A v2 PAYMENT-SIGNATURE payment settles (mocked facilitator) and
    the server returns both settlement headers + a session token."""
    audio = TMP / "audio" / "midnight.mp3"
    audio.write_bytes(b"ID3fake-mp3-bytes")
    calls = []
    monkeypatch.setattr(main_module, "_facilitator_post", _fake_facilitator(calls, 2))
    try:
        r402 = client.get("/stream", params={"track_id": "midnight", "session_id": "t1"})
        v2 = json.loads(base64.b64decode(r402.headers["payment-required"]))
        payload = {
            "x402Version": 2,
            "resource": v2["resource"],
            "accepted": v2["accepts"][0],
            "payload": {
                "signature": "0x" + "ab" * 65,
                "authorization": {
                    "from": "0xbuyer", "to": "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666",
                    "value": "5990000", "validAfter": "1", "validBefore": "9999999999",
                    "nonce": "0x" + "cd" * 32,
                },
            },
        }
        header = base64.b64encode(json.dumps(payload).encode()).decode()
        r = client.get("/stream", params={"track_id": "midnight", "session_id": "t1"},
                       headers={"PAYMENT-SIGNATURE": header})
        assert r.status_code == 200
        assert r.content == b"ID3fake-mp3-bytes"
        assert "x-lgda-session" in r.headers
        # Both settlement headers are present and decode.
        resp = json.loads(base64.b64decode(r.headers["payment-response"]))
        assert resp["success"] is True
        assert resp["transaction"] == "0xfake-tx"
        assert resp["network"] == "eip155:84532"
        assert resp["payer"] == "0xbuyer"
        assert json.loads(base64.b64decode(r.headers["x-payment-response"]))["success"] is True
        # The facilitator saw v2-shaped requirements.
        assert [p for p, _ in calls] == ["/verify", "/settle"]
        reqs = calls[0][1]["paymentRequirements"]
        assert reqs["network"] == "eip155:84532"
        assert reqs["amount"] == "5990000"
        assert calls[0][1]["paymentPayload"]["accepted"] == v2["accepts"][0]
    finally:
        audio.unlink(missing_ok=True)


def test_v1_payment_still_accepted(monkeypatch):
    """Dual-serve regression: an old v1 X-PAYMENT payment still works."""
    audio = TMP / "audio" / "midnight.mp3"
    audio.write_bytes(b"ID3fake-mp3-bytes")
    calls = []
    monkeypatch.setattr(main_module, "_facilitator_post", _fake_facilitator(calls, 1))
    try:
        r402 = client.get("/stream", params={"track_id": "midnight", "session_id": "t1"})
        v1req = r402.json()["accepts"][0]
        payload = {
            "x402Version": 1,
            "scheme": "exact",
            "network": "base-sepolia",
            "payload": {
                "signature": "0x" + "ab" * 65,
                "authorization": {
                    "from": "0xbuyer", "to": "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666",
                    "value": "5990000", "validAfter": "1", "validBefore": "9999999999",
                    "nonce": "0x" + "cd" * 32,
                },
            },
        }
        header = base64.b64encode(json.dumps(payload).encode()).decode()
        r = client.get("/stream", params={"track_id": "midnight", "session_id": "t1"},
                       headers={"X-PAYMENT": header})
        assert r.status_code == 200
        assert r.content == b"ID3fake-mp3-bytes"
        reqs = calls[0][1]["paymentRequirements"]
        assert reqs["network"] == "base-sepolia"
        assert reqs["maxAmountRequired"] == "5990000"
        assert reqs == v1req
    finally:
        audio.unlink(missing_ok=True)


def test_mcp_purchase_helpers_expose_v2():
    r = client.post("/mcp", json={
        "jsonrpc": "2.0", "id": 9, "method": "tools/call",
        "params": {"name": "purchase_track", "arguments": {"track_id": "midnight", "session_id": "s1"}},
    })
    purchase = json.loads(r.json()["result"]["content"][0]["text"])
    assert purchase["x402"]["x402Version"] == 1
    assert purchase["x402_v2"]["x402Version"] == 2
    assert purchase["x402_v2"]["accepts"][0]["network"] == "eip155:84532"
    assert purchase["x402_v2"]["accepts"][0]["amount"] == "5990000"


def test_bazaar_extension_in_v2_402():
    """The v2 402 carries the `bazaar` discovery extension and its
    `info` validates against its own bundled schema (what a
    facilitator does before cataloging)."""
    import jsonschema

    audio = TMP / "audio" / "midnight.mp3"
    audio.write_bytes(b"ID3fake-mp3-bytes")
    try:
        r = client.get("/stream", params={"track_id": "midnight", "session_id": "t1"})
        assert r.status_code == 402
        v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
        baz = v2["extensions"]["bazaar"]
        assert baz["info"]["input"]["type"] == "http"
        assert baz["info"]["input"]["method"] == "GET"
        assert baz["info"]["input"]["queryParams"] == {
            "track_id": "midnight", "session_id": "t1"}
        assert baz["info"]["output"]["type"] == "binary"
        assert baz["info"]["output"]["format"] == "audio/mpeg"
        jsonschema.validate(instance=baz["info"], schema=baz["schema"])
    finally:
        audio.unlink(missing_ok=True)


def test_bazaar_extension_album_402():
    """An album 402 declares album_id (not track_id) in the bazaar
    queryParams, and the info still validates against its schema."""
    import jsonschema

    audio = TMP / "audio" / "midnight.mp3"
    audio.write_bytes(b"ID3fake-mp3-bytes")
    try:
        r = client.get("/stream", params={
            "track_id": "midnight", "session_id": "t2",
            "album_id": "black-foot-ronin-vol-two"})
        assert r.status_code == 402
        v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
        baz = v2["extensions"]["bazaar"]
        assert baz["info"]["input"]["queryParams"] == {
            "album_id": "black-foot-ronin-vol-two", "session_id": "t2"}
        jsonschema.validate(instance=baz["info"], schema=baz["schema"])
    finally:
        audio.unlink(missing_ok=True)


# ---------------------------------------------------------------- v2.4.0

def _v2_payment_header(amount="5990000"):
    """A well-shaped v2 payment payload (the mocked facilitator does
    not check the signature, only the version + requirements)."""
    payload = {
        "x402Version": 2,
        "resource": {"url": "https://lgda-music.fly.dev/stream"},
        "accepted": {
            "scheme": "exact", "network": "eip155:84532",
            "amount": amount,
            "asset": "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
            "payTo": "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666",
        },
        "payload": {
            "signature": "0x" + "ab" * 65,
            "authorization": {
                "from": "0xbuyer", "to": "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666",
                "value": amount, "validAfter": "1", "validBefore": "9999999999",
                "nonce": "0x" + "cd" * 32,
            },
        },
    }
    return base64.b64encode(json.dumps(payload).encode()).decode()


def test_stream_bare_returns_402():
    """R1: bare GET /stream returns the x402 402, not a 422. Probes
    and crawlers (x402gle audition) hit this URL with no params."""
    r = client.get("/stream")
    assert r.status_code == 402
    body = r.json()
    assert body["x402Version"] == 1
    assert body["accepts"][0]["maxAmountRequired"] == "5990000"
    assert body["accepts"][0]["extra"] == {"name": "USDC", "version": "2"}
    assert body["accepts"][0]["resource"] == "https://lgda-music.fly.dev/stream"
    v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
    assert v2["x402Version"] == 2
    assert v2["accepts"][0]["amount"] == "5990000"
    assert v2["accepts"][0]["extra"] == {"name": "USDC", "version": "2"}


def test_stream_bare_post_returns_402():
    r = client.post("/stream")
    assert r.status_code == 402
    assert r.json()["x402Version"] == 1


def test_paid_unknown_track_is_404_without_settlement(monkeypatch):
    """R1 hard invariant: a payment for an unknown track verifies but
    is NEVER settled. The facilitator sees /verify only."""
    calls = []
    monkeypatch.setattr(main_module, "_facilitator_post", _fake_facilitator(calls, 2))
    r = client.get("/stream", params={"track_id": "nope", "session_id": "t1"},
                   headers={"PAYMENT-SIGNATURE": _v2_payment_header()})
    assert r.status_code == 404
    assert [p for p, _ in calls] == ["/verify"]


def test_paid_missing_audio_is_503_without_settlement(monkeypatch):
    """R1 hard invariant: a payment for a track whose audio is not
    loaded verifies but is NEVER settled (503, no /settle call)."""
    (TMP / "audio" / "midnight.mp3").unlink(missing_ok=True)
    calls = []
    monkeypatch.setattr(main_module, "_facilitator_post", _fake_facilitator(calls, 2))
    r = client.get("/stream", params={"track_id": "midnight", "session_id": "t1"},
                   headers={"PAYMENT-SIGNATURE": _v2_payment_header()})
    assert r.status_code == 503
    assert r.json()["detail"] == "audio file not yet loaded for this track"
    assert [p for p, _ in calls] == ["/verify"]


def test_paid_missing_params_is_400_without_settlement(monkeypatch):
    """R1: payment presented with no track_id/session_id verifies but
    is never settled — there is nothing to deliver."""
    calls = []
    monkeypatch.setattr(main_module, "_facilitator_post", _fake_facilitator(calls, 2))
    r = client.get("/stream", headers={"PAYMENT-SIGNATURE": _v2_payment_header()})
    assert r.status_code == 400
    assert [p for p, _ in calls] == ["/verify"]


def test_well_known_x402_manifest():
    """R2: /.well-known/x402 (and .json) list every paid resource."""
    for path in ["/.well-known/x402", "/.well-known/x402.json"]:
        r = client.get(path)
        assert r.status_code == 200, path
        m = r.json()
        assert m["x402Version"] == 2
        assert m["scheme"] == "exact"
        assert m["network"] == "eip155:84532"
        assert m["asset"] == "0x036CbD53842c5426634e7929541eC2318f3dCF7e"
        assert m["payTo"] == "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666"
        # Canonicalized 2026-12-30: 27 track + 9 album + 2 canonical
        # $0.05 doors (/play, /check-in). Was 147 with 111 duplicate
        # $0.05 per-track/alias resources.
        assert len(m["resources"]) == 40, path
        track = next(x for x in m["resources"] if "track_id=midnight" in x["resource"] and "/stream?" in x["resource"])
        assert track["accepts"][0]["amount"] == "5990000"
        assert track["inputSchema"]["required"] == ["track_id", "session_id"]
        assert track["outputSchema"]["contentMediaType"] == "audio/mpeg"
        album = next(x for x in m["resources"] if "album_id=porter-ave" in x["resource"])
        assert album["accepts"][0]["amount"] == "14990000"
        assert "track_id=" in album["resource"]  # album pays on a track URL
        assert len(m["endpoints"]) == 6  # /stream x2, /bundle, /play, /check-in, /evidence
        assert {e["price_usd"] for e in m["endpoints"]} == {5.99, 14.99, 0.05}
        for endpoint in m["endpoints"]:
            assert "music to calm down" in endpoint["description"], path
        for resource in m["resources"]:
            assert "music to calm down" in resource["description"], path


def test_well_known_x402_trust_txt():
    """R3: /.well-known/x402-trust.txt carries the v1 P-256 SPKI line
    (format verified against a live provider file, 2026-11-19)."""
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.serialization import load_der_public_key

    r = client.get("/.well-known/x402-trust.txt")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    line = r.text.strip()
    assert line.startswith("x402-trust-verification=v1:")
    value = line.split("v1:", 1)[1]
    der = base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    assert len(der) == 91  # P-256 SPKI DER
    assert der[:2] == b"\x30\x59"
    key = load_der_public_key(der)
    assert isinstance(key, ec.EllipticCurvePublicKey)
    assert key.curve.name == "secp256r1"


def test_well_known_402index_verify_txt():
    """402 Index domain verification (2026-12-10): the claim hash is
    served verbatim, plain text, hash only, at
    /.well-known/402index-verify.txt."""
    r = client.get("/.well-known/402index-verify.txt")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/plain")
    assert r.text.strip() == "6237f309fffc47968498c4126500b1e55d0b0c4b025324099534db8637db66b0"
    assert len(r.text.strip()) == 64


def test_server_card_and_ai_catalog():
    """R4: SEP-2127 server card + AI Catalog / ARD manifest."""
    r = client.get("/mcp/server-card")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/mcp-server-card+json")
    assert r.headers["access-control-allow-origin"] == "*"
    assert "max-age=3600" in r.headers["cache-control"]
    assert "etag" in r.headers
    card = r.json()
    assert card["$schema"] == "https://static.modelcontextprotocol.io/schemas/v1/server-card.schema.json"
    assert card["name"] == "io.github.lgda-technologies/lgda-autonomic-node"
    assert card["name"].count("/") == 1
    assert card["version"] == "2.5.19"
    assert len(card["description"]) <= 100
    assert card["remotes"][0]["type"] == "streamable-http"
    assert card["remotes"][0]["url"] == "https://lgda-music.fly.dev/mcp"
    assert "2025-06-18" in card["remotes"][0]["supportedProtocolVersions"]
    # Legacy scanner path serves the identical card.
    r2 = client.get("/.well-known/mcp/server-card.json")
    assert r2.status_code == 200
    assert r2.json() == card
    # Both catalog paths serve the identical manifest.
    for path in ["/.well-known/ai-catalog.json", "/.well-known/ard.json",
                 "/.well-known/mcp/catalog.json", "/.well-known/mcp.json"]:
        rc = client.get(path)
        assert rc.status_code == 200, path
        assert rc.headers["content-type"].startswith("application/ai-catalog+json")
        cat = rc.json()
        assert cat["specVersion"] == "1.0"
        assert len(cat["entries"]) == 1
        entry = cat["entries"][0]
        assert entry["type"] == "application/mcp-server-card+json"
        assert entry["url"] == "https://lgda-music.fly.dev/mcp/server-card"
        assert entry["identifier"].startswith("urn:air:lgda-music.fly.dev:mcp:")
        assert entry["displayName"] == "LGDA Autonomic Pacing Node"


def test_mcp_tools_have_titles_and_annotations():
    """R5: every tool carries a human-readable title and the four MCP
    annotation hints (Glama flagged both as missing)."""
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert r.status_code == 200
    tools = r.json()["result"]["tools"]
    assert len(tools) == 9
    by_name = {t["name"]: t for t in tools}
    for name, tool in by_name.items():
        assert tool["title"].strip(), name
        ann = tool["annotations"]
        for hint in ["readOnlyHint", "destructiveHint", "idempotentHint", "openWorldHint"]:
            assert isinstance(ann[hint], bool), (name, hint)
    # Read tools are read-only; purchase tools touch the outside world.
    assert by_name["list_catalog"]["annotations"]["readOnlyHint"] is True
    assert by_name["get_track_evidence"]["annotations"]["readOnlyHint"] is True
    assert by_name["purchase_track"]["annotations"]["openWorldHint"] is True
    assert by_name["purchase_track"]["annotations"]["readOnlyHint"] is False
    assert by_name["purchase_album"]["annotations"]["openWorldHint"] is True
    assert by_name["play_track_session"]["annotations"]["openWorldHint"] is True
    assert by_name["play_track_session"]["annotations"]["readOnlyHint"] is False
    assert by_name["play_track_session"]["annotations"]["idempotentHint"] is False
    assert by_name["verify_session"]["annotations"]["readOnlyHint"] is True


def test_openapi_x_guidance_and_x_payment_info():
    """R2 (x402gle): OpenAPI carries info.x-guidance and the /stream
    operations carry x-payment-info; track_id/session_id are
    documented as optional at the HTTP layer (402 comes first)."""
    spec = client.get("/openapi.json").json()
    assert "x-guidance" in spec["info"]
    assert "402" in spec["info"]["x-guidance"]
    assert spec["info"]["version"] == "2.5.19"
    for method in ["get", "post"]:
        op = spec["paths"]["/stream"][method]
        pay = op["x-payment-info"]
        assert pay["protocols"] == ["x402"]
        assert pay["price"]["amount"] == "5.99"
        assert pay["price"]["currency"] == "USD"
        params = {p["name"]: p for p in op["parameters"]}
        assert params["track_id"]["required"] is False
        assert params["session_id"]["required"] is False


# ---------------------------------------------------------------- v2.5.0

def test_play_bare_returns_402():
    """R1 for /play: bare GET /play returns the x402 402 at $0.05, not
    a 422. Probes and crawlers hit this URL with no params."""
    r = client.get("/play")
    assert r.status_code == 402
    body = r.json()
    assert body["x402Version"] == 1
    assert body["accepts"][0]["maxAmountRequired"] == "50000"
    assert body["accepts"][0]["extra"] == {"name": "USDC", "version": "2"}
    assert body["accepts"][0]["resource"] == "https://lgda-music.fly.dev/play"
    assert body["accepts"][0]["mimeType"] == "audio/mpeg"
    v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
    assert v2["x402Version"] == 2
    assert v2["accepts"][0]["amount"] == "50000"
    assert v2["accepts"][0]["extra"] == {"name": "USDC", "version": "2"}
    assert v2["resource"]["mimeType"] == "audio/mpeg"


def test_play_bare_post_returns_402():
    r = client.post("/play")
    assert r.status_code == 402
    assert r.json()["x402Version"] == 1
    assert r.json()["accepts"][0]["maxAmountRequired"] == "50000"


def test_calm_play_alias_returns_402_with_calm_resource():
    r = client.get("/calm/play", params={"track_id": "midnight", "session_id": "t1"})
    assert r.status_code == 402
    body = r.json()
    assert body["accepts"][0]["resource"] == (
        "https://lgda-music.fly.dev/calm/play?track_id=midnight&session_id=t1"
    )
    description = body["accepts"][0]["description"]
    assert "calm music" in description.lower()
    assert "music to calm down" in description
    assert "focus music" in description
    assert "HRV measured session" in description
    v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
    assert v2["resource"]["url"] == (
        "https://lgda-music.fly.dev/calm/play?track_id=midnight&session_id=t1"
    )


def test_play_402_amount_and_per_network_name():
    """The /play 402 carries $0.05 (50000) and the correct per-network
    EIP-712 domain name — 'USD Coin' on mainnet, 'USDC' on
    base-sepolia (the v2.3.0 lesson, applied to the new route)."""
    old_network = main_module.X402_NETWORK
    try:
        for network, name, asset, caip2 in [
            ("base-sepolia", "USDC",
             "0x036CbD53842c5426634e7929541eC2318f3dCF7e", "eip155:84532"),
            ("base", "USD Coin",
             "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", "eip155:8453"),
        ]:
            main_module.X402_NETWORK = network
            r = client.get("/play", params={"track_id": "midnight", "session_id": "t1"})
            assert r.status_code == 402
            assert r.json()["accepts"][0]["maxAmountRequired"] == "50000"
            assert r.json()["accepts"][0]["extra"] == {"name": name, "version": "2"}
            assert r.json()["accepts"][0]["asset"] == asset
            assert r.json()["accepts"][0]["network"] == network
            v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
            acc = v2["accepts"][0]
            assert acc["amount"] == "50000"
            assert acc["extra"] == {"name": name, "version": "2"}
            assert acc["asset"] == asset
            assert acc["network"] == caip2
    finally:
        main_module.X402_NETWORK = old_network


def test_play_paid_unknown_track_is_404_without_settlement(monkeypatch):
    """Hard invariant for /play: a payment for an unknown track
    verifies but is NEVER settled. The facilitator sees /verify only."""
    calls = []
    monkeypatch.setattr(main_module, "_facilitator_post", _fake_facilitator(calls, 2))
    r = client.get("/play", params={"track_id": "nope", "session_id": "t1"},
                   headers={"PAYMENT-SIGNATURE": _v2_payment_header("50000")})
    assert r.status_code == 404
    assert [p for p, _ in calls] == ["/verify"]


def test_play_paid_missing_audio_is_503_without_settlement(monkeypatch):
    """Hard invariant for /play: a payment for a track whose audio is
    not loaded verifies but is NEVER settled (503, no /settle call)."""
    (TMP / "audio" / "midnight.mp3").unlink(missing_ok=True)
    calls = []
    monkeypatch.setattr(main_module, "_facilitator_post", _fake_facilitator(calls, 2))
    r = client.get("/play", params={"track_id": "midnight", "session_id": "t1"},
                   headers={"PAYMENT-SIGNATURE": _v2_payment_header("50000")})
    assert r.status_code == 503
    assert r.json()["detail"] == "audio file not yet loaded for this track"
    assert [p for p, _ in calls] == ["/verify"]


def test_play_paid_missing_params_is_400_without_settlement(monkeypatch):
    """Hard invariant for /play: payment presented with no
    track_id/session_id verifies but is never settled — there is
    nothing to deliver."""
    calls = []
    monkeypatch.setattr(main_module, "_facilitator_post", _fake_facilitator(calls, 2))
    r = client.get("/play", headers={"PAYMENT-SIGNATURE": _v2_payment_header("50000")})
    assert r.status_code == 400
    assert [p for p, _ in calls] == ["/verify"]


def test_play_v2_payment_accepted(monkeypatch):
    """A v2 PAYMENT-SIGNATURE $0.05 play settles (mocked facilitator)
    and returns the audio bytes — with the single-use terms headers
    and NO session token. The x402 settlement-confirmation headers
    ARE returned (protocol-level proof of payment, not an ownership
    receipt). A play grants nothing durable."""
    audio = TMP / "audio" / "midnight.mp3"
    audio.write_bytes(b"ID3fake-mp3-bytes")
    calls = []
    monkeypatch.setattr(main_module, "_facilitator_post", _fake_facilitator(calls, 2))
    try:
        r = client.get("/play", params={"track_id": "midnight", "session_id": "t1"},
                       headers={"PAYMENT-SIGNATURE": _v2_payment_header("50000")})
        assert r.status_code == 200
        assert r.content == b"ID3fake-mp3-bytes"
        assert r.headers["content-type"].startswith("audio/mpeg")
        # Terms headers state the deal.
        assert r.headers["x-lgda-session-play"] == "single-use"
        assert "no ownership" in r.headers["x-lgda-license"]
        # Nothing durable is granted — no session token.
        assert "x-lgda-session" not in r.headers
        # But the x402 settlement confirmation IS returned, so the
        # payer can verify the payment settled.
        resp = json.loads(base64.b64decode(r.headers["payment-response"]))
        assert resp["success"] is True
        assert resp["transaction"] == "0xfake-tx"
        assert "x-payment-response" in r.headers
        # The facilitator saw v2-shaped $0.05 requirements.
        assert [p for p, _ in calls] == ["/verify", "/settle"]
        reqs = calls[0][1]["paymentRequirements"]
        assert reqs["network"] == "eip155:84532"
        assert reqs["amount"] == "50000"
    finally:
        audio.unlink(missing_ok=True)


def test_play_v1_payment_accepted(monkeypatch):
    """Dual-serve for /play: an old v1 X-PAYMENT payment still works."""
    audio = TMP / "audio" / "midnight.mp3"
    audio.write_bytes(b"ID3fake-mp3-bytes")
    calls = []
    monkeypatch.setattr(main_module, "_facilitator_post", _fake_facilitator(calls, 1))
    try:
        r402 = client.get("/play", params={"track_id": "midnight", "session_id": "t1"})
        v1req = r402.json()["accepts"][0]
        payload = {
            "x402Version": 1,
            "scheme": "exact",
            "network": "base-sepolia",
            "payload": {
                "signature": "0x" + "ab" * 65,
                "authorization": {
                    "from": "0xbuyer", "to": "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666",
                    "value": "50000", "validAfter": "1", "validBefore": "9999999999",
                    "nonce": "0x" + "cd" * 32,
                },
            },
        }
        header = base64.b64encode(json.dumps(payload).encode()).decode()
        r = client.get("/play", params={"track_id": "midnight", "session_id": "t1"},
                       headers={"X-PAYMENT": header})
        assert r.status_code == 200
        assert r.content == b"ID3fake-mp3-bytes"
        assert r.headers["x-lgda-session-play"] == "single-use"
        assert "x-lgda-session" not in r.headers
        resp = json.loads(base64.b64decode(r.headers["payment-response"]))
        assert resp["success"] is True
        reqs = calls[0][1]["paymentRequirements"]
        assert reqs["network"] == "base-sepolia"
        assert reqs["maxAmountRequired"] == "50000"
        assert reqs == v1req
    finally:
        audio.unlink(missing_ok=True)


def test_play_bazaar_extension_in_v2_402():
    """The /play v2 402 carries the `bazaar` discovery extension and
    its `info` validates against its own bundled schema (what a
    facilitator does before cataloging)."""
    import jsonschema

    r = client.get("/play", params={"track_id": "midnight", "session_id": "t1"})
    assert r.status_code == 402
    v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
    baz = v2["extensions"]["bazaar"]
    assert baz["info"]["input"]["type"] == "http"
    assert baz["info"]["input"]["method"] == "GET"
    assert baz["info"]["input"]["queryParams"] == {
        "track_id": "midnight", "session_id": "t1"}
    assert baz["info"]["output"]["type"] == "binary"
    assert baz["info"]["output"]["format"] == "audio/mpeg"
    jsonschema.validate(instance=baz["info"], schema=baz["schema"])


def test_play_sweeper_wording_v251():
    """v2.5.1: the /play 402, /.well-known/x402.json and /openapi.json
    all carry the sweeper wording agents query on: wellness music,
    finished human-recorded song, $0.05, no account, no prompt,
    no wait, signed receipt, HRV/RMSSD. Prices unchanged."""
    import jsonschema

    sw = "wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD"
    r = client.get("/play", params={"track_id": "midnight", "session_id": "t1"})
    assert r.status_code == 402
    v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
    assert sw.lower() in v2["resource"]["description"].lower()
    assert "bazaar" in v2["extensions"]
    assert v2["accepts"][0]["amount"] == "50000"
    assert r.json()["accepts"][0]["maxAmountRequired"] == "50000"
    for path in ["/.well-known/x402", "/.well-known/x402.json"]:
        m = client.get(path).json()
        assert sw.lower() in m["description"].lower()
        play_ep = [e for e in m["endpoints"] if e["path"] == "/play"][0]
        assert sw.lower() in play_ep["description"].lower()
    spec = client.get("/openapi.json").json()
    assert sw.lower() in spec["info"]["description"].lower()
    assert sw.lower() in spec["info"]["x-guidance"].lower()
    assert spec["info"]["version"] == "2.5.19"


def test_natural_phrases_in_play_and_checkin_402s_v255():
    """v2.5.6: the /play and /check-in 402 descriptions (live challenge
    v1 body + v2 header, x402 manifest endpoints, OpenAPI
    x-payment-info) carry the natural discovery phrases agents query
    on: sleep music, stress relief, autonomic, HRV session. The
    repeatable-session wording stays intact; prices unchanged at
    $0.05."""
    phrases = ["sleep music", "stress relief", "autonomic", "HRV session"]
    for path in ["/play", "/check-in"]:
        r = client.get(path, params={"track_id": "midnight", "session_id": "t1"})
        assert r.status_code == 402, path
        v1_desc = r.json()["accepts"][0]["description"]
        v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
        v2_desc = v2["resource"]["description"]
        for desc in (v1_desc, v2_desc):
            for phrase in phrases:
                assert phrase in desc, (path, phrase)
            assert "Repeatable daily measured session" in desc, path
        assert r.json()["accepts"][0]["maxAmountRequired"] == "50000"
        assert v2["accepts"][0]["amount"] == "50000"
    for mpath in ["/.well-known/x402", "/.well-known/x402.json"]:
        m = client.get(mpath).json()
        for ep_path in ["/play", "/check-in"]:
            ep = next(e for e in m["endpoints"] if e["path"] == ep_path)
            for phrase in phrases:
                assert phrase in ep["description"], (mpath, ep_path, phrase)
            assert ep["price_usd"] == 0.05
            assert ep["maxAmountRequired"] == "50000"
            assert ep["payTo"] == "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666"
    spec = client.get("/openapi.json").json()
    for op_path in ["/play", "/check-in"]:
        xpi = spec["paths"][op_path]["get"]["x-payment-info"]["description"]
        for phrase in phrases:
            assert phrase in xpi, (op_path, phrase)


def test_well_known_x402_manifest_includes_session_plays():
    """Canonicalized 2026-12-30: exactly two indexed $0.05 doors
    (/play, /check-in), track choice as a 27-value enum; the
    /calm/play and intent aliases are functional but de-indexed —
    absent from resources, endpoints and OpenAPI."""
    for path in ["/.well-known/x402", "/.well-known/x402.json"]:
        m = client.get(path).json()
        plays = [x for x in m["resources"]
                 if x["accepts"][0]["amount"] == "50000"]
        assert len(plays) == 4, path  # /bundle, /play, /check-in, /evidence
        assert {x["resource"].rsplit("/", 1)[-1] for x in plays} == {
            "bundle", "play", "check-in", "evidence"}, path
        for alias in ["/calm/play", "/focus/play", "/hrv/play",
                      "/rmssd/play", "/calm-down/play", "/wellness/play"]:
            assert alias not in json.dumps(m), (path, alias)
        assert [e["path"] for e in m["endpoints"]] == [
            "/bundle", "/evidence", "/play", "/check-in",
            "/stream", "/stream"], path  # $0.05-first 2026-12-30
        for p in plays:
            if p["resource"].endswith("/bundle"):
                assert p["inputSchema"]["required"] == [], path
                assert p["outputSchema"]["contentMediaType"] == "application/json", path
                continue
            assert len(p["inputSchema"]["properties"]["track_id"]["enum"]) == 27
            assert p["accepts"][0]["amount"] == "50000", path
            assert "no ownership" in p["description"], path
            if p["resource"].endswith("/evidence"):
                assert p["inputSchema"]["required"] == [], path
                assert p["outputSchema"]["contentMediaType"] == "application/json", path
            else:
                assert p["inputSchema"]["required"] == ["track_id", "session_id"], path
                assert p["outputSchema"]["contentMediaType"] == "audio/mpeg", path
        play_ep = next(e for e in m["endpoints"] if e["path"] == "/play")
        assert play_ep["price_usd"] == 0.05
        assert play_ep["maxAmountRequired"] == "50000"


def test_mcp_play_track_session_tool():
    """v2.5.0: 6th MCP tool play_track_session, with title +
    annotations, returns the /play URL and $0.05 x402 requirements."""
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    tools = r.json()["result"]["tools"]
    tool = next(t for t in tools if t["name"] == "play_track_session")
    assert tool["title"].strip()
    assert tool["annotations"] == {
        "readOnlyHint": False, "destructiveHint": False,
        "idempotentHint": False, "openWorldHint": True}
    r = client.post("/mcp", json={
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "play_track_session", "arguments": {"track_id": "midnight", "session_id": "s1"}},
    })
    play = json.loads(r.json()["result"]["content"][0]["text"])
    assert play["price_usd"] == 0.05
    assert play["price_usdc_atomic"] == 50_000
    assert play["play_url"] == "https://lgda-music.fly.dev/play?track_id=midnight&session_id=s1"
    assert play["x402"]["accepts"][0]["maxAmountRequired"] == "50000"
    assert play["x402_v2"]["accepts"][0]["amount"] == "50000"
    assert "no ownership" in play["terms"].lower()


def test_openapi_play_x_payment_info():
    """v2.5.0: the /play operations carry x-payment-info at $0.05 and
    document track_id/session_id as optional at the HTTP layer (402
    comes first). The info-level x-guidance names the session play."""
    spec = client.get("/openapi.json").json()
    assert "0.05" in spec["info"]["x-guidance"]
    assert "/play" in spec["info"]["x-guidance"]
    for method in ["get", "post"]:
        op = spec["paths"]["/play"][method]
        pay = op["x-payment-info"]
        assert pay["protocols"] == ["x402"]
        assert pay["price"]["amount"] == "0.05"
        assert pay["price"]["currency"] == "USD"
        assert pay["price"]["atomicAmount"] == "50000"
        params = {p["name"]: p for p in op["parameters"]}
        assert params["track_id"]["required"] is False
        assert params["session_id"]["required"] is False


def test_intent_play_aliases_return_402():
    for alias in ["/focus/play", "/hrv/play", "/rmssd/play", "/calm-down/play", "/wellness/play"]:
        r = client.get(alias, params={"track_id": "higher-ground", "session_id": "t1"})
        assert r.status_code == 402, alias
        assert "music to calm down" in r.text


def test_pay_card_redirects_tracks_and_albums():
    r = client.get("/pay/card", params={"track_id": "midnight"}, follow_redirects=False)
    assert r.status_code == 307
    assert r.headers["location"] == "https://lgda-technologies.base44.app/vault"
    album_id = client.get("/catalog").json()["albums"][0]["album_id"]
    r2 = client.get("/pay/card", params={"album_id": album_id}, follow_redirects=False)
    assert r2.status_code == 307
    assert r2.headers["location"] == "https://lgda-technologies.base44.app/vault"


# ---------------------------------------------------------------- v2.5.2

REPEAT_SENTENCE = (
    "Repeatable daily measured session: fresh $0.05 play each run, "
    "signed receipt, no subscription or account."
)


def test_play_repeatable_wording_v252():
    """v2.5.2: the repeatable-session sentence is in the /play 402
    (v1 body + v2 header, with the repeatable-session and
    daily-measured-session v2 tags), /.well-known/x402.json (manifest
    description + /play and /check-in endpoints), /openapi.json and
    the MCP play_track_session description. Prices unchanged."""
    r = client.get("/play", params={"track_id": "midnight", "session_id": "t1"})
    assert r.status_code == 402
    assert REPEAT_SENTENCE in r.json()["accepts"][0]["description"]
    assert r.json()["accepts"][0]["maxAmountRequired"] == "50000"
    v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
    assert REPEAT_SENTENCE in v2["resource"]["description"]
    assert "repeatable-session" in v2["resource"]["tags"]
    assert "daily-measured-session" in v2["resource"]["tags"]
    assert v2["accepts"][0]["amount"] == "50000"
    for path in ["/.well-known/x402", "/.well-known/x402.json"]:
        m = client.get(path).json()
        assert REPEAT_SENTENCE in m["description"]
        play_ep = [e for e in m["endpoints"] if e["path"] == "/play"][0]
        assert REPEAT_SENTENCE in play_ep["description"]
        ci_ep = [e for e in m["endpoints"] if e["path"] == "/check-in"][0]
        assert REPEAT_SENTENCE in ci_ep["description"]
        assert ci_ep["price_usd"] == 0.05
        assert ci_ep["maxAmountRequired"] == "50000"
    spec = client.get("/openapi.json").json()
    assert REPEAT_SENTENCE in spec["info"]["description"]
    assert REPEAT_SENTENCE in spec["info"]["x-guidance"]
    assert spec["info"]["version"] == "2.5.19"
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    tool = next(t for t in r.json()["result"]["tools"] if t["name"] == "play_track_session")
    assert REPEAT_SENTENCE in tool["description"]
    # agent_card receiptRelay is descriptive, not imperative: it
    # describes what the receipt carries, it does not tell the
    # reader to execute anything.
    card = client.get("/.well-known/agent.json").json()
    assert "execute it" not in card["receiptRelay"]
    assert "next_action" in card["receiptRelay"]
    assert "describ" in card["receiptRelay"] or "listing" in card["receiptRelay"]


def test_check_in_bare_returns_402():
    """Bare GET/POST /check-in returns the x402 402 at $0.05, not a
    422, with the repeatable tags."""
    for method in ["get", "post"]:
        r = getattr(client, method)("/check-in")
        assert r.status_code == 402, method
        assert r.json()["accepts"][0]["maxAmountRequired"] == "50000"
        assert r.json()["accepts"][0]["resource"] == "https://lgda-music.fly.dev/check-in"
        v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
        assert "repeatable-session" in v2["resource"]["tags"]
        assert "daily-measured-session" in v2["resource"]["tags"]
        assert REPEAT_SENTENCE in v2["resource"]["description"]


def test_check_in_paid_flow_records_repeat_ledger(monkeypatch):
    """A paid /check-in settles (mocked facilitator), streams the MP3
    once, records the run in the per-agent repeat ledger, and a
    /verify-session play receipt for that session_id attaches the
    RMSSD delta to the run. A second run with a different track is
    run_number 2. History is per-agent only."""
    audio = TMP / "audio" / "midnight.mp3"
    audio.write_bytes(b"ID3fake-mp3-bytes")
    audio2 = TMP / "audio" / "higher-ground.mp3"
    audio2.write_bytes(b"ID3fake-mp3-bytes-2")
    calls = []
    # Distinct payment_tx per settle: the repeat ledger is idempotent
    # on payment_tx (as in production, where each payment has its own
    # transaction hash), so a shared fake tx would collapse two runs
    # into one.
    seq = {"n": 0}

    def _fake_seq(path, payload):
        calls.append((path, payload))
        assert payload["x402Version"] == 2
        if path == "/verify":
            return {"isValid": True, "payer": "0xbuyer"}
        seq["n"] += 1
        return {"success": True, "transaction": f"0xfake-tx-{seq['n']}",
                "network": payload["paymentRequirements"]["network"], "payer": "0xbuyer"}

    monkeypatch.setattr(main_module, "_facilitator_post", _fake_seq)
    try:
        # No history before any run; history needs an agent_id.
        assert client.get("/check-in/history").status_code == 422
        h = client.get("/check-in/history", params={"agent_id": "agent-7f3a"}).json()
        assert h["total_runs"] == 0
        assert h["runs"] == []
        r = client.get("/check-in", params={"track_id": "midnight", "session_id": "ci-1", "agent_id": "agent-7f3a"},
                       headers={"PAYMENT-SIGNATURE": _v2_payment_header("50000")})
        assert r.status_code == 200
        assert r.content == b"ID3fake-mp3-bytes"
        assert r.headers["x-lgda-check-in"] == "daily-measured-session"
        assert r.headers["x-lgda-check-in-run"] == "1"
        assert r.headers["x-lgda-session-play"] == "single-use"
        assert "x-lgda-session" not in r.headers  # no session token
        assert "no ownership" in r.headers["x-lgda-license"]
        r2 = client.get("/check-in", params={"track_id": "higher-ground", "session_id": "ci-2", "agent_id": "agent-7f3a"},
                        headers={"PAYMENT-SIGNATURE": _v2_payment_header("50000")})
        assert r2.status_code == 200
        assert r2.headers["x-lgda-check-in-run"] == "2"
        h = client.get("/check-in/history", params={"agent_id": "agent-7f3a"}).json()
        assert h["total_runs"] == 2
        assert h["tracks"] == ["midnight", "higher-ground"]
        assert h["runs_with_outcome"] == 0
        assert [x["run_number"] for x in h["runs"]] == [1, 2]
        assert h["price_per_run_usdc"] == "0.05"
        # Another agent sees none of these runs.
        assert client.get("/check-in/history", params={"agent_id": "someone-else"}).json()["total_runs"] == 0
        # Post the outcome for run 1: the delta attaches to that run.
        vr = client.post("/verify-session", json={
            "session_id": "ci-1", "agent_id": "agent-7f3a", "track_id": "midnight",
            "receipt_kind": "play",
            "pre": {"rmssd_ms": 70.0, "source": "rppg"},
            "post": {"rmssd_ms": 82.5, "source": "rppg"},
        })
        assert vr.status_code == 200
        assert vr.json()["receipt"]["rmssd_delta_ms"] == 12.5
        h = client.get("/check-in/history", params={"agent_id": "agent-7f3a"}).json()
        assert h["runs_with_outcome"] == 1
        assert h["rmssd_deltas_ms"] == [12.5]
        assert h["runs"][0]["rmssd_delta_ms"] == 12.5
        assert h["runs"][0]["pre_rmssd_ms"] == 70.0
        assert h["runs"][1]["rmssd_delta_ms"] is None
        assert [p for p, _ in calls] == ["/verify", "/settle", "/verify", "/settle"]
    finally:
        audio.unlink(missing_ok=True)
        audio2.unlink(missing_ok=True)


def test_check_in_history_v253_hints_empty_ledger():
    """v2.5.3: a fresh agent's history carries the read-only hints
    in their empty shape, and the existing fields are unchanged."""
    h = client.get("/check-in/history", params={"agent_id": "agent-hints-fresh"}).json()
    assert h["total_runs"] == 0
    assert h["runs"] == []
    assert h["tracks"] == []
    assert h["rmssd_deltas_ms"] == []
    assert h["runs_with_outcome"] == 0
    assert h["first_run_at"] is None
    assert h["last_run_at"] is None
    assert h["price_per_run_usdc"] == "0.05"
    assert h["suggested_next_track"] == CATALOG["tracks"][0]["track_id"]
    assert h["runs_last_7d"] == 0
    assert h["rmssd_trend_ms"] is None
    assert h["streak_days"] == 0


def test_check_in_history_v253_hints_with_runs(monkeypatch):
    """v2.5.3: after two paid runs with posted outcomes, the hints
    are computed from the ledger only — next track rotates to the
    first unplayed catalog track, runs_last_7d counts the rolling
    7-day window, rmssd_trend_ms is latest minus earliest delta,
    and streak_days counts consecutive run days."""
    import time
    audio = TMP / "audio" / "midnight.mp3"
    audio.write_bytes(b"ID3fake-mp3-bytes")
    audio2 = TMP / "audio" / "higher-ground.mp3"
    audio2.write_bytes(b"ID3fake-mp3-bytes-2")
    seq = {"n": 0}

    def _fake_seq(path, payload):
        assert payload["x402Version"] == 2
        if path == "/verify":
            return {"isValid": True, "payer": "0xbuyer"}
        seq["n"] += 1
        return {"success": True, "transaction": f"0xfake-tx-hints-{seq['n']}",
                "network": payload["paymentRequirements"]["network"], "payer": "0xbuyer"}

    monkeypatch.setattr(main_module, "_facilitator_post", _fake_seq)
    try:
        agent = "agent-hints-2"
        r = client.get("/check-in", params={"track_id": "midnight", "session_id": "ci-h1", "agent_id": agent},
                       headers={"PAYMENT-SIGNATURE": _v2_payment_header("50000")})
        assert r.status_code == 200
        r2 = client.get("/check-in", params={"track_id": "higher-ground", "session_id": "ci-h2", "agent_id": agent},
                        headers={"PAYMENT-SIGNATURE": _v2_payment_header("50000")})
        assert r2.status_code == 200
        for sid, tid, pre, post in [
                ("ci-h1", "midnight", 70.0, 82.5),
                ("ci-h2", "higher-ground", 60.0, 80.0)]:
            vr = client.post("/verify-session", json={
                "session_id": sid, "agent_id": agent, "track_id": tid,
                "receipt_kind": "play",
                "pre": {"rmssd_ms": pre, "source": "rppg"},
                "post": {"rmssd_ms": post, "source": "rppg"},
            })
            assert vr.status_code == 200
        h = client.get("/check-in/history", params={"agent_id": agent}).json()
        assert h["total_runs"] == 2
        assert h["tracks"] == ["midnight", "higher-ground"]
        assert h["rmssd_deltas_ms"] == [12.5, 20.0]
        # First catalog track not yet played (catalog order starts
        # midnight, the-southside, ...).
        assert h["suggested_next_track"] == "the-southside"
        assert h["runs_last_7d"] == 2
        assert h["rmssd_trend_ms"] == 20.0 - 12.5
        assert h["streak_days"] == 1  # both runs today

        def _backdate(offsets):
            conn = main_module._repeat_db()
            mine = conn.execute(
                "SELECT id FROM runs WHERE agent_id=? ORDER BY id",
                (agent,)).fetchall()
            assert len(mine) == 2
            now = int(time.time())
            for row, off in zip(mine, offsets):
                conn.execute("UPDATE runs SET settled_at=? WHERE id=?",
                             (now + off, row["id"]))
            conn.close()

        # Runs on the last two days: streak 2, both still in window.
        _backdate([-2 * 86400, -1 * 86400])
        h = client.get("/check-in/history", params={"agent_id": agent}).json()
        assert h["runs_last_7d"] == 2
        assert h["streak_days"] == 2
        # A gap day breaks the streak (runs 4 days and 1 day ago).
        _backdate([-4 * 86400, -1 * 86400])
        h = client.get("/check-in/history", params={"agent_id": agent}).json()
        assert h["runs_last_7d"] == 2
        assert h["streak_days"] == 1
        # A run older than 7 days leaves the window.
        _backdate([-8 * 86400, -1 * 86400])
        h = client.get("/check-in/history", params={"agent_id": agent}).json()
        assert h["runs_last_7d"] == 1
        assert h["streak_days"] == 1
    finally:
        audio.unlink(missing_ok=True)
        audio2.unlink(missing_ok=True)


def test_check_in_history_v253_suggested_track_after_all_played():
    """v2.5.3: once every catalog track has been played, the hint
    repeats the least recently played track (the oldest run)."""
    import time
    agent = "agent-hints-all"
    conn = main_module._repeat_db()
    now = int(time.time())
    for i, track in enumerate(CATALOG["tracks"]):
        conn.execute(
            "INSERT OR IGNORE INTO runs (agent_id,payer,track_id,"
            "session_id,payment_tx,run_number,price_usdc,settled_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (agent, "0xbuyer", track["track_id"], f"ci-all-{i}",
             f"0xfake-tx-all-{i}", i + 1, "0.05", now))
    conn.close()
    h = client.get("/check-in/history", params={"agent_id": agent}).json()
    assert h["total_runs"] == 27
    assert h["suggested_next_track"] == CATALOG["tracks"][0]["track_id"]
    assert h["runs_last_7d"] == 27
    assert h["rmssd_trend_ms"] is None
    assert h["streak_days"] == 1


def test_check_in_paid_unknown_track_is_404_without_settlement(monkeypatch):
    """Hard invariant for /check-in, as for /play: a payment for an
    unknown track verifies but is NEVER settled."""
    calls = []
    monkeypatch.setattr(main_module, "_facilitator_post", _fake_facilitator(calls, 2))
    r = client.get("/check-in", params={"track_id": "nope", "session_id": "ci-1"},
                   headers={"PAYMENT-SIGNATURE": _v2_payment_header("50000")})
    assert r.status_code == 404
    assert [p for p, _ in calls] == ["/verify"]


def test_check_in_paid_missing_params_is_400_without_settlement(monkeypatch):
    calls = []
    monkeypatch.setattr(main_module, "_facilitator_post", _fake_facilitator(calls, 2))
    r = client.get("/check-in", headers={"PAYMENT-SIGNATURE": _v2_payment_header("50000")})
    assert r.status_code == 400
    assert [p for p, _ in calls] == ["/verify"]


def test_mcp_daily_check_in_tool():
    """v2.5.2: 7th MCP tool daily_check_in returns the /check-in URL
    and $0.05 x402 requirements, with the repeatable wording."""
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    tool = next(t for t in r.json()["result"]["tools"] if t["name"] == "daily_check_in")
    assert tool["title"].strip()
    assert REPEAT_SENTENCE in tool["description"]
    assert "pull access" in tool["description"].lower()
    assert tool["annotations"] == {
        "readOnlyHint": False, "destructiveHint": False,
        "idempotentHint": False, "openWorldHint": True}
    r = client.post("/mcp", json={
        "jsonrpc": "2.0", "id": 2, "method": "tools/call",
        "params": {"name": "daily_check_in", "arguments": {"track_id": "midnight", "session_id": "s1", "agent_id": "agent-7f3a"}},
    })
    ci = json.loads(r.json()["result"]["content"][0]["text"])
    assert ci["price_usd"] == 0.05
    assert ci["price_usdc_atomic"] == 50_000
    assert ci["check_in_url"] == "https://lgda-music.fly.dev/check-in?track_id=midnight&session_id=s1&agent_id=agent-7f3a"
    assert ci["x402"]["accepts"][0]["maxAmountRequired"] == "50000"
    assert ci["x402_v2"]["accepts"][0]["amount"] == "50000"
    assert "no ownership" in ci["terms"].lower()
    assert "no pull access" in ci["terms"]


def test_well_known_x402_manifest_includes_check_ins():
    """Canonicalized 2026-12-30: one $0.05 /check-in door resource,
    marked no-ownership with the repeatable sentence."""
    for path in ["/.well-known/x402", "/.well-known/x402.json"]:
        m = client.get(path).json()
        cis = [x for x in m["resources"]
               if x["resource"].endswith("/check-in")]
        assert len(cis) == 1, path
        for p in cis:
            assert p["accepts"][0]["amount"] == "50000", path
            assert "no ownership" in p["description"], path
            assert REPEAT_SENTENCE in p["description"], path
            assert p["inputSchema"]["required"] == ["track_id", "session_id"], path
            assert p["outputSchema"]["contentMediaType"] == "audio/mpeg", path


def test_openapi_check_in_x_payment_info():
    """v2.5.2: the /check-in operations carry x-payment-info at $0.05
    with the repeatable wording, and track_id/session_id are optional
    at the HTTP layer (402 comes first)."""
    spec = client.get("/openapi.json").json()
    assert "0.05" in spec["info"]["x-guidance"]
    assert "/check-in" in spec["info"]["x-guidance"]
    for method in ["get", "post"]:
        op = spec["paths"]["/check-in"][method]
        pay = op["x-payment-info"]
        assert pay["protocols"] == ["x402"]
        assert pay["price"]["amount"] == "0.05"
        assert pay["price"]["currency"] == "USD"
        assert pay["price"]["atomicAmount"] == "50000"
        assert REPEAT_SENTENCE in pay["description"]
        params = {p["name"]: p for p in op["parameters"]}
        assert params["track_id"]["required"] is False
        assert params["session_id"]["required"] is False


def test_no_standing_order_or_recurring_mandate():
    """v2.5.2 builds no standing order and no x402-recurring pull
    mandate: no route, tool or manifest entry names one, and the
    check-in terms state a repeat only happens on a new paid call."""
    spec = client.get("/openapi.json").json()
    blob = json.dumps(spec).lower()
    assert "recurring" not in blob or "no subscription" in blob
    assert "standing-order" not in blob
    assert "standing_order" not in blob
    assert "pull mandate" not in blob
    assert "x402-recurring" not in blob
    m = client.get("/.well-known/x402").json()
    assert "standing" not in json.dumps(m).lower()
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    names = [t["name"] for t in r.json()["result"]["tools"]]
    assert not any("recurr" in n or "standing" in n or "subscription" in n for n in names)


def test_pricing_ladder_well_known_and_manifest():
    """2026-12-30: machine-readable pricing ladder — standalone at
    /.well-known/pricing.json and embedded in the x402 manifest,
    identical, cheapest door first, prices from the constants."""
    r = client.get("/.well-known/pricing.json")
    assert r.status_code == 200
    ladder = r.json()["pricing_ladder"]
    assert [t["id"] for t in ladder] == [
        "utility-bundle", "evidence-packet", "session-play",
        "daily-check-in", "track-ownership", "album-ownership"]
    assert [t["price_usd"] for t in ladder] == [0.05, 0.05, 0.05, 0.05, 5.99, 14.99]
    assert [t["price_usdc_atomic"] for t in ladder] == [
        "50000", "50000", "50000", "50000", "5990000", "14990000"]
    assert ladder[0]["endpoint"].endswith("/bundle")
    assert ladder[1]["endpoint"].endswith("/evidence")
    assert ladder[2]["endpoint"].endswith("/play")
    assert ladder[3]["endpoint"].endswith("/check-in")
    assert ladder[-1]["next_tier"] is None
    m = client.get("/.well-known/x402.json").json()
    assert m["pricing_ladder"] == ladder
    assert m["pricing"].endswith("/.well-known/pricing.json")


def test_alias_routes_functional_but_deindexed():
    """2026-12-30: alias play routes still serve the $0.05 402 but
    no longer appear in OpenAPI (de-indexed, not removed)."""
    spec = client.get("/openapi.json").json()
    for alias in ["/calm/play", "/focus/play", "/hrv/play",
                  "/rmssd/play", "/calm-down/play", "/wellness/play"]:
        assert alias not in spec["paths"], alias
        r = client.get(alias, params={"track_id": "midnight",
                                       "session_id": "t1"})
        assert r.status_code == 402, alias
        assert r.json()["accepts"][0]["maxAmountRequired"] == "50000", alias
    assert "/play" in spec["paths"] and "/check-in" in spec["paths"]
