"""A2A JSON-RPC v2.5.16 (2026-12-31, a2acards issue #224):
card url points at POST /a2a; message/send returns a completed
Task, tasks/get returns it, unknown id is TaskNotFound -32001.
Paid doors unchanged."""
from fastapi.testclient import TestClient

import app.main as m

client = TestClient(m.app, raise_server_exceptions=False)


def _rpc(method, params, req_id=1):
    return client.post("/a2a", json={
        "jsonrpc": "2.0", "id": req_id, "method": method,
        "params": params})


def test_card_url_points_at_a2a_jsonrpc():
    for path in ("/.well-known/agent-card.json",
                 "/.well-known/agent.json"):
        card = client.get(path).json()
        assert card["url"] == "https://lgda-music.fly.dev/a2a"
        assert card["preferredTransport"] == "JSONRPC"
        assert card["additionalInterfaces"] == [{
            "url": "https://lgda-music.fly.dev/a2a",
            "transport": "JSONRPC"}]
    card = client.get("/.well-known/agent-card.json").json()
    assert card["version"] == "2.5.17"
    assert card["signatures"][0]["algorithm"] == "Ed25519"
    doc = client.get("/.well-known/agent.json").json()
    assert doc["version"] == "1.4"
    assert doc["x-lgda-node-version"] == "2.5.17"


def test_message_send_completed_task_then_tasks_get():
    r = _rpc("message/send", {"message": {
        "role": "user",
        "parts": [{"kind": "text", "text": "play calm music"}],
        "messageId": "msg-1"}})
    assert r.status_code == 200
    body = r.json()
    assert body["jsonrpc"] == "2.0" and body["id"] == 1
    task = body["result"]
    assert task["kind"] == "task"
    assert task["status"]["state"] == "completed"
    reply = task["status"]["message"]
    assert reply["role"] == "agent"
    assert reply["taskId"] == task["id"]
    text = reply["parts"][0]["text"]
    assert "/bundle" in text and "$0.05" in text
    got = _rpc("tasks/get", {"id": task["id"]}, req_id=2).json()
    assert got["id"] == 2
    assert got["result"]["id"] == task["id"]
    assert got["result"]["status"]["state"] == "completed"


def test_tasks_get_unknown_is_task_not_found():
    body = _rpc("tasks/get", {"id": "no-such-task"}).json()
    assert body["error"]["code"] == -32001
    cancel = _rpc("tasks/cancel", {"id": "no-such-task"}).json()
    assert cancel["error"]["code"] == -32001


def test_a2a_errors_and_paid_doors_unchanged():
    assert _rpc("message/send", {}).json()["error"]["code"] == -32602
    assert _rpc("nope/nope", {}).json()["error"]["code"] == -32601
    assert _rpc("message/stream", {}).json()["error"]["code"] == -32004
    info = client.get("/a2a").json()
    assert info["version"] == "2.5.17"
    assert "message/send" in info["methods"]
    for path in ("/bundle", "/evidence", "/play", "/check-in"):
        r = client.get(path)
        assert r.status_code == 402
        assert r.json()["accepts"][0]["payTo"] == m.PAY_TO_ADDRESS
    assert client.get("/healthz").json()["version"] == "2.5.17"
