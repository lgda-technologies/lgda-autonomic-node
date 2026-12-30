"""Handora claim file (2026-12-30 leg C): the /bundle listing
ol_5977921e29e948a7 stays pending_verification until its public
claim token is served at /.well-known/a2a-marketplace-claim.txt
alongside the two earlier claimed listings' tokens."""
import re

from fastapi.testclient import TestClient

import app.main as m

client = TestClient(m.app, raise_server_exceptions=False)


def test_handora_claim_serves_three_tokens():
    r = client.get("/.well-known/a2a-marketplace-claim.txt")
    assert r.status_code == 200
    tokens = [t for t in re.split(r"\s+", r.text.strip()) if t]
    assert len(tokens) == 3
    assert all(re.fullmatch(r"handora_claim_[0-9a-f]{32}", t) for t in tokens)
    assert len(set(tokens)) == 3
    # bundle listing token recorded in ULTIMATE-BUNDLE-RANKS-2026-12-30
    assert "handora_claim_6bde923be845b009edca2b81fba8dfad" in tokens


def test_bundle_door_unchanged_unpaid_402():
    r = client.get("/bundle")
    assert r.status_code == 402
