"""v2.5.9 bundle (2026-12-30): root $0.05-first price order,
/.well-known/x402-service.json, OpenAPI/manifest descriptions <500,
agent-card tags/protocolVersion/evidence skill, 402Index stream
description. No price/payment change."""
import base64
import json

from fastapi.testclient import TestClient

import app.main as m

client = TestClient(m.app, raise_server_exceptions=False)


def test_root_price_order_005_first():
    r = client.get("/")
    assert r.status_code == 200
    assert "v2.5.13" in r.text
    assert r.text.index("$0.05") < r.text.index("$5.99") < r.text.index("$14.99")
    assert "/evidence" in r.text
    assert "/.well-known/x402-service.json" in r.text


def test_x402_service_manifest():
    r = client.get("/.well-known/x402-service.json")
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "*"
    svc = r.json()
    assert svc["version"] == "2.5.13"
    assert len(svc["description"]) < 500
    assert svc["description"].index("$0.05") >= 0
    assert svc["payment"]["payTo"] == m.PAY_TO_ADDRESS
    assert svc["payment"]["protocol"] == "x402"
    prices = [t["price_usd"] for t in svc["pricing_ladder"]]
    assert prices == [0.05, 0.05, 0.05, 0.05, 5.99, 14.99]
    assert [e["path"] for e in svc["endpoints"]] == [
        "/bundle", "/evidence", "/play", "/check-in", "/stream", "/stream"]  # $0.05-first 2026-12-30
    assert svc["discovery"]["agent_card"].endswith(
        "/.well-known/agent-card.json")
    assert svc["tags"]


def test_openapi_and_manifest_descriptions_under_500():
    spec = client.get("/openapi.json").json()
    assert spec["info"]["version"] == "2.5.13"
    bad = []

    def walk(o, path=""):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in ("description", "summary", "x-guidance") \
                        and isinstance(v, str) and len(v) >= 500:
                    bad.append((len(v), path + "/" + k))
                walk(v, path + "/" + str(k))
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{path}[{i}]")

    walk(spec)
    assert bad == []
    for path in ["/play", "/check-in", "/evidence", "/stream"]:
        xpi = spec["paths"][path]["get"]["x-payment-info"]
        assert len(xpi["description"]) < 500, path
    man = client.get("/.well-known/x402.json").json()
    assert len(man["description"]) < 500
    assert all(len(r["description"]) < 500 for r in man["resources"])
    assert all(len(e["description"]) < 500 for e in man["endpoints"])


def test_agent_card_tags_protocol_evidence_skill():
    card = client.get("/.well-known/agent-card.json").json()
    assert card["version"] == "2.5.13"
    assert card["protocolVersion"] == "0.3.0"
    assert "x402" in card["tags"] and "evidence" in card["tags"]
    assert all(sk.get("tags") for sk in card["skills"])
    ids = [sk["id"] for sk in card["skills"]]
    assert ids.index("evidence-packet") < ids.index("ownership-purchase")
    ev = next(sk for sk in card["skills"] if sk["id"] == "evidence-packet")
    assert ev["endpoint"].endswith("/evidence")
    assert ev["pricing"]["amount"] == "0.05"
    assert len(ev["description"]) < 500


def test_stream_402_description_402index():
    for params, price, amount in [
            ({}, "$5.99", "5990000"),
            ({"track_id": "midnight", "session_id": "t1"}, "$5.99", "5990000"),
            ({"album_id": "x", "session_id": "t1"}, "$14.99", "14990000")]:
        r = client.get("/stream", params=params)
        assert r.status_code == 402
        a = r.json()["accepts"][0]
        assert a["maxAmountRequired"] == amount
        assert a["payTo"] == m.PAY_TO_ADDRESS
        d = a["description"]
        assert len(d) < 500
        assert price in d and "$0.05 session play" in d
        for phrase in ["music to calm down", "sleep music",
                       "stress relief", "HRV measured session"]:
            assert phrase in d
        v2 = json.loads(base64.b64decode(r.headers["payment-required"]))
        assert v2["resource"]["description"] == d


def test_discovery_cached_with_cache_control():
    for path in ["/.well-known/x402", "/.well-known/x402.json",
                 "/.well-known/x402-service.json",
                 "/.well-known/pricing.json",
                 "/.well-known/agent-card.json"]:
        r1 = client.get(path)
        r2 = client.get(path)
        assert r1.status_code == 200, path
        assert r1.headers["cache-control"] == "public, max-age=300", path
        assert r1.content == r2.content, path


def test_signed_receipt_carries_pricing_ladder():
    r = client.post("/verify-session", json={
        "session_id": "scale-test", "agent_id": "scale-agent", "track_id": "midnight",
        "receipt_kind": "play",
        "pre": {"rmssd_ms": 40.0}, "post": {"rmssd_ms": 45.0},
    })
    assert r.status_code == 200, r.text
    receipt = r.json()["receipt"]
    prices = [t["price_usd"] for t in receipt["pricing_ladder"]]
    assert prices == [0.05, 0.05, 0.05, 0.05, 5.99, 14.99]
    assert receipt["next_action"]["pricing_ladder"] == receipt["pricing_ladder"]
    assert receipt["license"].startswith("none")


def test_fly_concurrency_for_222k_day():
    import pathlib
    toml = (pathlib.Path(__file__).parent.parent / "fly.toml").read_text()
    assert "[http_service.concurrency]" in toml
    assert "hard_limit = 250" in toml
