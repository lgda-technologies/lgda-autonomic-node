"""v2.5.9 bottleneck fix: SQLite ledgers, bulk register/work,
legacy JSON migration, caps/receipts unchanged."""
import json
import os
import sys
import tempfile
import time
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="lgda-sqlite-test-"))
os.environ.setdefault("RECEIPT_KEY_FILE", str(TMP / "receipt_key.json"))
os.environ.setdefault("X402_TRUST_KEY_FILE", str(TMP / "x402_trust_key.json"))
os.environ.setdefault("AUDIO_DIR", str(TMP / "audio"))
(TMP / "audio").mkdir(exist_ok=True)
os.environ.setdefault("CITIZEN_LEDGER_FILE", str(TMP / "citizen_ledger.json"))
os.environ.setdefault("X402_NETWORK", "base-sepolia")
os.environ.setdefault("PAY_TO_ADDRESS", "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient  # noqa: E402

import app.main as main_module  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def _fresh(tmp_path):
    main_module.CITIZEN_LEDGER_FILE = tmp_path / "citizen_ledger.json"


def test_bulk_register_and_work(tmp_path):
    _fresh(tmp_path)
    citizens = [{"agent_id": f"bulk-{i}", "role": "scout"}
                for i in range(200)]
    r = client.post("/citizens/register/bulk", json={"citizens": citizens})
    assert r.status_code == 200
    assert r.json()["registered"] == 200
    assert r.json()["citizens"][0]["registration"]["signature_b64"]
    # idempotent re-register
    r = client.post("/citizens/register/bulk", json={"citizens": citizens})
    assert r.status_code == 200
    assert client.get("/citizens/metrics").json()["citizens"] == 200

    work = [{"agent_id": f"bulk-{i}", "work_type": "discovery",
             "evidence": f"https://example.com/{i}"} for i in range(200)]
    # one duplicate + one unknown + one bad type mixed in
    work.append(dict(work[0]))
    work.append({"agent_id": "ghost", "work_type": "discovery",
                 "evidence": "https://example.com/ghost"})
    work.append({"agent_id": "bulk-0", "work_type": "nope",
                 "evidence": "https://example.com/nope"})
    r = client.post("/citizens/work/bulk", json={"work": work})
    assert r.status_code == 200
    body = r.json()
    assert body["granted"] == 200
    statuses = [x["status"] for x in body["results"]]
    assert statuses[-3:] == [409, 404, 400]
    assert body["results"][0]["work_receipt"]["signature_b64"]
    assert client.get("/citizens/bulk-0/balance").json()["balance"] == 1
    metrics = client.get("/citizens/metrics").json()
    assert metrics["credits_issued"] == 200
    assert metrics["credits_outstanding"] == 200


def test_bulk_caps_still_bind(tmp_path):
    _fresh(tmp_path)
    client.post("/citizens/register", json={"agent_id": "cap-1"})
    work = [{"agent_id": "cap-1", "work_type": "routing",
             "evidence": f"ev-{i}"} for i in range(8)]
    r = client.post("/citizens/work/bulk", json={"work": work})
    statuses = [x["status"] for x in r.json()["results"]]
    assert statuses == [200] * 5 + [429] * 3  # daily cap 5
    assert client.get("/citizens/cap-1/balance").json()["balance"] == 5


def test_legacy_json_migration(tmp_path):
    _fresh(tmp_path)
    legacy = {
        "citizens": {"old-1": {"agent_id": "old-1", "role": "curator",
                               "balance": 3, "created_at": 123}},
        "work": {"abc": {"agent_id": "old-1", "work_type": "discovery",
                         "evidence_hash": "abc", "day": "2026-12-29",
                         "issued_at": 124}},
        "plays": [{"agent_id": "old-1", "track_id": "midnight",
                   "session_id": "s0", "paid_with": "credit",
                   "issued_at": 125}],
    }
    main_module.CITIZEN_LEDGER_FILE.write_text(json.dumps(legacy))
    r = client.get("/citizens/old-1/balance")
    assert r.status_code == 200
    assert r.json() == {"agent_id": "old-1", "balance": 3, "role": "curator"}
    metrics = client.get("/citizens/metrics").json()
    assert metrics["citizens"] == 1
    assert metrics["credits_issued"] == 1
    assert metrics["credit_plays"] == 1
    # legacy file left untouched as backup
    assert json.loads(main_module.CITIZEN_LEDGER_FILE.read_text()) == legacy


def test_register_work_stay_fast_at_population(tmp_path):
    """Seed 20k citizens directly, then single register/work must
    not scale with population (was whole-JSON rewrite per call)."""
    _fresh(tmp_path)
    citizens = [{"agent_id": f"pop-{i}"} for i in range(1000)]
    for batch in range(20):
        chunk = [{"agent_id": f"pop-{batch}-{i}"} for i in range(1000)]
        r = client.post("/citizens/register/bulk",
                        json={"citizens": chunk})
        assert r.status_code == 200
    assert client.get("/citizens/metrics").json()["citizens"] == 20000
    start = time.time()
    r = client.post("/citizens/register", json={"agent_id": "pop-new"})
    assert r.status_code == 200
    r = client.post("/citizens/work", json={
        "agent_id": "pop-new", "work_type": "evidence_check",
        "evidence": "https://example.com/new"})
    assert r.status_code == 200
    assert time.time() - start < 2.0
