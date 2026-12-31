"""v2.5.9 platform directory package: read-only /mcp-directory,
/privacy /terms /support, logo, OpenAI challenge route.
No prices, checkout or crypto steering on the directory surface."""
import json

from fastapi.testclient import TestClient

from app.main import app, RECEIPT_KEY

client = TestClient(app)
BANNED = ["$", "price", "checkout", "x402", "usdc", "crypto", "buy", "purchase", "payment"]


def _rpc(method, params=None):
    r = client.post("/mcp-directory", json={
        "jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}})
    assert r.status_code == 200, r.text
    return r.json()


def test_directory_info_no_steering():
    r = client.get("/mcp-directory")
    assert r.status_code == 200
    body = r.json()
    assert body["version"] == "2.5.15"
    assert [t["name"] for t in body["tools"]] == [
        "list_catalog", "get_track_evidence", "verify_session"]
    text = json.dumps(body).lower()
    for word in BANNED:
        assert word not in text, word
    for t in body["tools"]:
        assert t["title"]
        assert t["annotations"]["readOnlyHint"] is True
        assert t["annotations"]["destructiveHint"] is False
        assert len(t["name"]) <= 64


def test_directory_tools_list_and_catalog():
    tools = _rpc("tools/list")["result"]["tools"]
    assert len(tools) == 3
    out = _rpc("tools/call", {"name": "list_catalog", "arguments": {}})
    payload = json.loads(out["result"]["content"][0]["text"])
    assert payload["album_count"] == 9
    assert payload["track_count"] == 27
    text = json.dumps(payload).lower()
    for word in BANNED:
        assert word not in text, word


def test_directory_evidence_aggregate_and_unknown():
    out = _rpc("tools/call", {"name": "get_track_evidence",
                              "arguments": {"track_id": "midnight"}})
    payload = json.loads(out["result"]["content"][0]["text"])
    assert payload["track_id"] == "midnight"
    assert "session_count" in payload["aggregate_evidence"]
    assert "sessions" not in payload["aggregate_evidence"]
    assert "not a medical" in payload["disclaimer"].lower()
    bad = _rpc("tools/call", {"name": "get_track_evidence",
                              "arguments": {"track_id": "does-not-exist"}})
    assert bad["result"]["isError"] is True
    assert "does-not-exist" in bad["result"]["content"][0]["text"]


def test_directory_verify_receipt():
    receipt = {"node": "lgda-autonomic-node", "session_id": "test-1"}
    sig = RECEIPT_KEY.sign(receipt)
    out = _rpc("tools/call", {"name": "verify_session", "arguments": {
        "receipt": receipt, "signature_b64": sig}})
    payload = json.loads(out["result"]["content"][0]["text"])
    assert payload["valid"] is True
    out = _rpc("tools/call", {"name": "verify_session", "arguments": {
        "receipt": receipt, "signature_b64": sig[:-4] + "AAAA"}})
    payload = json.loads(out["result"]["content"][0]["text"])
    assert payload["valid"] is False


def test_directory_unknown_tool_detailed_error():
    out = _rpc("tools/call", {"name": "purchase_track", "arguments": {}})
    assert out["error"]["code"] == -32601
    assert "read-only" in out["error"]["message"]


def test_directory_pages_and_logo():
    for path in ["/privacy", "/terms", "/support"]:
        r = client.get(path)
        assert r.status_code == 200, path
        assert "LGDA Technologies" in r.text
    assert "no payment" in client.get("/privacy").text.lower()
    for path in ["/logo.png", "/icon.png"]:
        r = client.get(path)
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("image/png")
        assert len(r.content) > 1000
    r = client.get("/logo.svg")
    assert r.status_code == 200


def test_openai_challenge_unconfigured_404(monkeypatch):
    monkeypatch.delenv("OPENAI_APPS_CHALLENGE_TOKEN", raising=False)
    r = client.get("/.well-known/openai-apps-challenge")
    assert r.status_code == 404


def test_healthz_version():
    assert client.get("/healthz").json()["version"] == "2.5.15"
