"""Seller ?ref= attribution capture (2026-12-30): unpaid 402 binds
the ref into the resource URL on every paid door; invalid refs are
ignored; settled attributions record tx-unique and read back."""
import base64
import json

from fastapi.testclient import TestClient

import app.main as m

client = TestClient(m.app, raise_server_exceptions=False)
REF = "banana-payout-desk"


def _v2(r):
    return json.loads(base64.b64decode(r.headers["payment-required"]))


def test_ref_bound_into_402_resource_all_doors():
    for url in (f"/play?track_id=midnight&session_id=s1&ref={REF}",
                f"/check-in?track_id=midnight&session_id=s1&ref={REF}",
                f"/evidence?ref={REF}",
                f"/stream?track_id=midnight&session_id=s1&ref={REF}"):
        r = client.get(url)
        assert r.status_code == 402, url
        assert f"ref={REF}" in r.json()["accepts"][0]["resource"], url
        assert f"ref={REF}" in _v2(r)["resource"]["url"], url


def test_invalid_ref_ignored_still_402():
    r = client.get("/play?track_id=midnight&session_id=s1&ref=bad%20ref!")
    assert r.status_code == 402
    assert "ref=" not in r.json()["accepts"][0]["resource"]


def test_attribution_ledger_tx_unique_and_readback(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "SETTLED_PLAYS_FILE",
                        tmp_path / "settled_plays.json")
    m._record_attribution(REF, "0xbuyer", "/play", 50000, "s1", "0xtx1")
    m._record_attribution("other-seller", "0xbuyer", "/play", 50000,
                          "s1", "0xtx1")  # same tx: ignored
    r = client.get(f"/attributions?ref={REF}")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    assert body["total_amount_atomic"] == 50000
    assert body["attributions"][0]["payment_tx"] == "0xtx1"
    assert client.get("/attributions?ref=other-seller").json()["total"] == 0


def test_paidbybots_claim_file():
    r = client.get("/.well-known/paidbybots-claim.txt")
    assert r.status_code == 200
    assert r.text.strip() == m.PAIDBYBOTS_CLAIM and r.text.strip().startswith("paidbybots-claim: ")
