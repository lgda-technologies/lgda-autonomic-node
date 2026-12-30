"""Multi-rail facilitator tests (2026-11-29): verify falls through
rails until one verifies; settle pins the verifying rail; CDP JWT
shape; bazaar output example present."""
import base64
import json

import app.main as m


def _payload():
    return base64.b64encode(json.dumps({
        "x402Version": 1,
        "scheme": "exact",
        "network": "base-sepolia",
        "payload": {"signature": "0x00", "authorization": {"from": "0xbuyer", "to": m.PAY_TO_ADDRESS, "value": "50000", "validAfter": "1", "validBefore": "9999999999", "nonce": "0x"+"cd"*32}},
    }).encode()).decode()


def test_verify_falls_through_to_second_rail(monkeypatch):
    rails = [
        {"name": "down", "url": "https://down.example", "auth": None},
        {"name": "up", "url": "https://up.example", "auth": None},
    ]
    monkeypatch.setattr(m, "FACILITATORS", rails)
    seen = []

    def fake(path, payload):
        rail = m._FACILITATOR_OVERRIDE.get()
        seen.append((rail["name"], path))
        if rail["name"] == "down":
            raise RuntimeError("connection refused")
        if path == "/verify":
            return {"isValid": True, "payer": "0xbuyer"}
        return {"success": True, "transaction": "0xtx",
                "network": "base-sepolia", "payer": "0xbuyer"}

    monkeypatch.setattr(m, "_facilitator_post", fake)
    payload, reqs, version = m.verify_payment(_payload(), 50000, "r", "d")
    settled = m.settle_payment(payload, reqs, version)
    assert settled["success"] is True
    assert seen == [("down", "/verify"), ("up", "/verify"), ("up", "/settle")]


def test_verify_invalid_on_all_rails_reports_reason(monkeypatch):
    rails = [
        {"name": "a", "url": "https://a.example", "auth": None},
        {"name": "b", "url": "https://b.example", "auth": None},
    ]
    monkeypatch.setattr(m, "FACILITATORS", rails)
    monkeypatch.setattr(
        m, "_facilitator_post",
        lambda path, payload: {"isValid": False, "invalidReason": "bad_sig"})
    try:
        m.verify_payment(_payload(), 50000, "r", "d")
        raise AssertionError("expected HTTPException")
    except m.HTTPException as exc:
        assert "bad_sig" in str(exc.detail)


def test_cdp_jwt_shape(monkeypatch):
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey)
    key = Ed25519PrivateKey.generate()
    from cryptography.hazmat.primitives import serialization
    raw = key.private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw,
        serialization.NoEncryption())
    secret = base64.b64encode(raw + b"\x00" * 32).decode()
    monkeypatch.setattr(m, "CDP_API_KEY_ID", "test-key-id")
    monkeypatch.setattr(m, "CDP_API_KEY_SECRET", secret)
    token = m._cdp_jwt("POST", "/platform/v2/x402/verify")
    head, claims, sig = token.split(".")
    header = json.loads(m._b64url_decode(head))
    body = json.loads(m._b64url_decode(claims))
    assert header["alg"] == "EdDSA" and header["kid"] == "test-key-id"
    assert body["iss"] == "cdp" and body["sub"] == "test-key-id"
    assert body["uri"] == "POST api.cdp.coinbase.com/platform/v2/x402/verify"
    assert body["exp"] - body["iat"] == 120
    key.public_key().verify(m._b64url_decode(sig), f"{head}.{claims}".encode())


def test_bazaar_output_example_present():
    ext = m.bazaar_extension("https://lgda-music.fly.dev/play?track_id=midnight")
    assert ext["info"]["output"]["example"]["contentType"] == "audio/mpeg"


def test_bazaar_bare_play_example_includes_track_id():
    """A bare /play probe's advertised example must be callable first
    time: /play requires track_id, so the example carries a real one
    (PayAPI listing check, 2026-12-03). Album examples stay album-only."""
    ext = m.bazaar_extension("https://lgda-music.fly.dev/play")
    assert ext["info"]["input"]["queryParams"] == {
        "track_id": "midnight", "session_id": "your-session-id"}
    album_ext = m.bazaar_extension(
        "https://lgda-music.fly.dev/stream?album_id=black-foot-ronin-vol-two")
    assert "track_id" not in album_ext["info"]["input"]["queryParams"]


def test_catalog_audio_files_are_real_mp3s():
    """Every catalog track's shipped audio file is a real MP3, not a
    test stub: PayAPI's paid retest on 2026-12-03 settled, then got
    the 8-byte 'ID3-test' placeholder for midnight."""
    from pathlib import Path

    audio_dir = Path(__file__).resolve().parent.parent / "audio"
    for track_id in m.TRACKS:
        path = audio_dir / f"{track_id}.mp3"
        assert path.exists(), track_id
        assert path.stat().st_size > 100_000, (track_id, path.stat().st_size)


def test_agent_card():
    from app.main import agent_card
    card = agent_card()
    assert card["name"] == "LGDA Agent"
    assert card["provider"]["organization"] == "LGDA Technologies"
    ids = {s["id"] for s in card["skills"]}
    assert ids == {"utility-bundle", "state-session", "daily-check-in", "ownership-purchase", "receipt-verification", "evidence-packet"}  # pilot/cohort dropped 2026-12-30 agents-only
    prices = {s["id"]: s.get("pricing", {}) for s in card["skills"]}
    assert prices["state-session"]["amount"] == "0.05"
    assert prices["ownership-purchase"]["track"] == "5.99"
    assert prices["ownership-purchase"]["album"] == "14.99"
