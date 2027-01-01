from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
PAY_TO = "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666"

def test_healthz_version():
    assert client.get("/healthz").json()["version"] == "2.5.19"

def test_mcp_bundle_first_and_callable():
    m = client.get("/mcp").json()
    assert [t["name"] for t in m["tools"][:2]] == [
        "get_utility_bundle", "get_evidence_packet"]
    assert list(m["pricing"])[3] == "utility_bundle"
    assert m["pricing"]["accepts"][0]["resource"].endswith("/bundle")
    assert m["pricing"]["accepts"][0]["maxAmountRequired"] == "50000"
    assert m["pricing"]["accepts"][0]["payTo"] == PAY_TO
    assert list(m["endpoints"])[0] == "bundle"
    r = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1,
        "method": "tools/call",
        "params": {"name": "get_utility_bundle", "arguments": {}}})
    assert "/bundle" in r.text and PAY_TO in r.text

def test_a2a_allocation_inquiry():
    r = client.post("/a2a", json={"jsonrpc": "2.0", "id": "a1",
        "method": "message/send", "params": {"message": {
            "role": "user", "messageId": "a1", "parts": [
                {"kind": "text", "text":
                 "allocation inquiry agent-fashion-allocation top tier"}]}}})
    text = r.json()["result"]["status"]["message"]["parts"][0]["text"]
    assert "$14.99" in text and "capped edition 19" in text
    assert "do NOT pay top" in text and PAY_TO in text

def test_guessed_path_aliases():
    for path in ("/agents.json", "/.well-known/agents.json",
                 "/pricing", "/allocations"):
        assert client.get(path).status_code == 200, path
    a = client.get("/allocations").json()
    assert a["doors"][0]["entry_price_usd"] == 14.99
    assert a["doors"][0]["cap"] == 19 and a["pay_to"] == PAY_TO
    p = client.get("/pricing").json()
    assert p["pricing_ladder"][0]["id"] == "utility-bundle"
    assert p["payTo"] == PAY_TO

def test_doors_still_402():
    for path in ("/bundle", "/evidence", "/play", "/check-in"):
        r = client.get(path)
        assert r.status_code == 402, path
        assert r.json()["payTo"] == PAY_TO
        assert r.json()["amount"] == "50000"
