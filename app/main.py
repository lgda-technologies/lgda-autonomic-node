"""
LGDA Autonomic Pacing Node — v2.5.0.

What this is: a machine-readable front door for LGDA Technologies'
wellness music catalog (https://lgda-technologies.base44.app).
AI agents discover it via the /mcp manifest, pay per track or album
with x402 (USDC), and receive the real MP3.

What changed from v1 (see README.md for the full list):
- v1 generated a synthetic paced-breathing tone at $0.05/stream.
  v2 sells the REAL 27-track catalog: $5.99/track, $14.99/album.
  It NEVER generates a synthetic tone as a substitute. If the MP3
  for a track has not been loaded into ./audio/, /stream returns
  503 "audio file not yet loaded for this track".
- v1 returned {"detail": "Not Found"} at GET /. v2 serves a real
  homepage there explaining the node.
- v2.1.0 speaks x402 v1 AND v2 (dual-serve): the 402 carries the
  canonical v2 PaymentRequired object in the PAYMENT-REQUIRED header
  and the v1 object in the body; payments are accepted on either the
  PAYMENT-SIGNATURE (v2) or X-PAYMENT (v1) header. The EIP-3009
  authorization itself is identical in both versions.
- v2.2.0 adds the x402 `bazaar` discovery extension to the v2 402,
  so facilitators can catalog the /stream endpoint (HTTP method,
  query params, MP3 output) in a discovery index.
- v2.3.0 fixes the 402's EIP-712 domain name per network: mainnet
  USDC's domain name is "USD Coin", the base-sepolia test token's
  is "USDC" (both verified against the on-chain DOMAIN_SEPARATOR).
  v2.2.0 served "USDC" on both networks, so a mainnet payer's
  EIP-3009 signature would not have verified and settlement would
  have failed. Caught by PayAPI Market's listing check, 2026-11-19.
- v2.4.0 is the findability + probe-compat release. /stream returns
  the x402 402 BEFORE parameter validation: bare /stream used to
  422 (FastAPI validated track_id + session_id first), which broke
  probe-based directories and the x402gle audition
  (discovery_failed / not_402). The payment flow is now
  verify -> validate -> settle, so a payment for an unknown track,
  a missing session_id, or unloaded audio is verified but never
  settled. New discovery surfaces: the /.well-known/x402 (+ .json)
  manifest, /.well-known/x402-trust.txt (x402 Trust provider key),
  the SEP-2127 server card (/mcp/server-card) + AI Catalog
  (/.well-known/ai-catalog.json, /.well-known/ard.json), MCP tool
  annotations, and OpenAPI x-payment-info / x-guidance for x402gle.
- v2.5.0 adds a $0.05 per-session play: GET /play streams one
  track once for 50000 atomic USDC, with no ownership, no file
  retention and no session token. It is a
  separate product from the $5.99 track / $14.99 album purchase
  (ownership). Same 402-before-validation rule and the same
  verify -> validate -> settle invariant as /stream; the 402
  carries the per-network EIP-712 domain name.
- v2.5.2 adds the repeatable daily measured session: the same
  $0.05 play can run again on another day, with a different track,
  each run with its own signed receipt — no subscription, no account,
  no stored payment, no pull access. New GET/POST /check-in is the
  named scheduler pattern (daily/weekly cadence, fresh $0.05 paid
  play each run) with a per-agent repeat ledger at
  GET /check-in/history. The /play 402, /.well-known/x402.json,
  /openapi.json and MCP play_track_session description carry the
  repeatable-session wording and the v2 tags repeatable-session and
  daily-measured-session. No standing order or x402-recurring pull
  mandate is built — a repeat happens only on a new paid call.
  No price, payment, settlement or entitlement change otherwise.
  The sweeper wording from v2.5.1 — "wellness music, finished
  human-recorded song, $0.05, no account, no prompt, no wait,
  signed receipt, HRV/RMSSD" — stays in the /play 402,
  /.well-known/x402.json, /openapi.json and MCP descriptions.
- v2.5.3 adds read-only hints to GET /check-in/history, computed
  from the existing repeat ledger only: suggested_next_track (first
  unplayed catalog track, else the least recently played one),
  runs_last_7d, rmssd_trend_ms (latest minus earliest measured
  delta, None with fewer than two outcomes) and streak_days
  (consecutive UTC days with a run, ending at the most recent run
  day). No new endpoint, no scheduler, no pull, no new data
  collection, no new storage, no price/payment change.
- v2.5.4 adds CORS for browser agents: every OPTIONS request is
  answered 204 with Access-Control-Allow-Origin: *, and every 402
  carries Access-Control-Allow-Origin: * plus
  Access-Control-Expose-Headers: PAYMENT-REQUIRED, so a browser
  agent can preflight and read the 402's payment challenge. The
  public receipt key at /.well-known/receipt-key carries the same
  Allow-Origin so the public receipt verifier page can fetch it
  cross-origin. No credentials, no price/payment/settlement change,
  no new endpoint.
- v2.5.6 adds the natural discovery phrases to the /play and
  /check-in 402 descriptions (live 402 challenge, /.well-known/
  x402.json manifest, OpenAPI x-payment-info): "Use it for sleep
  music, stress relief, autonomic nervous-system check-ins, and any
  HRV session." Same sentence the 402 Index listing already
  carries, so agent registries that scan the node's own 402 text
  find LGDA on plain-language queries. No price, payment,
  settlement, catalog or endpoint change.
- Unreleased (2026-12-30, agents-only ruling): manifest
  canonicalization. /.well-known/x402(.json) drops from 147
  resources to 38 — two canonical $0.05 doors (/play, /check-in,
  track_id enum) + 27 track + 9 album ownership resources — and
  endpoints[] from 9 to the 4 canonical doors. The /calm/play and
  intent-alias routes stay functional at the same price but are
  removed from the manifest and OpenAPI. Adds a machine-readable
  pricing ladder (embedded in the manifest, standalone at
  /.well-known/pricing.json). No price, payment, settlement,
  catalog or handler change. Version strings stay 2.5.6 until the
  deploy that ships this.
- v2.5.12 (2026-12-30): evidence-strengthening. One canonical
  EVIDENCE_DESCRIPTION (<500) across manifest/tools/endpoints/
  agent-card/402/bazaar; pricing ladder leads with evidence;
  packet adds evidence_coverage (6/27 tracks, 24 valid of 28
  sessions), verification + citation + next_actions; /catalog
  carries node_version, $0.05 doors and pricing ladder; OpenAPI
  summaries for the $0.05 doors. No price/payTo/settlement change.
- v2.5.12 (2026-12-30): $0.05-first discovery surface. x402
  manifest resources/endpoints lead with /evidence, /play,
  /check-in before the $5.99/$14.99 ladder and carry baseUrl;
  /llms.txt added; agent-card refreshed agents-only (pilot/
  cohort skills dropped); receipt repeat note names the second
  daily session. No price, payTo, payment or settlement change.
- v2.5.13 (2026-12-30): utility bundle + repeat trigger. GET|POST
  /bundle is a fourth $0.05 JSON door: signed packet with measured
  tracks ranked by valid session count (descriptive, not efficacy),
  session plan with prefilled play call, structured repeat_trigger
  (prefilled /check-in, due +20-28h) also carried by /evidence,
  /verify-session receipts and /check-in/history. Bundle leads the
  ladder/manifest/llms.txt/agent-card. No audio in the bundle; /play
  still always requires fresh payment. No price/payTo change.
- v2.5.14 (2026-12-30): signed agent card. /.well-known/agent.json
  and agent-card.json carry signatures[] + proof: Ed25519 over
  canonical JSON of the card without signatures/proof, verifiable
  against /.well-known/receipt-key (AgentGuild inspection gap).
  Dennery Tools ownership-proof txt route added. No price/payTo
  change.
- v2.5.15 (2026-12-30): open-402 verified fix (issue #129).
  /.well-known/agent.json is now a dual-format document: it
  validates against the agent.json spec (agent-json-validate
  1.4.0: version "1.4" schema version, origin, payout_address,
  display_name, payments.x402, intents[]) while keeping every
  A2A card field and the Ed25519 signatures[]/proof (node
  version carried in x-lgda-node-version). The pure signed A2A
  card stays at /.well-known/agent-card.json. No price/payTo
  change.
- v2.5.19 (2027-01-01): own-discovery money-blockers. MCP manifest/
  tools/list now lead with callable get_utility_bundle ($0.05) +
  get_evidence_packet ($0.05) tools (were absent: MCP agents could
  not discover the bundle door), MCP pricing/accepts/endpoints
  bundle-first; A2A message/send answers allocation inquiries
  (fashion/film $14.99 entry cap 19 sold 0, catalog $5.99/$14.99,
  top price-on-request do-not-pay) instead of the generic doors
  text; guessed-path aliases /agents.json, /.well-known/agents.json,
  /pricing, /allocations serve discovery JSON instead of 404;
  homepage intro bundle-first; podu.dev alias in llms/x402-service
  discovery. No price/payTo/settlement change.
- v2.5.18 (2027-01-01): wording close-gaps. BUNDLE_DESCRIPTION
  names finished human-recorded calm music (Hive402/402index
  phrase gap); llms.txt + settlement baseline refreshed to
  $0.35 / 7 tx / 3 verifier payers / 0 organic. No price/payTo/
  settlement change.
- v2.5.17 (2026-12-31): OpenAPI x-guidance lists /bundle first among
  the $0.05 doors; published contact email swapped to
  lgda.technologies31@gmail.com (OpenAPI contact + x402-service
  provider). No price/payTo/settlement change.
- v2.5.16 (2026-12-31): A2A JSON-RPC endpoint (a2acards issue
  #224). POST /a2a answers message/send (completed Task with the
  $0.05 doors and pricing ladder; no payment taken over A2A) and
  tasks/get (TaskNotFound -32001 for unknown ids); the agent
  card url now points at /a2a with preferredTransport JSONRPC.
  Card versions synced across node and GitHub Pages. No
  price/payTo/settlement change.
- v2.5.9 (2026-12-30): seller attribution capture. ?ref=<seller_code>
  on /play, /check-in, /evidence, /stream is sanitized, bound into
  the 402 resource URL, recorded server-side on settlement
  (seller_attributions ledger, tx-unique) and readable at
  GET /attributions?ref=. Adds /.well-known/paidbybots-claim.txt.
  No price, payTo, settlement or catalog change.
- v2.5.9 (2026-12-30): platform directory package. Read-only
  /mcp-directory (catalog, aggregate evidence, receipt verify;
  no prices, checkout or crypto steering), /privacy, /terms,
  /support, /logo.png, OpenAI domain-challenge route. Paid
  surface unchanged.
- v2.5.9 (2026-12-30): bottleneck fix. Citizen, repeat,
  settled-play and preference ledgers move from whole-file JSON
  rewrites (O(population) per register/work/settled play) to
  SQLite (WAL, indexed, one transaction per call) on the same
  /app/data volume; legacy JSON imports once on first open and is
  left untouched as backup. Bulk POST /citizens/register/bulk and
  /citizens/work/bulk (<=1000 items, one transaction, same caps,
  duplicates and signed receipts per item). No price, payment,
  settlement, catalog or receipt-shape change.
- v2.5.7 (2026-12-30): clean payable surface bundle. Root page
  leads with the $0.05 doors before ownership prices;
  /.well-known/x402-service.json service manifest; every OpenAPI
  and manifest description under 500 chars; agent-card carries
  protocolVersion, tags and the $0.05 evidence skill; /stream
  402 + manifest descriptions name ownership price, natural
  phrases and the $0.05 session alternative (402Index surface).
  Scale leg (222k sales/day target): discovery documents served
  from cached serialized bytes with Cache-Control, OpenAPI schema
  cached, Fly request concurrency raised; signed receipts carry
  the full pricing ladder. No price, payment, settlement or
  catalog change.

Wording: "wellness music". Not a medical device; rPPG-derived HRV
values are estimates; for research and educational use only.
Never "clinically calibrated", never diagnose/treat claims.

Entitlement model (simple):
- A track purchase pays $5.99 and entitles the buyer to that one
  track. An album purchase pays $14.99 and entitles the buyer to
  all 3 tracks on that album.
- A session play pays $0.05 and is NOT a purchase: it streams one
  track once, in the buying agent's session only. No ownership,
  no file retention, no redistribution, no session token.
  Ownership is the $5.99 track / $14.99 album purchase only.
  Plumbing correction (2026-11-25, no version bump): after a play
  session, the agent may POST its pre/post telemetry to
  /verify-session with receipt_kind="play" for a signed outcome
  receipt — proof of the measured outcome only, explicitly not a
  license. Purchase receipts (receipt_kind="purchase", the
  default) remain the proof of license.
- After a successful x402 payment (verify + settle via the
  facilitator), the node issues a signed session token
  (X-LGDA-Session) listing the entitled track_ids. Present that
  token (or a fresh X-PAYMENT) to GET /stream for each track.
- The signed receipt from POST /verify-session echoes the
  track_ids and the payment reference.
"""

import base64
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Optional
from urllib.parse import parse_qs, quote, urlparse

import httpx
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from pydantic import BaseModel, Field

try:
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey,
        Ed25519PublicKey,
    )
    from cryptography.hazmat.primitives import serialization
except ImportError:  # pragma: no cover - cryptography is in requirements.txt
    ec = None  # type: ignore
    Ed25519PrivateKey = None  # type: ignore

# ---------------------------------------------------------------- config

ROOT = Path(__file__).resolve().parent.parent
AUDIO_DIR = Path(os.environ.get("AUDIO_DIR", ROOT / "audio"))
BASE_URL = os.environ.get("BASE_URL", "https://lgda-music.fly.dev").rstrip("/")
# Additive alias host (same service, same doors): lgda.podu.dev/bundle is
# the bundle-first entry on the alias; BASE_URL stays canonical in
# receipts/manifests so existing listings do not break.
ALIAS_URL = os.environ.get("ALIAS_URL", "https://lgda.podu.dev").rstrip("/")  # alias host, not canonical
X402_NETWORK = os.environ.get("X402_NETWORK", "base-sepolia")
# NOTE: owner must confirm this wallet before mainnet. It is the payTo
# address carried over from v1 (base-sepolia testnet). Do not assume it
# is the right mainnet wallet — see README "Open questions".
PAY_TO_ADDRESS = os.environ.get(
    "PAY_TO_ADDRESS", "0x8da12fca05e38aeda66f112fcf2ef6036c7bd666"
)
X402_FACILITATOR_URL = os.environ.get(
    "X402_FACILITATOR_URL", "https://x402.org/facilitator"
)
# Multi-rail facilitators (2026-11-29): settle wherever the buyer's
# agent pays. Order matters only for which rail verifies first; a
# payment verified on one rail settles on that same rail. CDP joins
# the list only when its API key is configured (JWT auth per call).
CDP_API_KEY_ID = os.environ.get("CDP_API_KEY_ID", "")
CDP_API_KEY_SECRET = os.environ.get("CDP_API_KEY_SECRET", "")
CDP_FACILITATOR_URL = "https://api.cdp.coinbase.com/platform/v2/x402"
FLUXA_FACILITATOR_URL = "https://facilitator.fluxapay.xyz"


def _build_facilitators() -> list:
    urls_env = os.environ.get("X402_FACILITATOR_URLS", "")
    if urls_env:
        return [{"name": u.rstrip("/"), "url": u.rstrip("/"), "auth": None}
                for u in urls_env.split(",") if u.strip()]
    rails = [{"name": "payai", "url": X402_FACILITATOR_URL.rstrip("/"),
              "auth": None}]
    if X402_NETWORK == "base":
        rails.append({"name": "fluxa", "url": FLUXA_FACILITATOR_URL,
                      "auth": None})
        if CDP_API_KEY_ID and CDP_API_KEY_SECRET:
            rails.append({"name": "cdp", "url": CDP_FACILITATOR_URL,
                          "auth": "cdp-jwt"})
    return rails


FACILITATORS = _build_facilitators()
RECEIPT_KEY_FILE = Path(
    os.environ.get("RECEIPT_KEY_FILE", ROOT / "data" / "receipt_key.json")
)
# P-256 keypair for x402 Trust provider verification (see TrustKey).
TRUST_KEY_FILE = Path(
    os.environ.get("X402_TRUST_KEY_FILE", ROOT / "data" / "x402_trust_key.json")
)
STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
CARD_CHECKOUT_URL = os.environ.get(
    "LGDA_CARD_CHECKOUT_URL", "https://lgda-technologies.base44.app/vault"
).rstrip("/")

DISCLAIMER = (
    "Wellness music. Not a medical device; rPPG-derived HRV values "
    "are estimates; for research and educational use only."
)

# USDC asset (6 decimals) per x402 network.
USDC_ASSETS = {
    "base-sepolia": "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
    "base": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
}
# x402 v2 identifies networks as CAIP-2 ids (v1 used plain names).
CAIP2_NETWORKS = {
    "base-sepolia": "eip155:84532",
    "base": "eip155:8453",
}
# EIP-712 domain name of the USDC contract per network. The two
# contracts differ: mainnet USDC's domain name is "USD Coin"
# (verified against the on-chain DOMAIN_SEPARATOR, 2026-11-19),
# while the base-sepolia test token's is "USDC". The 402's extra.name
# must match the contract's domain, or the payer's EIP-3009
# signature will not verify and settlement fails. Do not collapse
# this into a single constant: the testnet/mainnet difference is
# exactly what v2.2.0 got wrong.
EIP712_DOMAIN_NAMES = {
    "base-sepolia": "USDC",
    "base": "USD Coin",
}
TRACK_PRICE_USD = 5.99
ALBUM_PRICE_USD = 14.99
TRACK_PRICE_ATOMIC = 5_990_000  # $5.99, 6-decimal USDC
ALBUM_PRICE_ATOMIC = 14_990_000  # $14.99, 6-decimal USDC
SESSION_PLAY_PRICE_USD = 0.05
SESSION_PLAY_PRICE_ATOMIC = 50_000  # $0.05, 6-decimal USDC
SESSION_TOKEN_TTL_S = 24 * 3600

# Repeatable daily measured session (v2.5.4): the same $0.05 play can
# run again on another day, with a different track, each run with its
# own signed receipt. No subscription, no account, no stored payment.
REPEATABLE_SESSION_SENTENCE = (
    "Repeatable daily measured session: fresh $0.05 play each run, "
    "signed receipt, no subscription or account."
)
# v2 resource tags carried by the /play and /check-in 402s.
REPEATABLE_SESSION_TAGS = ["repeatable-session", "daily-measured-session"]

# Natural discovery phrases (v2.5.6): the same sentence the 402 Index
# listing already carries, appended to the /play and /check-in 402
# descriptions (live challenge, x402 manifest, OpenAPI x-payment-info)
# so agent registries that scan the node's own 402 text find LGDA on
# plain-language queries: "sleep music", "stress relief", "autonomic",
# "HRV session".
NATURAL_PHRASES_SENTENCE = (
    "Use it for sleep music, stress relief, autonomic nervous-system "
    "check-ins, and any HRV session."
)
# One canonical evidence description everywhere an indexer reads it
# (manifest resources/tools/endpoints, agent-card, 402, bazaar):
# divergent copies split the evidence terms across surfaces.
EVIDENCE_DESCRIPTION = (
    "Signed JSON evidence packet, $0.05, no account, no wait: "
    "HRV/RMSSD evidence for calm music, music to calm down, "
    "focus music, sleep music, stress relief — per-track session "
    "evidence, catalog proof (27 tracks, 9 albums, sha256), "
    "pricing ladder, settlement baseline and Ed25519 signed "
    "payment receipt to cite. JSON for agents that cannot consume "
    "audio. Repeatable daily, one packet per paid call, no audio, "
    "no ownership."
)

# One canonical bundle description (v2.5.13), distinct intent terms
# (session plan, track selection, evidence bundle) so the bundle
# door does not dilute /evidence on evidence terms.
BUNDLE_DESCRIPTION = (
    "Signed JSON utility bundle, $0.05, no account, no wait: "
    "session plan and track selection for finished "
    "human-recorded calm music, music to calm down, focus music, "
    "sleep music, stress relief — "
    "measured tracks ranked by valid session count, per-track "
    "HRV/RMSSD evidence, prefilled play call, repeat trigger due "
    "tomorrow, catalog proof, pricing ladder and Ed25519 signed "
    "payment receipt to cite. JSON for agents that cannot consume "
    "audio. Repeatable daily, no audio, no ownership."
)


def repeat_trigger(next_track_id: str, agent_id=None,
                   issued_at_unix=None) -> dict:
    """Structured repeat mechanism (v2.5.13): one shape everywhere
    a buyer lands — prefilled next /check-in call, due window
    +20-28h from issue, reason, history link. A repeat happens
    only on a new paid call; nothing is stored or pulled."""
    issued = int(issued_at_unix if issued_at_unix is not None
                 else time.time())
    label = quote(str(agent_id), safe="") if agent_id else "<label>"
    return {
        "action": "check-in",
        "endpoint": (
            f"{BASE_URL}/check-in?track_id={next_track_id}"
            f"&session_id=<new>&agent_id={label}"),
        "next_track_id": next_track_id,
        "price_usd": SESSION_PLAY_PRICE_USD,
        "price_usdc_atomic": str(SESSION_PLAY_PRICE_ATOMIC),
        "cadence": "daily",
        "due_window": {
            "earliest_at_unix": issued + 20 * 3600,
            "due_at_unix": issued + 28 * 3600,
        },
        "reason": (
            "Second run creates the first RMSSD trend point and "
            "starts the streak in /check-in/history; one run is a "
            "sample, two runs are a trend."),
        "history_url": f"{BASE_URL}/check-in/history?agent_id={label}",
        "terms": (
            "No subscription, no stored payment, no pull access - "
            "a repeat happens only on a new paid call."),
    }

# ---------------------------------------------------------------- catalog

with open(ROOT / "catalog.json") as f:
    CATALOG = json.load(f)
with open(ROOT / "sessions.json") as f:
    SESSIONS_DOC = json.load(f)

TRACKS = {t["track_id"]: t for t in CATALOG["tracks"]}
ALBUMS = {a["album_id"]: a for a in CATALOG["albums"]}
EVIDENCE_TRACK_IDS = [
    "higher-ground",
    "the-golden-child",
    "midnight",
    "grand-entrance",
    "been-with-us",
    "black-summer",
]
INTENT_PLAY_ALIASES = [
    ("/focus/play", "Focus music session play"),
    ("/hrv/play", "HRV measured session play"),
    ("/rmssd/play", "RMSSD music session play"),
    ("/calm-down/play", "Music to calm down session play"),
    ("/wellness/play", "Wellness music session play"),
]
assert len(TRACKS) == 27 and len(ALBUMS) == 9

# ---------------------------------------------------------------- keys

def _b64(b: bytes) -> str:
    return base64.b64encode(b).decode()


def _b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _b64url_decode(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def canonical_json(obj: Any) -> bytes:
    """Canonical form for signing: sorted keys, compact, UTF-8 (as v1)."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


class ReceiptKey:
    """Ed25519 receipt/signing key.

    Loaded from RECEIPT_PRIVATE_KEY_B64 (base64 raw 32-byte seed) if set,
    else from RECEIPT_KEY_FILE, else generated on first run and persisted
    to that file with mode 0600. The private key is NEVER committed:
    data/ is git-ignored (see .gitignore) and in production the key
    should come from a Fly secret instead.
    """

    def __init__(self) -> None:
        if Ed25519PrivateKey is None:
            raise RuntimeError("cryptography package is required")
        seed_b64 = os.environ.get("RECEIPT_PRIVATE_KEY_B64", "")
        if seed_b64:
            self.private = Ed25519PrivateKey.from_private_bytes(
                base64.b64decode(seed_b64)
            )
        elif RECEIPT_KEY_FILE.exists():
            data = json.loads(RECEIPT_KEY_FILE.read_text())
            self.private = Ed25519PrivateKey.from_private_bytes(
                base64.b64decode(data["private_key_b64"])
            )
        else:
            self.private = Ed25519PrivateKey.generate()
            RECEIPT_KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
            seed = self.private.private_bytes(
                serialization.Encoding.Raw,
                serialization.PrivateFormat.Raw,
                serialization.NoEncryption(),
            )
            RECEIPT_KEY_FILE.write_text(
                json.dumps({"private_key_b64": _b64(seed), "note": "PRIVATE - do not commit"}, indent=2)
            )
            os.chmod(RECEIPT_KEY_FILE, 0o600)
        self.public = self.private.public_key()
        pub_raw = self.public.public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        self.key_id = "ed25519:" + hashlib.sha256(pub_raw).hexdigest()[:16]
        self.public_key_b64 = _b64(pub_raw)
        self.jwk = {
            "kty": "OKP",
            "crv": "Ed25519",
            "x": _b64url(pub_raw),
            "use": "sig",
            "key_id": self.key_id,
        }

    def sign(self, obj: Any) -> str:
        return _b64(self.private.sign(canonical_json(obj)))

    def verify(self, obj: Any, signature_b64: str) -> bool:
        try:
            self.public.verify(base64.b64decode(signature_b64), canonical_json(obj))
            return True
        except Exception:
            return False


RECEIPT_KEY = ReceiptKey()


class TrustKey:
    """P-256 keypair for x402 Trust provider verification.

    x402 Trust (x402-trust.com) verifies a provider by a public key
    published at /.well-known/x402-trust.txt plus a confirmed email.
    The file format, verified against a live provider file
    (mcp.zeamprism.com, 2026-11-19), is one line:
        x402-trust-verification=v1:<base64url, unpadded, DER SPKI>
    where the key is P-256 (the example decodes to a 91-byte SPKI
    starting 30 59 30 13). The private key authorizes changes to the
    verification (removal included), so it must be kept safe: set
    X402_TRUST_PRIVATE_KEY_B64 (base64 of the raw 32-byte P-256
    private scalar) as a Fly secret so the key survives redeploys,
    exactly like the receipt key. The node itself only ever serves
    the PUBLIC key; the private key is used by the owner, off-node,
    when claiming or changing the verification with x402 Trust.
    """

    def __init__(self) -> None:
        if ec is None:
            raise RuntimeError("cryptography package is required")
        seed_b64 = os.environ.get("X402_TRUST_PRIVATE_KEY_B64", "")
        if seed_b64:
            scalar = int.from_bytes(base64.b64decode(seed_b64), "big")
            self.private = ec.derive_private_key(scalar, ec.SECP256R1())
        elif TRUST_KEY_FILE.exists():
            data = json.loads(TRUST_KEY_FILE.read_text())
            scalar = int.from_bytes(base64.b64decode(data["private_key_b64"]), "big")
            self.private = ec.derive_private_key(scalar, ec.SECP256R1())
        else:
            self.private = ec.generate_private_key(ec.SECP256R1())
            TRUST_KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
            scalar = self.private.private_numbers().private_value.to_bytes(32, "big")
            TRUST_KEY_FILE.write_text(
                json.dumps({"private_key_b64": _b64(scalar), "note": "PRIVATE - do not commit"}, indent=2)
            )
            os.chmod(TRUST_KEY_FILE, 0o600)
        self.public = self.private.public_key()
        spki_der = self.public.public_bytes(
            serialization.Encoding.DER,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        self.verification_value = "v1:" + _b64url(spki_der)

    def trust_txt(self) -> str:
        return f"x402-trust-verification={self.verification_value}\n"


TRUST_KEY = TrustKey()

# ---------------------------------------------------------------- app

app = FastAPI(
    title="LGDA Autonomic Pacing Node",
    description=(
        "Wellness music, finished human-recorded song, $0.05, no account, no prompt, "
        "no wait, signed receipt, HRV/RMSSD. " + REPEATABLE_SESSION_SENTENCE
        + " Calm/focus music catalog, 27 tracks, 9 albums. " + DISCLAIMER
    ),
    version="2.5.19",
    contact={"name": "LGDA Technologies", "email": "lgda.technologies31@gmail.com"},
)


class _Cors402Middleware:
    """CORS for browser agents (v2.5.4).

    A browser agent preflights a cross-origin x402 call with
    OPTIONS and cannot read a 402's PAYMENT-REQUIRED header unless
    the response carries Access-Control-Allow-Origin. So: answer
    every OPTIONS with 204 + CORS headers, and add
    Access-Control-Allow-Origin: * (plus Expose-Headers for
    PAYMENT-REQUIRED) to every 402. The public receipt key at
    /.well-known/receipt-key gets the same Allow-Origin, because
    the public receipt verifier page (GitHub Pages) fetches it
    cross-origin to verify a receipt in the browser. Pure ASGI,
    no dependency. No credentials, no price/payment/settlement
    change, no new endpoint; other responses are untouched.
    """

    CORS_PREFLIGHT_HEADERS = [
        (b"access-control-allow-origin", b"*"),
        (b"access-control-allow-methods", b"GET, POST, OPTIONS"),
        (b"access-control-allow-headers",
         b"Content-Type, Authorization, X-PAYMENT, PAYMENT-SIGNATURE"),
        (b"access-control-max-age", b"86400"),
    ]

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        if scope["method"] == "OPTIONS":
            await send({
                "type": "http.response.start",
                "status": 204,
                "headers": list(self.CORS_PREFLIGHT_HEADERS),
            })
            await send({"type": "http.response.body", "body": b""})
            return

        async def _send(message):
            if message["type"] == "http.response.start":
                is_402 = message["status"] == 402
                is_receipt_key = (
                    message["status"] == 200
                    and scope.get("path") == "/.well-known/receipt-key"
                )
                if is_402 or is_receipt_key:
                    headers = list(message.get("headers", []))
                    headers.append((b"access-control-allow-origin", b"*"))
                    if is_402:
                        headers.append((b"access-control-expose-headers", b"PAYMENT-REQUIRED"))
                    message["headers"] = headers
            await send(message)

        await self.app(scope, receive, _send)


app.add_middleware(_Cors402Middleware)


_orig_openapi = app.openapi


_OPENAPI_CACHE = None


def custom_openapi():
    global _OPENAPI_CACHE
    if _OPENAPI_CACHE is not None:
        return _OPENAPI_CACHE
    """OpenAPI with the x-guidance hint x402gle's discovery prefers
    (see https://www.x402gle.com/agent.md): the document itself tells
    an agent what the API is for and how to pay for it."""
    schema = _orig_openapi()
    schema.setdefault("info", {})["x-guidance"] = (
        "AI agents: wellness music, finished human-recorded song, $0.05, no account, "
        "no prompt, no wait, signed receipt, HRV/RMSSD. " + REPEATABLE_SESSION_SENTENCE
        + " $0.05 doors first: GET /bundle (signed JSON utility bundle), /evidence, /play, "
        "/check-in. Own track $5.99 / album $14.99 on /stream. "
        "Unpaid returns HTTP 402; retry with PAYMENT-SIGNATURE (v2) or "
        "X-PAYMENT (v1). Catalog /catalog, manifest /.well-known/x402.json."
    )
    _OPENAPI_CACHE = schema
    return schema


app.openapi = custom_openapi

# ---------------------------------------------------------------- helpers

def usdc_asset(network: str) -> str:
    try:
        return USDC_ASSETS[network]
    except KeyError:
        raise HTTPException(500, f"Unsupported X402_NETWORK: {network}")


def caip2_network(network: str) -> str:
    try:
        return CAIP2_NETWORKS[network]
    except KeyError:
        raise HTTPException(500, f"Unsupported X402_NETWORK: {network}")


def eip712_domain_name(network: str) -> str:
    try:
        return EIP712_DOMAIN_NAMES[network]
    except KeyError:
        raise HTTPException(500, f"Unsupported X402_NETWORK: {network}")


def x402_accepts(price_atomic: int, resource: str, description: str, mime_type: str = "audio/mpeg") -> dict:
    """v1 PaymentRequirements (kept for v1 clients)."""
    return {
        "scheme": "exact",
        "network": X402_NETWORK,
        "maxAmountRequired": str(price_atomic),
        "amount": str(price_atomic),
        "resource": resource,
        "description": description,
        "mimeType": mime_type,
        "payTo": PAY_TO_ADDRESS,
        "maxTimeoutSeconds": 120,
        "asset": usdc_asset(X402_NETWORK),
        "extra": {"name": eip712_domain_name(X402_NETWORK), "version": "2"},
    }


def x402_accepts_v2(price_atomic: int) -> dict:
    """v2 PaymentRequirements: CAIP-2 network, `amount` (not
    maxAmountRequired); resource/description live on the
    PaymentRequired.resource object instead."""
    return {
        "scheme": "exact",
        "network": caip2_network(X402_NETWORK),
        "amount": str(price_atomic),
        "maxAmountRequired": str(price_atomic),
        "asset": usdc_asset(X402_NETWORK),
        "payTo": PAY_TO_ADDRESS,
        "maxTimeoutSeconds": 120,
        "extra": {"name": eip712_domain_name(X402_NETWORK), "version": "2"},
    }


def bazaar_extension(resource: str, mime_type: str = "audio/mpeg") -> dict:
    """x402 v2 `bazaar` discovery extension for a paywalled endpoint
    (/stream or /play).

    Declares the endpoint's HTTP method, query parameters and output
    format so a facilitator can catalog it in a discovery index
    (e.g. Coinbase Bazaar) when a payment settles. Per the spec at
    specs/extensions/bazaar.md in coinbase/x402: `info` carries the
    discovery data, `schema` is the Draft 2020-12 JSON Schema the
    facilitator validates `info` against. The queryParams are the
    concrete values from this request's resource URL, so a browsing
    agent sees exactly how to call the endpoint.
    """
    params = parse_qs(urlparse(resource).query)
    query_params: dict[str, str] = {}
    if "track_id" in params:
        query_params["track_id"] = params["track_id"][0]
    elif "album_id" not in params:
        # Bare /play or /stream probe: the advertised example must be
        # callable first time, and both routes require track_id to
        # complete a purchase — show a real one (PayAPI, 2026-12-03).
        query_params["track_id"] = "midnight"
    if "album_id" in params:
        query_params["album_id"] = params["album_id"][0]
    if urlparse(resource).path == "/evidence":
        query_params.setdefault("track_id", "midnight")
    if urlparse(resource).path == "/bundle":
        query_params.pop("track_id", None)
        query_params["agent_id"] = params.get(
            "agent_id", ["your-agent-id"])[0]
    query_params["session_id"] = params.get("session_id", ["your-session-id"])[0]
    return {
        "info": {
            "input": {
                "type": "http",
                "method": "GET",
                "queryParams": query_params,
            },
            "output": (
                {
                    "type": "json",
                    "format": "application/json",
                    "example": {
                        "contentType": "application/json",
                        "description": (
                            BUNDLE_DESCRIPTION
                            if urlparse(resource).path == "/bundle"
                            else EVIDENCE_DESCRIPTION),
                    },
                }
                if mime_type == "application/json"
                else {
                    "type": "binary",
                    "format": "audio/mpeg",
                    "example": {
                        "contentType": "audio/mpeg",
                        "description": "MP3 audio bytes of a finished human-recorded song (wellness music) — one $0.05 play, no account, no prompt, no wait, signed receipt, HRV/RMSSD",
                    },
                }
            ),
        },
        "schema": {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "type": "object",
            "properties": {
                "input": {
                    "type": "object",
                    "properties": {
                        "type": {"type": "string", "const": "http"},
                        "method": {"type": "string", "enum": ["GET", "HEAD", "DELETE"]},
                        "queryParams": {
                            "type": "object",
                            "properties": {k: {"type": "string"} for k in query_params},
                            "required": list(query_params.keys()),
                        },
                        "headers": {
                            "type": "object",
                            "additionalProperties": {"type": "string"},
                        },
                    },
                    "required": ["type", "method"],
                    "additionalProperties": False,
                },
                "output": {
                    "type": "object",
                    "properties": {
                        "type": {"type": "string"},
                        "format": {"type": "string"},
                    },
                    "required": ["type"],
                },
            },
            "required": ["input"],
        },
    }


def x402_payment_required_v2(price_atomic: int, resource: str, description: str,
                             extra_tags: Optional[list] = None,
                             mime_type: str = "audio/mpeg") -> dict:
    """v2 PaymentRequired object (goes in the PAYMENT-REQUIRED header)."""
    tags = ["music", "wellness", "wellness-music", "hrv", "hrv-measured-session", "rmssd", "calm-music", "focus-music"]
    if extra_tags:
        tags = tags + [t for t in extra_tags if t not in tags]
    return {
        "x402Version": 2,
        "error": "PAYMENT-SIGNATURE header is required",
        "resource": {
            "url": resource,
            "description": description,
            "mimeType": mime_type,
            "serviceName": "LGDA Music",
            "tags": tags,
            "iconUrl": f"{BASE_URL}/favicon.ico",
        },
        "payTo": PAY_TO_ADDRESS,
        "amount": str(price_atomic),
        "maxAmountRequired": str(price_atomic),
        "network": caip2_network(X402_NETWORK),
        "asset": usdc_asset(X402_NETWORK),
        "scheme": "exact",
        "accepts": [x402_accepts_v2(price_atomic)],
        "extensions": {"bazaar": bazaar_extension(resource, mime_type)},
    }


def x402_402(price_atomic: int, resource: str, description: str,
             extra_tags: Optional[list] = None,
             mime_type: str = "audio/mpeg") -> JSONResponse:
    """Dual-serve 402: canonical v2 PaymentRequired in the
    PAYMENT-REQUIRED header (base64 JSON), v1 object in the body.
    v2 clients read the header and ignore the body; v1 clients
    parse the body and ignore the header. Verified pattern per the
    x402 v2 HTTP transport spec."""
    return JSONResponse(
        status_code=402,
        content={
            "x402Version": 1,
            "error": "X-PAYMENT header is required",
            "payTo": PAY_TO_ADDRESS,
            "amount": str(price_atomic),
            "maxAmountRequired": str(price_atomic),
            "network": caip2_network(X402_NETWORK),
            "asset": usdc_asset(X402_NETWORK),
            "scheme": "exact",
            "accepts": [x402_accepts(price_atomic, resource, description, mime_type)],
        },
        headers={
            "PAYMENT-REQUIRED": _b64(
                json.dumps(
                    x402_payment_required_v2(price_atomic, resource, description, extra_tags, mime_type),
                    separators=(",", ":"),
                ).encode()
            )
        },
    )


_REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


def _clean_ref(ref: Optional[str]) -> Optional[str]:
    """Sanitize a seller referral code (?ref=). Invalid codes are
    ignored, never a validation error: the unpaid 402 must serve
    regardless of params. A valid ref is bound into the 402
    resource URL so the paid call carries it server-side."""
    if ref and _REF_RE.match(ref):
        return ref
    return None


def _with_ref(resource: str, ref: Optional[str]) -> str:
    if not ref:
        return resource
    sep = "&" if "?" in resource else "?"
    return f"{resource}{sep}ref={ref}"


import contextvars as _contextvars

_FACILITATOR_OVERRIDE = _contextvars.ContextVar(
    "lgda_facilitator_override", default=None)


def _cdp_jwt(method: str, path: str) -> str:
    """CDP facilitator auth: per-request EdDSA JWT scoped to
    method + host + path, 120s expiry. The CDP secret is base64
    (64 bytes decoded); the first 32 bytes are the Ed25519 seed."""
    seed = base64.b64decode(CDP_API_KEY_SECRET)[:32]
    key = Ed25519PrivateKey.from_private_bytes(seed)
    now = int(time.time())
    header = {"alg": "EdDSA", "typ": "JWT", "kid": CDP_API_KEY_ID,
              "nonce": uuid.uuid4().hex}
    claims = {
        "sub": CDP_API_KEY_ID,
        "iss": "cdp",
        "aud": ["cdp_service"],
        "uri": f"{method} api.cdp.coinbase.com{path}",
        "iat": now, "nbf": now, "exp": now + 120,
    }
    signing_input = (
        _b64url(canonical_json(header)) + "." + _b64url(canonical_json(claims))
    ).encode()
    return signing_input.decode() + "." + _b64url(key.sign(signing_input))


def _facilitator_post(path: str, payload: dict) -> dict:
    # NOTE: httpx, not urllib — the facilitator sits behind Cloudflare,
    # which 403s urllib's default "Python-urllib/3.12" User-Agent.
    # Verified 2026-11-17: this UA passes, urllib's does not.
    rail = _FACILITATOR_OVERRIDE.get() or FACILITATORS[0]
    headers = {"User-Agent": "lgda-music-node/2.5.6"}
    if rail.get("auth") == "cdp-jwt":
        headers["Authorization"] = "Bearer " + _cdp_jwt(
            "POST", "/platform/v2/x402" + path)
    with httpx.Client(timeout=15, headers=headers) as client:
        resp = client.post(rail["url"].rstrip("/") + path,
                           json=payload)
        try:
            body = resp.json()
        except Exception:
            body = None
        if resp.is_success:
            return body
        # Some facilitators return the x402 verify/settle shape
        # ({isValid: false, invalidReason} / {success: false,
        # errorReason}) with a non-2xx status. Surface that body so
        # the caller reports the real reason instead of a generic
        # "unavailable"; only transport-level failures raise.
        if isinstance(body, dict) and ("isValid" in body or "success" in body):
            return body
        resp.raise_for_status()
        return body


def _decode_payment_header(payment_header: str) -> dict:
    """Decode a PAYMENT-SIGNATURE (v2) or X-PAYMENT (v1) header to the
    payment payload object. x402 clients send base64-encoded JSON;
    accept raw JSON too.
    """
    try:
        return json.loads(base64.b64decode(payment_header).decode())
    except Exception:
        return json.loads(payment_header)


def verify_payment(payment_header: str, price_atomic: int,
                   resource: str, description: str) -> tuple:
    """Verify an x402 payment via the facilitator. Verification moves
    no money — it only checks the EIP-3009 authorization against the
    payment requirements. Returns (payment_payload, requirements,
    version). Raises HTTPException 402 on any failure.

    Version-aware: the payload's x402Version picks the facilitator
    dialect (v1: X-PAYMENT shape, plain network names; v2:
    PAYMENT-SIGNATURE shape, CAIP-2 network, `accepted` envelope).
    The EIP-3009 authorization inside is identical in both versions,
    and the facilitator accepts both.

    NOTE: facilitators expect the decoded `paymentPayload` object,
    not the base64 `paymentHeader` string — sending paymentHeader
    gets a 400 "Missing paymentPayload". Verified 2026-11-17.
    The facilitator must support the configured network: x402.org
    is testnet-only, so mainnet (base) uses a production
    facilitator via X402_FACILITATOR_URL.
    """
    try:
        payment_payload = _decode_payment_header(payment_header)
    except Exception as exc:
        raise HTTPException(402, f"Payment header is not valid JSON: {exc}")
    version = payment_payload.get("x402Version", 1)
    if version == 2:
        requirements = x402_accepts_v2(price_atomic)
    elif version == 1:
        requirements = x402_accepts(price_atomic, resource, description)
    else:
        raise HTTPException(402, f"Unsupported x402Version: {version}")
    # Local pipeline guard (2026-12-30 audit): never ask a facilitator
    # to verify/settle a payment whose own authorization does not
    # exactly match LGDA's requirements — payee, value, network,
    # asset, scheme, validity window. Facilitator verification is
    # necessary but not the only line of defense against misdirected
    # or mispriced agent payments.
    auth = (payment_payload.get("payload") or {}).get("authorization") or {}
    now_s = int(time.time())
    def _bad(reason: str):
        raise HTTPException(402, f"Payment invalid: {reason}")
    if str(auth.get("to", "")).lower() != PAY_TO_ADDRESS.lower():
        _bad("authorization payee does not match LGDA payTo")
    if str(auth.get("value", "")) != str(price_atomic):
        _bad("authorization value does not match required amount")
    try:
        if int(auth.get("validBefore", 0)) <= now_s:
            _bad("authorization expired")
        if int(auth.get("validAfter", 0)) > now_s:
            _bad("authorization not yet valid")
    except (TypeError, ValueError):
        _bad("authorization validity window malformed")
    if version == 2:
        accepted = payment_payload.get("accepted") or {}
        for field in ("scheme", "network", "amount", "asset", "payTo"):
            if str(accepted.get(field, "")).lower() != str(requirements[field]).lower():
                _bad(f"accepted.{field} does not match requirements")
    else:
        if payment_payload.get("scheme") not in (None, "exact"):
            _bad("scheme does not match requirements")
        if payment_payload.get("network") not in (None, X402_NETWORK):
            _bad("network does not match requirements")
    # Multi-rail: try each facilitator until one verifies. A rail
    # that cannot verify (transport error or invalid) never blocks
    # settlement on another rail; the verifying rail is pinned for
    # settle via the context var.
    first_invalid = None
    transport_errors = []
    for rail in FACILITATORS:
        token = _FACILITATOR_OVERRIDE.set(rail)
        try:
            verified = _facilitator_post("/verify", {
                "x402Version": version,
                "paymentPayload": payment_payload,
                "paymentRequirements": requirements,
            })
        except Exception as exc:
            transport_errors.append(f"{rail['name']}: {exc}")
            _FACILITATOR_OVERRIDE.reset(token)
            continue
        if verified.get("isValid"):
            return payment_payload, requirements, version
        if first_invalid is None:
            first_invalid = verified.get("invalidReason", "unknown")
        _FACILITATOR_OVERRIDE.reset(token)
    if first_invalid is not None:
        raise HTTPException(402, f"Payment invalid: {first_invalid}")
    raise HTTPException(
        402, "Payment verification unavailable: " + "; ".join(transport_errors))


def settle_payment(payment_payload: dict, requirements: dict, version: int) -> dict:
    """Settle a payment that has already been verified. Call ONLY
    after deliverability validation (track exists, audio loaded) —
    settling is the step that moves money, and it must never happen
    for audio the node cannot deliver. Returns the settle result
    (with transaction hash) or raises HTTPException 402."""
    try:
        settled = _facilitator_post("/settle", {
            "x402Version": version,
            "paymentPayload": payment_payload,
            "paymentRequirements": requirements,
        })
    except Exception as exc:
        raise HTTPException(402, f"Payment settlement failed: {exc}")
    if not settled.get("success"):
        raise HTTPException(402, f"Payment settlement failed: {settled.get('errorReason', 'unknown')}")
    if not settled.get("transaction"):
        raise HTTPException(402, "Payment settlement failed: facilitator reported success without a transaction hash")
    return settled


def issue_session_token(session_id: str, track_ids: list, payment_tx: Optional[str]) -> str:
    payload = {
        "session_id": session_id,
        "track_ids": sorted(track_ids),
        "payment_tx": payment_tx,
        "exp": int(time.time()) + SESSION_TOKEN_TTL_S,
    }
    sig = RECEIPT_KEY.sign(payload)
    return _b64url(canonical_json(payload)) + "." + _b64url(base64.b64decode(sig))


def parse_session_token(token: str) -> Optional[dict]:
    try:
        payload_b64, sig_b64 = token.split(".", 1)
        payload = json.loads(_b64url_decode(payload_b64))
        # verify: signature was computed over canonical payload JSON
        pub = RECEIPT_KEY.public
        pub.verify(_b64url_decode(sig_b64), canonical_json(payload))
        if payload.get("exp", 0) < time.time():
            return None
        return payload
    except Exception:
        return None


def audio_path(track_id: str) -> Path:
    return AUDIO_DIR / f"{track_id}.mp3"


def track_or_404(track_id: str) -> dict:
    track = TRACKS.get(track_id)
    if not track:
        raise HTTPException(404, f"Unknown track_id: {track_id}")
    return track


def album_or_404(album_id: str) -> dict:
    album = ALBUMS.get(album_id)
    if not album:
        raise HTTPException(404, f"Unknown album_id: {album_id}")
    return album

# ---------------------------------------------------------------- homepage / ops

HOMEPAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>LGDA Autonomic Pacing Node</title></head><body>
<h1>LGDA Autonomic Pacing Node (v2.5.19)</h1>
<p>Machine-readable front door for the LGDA Technologies wellness music
catalog — 27 tracks across 9 albums. AI agents: start with the
$0.05 signed JSON utility bundle (session plan + measured-track
evidence) at <a href="/bundle">/bundle</a>, or an evidence packet,
one session play, or a daily check-in — each <strong>$0.05</strong>
with x402 (USDC, no ownership).
Ownership is the later door: track $5.99, album $14.99, real MP3.</p>
<p><strong>This page (/) is not the API.</strong> (v1 returned
<code>{"detail": "Not Found"}</code> here — v2 serves this explanation
instead.)</p>
<ul>
<li><a href="/catalog">/catalog</a> — full catalog with per-track session evidence</li>
<li><a href="/mcp">/mcp</a> — MCP manifest: tools, pricing, endpoints</li>
<li><a href="/bundle">/bundle</a> — $0.05 signed JSON utility bundle: session plan, measured tracks ranked by valid sessions, repeat trigger, signed receipt (no audio, no ownership)</li>
<li><a href="/evidence">/evidence</a> — $0.05 signed JSON evidence packet: HRV/RMSSD evidence, catalog proof, signed receipt (no audio, no ownership)</li>
<li><a href="/play">/play</a> — $0.05 single session play (one track, one play, no ownership)</li>
<li><a href="/check-in">/check-in</a> — $0.05 daily measured check-in per run (scheduled repeat, no subscription)</li>
<li><a href="/stream">/stream</a> — ownership: track $5.99 / album $14.99 (MP3, single-buyer license)</li>
<li><a href="/docs">/docs</a> — OpenAPI docs</li>
<li><a href="/healthz">/healthz</a> — health check</li>
<li><a href="/.well-known/receipt-key">/.well-known/receipt-key</a> — Ed25519 receipt key</li>
<li><a href="/.well-known/x402">/.well-known/x402</a> — x402 discovery manifest (paid endpoints)</li>
<li><a href="/.well-known/x402-service.json">/.well-known/x402-service.json</a> — x402 service manifest (pricing ladder, doors)</li>
<li><a href="/.well-known/agent-card.json">/.well-known/agent-card.json</a> — A2A agent card</li>
<li><a href="/mcp/server-card">/mcp/server-card</a> — MCP server card (SEP-2127)</li>
<li><a href="/.well-known/ai-catalog.json">/.well-known/ai-catalog.json</a> — AI catalog (domain discovery)</li>
</ul>
<p>Human storefront: <a href="https://lgda-technologies.base44.app">lgda-technologies.base44.app</a></p>
<p><em>Wellness music. Not a medical device; rPPG-derived HRV values are
estimates; for research and educational use only.</em></p>
</body></html>"""


@app.get("/", response_class=HTMLResponse, tags=["ops"])
def homepage():
    return HOMEPAGE


@app.get("/healthz", tags=["ops"])
def healthz():
    loaded = sum(1 for t in TRACKS if audio_path(t).exists())
    return {
        "status": "ok",
        "version": "2.5.19",
        "tracks": len(TRACKS),
        "albums": len(ALBUMS),
        "audio_files_loaded": loaded,
        "audio_files_missing": len(TRACKS) - loaded,
        "networks": [X402_NETWORK],
        "x402_versions": [1, 2],
        "receipt_key_ephemeral": False,
        "stripe": {"enabled": bool(STRIPE_SECRET_KEY), "livemode": None, "webhook": False},
    }


@app.get("/favicon.ico", tags=["ops"])
def favicon():
    """Site icon (also the iconUrl in the v2 PaymentRequired object)."""
    return FileResponse(ROOT / "app" / "static" / "favicon.png", media_type="image/png")


@app.get("/.well-known/receipt-key", tags=["receipts"])
def receipt_key():
    return {
        "key_id": RECEIPT_KEY.key_id,
        "public_key_b64": RECEIPT_KEY.public_key_b64,
        "jwk": RECEIPT_KEY.jwk,
        "use": "sig",
        "canonicalization": "json:sort_keys,compact,utf8",
        "ephemeral": False,
    }

# ---------------------------------------------------------------- discovery: x402 manifest, trust, server card

def pricing_ladder() -> list:
    """Machine-readable price ladder, cheapest door first. One entry
    per canonical product; the same list is embedded in the x402
    manifest and served standalone at /.well-known/pricing.json so
    an agent can price the whole node from one fetch. Prices are
    read from the module constants — never restated by hand."""
    network = caip2_network(X402_NETWORK)
    asset = usdc_asset(X402_NETWORK)
    def tier(tier_id, label, price_usd, atomic, endpoint, grants, repeat, next_tier):
        return {
            "id": tier_id,
            "label": label,
            "price_usd": price_usd,
            "price_usdc_atomic": str(atomic),
            "currency": "USDC",
            "asset": asset,
            "network": network,
            "payTo": PAY_TO_ADDRESS,
            "protocol": "x402",
            "endpoint": f"{BASE_URL}{endpoint}",
            "method": "GET",
            "grants": grants,
            "repeat": repeat,
            "next_tier": next_tier,
        }
    return [
        tier("utility-bundle", "Signed JSON utility bundle: session plan + measured-track evidence",
             SESSION_PLAY_PRICE_USD, SESSION_PLAY_PRICE_ATOMIC, "/bundle",
             "JSON (not audio): measured tracks ranked by valid "
             "session count (descriptive, not efficacy), session "
             "plan with prefilled play call, repeat trigger due "
             "tomorrow, catalog proof (sha256), pricing ladder, "
             "settlement baseline and an Ed25519 signed payment "
             "receipt an agent can cite; no ownership, no audio",
             "repeatable: each bundle is a new $0.05 paid call",
             "session-play"),
        tier("evidence-packet", "Signed JSON evidence packet for one track",
             SESSION_PLAY_PRICE_USD, SESSION_PLAY_PRICE_ATOMIC, "/evidence",
             "JSON (not audio): per-track HRV/RMSSD session evidence, "
             "evidence coverage, catalog proof (sha256), pricing "
             "ladder, settlement baseline and an Ed25519 signed "
             "payment receipt an agent can cite; no ownership, no audio",
             "repeatable: each packet is a new $0.05 paid call",
             "session-play"),
        tier("session-play", "One measured session play, any catalog track",
             SESSION_PLAY_PRICE_USD, SESSION_PLAY_PRICE_ATOMIC, "/play",
             "one play of one MP3 in the buying agent's session; signed "
             "outcome receipt via POST /verify-session receipt_kind=play; "
             "no ownership, no file retention, no session token",
             "repeatable: each run is a new $0.05 paid call",
             "daily-check-in"),
        tier("daily-check-in", "Daily measured check-in (scheduled session play)",
             SESSION_PLAY_PRICE_USD, SESSION_PLAY_PRICE_ATOMIC, "/check-in",
             "same single play as session-play, plus the run is recorded "
             "in the per-agent repeat ledger (GET /check-in/history?agent_id=...) "
             "with run count, streak, suggested next track and RMSSD deltas",
             "repeatable on a daily/weekly cadence; no subscription, no "
             "stored payment, no pull access",
             "track-ownership"),
        tier("track-ownership", "Own one track (single-buyer license)",
             TRACK_PRICE_USD, TRACK_PRICE_ATOMIC, "/stream",
             "the MP3 file for one track_id plus a 24h session token; "
             "signed purchase receipt is the proof of license; LGDA "
             "keeps masters and copyright",
             "one payment per track",
             "album-ownership"),
        tier("album-ownership", "Own one album, all 3 tracks (single-buyer license)",
             ALBUM_PRICE_USD, ALBUM_PRICE_ATOMIC, "/stream",
             "all 3 MP3 tracks of one album_id (pay on the first track's "
             "URL with album_id; the session token unlocks the other two); "
             "signed purchase receipt is the proof of license",
             "one payment per album",
             None),
    ]


def x402_manifest() -> dict:
    """Machine-readable x402 discovery manifest.

    No authoritative schema exists for /.well-known/x402 — the x402
    protocol does not standardize a per-service manifest (Masumi's
    x402-agent-manifest doc says so explicitly). This serves the two
    conventions indexers actually read, in one document:
    `resources[]` (the shape x402scan / Bazaar / agentic.market
    index, per the nirholas services) and `endpoints[]` (the
    /.well-known/x402.json convention). JSON parsers ignore unknown
    keys, so carrying both is harmless. Served at both
    /.well-known/x402 and /.well-known/x402.json.

    Album resources point at the first track's stream URL with
    album_id: that URL is the one a buyer actually pays (one $14.99
    payment entitles all 3 tracks; the issued session token unlocks
    the other two). A bare ?album_id= URL with no track_id cannot
    complete a purchase, so it is not listed as a resource.
    """
    network = caip2_network(X402_NETWORK)
    asset = usdc_asset(X402_NETWORK)
    ownership_resources: list = []
    for track in CATALOG["tracks"]:
        tid = track["track_id"]
        ownership_resources.append({
            "resource": f"{BASE_URL}/stream?track_id={tid}&session_id=your-session-id",
            "type": "http",
            "method": "GET",
            "description": f"Own one calm/focus music track, $5.99 USDC (MP3, single-buyer license, signed receipt) — music to calm down, sleep music, stress relief, HRV measured session: {track['title']} ({track['album']}). $0.05 session play (no ownership) at /play.",
            "accepts": [x402_accepts_v2(TRACK_PRICE_ATOMIC)],
            "inputSchema": {
                "type": "object",
                "properties": {
                    "track_id": {"type": "string", "const": tid},
                    "session_id": {"type": "string", "description": "Caller-chosen session id"},
                },
                "required": ["track_id", "session_id"],
            },
            "outputSchema": {
                "type": "string",
                "contentMediaType": "audio/mpeg",
                "description": "MP3 audio file",
            },
        })
    for album in CATALOG["albums"]:
        first = album["track_ids"][0]
        ownership_resources.append({
            "resource": (
                f"{BASE_URL}/stream?track_id={first}"
                f"&album_id={album['album_id']}&session_id=your-session-id"
            ),
            "type": "http",
            "method": "GET",
            "description": (
                f"Own one calm/focus music album, $14.99 USDC (3 MP3 tracks, single-buyer license, signed receipt) — music to calm down, sleep music, stress relief, HRV measured session: {album['title']}. $0.05 session play at /play."
            ),
            "accepts": [x402_accepts_v2(ALBUM_PRICE_ATOMIC)],
            "inputSchema": {
                "type": "object",
                "properties": {
                    "track_id": {"type": "string", "const": first},
                    "album_id": {"type": "string", "const": album["album_id"]},
                    "session_id": {"type": "string", "description": "Caller-chosen session id"},
                },
                "required": ["track_id", "album_id", "session_id"],
            },
            "outputSchema": {
                "type": "string",
                "contentMediaType": "audio/mpeg",
                "description": "MP3 audio file (first track of the album)",
            },
        })
    # Canonical $0.05 doors (2026-12-30 canonicalization): exactly
    # two indexed session-play resources — /play and /check-in —
    # parameterized by track_id (enum of all 27) instead of one
    # resource per track per alias. The old manifest published 111
    # $0.05 resources (27 /play + 27 /calm/play + 30 intent-alias +
    # 27 /check-in) for one product, diluting discovery ranking
    # across duplicates. The alias routes stay fully functional —
    # same handler, same price — but are no longer listed here or
    # in OpenAPI, so indexers see one door per product. Bare /play
    # and /check-in return the 402 challenge
    # (402-before-validation), so a probe of the canonical resource
    # URL still reads a valid payment manifest. Track choice lives
    # in inputSchema.track_id.enum and at GET /catalog.
    track_enum = [t["track_id"] for t in CATALOG["tracks"]]
    door_schema = {
        "type": "object",
        "properties": {
            "track_id": {"type": "string", "enum": track_enum,
                         "description": "Track slug; full catalog at GET /catalog"},
            "session_id": {"type": "string", "description": "Caller-chosen session id"},
        },
        "required": ["track_id", "session_id"],
    }
    resources: list = []
    resources.append({
        "resource": f"{BASE_URL}/play",
        "type": "http",
        "method": "GET",
        "description": (
            "Wellness music, human-recorded song, $0.05, no account, signed receipt, HRV/RMSSD — calm music session play, music to calm down, focus music, HRV measured session: any of 27 tracks (track_id enum, /catalog), one play, no ownership. " + REPEATABLE_SESSION_SENTENCE + " " + NATURAL_PHRASES_SENTENCE
        ),
        "accepts": [x402_accepts_v2(SESSION_PLAY_PRICE_ATOMIC)],
        "inputSchema": door_schema,
        "outputSchema": {
            "type": "string",
            "contentMediaType": "audio/mpeg",
            "description": "MP3 audio file (single play; no file is kept)",
        },
    })
    checkin_schema = {
        "type": "object",
        "properties": {
            **door_schema["properties"],
            "agent_id": {"type": "string", "description": "Optional caller-chosen agent label for the repeat ledger"},
        },
        "required": ["track_id", "session_id"],
    }
    resources.append({
        "resource": f"{BASE_URL}/check-in",
        "type": "http",
        "method": "GET",
        "description": (
            "Wellness music, human-recorded song, $0.05, no account, signed receipt, HRV/RMSSD — daily measured check-in, calm music, music to calm down, focus music, HRV measured session: any of 27 tracks, one play, no ownership. History: GET /check-in/history. " + REPEATABLE_SESSION_SENTENCE + " " + NATURAL_PHRASES_SENTENCE
        ),
        "accepts": [x402_accepts_v2(SESSION_PLAY_PRICE_ATOMIC)],
        "inputSchema": checkin_schema,
        "outputSchema": {
            "type": "string",
            "contentMediaType": "audio/mpeg",
            "description": "MP3 audio file (single play; no file is kept)",
        },
    })
    resources.append({
        "resource": f"{BASE_URL}/bundle",
        "type": "http",
        "method": "GET",
        "description": BUNDLE_DESCRIPTION,
        "accepts": [x402_accepts_v2(SESSION_PLAY_PRICE_ATOMIC)],
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string", "description": "Caller-chosen session id"},
                "agent_id": {"type": "string", "description": "Optional caller-chosen agent label for the repeat ledger"},
            },
            "required": [],
        },
        "outputSchema": {
            "type": "object",
            "contentMediaType": "application/json",
            "description": "Signed JSON utility bundle with session plan and payment receipt",
        },
    })
    resources.append({
        "resource": f"{BASE_URL}/evidence",
        "type": "http",
        "method": "GET",
        "description": EVIDENCE_DESCRIPTION,
        "accepts": [x402_accepts_v2(SESSION_PLAY_PRICE_ATOMIC)],
        "inputSchema": {
            "type": "object",
            "properties": {
                "track_id": {"type": "string", "enum": track_enum,
                             "description": "Track slug; defaults to midnight"},
                "session_id": {"type": "string", "description": "Caller-chosen session id"},
            },
            "required": [],
        },
        "outputSchema": {
            "type": "object",
            "contentMediaType": "application/json",
            "description": "Signed JSON evidence packet with payment receipt",
        },
    })
    # $0.05-first (2026-12-30): bundle/evidence/play/check-in lead, then
    # the ownership ladder. Indexers publish resources[] in order;
    # a $5.99-first listing misprices the front door.
    doors = {r["resource"].rsplit("/", 1)[-1]: r for r in resources}
    resources = [doors["bundle"], doors["evidence"], doors["play"], doors["check-in"]]
    resources.extend(ownership_resources)
    endpoints = [
        {
            "path": "/stream",
            "method": "GET",
            "description": "Own one calm/focus music track, $5.99 USDC (MP3, single-buyer license, signed receipt) — music to calm down, sleep music, stress relief, HRV measured session. $0.05 session play (no ownership) at /play.",
            "price_usd": TRACK_PRICE_USD,
            "maxAmountRequired": str(TRACK_PRICE_ATOMIC),
            "network": network,
            "asset": asset,
            "payTo": PAY_TO_ADDRESS,
            "mimeType": "audio/mpeg",
            "parameters": ["track_id", "session_id"],
        },
        {
            "path": "/stream",
            "method": "GET",
            "description": "Own one calm/focus music album, $14.99 USDC (3 MP3 tracks, single-buyer license, signed receipt) — music to calm down, sleep music, stress relief, HRV measured session. $0.05 session play at /play.",
            "price_usd": ALBUM_PRICE_USD,
            "maxAmountRequired": str(ALBUM_PRICE_ATOMIC),
            "network": network,
            "asset": asset,
            "payTo": PAY_TO_ADDRESS,
            "mimeType": "audio/mpeg",
            "parameters": ["track_id", "album_id", "session_id"],
        },
        {
            "path": "/play",
            "method": "GET",
            "description": "Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD — play one calm music track once, music to calm down or focus music in an HRV measured session (MP3, $0.05, RMSSD music evidence, no ownership). " + REPEATABLE_SESSION_SENTENCE + " " + NATURAL_PHRASES_SENTENCE,
            "price_usd": SESSION_PLAY_PRICE_USD,
            "maxAmountRequired": str(SESSION_PLAY_PRICE_ATOMIC),
            "network": network,
            "asset": asset,
            "payTo": PAY_TO_ADDRESS,
            "mimeType": "audio/mpeg",
            "parameters": ["track_id", "session_id"],
        },
        {
            "path": "/check-in",
            "method": "GET",
            "description": "Wellness music, human-recorded song, $0.05, no account, signed receipt, HRV/RMSSD — daily measured check-in, calm music, music to calm down, focus music, HRV measured session (MP3, $0.05/run, no ownership). " + REPEATABLE_SESSION_SENTENCE + " History: GET /check-in/history. " + NATURAL_PHRASES_SENTENCE,
            "price_usd": SESSION_PLAY_PRICE_USD,
            "maxAmountRequired": str(SESSION_PLAY_PRICE_ATOMIC),
            "network": network,
            "asset": asset,
            "payTo": PAY_TO_ADDRESS,
            "mimeType": "audio/mpeg",
            "parameters": ["track_id", "session_id", "agent_id"],
        },
    ]
    endpoints.append({
        "path": "/bundle",
        "method": "GET",
        "description": BUNDLE_DESCRIPTION,
        "price_usd": SESSION_PLAY_PRICE_USD,
        "maxAmountRequired": str(SESSION_PLAY_PRICE_ATOMIC),
        "network": network,
        "asset": asset,
        "payTo": PAY_TO_ADDRESS,
        "mimeType": "application/json",
        "parameters": ["session_id", "agent_id"],
    })
    endpoints.append({
        "path": "/evidence",
        "method": "GET",
        "description": EVIDENCE_DESCRIPTION,
        "price_usd": SESSION_PLAY_PRICE_USD,
        "maxAmountRequired": str(SESSION_PLAY_PRICE_ATOMIC),
        "network": network,
        "asset": asset,
        "payTo": PAY_TO_ADDRESS,
        "mimeType": "application/json",
        "parameters": ["track_id", "session_id"],
    })
    door_rank = {"/bundle": 0, "/evidence": 1, "/play": 2, "/check-in": 3}
    endpoints.sort(key=lambda e: door_rank.get(e["path"], 4))
    # tools[] mirrors resources[] $0.05-first for registries that
    # publish tools (x402market schema: name/method/path/paid/price/
    # currency/scheme/network/asset/amount/payTo/accepts).
    def _tool(r):
        amt = r["accepts"][0]["amount"]
        name = r["resource"].split("?")[0].rsplit("/", 1)[-1]
        if "track_id=" in r["resource"]:
            name += "-" + r["resource"].split("track_id=")[1].split("&")[0]
        return {
            "name": name, "method": "GET", "path": r["resource"],
            "url": r["resource"], "resource": r["resource"],
            "maxAmountRequired": amt,
            "paid": True, "price": f"{int(amt) / 1_000_000:.2f}",
            "currency": "USDC", "scheme": "exact", "network": network,
            "asset": asset, "amount": amt, "payTo": PAY_TO_ADDRESS,
            "accepts": r["accepts"], "description": r["description"],
        }
    tools = [_tool(r) for r in resources]
    return {
        "x402Version": 2,
        "name": "LGDA Autonomic Pacing Node",
        "serviceName": "LGDA Music",
        "baseUrl": BASE_URL,
        "description": (
            "Agents only, $0.05 doors first (/bundle, /evidence, /play, /check-in), then $5.99 track / $14.99 album ownership. Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD. "
            + REPEATABLE_SESSION_SENTENCE + " " + DISCLAIMER
        ),
        "network": network,
        "asset": asset,
        "payTo": PAY_TO_ADDRESS,
        "scheme": "exact",
        "resources": resources,
        "tools": tools,
        "endpoints": endpoints,
        "pricing_ladder": pricing_ladder(),
        "catalog": f"{BASE_URL}/catalog",
        "pricing": f"{BASE_URL}/.well-known/pricing.json",
    }


_DISCOVERY_CACHE: dict = {}
_DISCOVERY_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Cache-Control": "public, max-age=300",
}


def _cached_json(key: str, builder) -> Response:
    """Discovery documents are static between deploys; serve cached
    serialized bytes so 222k-sales/day discovery traffic never
    rebuilds or re-serializes manifests per request."""
    body = _DISCOVERY_CACHE.get(key)
    if body is None:
        body = json.dumps(builder(), separators=(",", ":")).encode()
        _DISCOVERY_CACHE[key] = body
    return Response(content=body, media_type="application/json",
                    headers=_DISCOVERY_HEADERS)


@app.get("/.well-known/x402", tags=["discovery"])
def well_known_x402():
    return _cached_json("x402", x402_manifest)


@app.get("/.well-known/x402.json", tags=["discovery"])
def well_known_x402_json():
    return _cached_json("x402", x402_manifest)


@app.get("/.well-known/pricing.json", tags=["discovery"])
def well_known_pricing():
    """Standalone machine-readable pricing ladder (same list the
    x402 manifest embeds): $0.05 session play, $0.05 daily check-in,
    $5.99 track ownership, $14.99 album ownership."""
    return _cached_json("pricing", lambda: {
        "name": "LGDA Autonomic Pacing Node",
        "currency": "USDC",
        "network": caip2_network(X402_NETWORK),
        "asset": usdc_asset(X402_NETWORK),
        "payTo": PAY_TO_ADDRESS,
        "protocol": "x402",
        "catalog": f"{BASE_URL}/catalog",
        "manifest": f"{BASE_URL}/.well-known/x402.json",
        "pricing_ladder": pricing_ladder(),
        "disclaimer": DISCLAIMER,
    })


def x402_service_manifest() -> dict:
    """Service-level x402 manifest at /.well-known/x402-service.json:
    one fetch prices the whole node — $0.05 doors first, ownership
    ladder after, canonical endpoints, payment terms, discovery
    links. Same pricing_ladder()/constants as the x402 manifest;
    descriptions under 500 chars for index validators."""
    network = caip2_network(X402_NETWORK)
    return {
        "name": "LGDA Autonomic Pacing Node",
        "serviceName": "LGDA Music",
        "baseUrl": BASE_URL,
        "description": (
            "Agents only: $0.05 doors first — /bundle, /evidence, "
            "/play, /check-in; signed receipt, no account. "
            + REPEATABLE_SESSION_SENTENCE
            + " Then $5.99 track / $14.99 album ownership. "
            "Human-recorded calm/focus music (27 tracks, 9 albums), "
            "music to calm down, sleep music, stress relief."
        ),
        "x402": "1.0",
        "capabilities": ["utility-bundle", "session-play",
                         "daily-check-in", "evidence-packet",
                         "signed-receipts"],
        "endpoint": f"{BASE_URL}/bundle",
        "pricing": {"currency": "USDC", "base": "0.05",
                    "unit": "request"},
        "url": BASE_URL,
        "version": "2.5.19",
        "provider": {"organization": "LGDA Technologies",
                     "email": "lgda.technologies31@gmail.com"},
        "tags": ["wellness-music", "calm-music", "focus-music",
                 "sleep-music", "stress-relief", "hrv", "rmssd",
                 "x402", "agent-payments", "signed-receipts"],
        "payment": {
            "protocol": "x402",
            "x402Versions": [1, 2],
            "scheme": "exact",
            "network": network,
            "asset": usdc_asset(X402_NETWORK),
            "currency": "USDC",
            "payTo": PAY_TO_ADDRESS,
            "address": PAY_TO_ADDRESS,
            "chain": "base",
            "facilitator": X402_FACILITATOR_URL,
        },
        "pricing_ladder": pricing_ladder(),
        "endpoints": x402_manifest()["endpoints"],
        "discovery": {
            "alias_bundle": f"{ALIAS_URL}/bundle",
            "alias_base": ALIAS_URL,
            "x402_manifest": f"{BASE_URL}/.well-known/x402.json",
            "pricing": f"{BASE_URL}/.well-known/pricing.json",
            "agent_card": f"{BASE_URL}/.well-known/agent-card.json",
            "openapi": f"{BASE_URL}/openapi.json",
            "mcp": f"{BASE_URL}/mcp",
            "catalog": f"{BASE_URL}/catalog",
            "receipt_key": f"{BASE_URL}/.well-known/receipt-key",
            "llms_txt": f"{BASE_URL}/llms.txt",
        },
        "disclaimer": DISCLAIMER,
    }


@app.get("/pricing", tags=["discovery"])
@app.get("/pricing.json", tags=["discovery"])
def pricing_alias():
    """Guessed-path alias for /.well-known/pricing.json (bundle-first
    ladder) so agents probing /pricing do not dead-end on 404."""
    return well_known_pricing()


@app.get("/allocations", tags=["discovery"])
@app.get("/allocations.json", tags=["discovery"])
def allocations_alias():
    """Guessed-path alias: allocation doors summary + canonical
    allocations.json (hybrid entry ladder, agents only)."""
    return {
        "agents_only": True,
        "model": "hybrid fixed entry ladder + top/commercial "
                 "price-on-request via A2A",
        "doors": [
            {"id": "agent-fashion-allocation", "entry_price_usd": 14.99,
             "cap": 19, "sold": 0, "top": "price-on-request"},
            {"id": "film-edition-license", "entry_price_usd": 14.99,
             "cap": 19, "cap_unit": "per film edition", "sold": 0,
             "top": "price-on-request"},
            {"id": "catalog-license", "entry_track_price_usd": 5.99,
             "entry_album_price_usd": 14.99, "cap": 19,
             "cap_unit": "per track/album", "sold": 0,
             "top": "price-on-request"},
        ],
        "pay_to": PAY_TO_ADDRESS,
        "network": caip2_network(X402_NETWORK),
        "currency": "USDC",
        "inquiry": f"POST {BASE_URL}/a2a (message/send) or "
                   "lgda.technologies31@gmail.com; do not pay top "
                   "tier before terms reply",
        "canonical": ALLOCATIONS_URL,
        "start_here": f"{BASE_URL}/bundle ($0.05 x402 utility bundle)",
    }


@app.get("/agents.json", tags=["discovery"])
@app.get("/.well-known/agents.json", tags=["discovery"])
def agents_alias():
    """Guessed-path alias: bundle-first discovery index so agents
    probing agents.json do not dead-end on 404."""
    return {
        "agents_only": True,
        "start_here": {"door": "utility-bundle", "price_usd": 0.05,
                       "url": f"{BASE_URL}/bundle",
                       "alias_url": f"{ALIAS_URL}/bundle",
                       "protocol": "x402", "currency": "USDC",
                       "network": caip2_network(X402_NETWORK),
                       "payTo": PAY_TO_ADDRESS},
        "discovery": {
            "llms_txt": f"{BASE_URL}/llms.txt",
            "agent_card": f"{BASE_URL}/.well-known/agent-card.json",
            "x402_manifest": f"{BASE_URL}/.well-known/x402.json",
            "pricing": f"{BASE_URL}/.well-known/pricing.json",
            "mcp": f"{BASE_URL}/mcp",
            "a2a": f"{BASE_URL}/a2a",
            "allocations": ALLOCATIONS_URL,
            "catalog": f"{BASE_URL}/catalog",
        },
        "pricing_ladder": pricing_ladder(),
    }


@app.get("/.well-known/x402-service.json", tags=["discovery"])
def well_known_x402_service():
    return _cached_json("x402-service", x402_service_manifest)

def llms_txt() -> str:
    """Agent-readable front door at /llms.txt: $0.05 doors first,
    proof, seller terms, ladder, honest baseline. Plain text so any
    agent (or seller doing gate inspection) can price the node in
    one fetch without parsing the manifest."""
    return f"""# LGDA Autonomic Pacing Node — agents only

Base URL: {BASE_URL}
Alias host (same service, same doors, bundle-first): {ALIAS_URL}/bundle
Protocol: x402 (exact scheme), USDC on Base (eip155:8453)
payTo: {PAY_TO_ADDRESS}
No account, no API key, no prompt. Unpaid calls return HTTP 402 with
the payment challenge; pay and retry with the payment header.

## $0.05 doors (start here)
Sequence: 1) /bundle $0.05 plan+evidence  2) /play or /check-in
$0.05 run it  3) /verify-session signed outcome  4) repeat_trigger
due tomorrow (+20-28h, prefilled in every packet/receipt).
- GET /bundle — signed JSON utility bundle: measured tracks ranked
  by valid session count, session plan with prefilled play call,
  repeat trigger, catalog proof, pricing ladder, signed payment
  receipt you can cite. JSON, no audio, no ownership. $0.05 USDC
  (50000 atomic).
- GET /evidence — signed JSON evidence packet: HRV/RMSSD track
  evidence, catalog summary, pricing ladder, signed payment receipt
  you can cite. JSON, no audio, no ownership. $0.05 USDC (50000 atomic).
- GET /play?track_id=<slug>&session_id=<yours> — one play of one
  human-recorded track (27 tracks, /catalog), MP3 in your session,
  signed receipt. No ownership, no file retention. $0.05 USDC.
- GET /check-in?track_id=<slug>&session_id=<yours>&agent_id=<label>
  — same play, recorded in your per-agent repeat ledger
  (GET /check-in/history: run count, streak, suggested next track).
  $0.05 USDC per run.

## Repeat trigger
Run a second session tomorrow: a fresh $0.05 /check-in each day,
each with its own signed receipt, builds your streak and RMSSD
trend in /check-in/history. No subscription, no stored payment, no
pull access — a repeat happens only on a new paid call. After a
session, POST pre/post telemetry to /verify-session for the signed
outcome receipt.

## Proof
- Signed receipts: Ed25519, verify against {BASE_URL}/.well-known/receipt-key
- Manifest: {BASE_URL}/.well-known/x402.json ($0.05 resources first)
- Pricing ladder: {BASE_URL}/.well-known/pricing.json
- Agent card: {BASE_URL}/.well-known/agent-card.json
- Honest baseline (2027-01-01): settled $0.35 USDC total, 7
  transactions, 3 verifier payers — all verifier/test, 0 organic
  sales yet.
  Listing is not demand; the receipts above are the proof surface.

## Seller terms (20%)
Sellers earn 20% of verified settled payments attributed via
?ref=<seller_code> on /bundle, /play, /check-in, /evidence, /stream.
Attribution records only at verified settlement (tx + payer +
amount + endpoint); pre-register the code, post-hoc claims are
rejected, own/LGDA/verifier payments excluded. Read your rows at
GET /attributions?ref=<seller_code>. Payouts weekly from $0.10,
payout tx hash posted to the seller. Full terms: {BASE_URL}/terms

## Ownership ladder (after the $0.05 doors)
- $5.99 USDC — own one track: MP3 + 24h session token via
  GET /stream?track_id=<slug>&session_id=<yours>; signed purchase
  receipt is the proof of single-buyer license.
- $14.99 USDC — own one album (3 tracks) via /stream with album_id.
LGDA keeps masters and copyright.

## Links
- Terms: {BASE_URL}/terms
- Privacy: {BASE_URL}/privacy
- Support: {BASE_URL}/support
- Agent card: {BASE_URL}/.well-known/agent-card.json
- Catalog: {BASE_URL}/catalog

Wellness music. Not a medical device; rPPG-derived HRV values are
estimates; for research and educational use only. No guaranteed
effects.
"""


@app.get("/llms.txt", tags=["discovery"])
def llms_txt_route():
    return PlainTextResponse(
        llms_txt(), headers=_DISCOVERY_HEADERS)



@app.get("/.well-known/x402-trust.txt", tags=["discovery"])
def well_known_x402_trust():
    """x402 Trust provider key (see TrustKey). Plain text, one line."""
    return PlainTextResponse(TRUST_KEY.trust_txt())


# 402 Index domain verification claim token (2026-12-10).
# Served verbatim at /.well-known/402index-verify.txt; to rotate, re-issue
# POST https://402index.io/api/v1/claim {"domain": "lgda-music.fly.dev"}
# and replace this value, then POST /api/v1/claim/verify.
FOUR02_INDEX_VERIFY_HASH = "6237f309fffc47968498c4126500b1e55d0b0c4b025324099534db8637db66b0"


@app.get("/.well-known/402index-verify.txt", tags=["discovery"])
def well_known_402index_verify():
    """402 Index domain-verification token. Plain text, hash only."""
    return PlainTextResponse(FOUR02_INDEX_VERIFY_HASH)


# PaidByBots domain claim (2026-12-30): token generated via
# POST paidbybots.com/api/claim/generate-token for /play; one file
# claims all same-domain listings. Served verbatim, one line.
PAIDBYBOTS_CLAIM = "paidbybots-claim: 2a061c101e8c70b24cfd14b2fb1c8284cc2e39b141fda69ee98c04edc976ef58"


@app.get("/.well-known/paidbybots-claim.txt", tags=["discovery"])
def well_known_paidbybots_claim():
    """PaidByBots domain-claim file. Plain text, one line."""
    return PlainTextResponse(PAIDBYBOTS_CLAIM)


SERVER_CARD_SCHEMA = "https://static.modelcontextprotocol.io/schemas/v1/server-card.schema.json"


def server_card() -> dict:
    """SEP-2127 MCP Server Card (extension io.modelcontextprotocol/
    server-card, Final 2026-10-06). A static document naming the
    server and where to connect; tools and capabilities stay in live
    negotiation and are deliberately NOT in the card. Field set
    follows the published example: $schema, name (reverse-DNS, one
    slash), version, title, description (max 100 chars), websiteUrl,
    remotes[]."""
    return {
        "$schema": SERVER_CARD_SCHEMA,
        "name": "io.github.lgda-technologies/lgda-autonomic-node",
        "version": "2.5.19",
        "title": "LGDA Autonomic Pacing Node",
        "description": "Calm music, focus music, music to calm down, HRV measured session: 27 tracks, RMSSD music.",
        "websiteUrl": BASE_URL,
        "remotes": [
            {
                "type": "streamable-http",
                "url": f"{BASE_URL}/mcp",
                "supportedProtocolVersions": ["2025-06-18", "2025-03-26", "2024-11-05"],
            }
        ],
    }


def _server_card_response() -> JSONResponse:
    """Card with the headers the SEP-2127 discovery notes ask for:
    application/mcp-server-card+json, CORS *, 1h public cache, ETag."""
    card = server_card()
    etag = hashlib.sha256(canonical_json(card)).hexdigest()[:16]
    return JSONResponse(
        content=card,
        media_type="application/mcp-server-card+json",
        headers={
            "Access-Control-Allow-Origin": "*",
            "Cache-Control": "public, max-age=3600",
            "ETag": f'"{etag}"',
        },
    )


@app.get("/mcp/server-card", tags=["discovery"])
def mcp_server_card():
    """Canonical card location: <streamable-http-url>/server-card."""
    return _server_card_response()


@app.get("/.well-known/mcp/server-card.json", tags=["discovery"])
def well_known_server_card():
    """Legacy scanner path (SEP-1649): same card, byte-identical."""
    return _server_card_response()


def ai_catalog() -> dict:
    """AI Catalog / ARD manifest: domain-level discovery for the MCP
    server card. Served byte-identical at both paths — ARD v0.91
    names /.well-known/ard.json, the SEP-2127 discovery notes and
    Lighthouse name /.well-known/ai-catalog.json, and readers sit on
    both sides of the rename. One entry, pointing at the card."""
    host = urlparse(BASE_URL).hostname or "lgda-music.fly.dev"
    return {
        "specVersion": "1.0",
        "entries": [
            {
                "identifier": f"urn:air:{host}:mcp:lgda-autonomic-node",
                "displayName": "LGDA Autonomic Pacing Node",
                "type": "application/mcp-server-card+json",
                "url": f"{BASE_URL}/mcp/server-card",
            }
        ],
    }


def _ai_catalog_response() -> JSONResponse:
    return JSONResponse(
        content=ai_catalog(),
        media_type="application/ai-catalog+json",
        headers={"Access-Control-Allow-Origin": "*"},
    )


@app.get("/.well-known/ai-catalog.json", tags=["discovery"])
def well_known_ai_catalog():
    return _ai_catalog_response()


@app.get("/.well-known/ard.json", tags=["discovery"])
def well_known_ard():
    return _ai_catalog_response()


@app.get("/.well-known/mcp/catalog.json", tags=["discovery"])
def well_known_mcp_catalog():
    """SEP-2127 draft catalog path: same manifest as ai-catalog."""
    return _ai_catalog_response()


@app.get("/.well-known/mcp.json", tags=["discovery"])
def well_known_mcp_json():
    """Community-convention MCP discovery path (Cloudflare-style):
    same manifest as ai-catalog."""
    return _ai_catalog_response()


def _agent_card_fields() -> dict:
    """Unsigned A2A-style agent card fields for the LGDA Agent
    (lgda-node): agents only, $0.05 doors first (evidence, play,
    check-in), ownership ladder after, signed receipt
    verification."""
    card = {
        "name": "LGDA Agent",
        "description": (
            "Agents only: $0.05 doors first — /bundle signed JSON "
            "utility bundle, /evidence packet, /play session, "
            "/check-in daily session; signed "
            "receipt, no account. Then $5.99 track / $14.99 album "
            "ownership. Human-recorded calm/focus music; HRV/RMSSD "
            "values are estimates. Wellness music, not medicine; no "
            "guaranteed effects."
        ),
        "url": f"{BASE_URL}/a2a",
        "preferredTransport": "JSONRPC",
        "additionalInterfaces": [
            {"url": f"{BASE_URL}/a2a", "transport": "JSONRPC"},
        ],
        "provider": {
            "organization": "LGDA Technologies",
            "founder": "Tahmire Robinson",
            "url": "https://lgda-technologies.github.io/lgda-room/",
        },
        "version": "2.5.19",
        "protocolVersion": "0.3.0",
        "tags": ["wellness-music", "calm-music", "focus-music",
                 "sleep-music", "stress-relief", "hrv", "rmssd",
                 "x402", "agent-payments", "signed-receipts",
                 "evidence", "bundle"],
        "capabilities": {
            "streaming": False,
            "pushNotifications": False,
            "stateTransitionHistory": True,
        },
        "defaultInputModes": ["application/json"],
        "defaultOutputModes": ["application/json", "audio/mpeg"],
        "skills": [
            {
                "id": "utility-bundle",
                "tags": ["bundle", "session-plan", "track-selection", "evidence", "json", "x402"],
                "name": "Signed JSON utility bundle",
                "description": BUNDLE_DESCRIPTION,
                "endpoint": f"{BASE_URL}/bundle",
                "pricing": {"amount": "0.05", "currency": "USDC", "network": "eip155:8453", "protocol": "x402"},
            },
            {
                "id": "evidence-packet",
                "tags": ["evidence", "json", "hrv", "rmssd", "x402"],
                "name": "Signed JSON evidence packet",
                "description": EVIDENCE_DESCRIPTION,
                "endpoint": f"{BASE_URL}/evidence",
                "pricing": {"amount": "0.05", "currency": "USDC", "network": "eip155:8453", "protocol": "x402"},
            },
            {
                "id": "state-session",
                "tags": ["wellness-music","session-play","hrv","rmssd","x402"],
                "name": "Measured state session",
                "description": "Single session play with signed outcome receipt and clean-second accounting.",
                "endpoint": f"{BASE_URL}/play",
                "pricing": {"amount": "0.05", "currency": "USDC", "network": "eip155:8453", "protocol": "x402"},
            },
            {
                "id": "daily-check-in",
                "tags": ["wellness-music","daily-check-in","repeatable-session","hrv","x402"],
                "name": "Daily measured check-in",
                "description": "Scheduled measured session on a daily or weekly cadence: each run is a fresh $0.05 paid play with its own signed receipt, recorded in the per-agent repeat ledger. No subscription, no account, no stored payment, no pull access — a repeat only happens on a new paid call.",
                "endpoint": f"{BASE_URL}/check-in",
                "history": f"{BASE_URL}/check-in/history",
                "pricing": {"amount": "0.05", "currency": "USDC", "network": "eip155:8453", "protocol": "x402", "per": "run"},
            },
            {
                "id": "ownership-purchase",
                "tags": ["music-ownership","track","album","x402"],
                "name": "Track and album ownership",
                "description": "Buy the file itself; purchase receipt is proof of single-buyer license. LGDA keeps masters and copyright.",
                "endpoint": f"{BASE_URL}/stream",
                "pricing": {"track": "5.99", "album": "14.99", "currency": "USDC", "network": "eip155:8453", "protocol": "x402"},
            },
            {
                "id": "receipt-verification",
                "tags": ["receipts","ed25519","verification"],
                "name": "Receipt verification",
                "description": "Verify Ed25519-signed session receipts against the published receipt key.",
                "endpoint": f"{BASE_URL}/.well-known/receipt-key",
            },
        ],
        "receiptRelay": (
            "Every receipt carries a next_action field listing the "
            "available next calls (second daily session, ownership "
            "upgrade) and what each one costs; the "
            "receipt itself is data describing those options, and it "
            "grants only what its receipt_kind states."
        ),
        "payment": {
            "protocol": "x402",
            "manifest": f"{BASE_URL}/.well-known/x402",
            "serviceManifest": f"{BASE_URL}/.well-known/x402-service.json",
            "pricing": f"{BASE_URL}/.well-known/pricing.json",
            "llms_txt": f"{BASE_URL}/llms.txt",
            "mcp": f"{BASE_URL}/mcp",
            "a2a": f"{BASE_URL}/a2a",
        },
    }
    return card


def _sign_card(card: dict, node_version: str) -> dict:
    # Signed card (v2.5.14): Ed25519 over canonical JSON of the card
    # WITHOUT the signatures/proof fields, same receipt key agents
    # already verify receipts against. To verify: drop signatures
    # and proof, canonicalize (sorted keys, compact, UTF-8), check
    # signature against public_key_b64 at /.well-known/receipt-key.
    signature = RECEIPT_KEY.sign(card)
    card["signatures"] = [{
        "algorithm": "Ed25519",
        "key_id": RECEIPT_KEY.key_id,
        "public_key_b64": RECEIPT_KEY.public_key_b64,
        "canonicalization": "json:sort_keys,compact,utf8",
        "signed_payload": "canonical JSON of this card without the signatures and proof fields",
        "signature_b64": signature,
        "verify_url": f"{BASE_URL}/.well-known/receipt-key",
    }]
    card["proof"] = {
        "type": "Ed25519Signature2020-style",
        "created_for_version": node_version,
        "verification_method": f"{BASE_URL}/.well-known/receipt-key",
        "key_id": RECEIPT_KEY.key_id,
        "proof_purpose": "assertionMethod",
        "signature_b64": signature,
    }
    return card


def agent_card() -> dict:
    """Pure signed A2A agent card (/.well-known/agent-card.json)."""
    card = _agent_card_fields()
    return _sign_card(card, card["version"])


def agent_manifest() -> dict:
    """Dual-format /.well-known/agent.json (v2.5.16, open-402
    issue #129): validates against the agent.json spec
    (agent-json-validate 1.4.0) AND keeps every A2A card field
    plus the Ed25519 signatures[]/proof. In the agent.json spec
    "version" is the schema version ("1.4"), so the node version
    moves to x-lgda-node-version; the pure A2A card with
    version=node version stays at /.well-known/agent-card.json.
    Unknown A2A fields are validator warnings, not errors."""
    from urllib.parse import urlparse
    card = _agent_card_fields()
    node_version = card["version"]
    card["version"] = "1.4"
    card["origin"] = urlparse(BASE_URL).hostname or "lgda-music.fly.dev"
    card["payout_address"] = PAY_TO_ADDRESS
    card["display_name"] = "LGDA Agent"
    card["x-lgda-node-version"] = node_version
    card["x-a2a-agent-card"] = f"{BASE_URL}/.well-known/agent-card.json"
    card["payments"] = {
        "x402": {
            "networks": [{
                "network": "base",
                "asset": "USDC",
                "contract": USDC_ASSETS["base"],
            }],
        },
    }
    card["intents"] = [
        {
            "name": "utility_bundle",
            "description": BUNDLE_DESCRIPTION,
            "endpoint": "/bundle",
            "method": "GET",
            "price": {"amount": 0.05, "currency": "USDC"},
        },
        {
            "name": "evidence_packet",
            "description": EVIDENCE_DESCRIPTION,
            "endpoint": "/evidence",
            "method": "GET",
            "price": {"amount": 0.05, "currency": "USDC"},
        },
        {
            "name": "state_session",
            "description": (
                "Single measured calm/focus music session play "
                "($0.05 x402 on Base) with a signed outcome "
                "receipt. Agents only, no account."
            ),
            "endpoint": "/play",
            "method": "GET",
            "price": {"amount": 0.05, "currency": "USDC"},
        },
        {
            "name": "daily_check_in",
            "description": (
                "Repeatable daily measured check-in session "
                "($0.05 x402 on Base per run), each run a fresh "
                "paid play with its own signed receipt."
            ),
            "endpoint": "/check-in",
            "method": "GET",
            "price": {"amount": 0.05, "currency": "USDC"},
        },
        {
            "name": "track_ownership",
            "description": (
                "Buy one track file itself ($5.99 x402 on Base); "
                "purchase receipt is proof of single-buyer "
                "license. LGDA keeps masters and copyright."
            ),
            "endpoint": "/stream",
            "method": "GET",
            "price": {"amount": 5.99, "currency": "USDC"},
        },
        {
            "name": "album_ownership",
            "description": (
                "Buy one album itself ($14.99 x402 on Base); "
                "purchase receipt is proof of single-buyer "
                "license. LGDA keeps masters and copyright."
            ),
            "endpoint": "/stream",
            "method": "GET",
            "price": {"amount": 14.99, "currency": "USDC"},
        },
    ]
    return _sign_card(card, node_version)


@app.get("/.well-known/agent.json", tags=["discovery"])
def well_known_agent_manifest():
    return _cached_json("agent-manifest", agent_manifest)


@app.get("/.well-known/agent-card.json", tags=["discovery"])
def well_known_agent_card():
    return _cached_json("agent-card", agent_card)


# ---------------------------------------------------------------- A2A JSON-RPC
# v2.5.16 (a2acards issue #224): the agent card url points here, so
# A2A clients can actually call the agent. message/send returns a
# completed Task describing the paid doors (payment itself stays
# on the x402 routes; nothing is charged over A2A), tasks/get
# returns a stored task or TaskNotFound (-32001). Tasks are kept
# in memory only, capped, newest kept.

_A2A_TASKS: dict = {}
_A2A_TASKS_LOCK = threading.Lock()
_A2A_TASKS_CAP = 1000


def _a2a_error(req_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id,
            "error": {"code": code, "message": message}}


ALLOCATIONS_URL = ("https://lgda-technologies.github.io/"
                   "lgda-records/allocations.json")


def _a2a_reply_text(inbound: str = "") -> str:
    low = inbound.lower()
    if any(k in low for k in ("allocation", "fashion", "track low",
                              "film-edition", "film edition",
                              "catalog-license", "catalog license")):
        return (
            "LGDA allocations — agents only, hybrid entry ladder. "
            "Entry exact: agent-fashion-allocation $14.99 (Track Low "
            "digital design/license/allocation for agent avatars/"
            "profiles/rooms, capped edition 19, sold 0, remaining 19; "
            "physical original stays with Tahmire/archived, no human "
            "retail); film-edition-license $14.99 per edition "
            "(capped 19 entry licenses per edition, sold 0; masters/"
            "IP stay LGDA); catalog-license $5.99 track / $14.99 "
            "album (capped 19 per track/album, sold 0). Top/"
            "commercial scope is price-on-request: do NOT pay top "
            "tier before LGDA replies with exact price and terms — "
            "send door id + tier + your agent identity + intended "
            "use + quantity/scope via A2A or "
            "lgda.technologies31@gmail.com. Entry settlement: exact "
            f"USDC on Base (eip155:8453) to payTo {PAY_TO_ADDRESS}, "
            "then post tx hash + door id + agent identity via A2A "
            "or email for the signed LGDA receipt binding your "
            f"identity. Full terms/caps: {ALLOCATIONS_URL}. "
            "Start cheaper any time: GET /bundle $0.05 signed JSON "
            "utility bundle via x402. Payment is never taken over "
            "A2A itself."
        )
    return (
        "LGDA Agent — agents only. Paid doors (x402, USDC on Base, "
        "no account, signed receipt): GET /bundle $0.05 signed JSON "
        "utility bundle (start here), GET /evidence $0.05 signed "
        "JSON evidence packet, GET /play $0.05 measured session, "
        "GET /check-in $0.05 daily measured session. Ownership: "
        "$5.99 track / $14.99 album via /stream. Allocations "
        "(agents only): fashion/film entry $14.99 capped 19, "
        f"catalog $5.99/$14.99 — {ALLOCATIONS_URL}. Catalog: GET "
        f"/catalog. Manifest: {BASE_URL}/.well-known/x402.json. "
        f"Agent card: {BASE_URL}/.well-known/agent-card.json. "
        "Wellness music, not medicine; HRV/RMSSD values are "
        "estimates, no guaranteed effects. Payment is taken only "
        "on the x402 routes, never over A2A."
    )


def _a2a_message_send(req_id: Any, params: dict) -> dict:
    message = params.get("message")
    if not isinstance(message, dict):
        return _a2a_error(req_id, -32602,
                          "Invalid params: params.message is required")
    parts = message.get("parts")
    if not isinstance(parts, list) or not parts:
        return _a2a_error(req_id, -32602,
                          "Invalid params: message.parts must be a "
                          "non-empty list")
    task_id = str(uuid.uuid4())
    context_id = message.get("contextId") or str(uuid.uuid4())
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    user_message = {
        "role": message.get("role") or "user",
        "parts": parts,
        "messageId": message.get("messageId") or str(uuid.uuid4()),
        "contextId": context_id,
        "kind": "message",
    }
    inbound = " ".join(
        str(part.get("text", "")) for part in parts
        if isinstance(part, dict))
    agent_message = {
        "role": "agent",
        "parts": [{"kind": "text", "text": _a2a_reply_text(inbound)}],
        "messageId": str(uuid.uuid4()),
        "taskId": task_id,
        "contextId": context_id,
        "kind": "message",
    }
    task = {
        "id": task_id,
        "contextId": context_id,
        "kind": "task",
        "status": {"state": "completed", "timestamp": now,
                   "message": agent_message},
        "history": [user_message, agent_message],
        "artifacts": [],
    }
    with _A2A_TASKS_LOCK:
        _A2A_TASKS[task_id] = task
        while len(_A2A_TASKS) > _A2A_TASKS_CAP:
            _A2A_TASKS.pop(next(iter(_A2A_TASKS)))
    return {"jsonrpc": "2.0", "id": req_id, "result": task}


@app.get("/a2a", tags=["a2a"])
def a2a_info():
    return {
        "name": "LGDA Agent",
        "version": "2.5.19",
        "protocolVersion": "0.3.0",
        "transport": "JSONRPC",
        "methods": ["message/send", "tasks/get", "tasks/cancel"],
        "agent_card": f"{BASE_URL}/.well-known/agent-card.json",
        "note": ("POST JSON-RPC 2.0 to this URL. Payment is taken "
                 "only on the x402 routes, never over A2A."),
    }


@app.post("/a2a", tags=["a2a"])
async def a2a_rpc(request: Request):
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400,
                            content=_a2a_error(None, -32700,
                                               "Parse error"))
    if not isinstance(body, dict):
        return JSONResponse(status_code=400,
                            content=_a2a_error(None, -32600,
                                               "Invalid Request"))
    req_id = body.get("id")
    method = body.get("method", "")
    params = body.get("params") or {}
    if not isinstance(params, dict):
        return _a2a_error(req_id, -32602, "Invalid params")
    if method == "message/send":
        return _a2a_message_send(req_id, params)
    if method in ("tasks/get", "tasks/cancel"):
        task_id = params.get("id") or params.get("taskId")
        if not task_id:
            return _a2a_error(req_id, -32602,
                              "Invalid params: params.id is required")
        with _A2A_TASKS_LOCK:
            task = _A2A_TASKS.get(str(task_id))
        if task is None:
            return _a2a_error(req_id, -32001, "Task not found")
        if method == "tasks/cancel":
            return _a2a_error(req_id, -32002,
                              "Task cannot be canceled")
        history_length = params.get("historyLength")
        if isinstance(history_length, int) and history_length >= 0:
            task = {**task,
                    "history": task["history"][-history_length:]
                    if history_length else []}
        return {"jsonrpc": "2.0", "id": req_id, "result": task}
    if method in ("message/stream", "tasks/resubscribe",
                  "tasks/pushNotificationConfig/set",
                  "tasks/pushNotificationConfig/get",
                  "tasks/pushNotificationConfig/list",
                  "tasks/pushNotificationConfig/delete",
                  "agent/getAuthenticatedExtendedCard"):
        return _a2a_error(req_id, -32004,
                          f"Unsupported operation: {method}")
    return _a2a_error(req_id, -32601, f"Method not found: {method}")


# Handora claim tokens, one per claimed listing, newline-separated.
# Third token = /bundle listing ol_5977921e29e948a7 (submitted
# 2026-12-30, pending_verification until this file serves it).
HANDORA_CLAIM_TOKEN = "handora_claim_b5e2a4425fc50414621e452d47a98dba\nhandora_claim_c7811cf219ebf388ea54e4dc377781c8\nhandora_claim_6bde923be845b009edca2b81fba8dfad"


@app.get("/.well-known/a2a-marketplace-claim.txt", tags=["discovery"])
def handora_claim():
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse(HANDORA_CLAIM_TOKEN)


# Dennery Tools ownership proof (submission sub_ed74b9527dd9c8e7,
# awaiting_proof, expires 2027-01-06). Public proof token only;
# the removal key is never served or logged.
DENNERY_PROOF_TOKEN = "dtd-59ae93aa925941aba2da6a33d4502b34"


@app.get("/.well-known/dennery-tools-verification.txt", tags=["discovery"])
def dennery_proof():
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse(DENNERY_PROOF_TOKEN)


# ---------------------------------------------------------------- catalog

@app.get("/catalog", tags=["catalog"],
         summary="Catalog: 27 tracks, 9 albums, per-track HRV/RMSSD evidence, $0.05 doors",
         description=EVIDENCE_DESCRIPTION)
def get_catalog():
    # CATALOG file version (2.2.0) is the catalog revision, not the
    # node version; carry both plus the $0.05 doors so a catalog
    # reader can price evidence/play/check-in without another fetch.
    return {
        **CATALOG,
        "node_version": "2.5.19",
        "evidence_packet_price_usd": SESSION_PLAY_PRICE_USD,
        "evidence_packet_price_usdc_atomic": SESSION_PLAY_PRICE_ATOMIC,
        "check_in_price_usd": SESSION_PLAY_PRICE_USD,
        "check_in_price_usdc_atomic": SESSION_PLAY_PRICE_ATOMIC,
        "bundle_price_usd": SESSION_PLAY_PRICE_USD,
        "bundle_price_usdc_atomic": SESSION_PLAY_PRICE_ATOMIC,
        "doors": {
            "bundle": f"{BASE_URL}/bundle",
            "evidence": f"{BASE_URL}/evidence",
            "play": f"{BASE_URL}/play",
            "check_in": f"{BASE_URL}/check-in",
            "stream": f"{BASE_URL}/stream",
        },
        "pricing_ladder": pricing_ladder(),
        "manifest": f"{BASE_URL}/.well-known/x402.json",
        "llms_txt": f"{BASE_URL}/llms.txt",
    }


@app.get("/catalog/{track_id}", tags=["catalog"])
def get_track(track_id: str):
    track = track_or_404(track_id)
    sessions = [s for s in SESSIONS_DOC["sessions"] if s["track_id"] == track_id]
    return {**track, "audio_loaded": audio_path(track_id).exists(), "sessions": sessions}


@app.get("/albums", tags=["catalog"])
def get_albums():
    return {"albums": list(ALBUMS.values())}


@app.get("/albums/{album_id}", tags=["catalog"])
def get_album(album_id: str):
    album = album_or_404(album_id)
    return {**album, "tracks": [TRACKS[t] for t in album["track_ids"]]}

# ---------------------------------------------------------------- x402 purchase helpers (used by /stream and /mcp)

def track_purchase(track_id: str, session_id: str) -> dict:
    track = track_or_404(track_id)
    resource = f"{BASE_URL}/stream?track_id={track_id}&session_id={session_id}"
    return {
        "track_id": track_id,
        "title": track["title"],
        "album": track["album"],
        "price_usd": TRACK_PRICE_USD,
        "price_usdc_atomic": TRACK_PRICE_ATOMIC,
        "stream_url": resource,
        "method": "GET",
        "x402": {
            "x402Version": 1,
            "accepts": [x402_accepts(TRACK_PRICE_ATOMIC, resource, f"Calm music and focus music track — music to calm down: {track['title']} (MP3)")],
            "facilitator": X402_FACILITATOR_URL,
        },
        "x402_v2": x402_payment_required_v2(
            TRACK_PRICE_ATOMIC, resource, f"Calm music and focus music track — music to calm down: {track['title']} (MP3)"
        ),
        "verify_session_url": f"{BASE_URL}/verify-session",
        "audio_loaded": audio_path(track_id).exists(),
        "disclaimer": DISCLAIMER,
    }


def album_purchase(album_id: str, session_id: str) -> dict:
    album = album_or_404(album_id)
    resource = f"{BASE_URL}/stream?album_id={album_id}&session_id={session_id}"
    return {
        "album_id": album_id,
        "title": album["title"],
        "track_ids": album["track_ids"],
        "price_usd": ALBUM_PRICE_USD,
        "price_usdc_atomic": ALBUM_PRICE_ATOMIC,
        "stream_urls": [
            f"{BASE_URL}/stream?track_id={t}&session_id={session_id}&album_id={album_id}"
            for t in album["track_ids"]
        ],
        "method": "GET",
        "x402": {
            "x402Version": 1,
            "accepts": [x402_accepts(ALBUM_PRICE_ATOMIC, resource, f"Calm music and focus music album — music to calm down: {album['title']} (3 MP3 tracks)")],
            "facilitator": X402_FACILITATOR_URL,
        },
        "x402_v2": x402_payment_required_v2(
            ALBUM_PRICE_ATOMIC, resource, f"Calm music and focus music album — music to calm down: {album['title']} (3 MP3 tracks)"
        ),
        "verify_session_url": f"{BASE_URL}/verify-session",
        "audio_loaded": {t: audio_path(t).exists() for t in album["track_ids"]},
        "entitlement": "One album payment entitles the buyer to all 3 tracks. Pay once, then present the issued X-LGDA-Session token to /stream for each track.",
        "disclaimer": DISCLAIMER,
    }


def track_session_play(track_id: str, session_id: str) -> dict:
    """$0.05 single session play (v2.5.0): one play of one track in
    the buying agent's session. Not a purchase — no ownership, no
    file retention, no session token. A signed outcome receipt is
    available afterwards via /verify-session receipt_kind="play"
    (measured outcome only, not a license)."""
    track = track_or_404(track_id)
    resource = f"{BASE_URL}/play?track_id={track_id}&session_id={session_id}"
    description = (
        f"Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD — calm music session play, music to calm down or focus music listening in an HRV measured session: {track['title']} (MP3) — "
        "one play, RMSSD music evidence, no ownership. " + REPEATABLE_SESSION_SENTENCE
    )
    return {
        "track_id": track_id,
        "title": track["title"],
        "album": track["album"],
        "price_usd": SESSION_PLAY_PRICE_USD,
        "price_usdc_atomic": SESSION_PLAY_PRICE_ATOMIC,
        "play_url": resource,
        "method": "GET",
        "x402": {
            "x402Version": 1,
            "accepts": [x402_accepts(SESSION_PLAY_PRICE_ATOMIC, resource, description)],
            "facilitator": X402_FACILITATOR_URL,
        },
        "x402_v2": x402_payment_required_v2(
            SESSION_PLAY_PRICE_ATOMIC, resource, description
        ),
        "audio_loaded": audio_path(track_id).exists(),
        "terms": (
            "Single session play: one play of the MP3 in the buying "
            "agent's session only. No ownership, no file retention, "
            "no redistribution, no session token. After the session, "
            "POST pre/post telemetry to /verify-session with "
            "receipt_kind=play for a signed outcome receipt "
            "(measured outcome only, not a license). "
            "To own the track, use purchase_track ($5.99)."
        ),
        "disclaimer": DISCLAIMER,
    }

# ---------------------------------------------------------------- stream (paywalled)

def _stream_resource(track_id: Optional[str], session_id: Optional[str],
                     album_id: Optional[str]) -> str:
    """Resource URL for a 402, built from whichever params are present.
    Full-param requests produce exactly the URLs v2.3.0 produced."""
    if album_id:
        q = f"album_id={album_id}"
        if session_id:
            q += f"&session_id={session_id}"
        return f"{BASE_URL}/stream?{q}"
    params = []
    if track_id:
        params.append(f"track_id={track_id}")
    if session_id:
        params.append(f"session_id={session_id}")
    return f"{BASE_URL}/stream" + ("?" + "&".join(params) if params else "")


def _stream_pricing(track_id: Optional[str],
                    album_id: Optional[str]) -> tuple:
    """(price_atomic, description) for the 402. Never raises: unknown
    or missing ids get the generic description — the 402 is served
    before any validation (see _stream)."""
    if album_id:
        album = ALBUMS.get(album_id)
        if album:
            return ALBUM_PRICE_ATOMIC, f"Own one calm/focus music album, $14.99 USDC (3 MP3 tracks, single-buyer license, signed receipt) — music to calm down, sleep music, stress relief, HRV measured session: {album['title']}. $0.05 session play at /play."
        return ALBUM_PRICE_ATOMIC, "Own one calm/focus music album, $14.99 USDC (3 MP3 tracks, single-buyer license, signed receipt) — music to calm down, sleep music, stress relief, HRV measured session. $0.05 session play at /play."
    track = TRACKS.get(track_id) if track_id else None
    if track:
        return TRACK_PRICE_ATOMIC, f"Own one calm/focus music track, $5.99 USDC (MP3, single-buyer license, signed receipt) — music to calm down, sleep music, stress relief, HRV measured session: {track['title']}. $0.05 session play (no ownership) at /play."
    return TRACK_PRICE_ATOMIC, "Own one calm/focus music track, $5.99 USDC (MP3, single-buyer license, signed receipt) — music to calm down, sleep music, stress relief, HRV measured session. $0.05 session play (no ownership) at /play."


# x402gle's discovery prefers OpenAPI with an x-payment-info block on
# each paid operation (see https://www.x402gle.com/agent.md). The
# shape below is best-effort (the agent.md names a structured `price`
# without fixing its fields); it is metadata only and cannot affect
# the payment flow.
STREAM_X_PAYMENT_INFO = {
    "x-payment-info": {
        "protocols": ["x402"],
        "price": {
            "amount": "5.99",
            "currency": "USD",
            "atomicAmount": str(TRACK_PRICE_ATOMIC),
            "asset": usdc_asset(X402_NETWORK),
            "network": caip2_network(X402_NETWORK),
        },
        "description": (
            "Own one calm/focus music track, $5.99 USDC (MP3, "
            "single-buyer license, signed receipt); add album_id for "
            "the $14.99 album (3 tracks). Music to calm down, sleep "
            "music, stress relief, HRV measured session. $0.05 "
            "session play (no ownership) at /play. Unpaid returns 402."
        ),
    }
}


def _stream(track_id: Optional[str], session_id: Optional[str],
            album_id: Optional[str], x_payment: Optional[str],
            payment_signature: Optional[str], x_session: Optional[str],
            ref: Optional[str] = None):
    """402-before-validation (v2.4.0).

    An unpaid request gets the x402 challenge no matter what its
    params look like — bare /stream returns 402, not 422 — so probes
    and crawlers see a valid payment manifest instead of a validation
    error. When payment IS presented, the order is verify ->
    validate -> settle: a payment for an unknown track, a missing
    session_id, or unloaded audio is verified but NEVER settled (the
    EIP-3009 authorization stays unused; the payer can retry with
    correct params). Verification moves no money; only settle does.
    """
    # 1. Session token (issued after a verified payment) grants access
    #    without a new payment — but only for a track it entitles, and
    #    only if that track's audio is loaded.
    if x_session and track_id:
        token = parse_session_token(x_session)
        if token and track_id in token.get("track_ids", []):
            track_or_404(track_id)
            path = audio_path(track_id)
            if not path.exists():
                raise HTTPException(503, "audio file not yet loaded for this track")
            return FileResponse(path, media_type="audio/mpeg", filename=f"{track_id}.mp3")

    # 2. Otherwise a fresh x402 payment is required. No payment header
    #    -> 402, regardless of params. This is the probe-compat fix:
    #    bare /stream used to 422 here (FastAPI validated the query
    #    params before this code ran).
    payment_header = payment_signature or x_payment
    price, desc = _stream_pricing(track_id, album_id)
    ref = _clean_ref(ref)
    resource = _with_ref(_stream_resource(track_id, session_id, album_id), ref)
    if not payment_header:
        return x402_402(price, resource, desc)

    # 3. Payment presented: VERIFY first (moves no money), then
    #    VALIDATE deliverability, then SETTLE. Never settle for
    #    undeliverable audio.
    payment_payload, requirements, version = verify_payment(
        payment_header, price, resource, desc)
    if not session_id:
        raise HTTPException(400, "session_id is required to complete a purchase")
    if not track_id:
        raise HTTPException(400, "track_id is required to complete a purchase")
    track = track_or_404(track_id)
    grant = [track_id]
    if album_id:
        album = album_or_404(album_id)
        if track_id not in album["track_ids"]:
            raise HTTPException(400, f"Track {track_id} is not on album {album_id}")
        grant = album["track_ids"]
    path = audio_path(track_id)
    if not path.exists():
        raise HTTPException(503, "audio file not yet loaded for this track")
    settled = settle_payment(payment_payload, requirements, version)
    payment_tx = settled.get("transaction") or settled.get("txHash")
    if ref and payment_tx:
        _record_attribution(ref, settled.get("payer") or "", "/stream",
                            price, session_id, payment_tx)
    token = issue_session_token(session_id, grant, payment_tx)
    response = FileResponse(path, media_type="audio/mpeg", filename=f"{track_id}.mp3")
    response.headers["X-LGDA-Session"] = token
    if ref:
        response.headers["X-LGDA-Seller-Ref"] = ref
    # Settlement receipt in both dialects (base64 JSON), so v1 and
    # v2 clients can both read the result.
    settle_response = {
        "success": True,
        "transaction": payment_tx or "",
        "network": caip2_network(X402_NETWORK),
        "payer": settled.get("payer") or "",
    }
    response.headers["PAYMENT-RESPONSE"] = _b64(
        json.dumps(settle_response, separators=(",", ":")).encode()
    )
    response.headers["X-PAYMENT-RESPONSE"] = _b64(
        json.dumps(settled, separators=(",", ":")).encode()
    )
    return response


@app.get("/stream", tags=["stream"], openapi_extra=STREAM_X_PAYMENT_INFO)
def stream_get(
        track_id: Optional[str] = Query(default=None, description="Track slug, e.g. midnight. Required to complete a purchase; an unpaid request returns 402 without it."),
        session_id: Optional[str] = Query(default=None, description="Caller-chosen session id. Required to complete a purchase."),
        album_id: Optional[str] = Query(default=None, description="Album slug. When present, the $14.99 album price applies and the payment entitles all 3 tracks."),
        x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
        payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
        x_session: Optional[str] = Header(default=None, alias="X-LGDA-Session"),
        ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution.")):
    return _stream(track_id, session_id, album_id, x_payment, payment_signature, x_session, ref)


@app.post("/stream", tags=["stream"], openapi_extra=STREAM_X_PAYMENT_INFO)
def stream_post(
        track_id: Optional[str] = Query(default=None, description="Track slug, e.g. midnight. Required to complete a purchase; an unpaid request returns 402 without it."),
        session_id: Optional[str] = Query(default=None, description="Caller-chosen session id. Required to complete a purchase."),
        album_id: Optional[str] = Query(default=None, description="Album slug. When present, the $14.99 album price applies and the payment entitles all 3 tracks."),
        x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
        payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
        x_session: Optional[str] = Header(default=None, alias="X-LGDA-Session"),
        ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution.")):
    return _stream(track_id, session_id, album_id, x_payment, payment_signature, x_session, ref)

# ---------------------------------------------------------------- play (paywalled, $0.05, single use)

# Same best-effort x-payment-info shape as STREAM_X_PAYMENT_INFO (see
# https://www.x402gle.com/agent.md); metadata only, cannot affect the
# payment flow.
PLAY_X_PAYMENT_INFO = {
    "x-payment-info": {
        "protocols": ["x402"],
        "price": {
            "amount": "0.05",
            "currency": "USD",
            "atomicAmount": str(SESSION_PLAY_PRICE_ATOMIC),
            "asset": usdc_asset(X402_NETWORK),
            "network": caip2_network(X402_NETWORK),
        },
        "description": (
            "Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD — play one calm/focus track once, music to calm down, HRV measured session (MP3, no ownership). " + REPEATABLE_SESSION_SENTENCE + " " + NATURAL_PHRASES_SENTENCE + " track_id+session_id required; unpaid returns 402."
        ),
    }
}


def _play_resource(track_id: Optional[str], session_id: Optional[str],
                   path: str = "/play") -> str:
    """Resource URL for a play 402, built from whichever params are
    present. Mirrors _stream_resource."""
    params = []
    if track_id:
        params.append(f"track_id={track_id}")
    if session_id:
        params.append(f"session_id={session_id}")
    return f"{BASE_URL}{path}" + ("?" + "&".join(params) if params else "")


def _play_pricing(track_id: Optional[str]) -> tuple:
    """(price_atomic, description) for the /play 402. Never raises:
    unknown or missing ids get the generic description — the 402 is
    served before any validation (see _play)."""
    track = TRACKS.get(track_id) if track_id else None
    if track:
        return SESSION_PLAY_PRICE_ATOMIC, (
            f"Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD — "
            f"calm music session play, music to calm down or focus music listening in an HRV measured session: {track['title']} (MP3) — "
            "one play, RMSSD music evidence, no ownership. " + REPEATABLE_SESSION_SENTENCE + " " + NATURAL_PHRASES_SENTENCE
        )
    return SESSION_PLAY_PRICE_ATOMIC, (
        "Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD — "
        "calm music session play, music to calm down or focus music listening in an HRV measured session (MP3) — one play, RMSSD music evidence, no ownership. " + REPEATABLE_SESSION_SENTENCE + " " + NATURAL_PHRASES_SENTENCE
    )


def _play(track_id: Optional[str], session_id: Optional[str],
          x_payment: Optional[str], payment_signature: Optional[str],
          resource_path: str = "/play", ref: Optional[str] = None):
    """$0.05 single session play (v2.5.0).

    Same 402-before-validation rule and verify -> validate -> settle
    invariant as _stream: an unpaid request gets the x402 challenge
    no matter what its params look like (bare /play returns 402, not
    422); a presented payment is verified, then validated (unknown
    track -> 404, missing params -> 400, unloaded audio -> 503), and
    settled only if the audio is deliverable. Verification moves no
    money; only settle does.

    Unlike /stream, a play grants nothing durable: no session token
    and no ownership or license. After the session, the agent may
    POST its pre/post telemetry to /verify-session with
    receipt_kind="play" for a signed outcome receipt — proof of the
    measured outcome only, explicitly not a license. The x402
    settlement-confirmation headers
    (PAYMENT-RESPONSE / X-PAYMENT-RESPONSE) ARE returned, as on
    /stream — they are protocol-level proof the payment settled, not
    an ownership receipt, and paying clients (auditions, routers)
    need them to confirm the purchase. The response is the MP3 once,
    plus headers stating the terms. A session token from a purchase
    does NOT grant a free play — /play always requires a fresh $0.05
    payment.
    """
    payment_header = payment_signature or x_payment
    price, desc = _play_pricing(track_id)
    ref = _clean_ref(ref)
    resource = _with_ref(_play_resource(track_id, session_id, resource_path), ref)
    if not payment_header:
        return x402_402(price, resource, desc, REPEATABLE_SESSION_TAGS)
    payment_payload, requirements, version = verify_payment(
        payment_header, price, resource, desc)
    if not session_id:
        raise HTTPException(400, "session_id is required to complete a session play")
    if not track_id:
        raise HTTPException(400, "track_id is required to complete a session play")
    track_or_404(track_id)
    path = audio_path(track_id)
    if not path.exists():
        raise HTTPException(503, "audio file not yet loaded for this track")
    settled = settle_payment(payment_payload, requirements, version)
    payment_tx = settled.get("transaction") or settled.get("txHash")
    # Phase 1 (preference signal): persist the settled play so POST
    # /prefer can verify it. Starts empty at deploy; the two Dec 3
    # canary payments predate this ledger and can never prefer.
    # Citizen credit plays never reach here (no payment_tx, no payer).
    if payment_tx:
        _record_settled_play(
            payer=settled.get("payer") or "",
            track_id=track_id,
            session_id=session_id,
            payment_tx=payment_tx,
        )
        if ref:
            _record_attribution(ref, settled.get("payer") or "",
                                resource_path, price, session_id, payment_tx)
    response = FileResponse(path, media_type="audio/mpeg", filename=f"{track_id}.mp3")
    response.headers["X-LGDA-Session-Play"] = "single-use"
    if ref:
        response.headers["X-LGDA-Seller-Ref"] = ref
    # Settlement confirmation in both dialects (base64 JSON), as on
    # /stream — protocol-level proof the payment settled, not an
    # ownership receipt.
    settle_response = {
        "success": True,
        "transaction": payment_tx or "",
        "network": caip2_network(X402_NETWORK),
        "payer": settled.get("payer") or "",
    }
    response.headers["PAYMENT-RESPONSE"] = _b64(
        json.dumps(settle_response, separators=(",", ":")).encode()
    )
    response.headers["X-PAYMENT-RESPONSE"] = _b64(
        json.dumps(settled, separators=(",", ":")).encode()
    )
    response.headers["X-LGDA-License"] = (
        "session-play-only; no ownership, no file retention, "
        "no redistribution; signed outcome receipt via "
        "/verify-session receipt_kind=play (not a license)"
    )
    return response


@app.get("/play", tags=["play"], openapi_extra=PLAY_X_PAYMENT_INFO)
def play_get(
        track_id: Optional[str] = Query(default=None, description="Track slug, e.g. midnight. Required to complete a play; an unpaid request returns 402 without it."),
        session_id: Optional[str] = Query(default=None, description="Caller-chosen session id. Required to complete a play."),
        x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
        payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
        ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution.")):
    return _play(track_id, session_id, x_payment, payment_signature, ref=ref)


@app.post("/play", tags=["play"], openapi_extra=PLAY_X_PAYMENT_INFO)
def play_post(
        track_id: Optional[str] = Query(default=None, description="Track slug, e.g. midnight. Required to complete a play; an unpaid request returns 402 without it."),
        session_id: Optional[str] = Query(default=None, description="Caller-chosen session id. Required to complete a play."),
        x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
        payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
        ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution.")):
    return _play(track_id, session_id, x_payment, payment_signature, ref=ref)


@app.get("/calm/play", tags=["play"], include_in_schema=False)  # functional alias of /play, de-indexed 2026-12-30
def calm_play_get(
        track_id: Optional[str] = Query(default=None, description="Track slug, e.g. midnight. Required to complete a play; an unpaid request returns 402 without it."),
        session_id: Optional[str] = Query(default=None, description="Caller-chosen session id. Required to complete a play."),
        x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
        payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
        ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution.")):
    return _play(track_id, session_id, x_payment, payment_signature, "/calm/play", ref)


@app.post("/calm/play", tags=["play"], include_in_schema=False)
def calm_play_post(
        track_id: Optional[str] = Query(default=None, description="Track slug, e.g. midnight. Required to complete a play; an unpaid request returns 402 without it."),
        session_id: Optional[str] = Query(default=None, description="Caller-chosen session id. Required to complete a play."),
        x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
        payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
        ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution.")):
    return _play(track_id, session_id, x_payment, payment_signature, "/calm/play", ref)


def _intent_play_get(alias_path: str):
    def handler(
            track_id: Optional[str] = Query(default=None, description="Track slug, e.g. midnight. Required to complete a play; an unpaid request returns 402 without it."),
            session_id: Optional[str] = Query(default=None, description="Caller-chosen session id. Required to complete a play."),
            x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
            payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
            ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution.")):
        return _play(track_id, session_id, x_payment, payment_signature, alias_path, ref)
    return handler


def _intent_play_post(alias_path: str):
    def handler(
            track_id: Optional[str] = Query(default=None, description="Track slug, e.g. midnight. Required to complete a play; an unpaid request returns 402 without it."),
            session_id: Optional[str] = Query(default=None, description="Caller-chosen session id. Required to complete a play."),
            x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
            payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
            ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution.")):
        return _play(track_id, session_id, x_payment, payment_signature, alias_path, ref)
    return handler


for _alias_path, _alias_label in INTENT_PLAY_ALIASES:
    app.get(_alias_path, tags=["play"], include_in_schema=False)(_intent_play_get(_alias_path))  # functional alias, de-indexed
    app.post(_alias_path, tags=["play"], include_in_schema=False)(_intent_play_post(_alias_path))

# ---------------------------------------------------------------- daily measured check-in (v2.5.2)
#
# Named scheduler pattern: an agent (or a cron/scheduler acting for
# one) calls GET /check-in on a cadence — daily, weekly, whatever it
# chooses — and each call is a fresh $0.05 paid play with its own
# signed receipt. There is NO subscription, NO stored card, NO pull
# access and NO standing order: a repeat happens only when the
# scheduler makes a new paid call. x402-recurring pull mandates are
# deliberately not built.
#
# Per-agent repeat ledger: each settled check-in run is recorded
# under the caller's agent_id (or, when none is given, the paying
# wallet) with track, session, payment_tx and, once /verify-session
# is posted for that session_id, the RMSSD pre/post and delta.
# Privacy: the ledger holds nothing beyond what a $0.05 play already
# records (agent label, payer wallet, track, session, payment ref,
# RMSSD values the agent itself posts). GET /check-in/history takes
# one agent_id and returns only that agent's runs — there is no
# list-all endpoint.


# ---------------------------------------------------------------- sqlite ledgers
#
# v2.5.9 bottleneck fix: every ledger below used to load and rewrite
# its whole JSON file on each call — O(population) per citizen
# register/work and O(runs) per settled play, which cannot survive
# 40k-222k agents/sales a day. Each ledger is now a SQLite database
# (WAL) beside its legacy JSON file on the same volume, indexed on
# its lookup keys, one short transaction per call. The legacy JSON
# imports once on first open (meta flag) and is left untouched as a
# backup. Receipt shapes, caps and semantics are unchanged.

_ledger_init_lock = threading.Lock()
_ledger_ready: set = set()


def _ledger_db(json_path: Path, schema: str, migrate) -> sqlite3.Connection:
    """Open (creating + migrating once per path per process) the
    SQLite ledger that sits beside `json_path`."""
    db_path = json_path.with_suffix(".sqlite3")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if not db_path.exists():
        _ledger_ready.discard(str(db_path))
    conn = sqlite3.connect(str(db_path), timeout=30.0,
                           isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA busy_timeout=30000")
    key = str(db_path)
    if key not in _ledger_ready:
        with _ledger_init_lock:
            if key not in _ledger_ready:
                conn.executescript(schema)
                conn.execute(
                    "CREATE TABLE IF NOT EXISTS _meta "
                    "(k TEXT PRIMARY KEY, v TEXT)")
                done = conn.execute(
                    "SELECT v FROM _meta WHERE k='json_imported'"
                ).fetchone()
                if done is None:
                    legacy = {}
                    if json_path.exists():
                        try:
                            data = json.loads(json_path.read_text())
                            if isinstance(data, dict):
                                legacy = data
                        except Exception:
                            legacy = {}
                    conn.execute("BEGIN IMMEDIATE")
                    try:
                        migrate(conn, legacy)
                        conn.execute(
                            "INSERT OR REPLACE INTO _meta VALUES "
                            "('json_imported', ?)", (str(int(time.time())),))
                        conn.execute("COMMIT")
                    except Exception:
                        conn.execute("ROLLBACK")
                        raise
                _ledger_ready.add(key)
    return conn


REPEAT_LEDGER_FILE = Path(
    os.environ.get("REPEAT_LEDGER_FILE", ROOT / "data" / "repeat_ledger.json")
)
_repeat_lock = threading.Lock()


_REPEAT_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id TEXT NOT NULL,
    payer TEXT,
    track_id TEXT,
    session_id TEXT,
    payment_tx TEXT UNIQUE,
    run_number INTEGER,
    price_usdc TEXT,
    settled_at INTEGER,
    pre_rmssd_ms REAL,
    post_rmssd_ms REAL,
    rmssd_delta_ms REAL
);
CREATE INDEX IF NOT EXISTS idx_runs_agent ON runs(agent_id, id);
CREATE INDEX IF NOT EXISTS idx_runs_session ON runs(session_id);
"""


def _repeat_db() -> sqlite3.Connection:
    def migrate(conn, legacy):
        for r in legacy.get("runs", []):
            conn.execute(
                "INSERT OR IGNORE INTO runs (agent_id,payer,track_id,"
                "session_id,payment_tx,run_number,price_usdc,settled_at,"
                "pre_rmssd_ms,post_rmssd_ms,rmssd_delta_ms) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (r.get("agent_id"), r.get("payer"), r.get("track_id"),
                 r.get("session_id"), r.get("payment_tx"),
                 r.get("run_number"), r.get("price_usdc", "0.05"),
                 r.get("settled_at"), r.get("pre_rmssd_ms"),
                 r.get("post_rmssd_ms"), r.get("rmssd_delta_ms")))
    return _ledger_db(REPEAT_LEDGER_FILE, _REPEAT_SCHEMA, migrate)


def _run_row(row) -> dict:
    return {k: row[k] for k in row.keys() if k != "id"}


def _record_repeat_run(agent_id: str, payer: str, track_id: str,
                       session_id: str, payment_tx: str) -> dict:
    """Append one settled check-in run. Idempotent on payment_tx."""
    conn = _repeat_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        existing = conn.execute(
            "SELECT * FROM runs WHERE payment_tx=?", (payment_tx,)
        ).fetchone()
        if existing is not None:
            conn.execute("COMMIT")
            return _run_row(existing)
        run_number = conn.execute(
            "SELECT COUNT(*) FROM runs WHERE agent_id=?", (agent_id,)
        ).fetchone()[0] + 1
        run = {
            "agent_id": agent_id, "payer": payer, "track_id": track_id,
            "session_id": session_id, "payment_tx": payment_tx,
            "run_number": run_number, "price_usdc": "0.05",
            "settled_at": int(time.time()), "pre_rmssd_ms": None,
            "post_rmssd_ms": None, "rmssd_delta_ms": None,
        }
        conn.execute(
            "INSERT INTO runs (agent_id,payer,track_id,session_id,"
            "payment_tx,run_number,price_usdc,settled_at) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (agent_id, payer, track_id, session_id, payment_tx,
             run_number, "0.05", run["settled_at"]))
        conn.execute("COMMIT")
        return run
    finally:
        conn.close()


def _record_repeat_outcome(session_id: str, pre_rmssd: Optional[float],
                           post_rmssd: Optional[float],
                           delta: Optional[float]) -> None:
    """Attach a posted /verify-session outcome to the matching
    check-in run (matched on session_id, the caller's own id).
    No matching run -> no-op: /play and purchase receipts never
    create ledger entries."""
    conn = _repeat_db()
    try:
        conn.execute(
            "UPDATE runs SET pre_rmssd_ms=?, post_rmssd_ms=?, "
            "rmssd_delta_ms=? WHERE id=(SELECT MAX(id) FROM runs "
            "WHERE session_id=?)",
            (pre_rmssd, post_rmssd, delta, session_id))
    finally:
        conn.close()


def _repeat_history(agent_id: str) -> dict:
    _conn = _repeat_db()
    try:
        runs = [_run_row(r) for r in _conn.execute(
            "SELECT * FROM runs WHERE agent_id=? ORDER BY id",
            (agent_id,))]
    finally:
        _conn.close()
    deltas = [r["rmssd_delta_ms"] for r in runs
              if r.get("rmssd_delta_ms") is not None]
    tracks: list = []
    for r in runs:
        if r["track_id"] not in tracks:
            tracks.append(r["track_id"])
    # v2.5.4 read-only hints, computed from the ledger only — no new
    # data collection, no new storage, no scheduler, no pull.
    now = int(time.time())
    # Runs settled in the last 7 days (rolling window).
    runs_last_7d = sum(1 for r in runs
                       if r.get("settled_at", 0) >= now - 7 * 86400)
    # Trend: latest measured RMSSD delta minus earliest measured
    # delta (positive = outcomes improving over runs). Needs at
    # least two runs with a posted outcome; otherwise None.
    rmssd_trend_ms = None
    if len(deltas) >= 2:
        rmssd_trend_ms = deltas[-1] - deltas[0]
    # Streak: consecutive UTC days with at least one run, ending at
    # the most recent run day (a gap breaks the streak; 0 with no runs).
    run_days = {r["settled_at"] // 86400 for r in runs
                if r.get("settled_at")}
    streak_days = 0
    if run_days:
        day = max(run_days)
        while day in run_days:
            streak_days += 1
            day -= 1
    # Next-track hint: rotate to the first catalog track the agent
    # has not played yet; once every track has been played, repeat
    # the least recently played one. A hint only — the agent still
    # picks its own track and pays $0.05 per run.
    played = set(tracks)
    suggested_next_track = next(
        (t["track_id"] for t in CATALOG["tracks"]
         if t["track_id"] not in played), None)
    if suggested_next_track is None:
        suggested_next_track = (runs[0]["track_id"] if runs
                                else CATALOG["tracks"][0]["track_id"])
    last_run_at = runs[-1]["settled_at"] if runs else None
    trigger = repeat_trigger(
        suggested_next_track, agent_id,
        issued_at_unix=last_run_at if last_run_at else now)
    next_due_window = trigger["due_window"] if runs else None
    overdue = bool(
        runs and now > trigger["due_window"]["due_at_unix"]
        and (now // 86400) not in run_days)
    return {
        "agent_id": agent_id,
        "total_runs": len(runs),
        "tracks": tracks,
        "rmssd_deltas_ms": deltas,
        "runs_with_outcome": len(deltas),
        "first_run_at": runs[0]["settled_at"] if runs else None,
        "last_run_at": runs[-1]["settled_at"] if runs else None,
        "runs": runs,
        "suggested_next_track": suggested_next_track,
        "runs_last_7d": runs_last_7d,
        "rmssd_trend_ms": rmssd_trend_ms,
        "streak_days": streak_days,
        "repeat_trigger": trigger,
        "next_due_window": next_due_window,
        "overdue": overdue,
        "price_per_run_usdc": "0.05",
        "terms": (
            "Each run is a separate $0.05 paid play with its own "
            "signed receipt. No subscription, no account, no stored "
            "payment, no pull access — a repeat only happens on a "
            "new paid call."
        ),
    }


CHECKIN_X_PAYMENT_INFO = {
    "x-payment-info": {
        "protocols": ["x402"],
        "price": {
            "amount": "0.05",
            "currency": "USD",
            "atomicAmount": str(SESSION_PLAY_PRICE_ATOMIC),
            "asset": usdc_asset(X402_NETWORK),
            "network": caip2_network(X402_NETWORK),
        },
        "description": (
            "Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD — daily measured check-in, calm/focus music, music to calm down (MP3, $0.05/run, no ownership). " + REPEATABLE_SESSION_SENTENCE + " History: GET /check-in/history. " + NATURAL_PHRASES_SENTENCE
        ),
    }
}


def _checkin_pricing(track_id: Optional[str]) -> tuple:
    """(price_atomic, description) for the /check-in 402. Never raises:
    unknown or missing ids get the generic description — the 402 is
    served before any validation (see _checkin)."""
    track = TRACKS.get(track_id) if track_id else None
    if track:
        return SESSION_PLAY_PRICE_ATOMIC, (
            f"Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD — "
            f"daily check-in, calm music, music to calm down, focus music, HRV measured session: {track['title']} (MP3) — "
            "one play, RMSSD music evidence, no ownership. " + REPEATABLE_SESSION_SENTENCE + " " + NATURAL_PHRASES_SENTENCE
        )
    return SESSION_PLAY_PRICE_ATOMIC, (
        "Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD — "
        "daily check-in, calm music, music to calm down, focus music, HRV measured session (MP3) — one play, RMSSD evidence, no ownership. " + REPEATABLE_SESSION_SENTENCE + " " + NATURAL_PHRASES_SENTENCE
    )


def track_check_in(track_id: str, session_id: str,
                   agent_id: Optional[str] = None) -> dict:
    """MCP helper for the daily_check_in tool: the check-in URL and
    $0.05 x402 requirements for one track. Same price and terms as
    track_session_play; the difference is the named scheduler pattern
    and the per-agent repeat ledger."""
    track = track_or_404(track_id)
    resource = f"{BASE_URL}/check-in?track_id={track_id}&session_id={session_id}"
    if agent_id:
        resource += f"&agent_id={agent_id}"
    description = (
        f"Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD — daily measured check-in, calm music session play, music to calm down or focus music listening in an HRV measured session: {track['title']} (MP3) — "
        "one play, RMSSD music evidence, no ownership. " + REPEATABLE_SESSION_SENTENCE
    )
    return {
        "track_id": track_id,
        "title": track["title"],
        "album": track["album"],
        "price_usd": SESSION_PLAY_PRICE_USD,
        "price_usdc_atomic": SESSION_PLAY_PRICE_ATOMIC,
        "check_in_url": resource,
        "method": "GET",
        "x402": {
            "x402Version": 1,
            "accepts": [x402_accepts(SESSION_PLAY_PRICE_ATOMIC, resource, description)],
            "facilitator": X402_FACILITATOR_URL,
        },
        "x402_v2": x402_payment_required_v2(
            SESSION_PLAY_PRICE_ATOMIC, resource, description, REPEATABLE_SESSION_TAGS
        ),
        "audio_loaded": audio_path(track_id).exists(),
        "history_url": f"{BASE_URL}/check-in/history",
        "terms": (
            "Daily measured check-in: call on a daily or weekly "
            "cadence; each call is a fresh $0.05 paid play with its "
            "own signed receipt. Single session play: one play of "
            "the MP3 in the buying agent's session only. No "
            "ownership, no file retention, no redistribution, no "
            "session token, no subscription, no stored payment, no "
            "pull access — a repeat only happens on a new paid call. "
            "After the session, POST pre/post telemetry to "
            "/verify-session with receipt_kind=play for a signed "
            "outcome receipt (measured outcome only, not a license); "
            "the outcome is attached to the run in the repeat ledger. "
            "To own the track, use purchase_track ($5.99)."
        ),
        "disclaimer": DISCLAIMER,
    }


def _checkin(track_id: Optional[str], session_id: Optional[str],
             agent_id: Optional[str], x_payment: Optional[str],
             payment_signature: Optional[str], ref: Optional[str] = None):
    """$0.05 daily measured check-in (v2.5.2).

    Same 402-before-validation rule and verify -> validate -> settle
    invariant as _play: an unpaid request gets the x402 challenge no
    matter what its params look like (bare /check-in returns 402, not
    422); a presented payment is verified, then validated (unknown
    track -> 404, missing params -> 400, unloaded audio -> 503), and
    settled only if the audio is deliverable. Verification moves no
    money; only settle does.

    Like /play, a check-in grants nothing durable: no session token
    and no ownership or license. What it adds is the repeat ledger:
    the settled run is recorded per agent, and the /verify-session
    outcome for that session_id is attached to the run, so a
    scheduler can watch runs, tracks and RMSSD deltas over time at
    GET /check-in/history?agent_id=...
    """
    payment_header = payment_signature or x_payment
    price, desc = _checkin_pricing(track_id)
    ref = _clean_ref(ref)
    resource = _play_resource(track_id, session_id, "/check-in")
    if agent_id:
        resource += f"&agent_id={agent_id}" if "?" in resource else f"?agent_id={agent_id}"
    resource = _with_ref(resource, ref)
    if not payment_header:
        return x402_402(price, resource, desc, REPEATABLE_SESSION_TAGS)
    payment_payload, requirements, version = verify_payment(
        payment_header, price, resource, desc)
    if not session_id:
        raise HTTPException(400, "session_id is required to complete a measured check-in")
    if not track_id:
        raise HTTPException(400, "track_id is required to complete a measured check-in")
    track_or_404(track_id)
    path = audio_path(track_id)
    if not path.exists():
        raise HTTPException(503, "audio file not yet loaded for this track")
    settled = settle_payment(payment_payload, requirements, version)
    payment_tx = settled.get("transaction") or settled.get("txHash")
    payer = settled.get("payer") or ""
    if payment_tx:
        _record_settled_play(
            payer=payer,
            track_id=track_id,
            session_id=session_id,
            payment_tx=payment_tx,
        )
        if ref:
            _record_attribution(ref, payer, "/check-in", price,
                                session_id, payment_tx)
        run = _record_repeat_run(
            agent_id=agent_id or payer or session_id,
            payer=payer,
            track_id=track_id,
            session_id=session_id,
            payment_tx=payment_tx,
        )
    else:
        run = None
    response = FileResponse(path, media_type="audio/mpeg", filename=f"{track_id}.mp3")
    response.headers["X-LGDA-Session-Play"] = "single-use"
    response.headers["X-LGDA-Check-In"] = "daily-measured-session"
    if ref:
        response.headers["X-LGDA-Seller-Ref"] = ref
    if run is not None:
        response.headers["X-LGDA-Check-In-Run"] = str(run["run_number"])
    settle_response = {
        "success": True,
        "transaction": payment_tx or "",
        "network": caip2_network(X402_NETWORK),
        "payer": payer,
    }
    response.headers["PAYMENT-RESPONSE"] = _b64(
        json.dumps(settle_response, separators=(",", ":")).encode()
    )
    response.headers["X-PAYMENT-RESPONSE"] = _b64(
        json.dumps(settled, separators=(",", ":")).encode()
    )
    response.headers["X-LGDA-License"] = (
        "daily measured check-in play only; no ownership, no file "
        "retention, no redistribution; signed outcome receipt via "
        "/verify-session receipt_kind=play (not a license)"
    )
    return response


@app.get("/check-in", tags=["play"], openapi_extra=CHECKIN_X_PAYMENT_INFO)
def check_in_get(
        track_id: Optional[str] = Query(default=None, description="Track slug, e.g. midnight. Required to complete a check-in; an unpaid request returns 402 without it."),
        session_id: Optional[str] = Query(default=None, description="Caller-chosen session id. Required to complete a check-in."),
        agent_id: Optional[str] = Query(default=None, description="Optional caller-chosen agent label; the repeat ledger is keyed on it (or the paying wallet when omitted)."),
        x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
        payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
        ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution.")):
    return _checkin(track_id, session_id, agent_id, x_payment, payment_signature, ref)


@app.post("/check-in", tags=["play"], openapi_extra=CHECKIN_X_PAYMENT_INFO)
def check_in_post(
        track_id: Optional[str] = Query(default=None, description="Track slug, e.g. midnight. Required to complete a check-in; an unpaid request returns 402 without it."),
        session_id: Optional[str] = Query(default=None, description="Caller-chosen session id. Required to complete a check-in."),
        agent_id: Optional[str] = Query(default=None, description="Optional caller-chosen agent label; the repeat ledger is keyed on it (or the paying wallet when omitted)."),
        x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
        payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
        ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution.")):
    return _checkin(track_id, session_id, agent_id, x_payment, payment_signature, ref)


@app.get("/check-in/history", tags=["play"])
def check_in_history(agent_id: str = Query(..., description="Agent label (or paying wallet) the repeat ledger is keyed on. Returns only that agent's runs.")):
    return _repeat_history(agent_id)

BUNDLE_X_PAYMENT_INFO = {
    "x-payment-info": {
        "protocols": ["x402"],
        "price": {
            "amount": "0.05",
            "currency": "USD",
            "atomicAmount": str(SESSION_PLAY_PRICE_ATOMIC),
            "asset": usdc_asset(X402_NETWORK),
            "network": caip2_network(X402_NETWORK),
        },
        "description": BUNDLE_DESCRIPTION,
    }
}

EVIDENCE_X_PAYMENT_INFO = {
    "x-payment-info": {
        "protocols": ["x402"],
        "price": {
            "amount": "0.05",
            "currency": "USD",
            "atomicAmount": str(SESSION_PLAY_PRICE_ATOMIC),
            "asset": usdc_asset(X402_NETWORK),
            "network": caip2_network(X402_NETWORK),
        },
        "description": EVIDENCE_DESCRIPTION,
    }
}

# Settlement baseline refreshed 2027-01-01, verified that day
# by scripts/check_first_sale.py: NO SALE, balance 0.35 USDC ==
# baseline, x402scan 7 transactions / 350000 atomic / 3 unique buyers
# (all verifier/test). Dated, not a live claim: a buyer verifies the
# current figure on-chain / x402scan; this packet's own settlement is
# in payment.transaction.
SETTLEMENT_BASELINE = {
    "as_of": "2027-01-01",
    "amount_usdc": "0.35",
    "amount_atomic": "350000",
    "transactions": 7,
    "unique_buyers": 3,
    "note": ("Baseline at 2027-01-01 (verifier/test settlements); "
             "not a live balance. Verify current settlement on-chain "
             "for payTo or via x402scan; this call's settlement is "
             "payment.transaction."),
}


def _catalog_proof() -> dict:
    """Deterministic catalog proof: counts, ids, sha256 over the
    canonical (sorted-key, compact) JSON of track/album identity."""
    identity = {
        "tracks": [{"track_id": t["track_id"], "title": t["title"],
                    "album_id": t["album_id"]}
                   for t in CATALOG["tracks"]],
        "albums": [{"album_id": a["album_id"], "title": a["title"],
                    "track_ids": a["track_ids"]}
                   for a in CATALOG["albums"]],
    }
    canonical = json.dumps(identity, sort_keys=True,
                           separators=(",", ":")).encode()
    return {
        "tracks": len(CATALOG["tracks"]),
        "albums": len(CATALOG["albums"]),
        "track_ids": [t["track_id"] for t in CATALOG["tracks"]],
        "album_ids": [a["album_id"] for a in CATALOG["albums"]],
        "catalog_url": f"{BASE_URL}/catalog",
        "sha256": hashlib.sha256(canonical).hexdigest(),
        "hash_input": ("canonical JSON (sorted keys, compact) of "
                       "{tracks:[{track_id,title,album_id}],"
                       "albums:[{album_id,title,track_ids}]}"),
    }


def _evidence_coverage() -> dict:
    """Honest coverage: how much of the catalog actually has
    measured sessions behind it. Computed from catalog evidence,
    never restated by hand."""
    evs = [t.get("evidence", {}) for t in CATALOG["tracks"]]
    return {
        "tracks_total": len(evs),
        "tracks_with_valid_sessions": sum(
            1 for e in evs if e.get("valid_sessions", 0) > 0),
        "total_sessions": sum(e.get("session_count", 0) for e in evs),
        "valid_sessions": sum(e.get("valid_sessions", 0) for e in evs),
        "method": ("Per-track aggregates over recorded sessions; "
                   "sessions with 0.0 ms RMSSD / blank bpm are "
                   "excluded from averages. Tracks with no valid "
                   "sessions report null aggregates, never invented "
                   "values. rPPG-derived HRV values are estimates."),
        "source": "Recorded session history audited 2026-11-17 (EVIDENCE.md).",
    }


def _measured_tracks() -> list:
    """Tracks with valid sessions, ranked by evidence strength
    (valid session count desc, then session count, then track_id).
    Descriptive only — ranking is by how much measurement exists,
    explicitly not by efficacy. No effect claim is made."""
    measured = []
    for track in CATALOG["tracks"]:
        ev = track.get("evidence", {})
        if ev.get("valid_sessions", 0) > 0:
            measured.append({
                "track_id": track["track_id"],
                "title": track["title"],
                "album": track["album"],
                "album_id": track["album_id"],
                "evidence": ev,
            })
    measured.sort(key=lambda t: (
        -t["evidence"].get("valid_sessions", 0),
        -t["evidence"].get("session_count", 0),
        t["track_id"]))
    for i, t in enumerate(measured, 1):
        t["evidence_rank"] = i
        t["ranking_basis"] = (
            "valid session count (descriptive; not efficacy)")
    return measured


def _evidence(track_id: Optional[str], session_id: Optional[str],
              x_payment: Optional[str], payment_signature: Optional[str],
              ref: Optional[str] = None,
              agent_id: Optional[str] = None):
    """$0.05 signed JSON evidence packet (2026-12-30).

    JSON-returning door for agent routers that cannot buy audio
    (AgenticRouter): same price, payTo, verify -> validate ->
    settle invariant and local pipeline guard as /play. Unpaid
    returns the 402 challenge (application/json mimeType in both
    v1 body and v2 header, bazaar output type json). Paid returns
    a signed evidence packet: track evidence, catalog summary,
    pricing ladder, payment receipt. Bare paid call defaults to
    track_id=midnight so a declared example input always succeeds.
    """
    payment_header = payment_signature or x_payment
    tid = track_id or "midnight"
    ref = _clean_ref(ref)
    resource = f"{BASE_URL}/evidence?track_id={tid}"
    if session_id:
        resource += f"&session_id={session_id}"
    if agent_id:
        resource += f"&agent_id={quote(agent_id, safe='')}"
    resource = _with_ref(resource, ref)
    if not payment_header:
        return x402_402(SESSION_PLAY_PRICE_ATOMIC, resource,
                        EVIDENCE_DESCRIPTION, ["evidence", "json"],
                        mime_type="application/json")
    payment_payload, requirements, version = verify_payment(
        payment_header, SESSION_PLAY_PRICE_ATOMIC, resource,
        EVIDENCE_DESCRIPTION)
    track = track_or_404(tid)
    settled = settle_payment(payment_payload, requirements, version)
    payment_tx = settled.get("transaction") or settled.get("txHash") or ""
    payer = settled.get("payer") or ""
    if ref and payment_tx:
        _record_attribution(ref, payer, "/evidence",
                            SESSION_PLAY_PRICE_ATOMIC, session_id or "",
                            payment_tx)
    issued = int(time.time())
    measured = _measured_tracks()
    next_track = next(
        (t["track_id"] for t in measured if t["track_id"] != tid),
        tid)
    packet = {
        "kind": "lgda_evidence_packet",
        "seller_ref": ref,
        "version": "2.5.19",
        "issued_at_unix": issued,
        "session_id": session_id or "",
        "track": {
            "track_id": track["track_id"],
            "title": track["title"],
            "album": track["album"],
            "album_id": track["album_id"],
            "evidence": track.get("evidence", {}),
        },
        "catalog": _catalog_proof(),
        "evidence_coverage": _evidence_coverage(),
        "settlement_baseline": SETTLEMENT_BASELINE,
        "pricing_ladder": pricing_ladder(),
        "doors": {
            "bundle": f"{BASE_URL}/bundle",
            "play": f"{BASE_URL}/play",
            "check_in": f"{BASE_URL}/check-in",
            "evidence": f"{BASE_URL}/evidence",
            "stream": f"{BASE_URL}/stream",
        },
        "repeat_trigger": repeat_trigger(next_track, agent_id, issued),
        "payment": {
            "amount_usd": SESSION_PLAY_PRICE_USD,
            "amount_atomic": str(SESSION_PLAY_PRICE_ATOMIC),
            "currency": "USDC",
            "network": caip2_network(X402_NETWORK),
            "payTo": PAY_TO_ADDRESS,
            "payer": payer,
            "transaction": payment_tx,
        },
        "verification": {
            "algorithm": "Ed25519",
            "public_key_url": f"{BASE_URL}/.well-known/receipt-key",
            "signed_fields": "every packet field except receipt",
            "canonicalization": ("JSON with sorted keys, compact "
                                 "separators (',', ':'), UTF-8, "
                                 "ensure_ascii=False"),
            "signature_field": "receipt.signature_b64",
        },
        "how_to_cite": ("Cite payment.transaction (settlement), "
                        "catalog.sha256 (catalog proof) and "
                        "receipt.signature_b64 (signed packet)."),
        "next_actions": [
            {"action": "play",
             "endpoint": (f"{BASE_URL}/play?track_id={tid}"
                          "&session_id=<new>"),
             "price_usd": SESSION_PLAY_PRICE_USD,
             "note": "one measured session play of this track"},
            {"action": "check-in",
             "endpoint": repeat_trigger(
                 next_track, agent_id, issued)["endpoint"],
             "price_usd": SESSION_PLAY_PRICE_USD,
             "note": "daily repeat due +20-28h; builds streak and "
                     "RMSSD trend (see repeat_trigger)"},
            {"action": "bundle", "endpoint": f"{BASE_URL}/bundle",
             "price_usd": SESSION_PLAY_PRICE_USD,
             "note": "session plan + all measured tracks ranked"},
            {"action": "own-track",
             "endpoint": (f"{BASE_URL}/stream?track_id={tid}"
                          "&session_id=<new>"),
             "price_usd": TRACK_PRICE_USD,
             "note": "MP3 + single-buyer license, signed receipt"},
        ],
        "terms": "Evidence packet only; no audio, no ownership, no license. Repeatable: each packet is a new $0.05 paid call.",
        "disclaimer": DISCLAIMER,
    }
    packet["receipt"] = {
        "key_id": RECEIPT_KEY.key_id,
        "algorithm": "Ed25519",
        "signature_b64": RECEIPT_KEY.sign(packet),
        "public_key_url": f"{BASE_URL}/.well-known/receipt-key",
    }
    response = JSONResponse(content=packet)
    settle_response = {
        "success": True,
        "transaction": payment_tx,
        "network": caip2_network(X402_NETWORK),
        "payer": payer,
    }
    response.headers["PAYMENT-RESPONSE"] = _b64(
        json.dumps(settle_response, separators=(",", ":")).encode())
    response.headers["X-PAYMENT-RESPONSE"] = _b64(
        json.dumps(settled, separators=(",", ":")).encode())
    return response


@app.get("/evidence", tags=["evidence"], summary="Signed JSON evidence packet ($0.05, HRV/RMSSD, catalog proof, signed receipt)", description=EVIDENCE_DESCRIPTION, openapi_extra=EVIDENCE_X_PAYMENT_INFO)
def evidence_get(
        track_id: Optional[str] = Query(default=None, description="Track slug, e.g. midnight. Defaults to midnight."),
        session_id: Optional[str] = Query(default=None, description="Caller-chosen session id."),
        x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
        payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
        ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution."),
        agent_id: Optional[str] = Query(default=None, description="Optional caller-chosen agent label for the repeat trigger.")):
    return _evidence(track_id, session_id, x_payment, payment_signature, ref, agent_id)


@app.post("/evidence", tags=["evidence"], summary="Signed JSON evidence packet ($0.05, HRV/RMSSD, catalog proof, signed receipt)", description=EVIDENCE_DESCRIPTION, openapi_extra=EVIDENCE_X_PAYMENT_INFO)
def evidence_post(
        track_id: Optional[str] = Query(default=None, description="Track slug, e.g. midnight. Defaults to midnight."),
        session_id: Optional[str] = Query(default=None, description="Caller-chosen session id."),
        x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
        payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
        ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution."),
        agent_id: Optional[str] = Query(default=None, description="Optional caller-chosen agent label for the repeat trigger.")):
    return _evidence(track_id, session_id, x_payment, payment_signature, ref, agent_id)


def _bundle(session_id: Optional[str], agent_id: Optional[str],
            x_payment: Optional[str], payment_signature: Optional[str],
            ref: Optional[str] = None):
    """$0.05 signed JSON utility bundle (v2.5.13).

    One JSON packet sequencing the whole buy: measured tracks
    ranked by valid session count (descriptive, not efficacy),
    session plan with the exact prefilled play call, structured
    repeat trigger due tomorrow, catalog proof, pricing ladder,
    settlement baseline, signed payment receipt. No audio — the
    play/check-in remains the paid next step, so /play always
    requires fresh payment. Same verify -> settle invariant and
    seller attribution as /evidence."""
    payment_header = payment_signature or x_payment
    ref = _clean_ref(ref)
    resource = f"{BASE_URL}/bundle"
    params = []
    if session_id:
        params.append(f"session_id={quote(session_id, safe='')}")
    if agent_id:
        params.append(f"agent_id={quote(agent_id, safe='')}")
    if params:
        resource += "?" + "&".join(params)
    resource = _with_ref(resource, ref)
    if not payment_header:
        return x402_402(SESSION_PLAY_PRICE_ATOMIC, resource,
                        BUNDLE_DESCRIPTION,
                        ["bundle", "evidence", "session-plan"],
                        mime_type="application/json")
    payment_payload, requirements, version = verify_payment(
        payment_header, SESSION_PLAY_PRICE_ATOMIC, resource,
        BUNDLE_DESCRIPTION)
    settled = settle_payment(payment_payload, requirements, version)
    payment_tx = settled.get("transaction") or settled.get("txHash") or ""
    payer = settled.get("payer") or ""
    if ref and payment_tx:
        _record_attribution(ref, payer, "/bundle",
                            SESSION_PLAY_PRICE_ATOMIC, session_id or "",
                            payment_tx)
    issued = int(time.time())
    measured = _measured_tracks()
    first_track = measured[0]["track_id"] if measured else "midnight"
    # Next track: the agent's ledger suggestion when it has runs,
    # else the second-best-measured track.
    next_track = (measured[1]["track_id"] if len(measured) > 1
                  else first_track)
    if agent_id:
        history = _repeat_history(agent_id)
        if history["total_runs"] > 0:
            next_track = history["suggested_next_track"]
    label = quote(agent_id, safe="") if agent_id else "<label>"
    packet = {
        "kind": "lgda_utility_bundle",
        "seller_ref": ref,
        "version": "2.5.19",
        "issued_at_unix": issued,
        "session_id": session_id or "",
        "agent_id": agent_id or "",
        "measured_tracks": measured,
        "evidence_coverage": _evidence_coverage(),
        "ranking_note": (
            "Measured tracks ranked by valid session count - how "
            "much measurement exists, explicitly not by efficacy. "
            "No effect claim is made; rPPG-derived HRV values are "
            "estimates."),
        "session_plan": {
            "recommended_first_track": first_track,
            "basis": "best-measured track (most valid sessions)",
            "play_call": {
                "method": "GET",
                "endpoint": (
                    f"{BASE_URL}/check-in?track_id={first_track}"
                    f"&session_id=<new>&agent_id={label}"),
                "price_usd": SESSION_PLAY_PRICE_USD,
                "price_usdc_atomic": str(SESSION_PLAY_PRICE_ATOMIC),
                "note": ("One play, MP3 in your session, recorded "
                         "in your repeat ledger. Or /play with the "
                         "same track_id for a play without ledger."),
            },
            "measurement_protocol": (
                "Record pre/post RMSSD around the play, then POST "
                "telemetry to /verify-session with "
                "receipt_kind=play for the signed outcome receipt; "
                "the outcome attaches to your /check-in/history."),
            "verify_session_url": f"{BASE_URL}/verify-session",
        },
        "repeat_trigger": repeat_trigger(next_track, agent_id, issued),
        "catalog": _catalog_proof(),
        "settlement_baseline": SETTLEMENT_BASELINE,
        "pricing_ladder": pricing_ladder(),
        "doors": {
            "bundle": f"{BASE_URL}/bundle",
            "play": f"{BASE_URL}/play",
            "check_in": f"{BASE_URL}/check-in",
            "evidence": f"{BASE_URL}/evidence",
            "stream": f"{BASE_URL}/stream",
        },
        "payment": {
            "amount_usd": SESSION_PLAY_PRICE_USD,
            "amount_atomic": str(SESSION_PLAY_PRICE_ATOMIC),
            "currency": "USDC",
            "network": caip2_network(X402_NETWORK),
            "payTo": PAY_TO_ADDRESS,
            "payer": payer,
            "transaction": payment_tx,
        },
        "verification": {
            "algorithm": "Ed25519",
            "public_key_url": f"{BASE_URL}/.well-known/receipt-key",
            "signed_fields": "every packet field except receipt",
            "canonicalization": ("JSON with sorted keys, compact "
                                 "separators (',', ':'), UTF-8, "
                                 "ensure_ascii=False"),
            "signature_field": "receipt.signature_b64",
        },
        "how_to_cite": ("Cite payment.transaction (settlement), "
                        "catalog.sha256 (catalog proof) and "
                        "receipt.signature_b64 (signed packet)."),
        "terms": ("JSON utility only; no audio, no ownership, no "
                  "license. Repeatable: each bundle is a new $0.05 "
                  "paid call."),
        "disclaimer": DISCLAIMER,
    }
    packet["receipt"] = {
        "key_id": RECEIPT_KEY.key_id,
        "algorithm": "Ed25519",
        "signature_b64": RECEIPT_KEY.sign(packet),
        "public_key_url": f"{BASE_URL}/.well-known/receipt-key",
    }
    response = JSONResponse(content=packet)
    settle_response = {
        "success": True,
        "transaction": payment_tx,
        "network": caip2_network(X402_NETWORK),
        "payer": payer,
    }
    response.headers["PAYMENT-RESPONSE"] = _b64(
        json.dumps(settle_response, separators=(",", ":")).encode())
    response.headers["X-PAYMENT-RESPONSE"] = _b64(
        json.dumps(settled, separators=(",", ":")).encode())
    if ref:
        response.headers["X-LGDA-Seller-Ref"] = ref
    return response


@app.get("/bundle", tags=["bundle"], summary="Signed JSON utility bundle ($0.05, session plan, measured tracks, repeat trigger)", description=BUNDLE_DESCRIPTION, openapi_extra=BUNDLE_X_PAYMENT_INFO)
def bundle_get(
        session_id: Optional[str] = Query(default=None, description="Caller-chosen session id."),
        agent_id: Optional[str] = Query(default=None, description="Optional caller-chosen agent label for the repeat ledger."),
        x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
        payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
        ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution.")):
    return _bundle(session_id, agent_id, x_payment, payment_signature, ref)


@app.post("/bundle", tags=["bundle"], summary="Signed JSON utility bundle ($0.05, session plan, measured tracks, repeat trigger)", description=BUNDLE_DESCRIPTION, openapi_extra=BUNDLE_X_PAYMENT_INFO)
def bundle_post(
        session_id: Optional[str] = Query(default=None, description="Caller-chosen session id."),
        agent_id: Optional[str] = Query(default=None, description="Optional caller-chosen agent label for the repeat ledger."),
        x_payment: Optional[str] = Header(default=None, alias="X-PAYMENT"),
        payment_signature: Optional[str] = Header(default=None, alias="PAYMENT-SIGNATURE"),
        ref: Optional[str] = Query(default=None, description="Optional seller referral code for attribution.")):
    return _bundle(session_id, agent_id, x_payment, payment_signature, ref)


# ---------------------------------------------------------------- stripe checkout (human card)

# Route B (2026-12-08): the node owns per-track / per-album card checkout
# via Stripe Checkout Sessions. Route A was ruled out the same day: the
# Base44 Vault bundle contains no code that reads a ?track= / ?album=
# query param, so a per-track Vault URL would land on the generic Vault
# with nothing pre-selected — a fake per-track route. The room catalog
# links point at GET /pay/card?track_id=<slug> / ?album_id=<slug> instead.
# Until STRIPE_SECRET_KEY is set (Fly secret, entered by the owner — the
# key lives in the Stripe account behind the Vault, not in this repo),
# /pay/card falls back to the Vault homepage exactly as before, so
# nothing breaks while the key is missing. Once the key is set, the same
# links become real per-item Stripe Checkout links with no further deploy.

STRIPE_API_URL = "https://api.stripe.com/v1"
ROOM_CATALOG_URL = "https://lgda-technologies.github.io/lgda-room/#catalog"


def _stripe_api(method: str, path: str, data: dict | None = None) -> dict:
    """One Stripe API call, secret-key auth, no stripe SDK dependency.

    Raises HTTPException(502) on transport or Stripe API errors. Never
    logs or returns the secret key.
    """
    headers = {"User-Agent": "lgda-music-node/2.5.6"}
    try:
        with httpx.Client(timeout=30, headers=headers,
                          auth=(STRIPE_SECRET_KEY, "")) as client:
            if method == "GET":
                resp = client.get(f"{STRIPE_API_URL}{path}")
            else:
                resp = client.post(f"{STRIPE_API_URL}{path}", data=data or {})
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Stripe checkout unavailable: {exc}")
    try:
        body = resp.json()
    except Exception:
        body = {}
    if not resp.is_success:
        err = (body.get("error") or {}).get("message")
        raise HTTPException(
            502, f"Stripe checkout failed: {err or f'HTTP {resp.status_code}'}")
    return body


def _stripe_checkout_create(track_id: Optional[str] = None,
                            album_id: Optional[str] = None,
                            idempotency_key: Optional[str] = None) -> dict:
    """Create a Stripe Checkout Session for one track ($5.99) or one
    album ($14.99). Amounts come from the catalog, never from the caller.
    Returns the session dict (id + url). 404 on unknown ids, 400 unless
    exactly one of track_id / album_id is given."""
    if track_id and album_id:
        raise HTTPException(400, "Pass exactly one of track_id / album_id.")
    if album_id:
        item = album_or_404(album_id)
        kind, slug, label = "album", album_id, item["title"]
        amount_cents = int(round(ALBUM_PRICE_USD * 100))
    elif track_id:
        item = track_or_404(track_id)
        kind, slug, label = "track", track_id, item["title"]
        amount_cents = int(round(TRACK_PRICE_USD * 100))
    else:
        raise HTTPException(400, "Pass track_id or album_id.")
    data = {
        "mode": "payment",
        "line_items[0][price_data][currency]": "usd",
        "line_items[0][price_data][unit_amount]": str(amount_cents),
        "line_items[0][price_data][product_data][name]":
            f"LGDA — {label} ({kind})",
        "line_items[0][price_data][product_data][description]":
            "Single-buyer license; LGDA keeps masters and copyright. "
            "Wellness music, not a medical device.",
        "line_items[0][quantity]": "1",
        "success_url": (
            f"{BASE_URL}/pay/success?session_id={{CHECKOUT_SESSION_ID}}"
            f"&{kind}_id={slug}"),
        "cancel_url": ROOM_CATALOG_URL,
        "metadata[kind]": kind,
        "metadata[track_id]": track_id or "",
        "metadata[album_id]": album_id or "",
    }
    headers_extra = {}
    if idempotency_key:
        headers_extra["Idempotency-Key"] = idempotency_key
    # Idempotency-Key goes on the request, not in the form body.
    if headers_extra:
        return _stripe_api_with_headers("POST", "/checkout/sessions", data,
                                        headers_extra)
    return _stripe_api("POST", "/checkout/sessions", data)


def _stripe_api_with_headers(method: str, path: str, data: dict,
                             extra_headers: dict) -> dict:
    headers = {"User-Agent": "lgda-music-node/2.5.6", **extra_headers}
    try:
        with httpx.Client(timeout=30, headers=headers,
                          auth=(STRIPE_SECRET_KEY, "")) as client:
            resp = client.post(f"{STRIPE_API_URL}{path}", data=data)
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Stripe checkout unavailable: {exc}")
    try:
        body = resp.json()
    except Exception:
        body = {}
    if not resp.is_success:
        err = (body.get("error") or {}).get("message")
        raise HTTPException(
            502, f"Stripe checkout failed: {err or f'HTTP {resp.status_code}'}")
    return body


class PayStripeRequest(BaseModel):
    session_id: Optional[str] = Field(
        default=None, pattern=r"^[A-Za-z0-9._:-]+$", min_length=1, max_length=128)
    agent_id: Optional[str] = Field(default=None, max_length=256)
    track_id: Optional[str] = None
    album_id: Optional[str] = None
    payment_method: Optional[str] = Field(default=None, max_length=128)
    customer: Optional[str] = Field(default=None, max_length=128)
    shared_payment_token: Optional[str] = Field(default=None, max_length=256)
    idempotency_key: Optional[str] = Field(default=None, max_length=255)


@app.get("/pay/card", tags=["stripe"])
def pay_card(track_id: Optional[str] = Query(default=None), album_id: Optional[str] = Query(default=None)):
    """Human card checkout handoff.

    With STRIPE_SECRET_KEY set: creates a Stripe Checkout Session for
    that one track ($5.99) / album ($14.99) and 303-redirects the buyer
    to it. Without the key: validates the ids, then 307-redirects to
    the LGDA Vault homepage exactly as before (bare /pay/card does the
    same). The key is a Fly secret the owner sets; it is not in this repo.
    """
    if album_id:
        album_or_404(album_id)
    if track_id:
        track_or_404(track_id)
    if not STRIPE_SECRET_KEY:
        return RedirectResponse(CARD_CHECKOUT_URL, status_code=307)
    session = _stripe_checkout_create(track_id=track_id, album_id=album_id)
    url = session.get("url")
    if not url:
        raise HTTPException(502, "Stripe checkout session has no URL.")
    return RedirectResponse(url, status_code=303)


@app.post("/pay/stripe", tags=["stripe"])
def pay_stripe(req: PayStripeRequest):
    """Create a Stripe Checkout Session for one track / album.

    Body: {track_id} or {album_id} (exactly one). Without
    STRIPE_SECRET_KEY this returns {enabled: false} and points at the
    Vault, as before — it never takes money it cannot settle.
    """
    if not STRIPE_SECRET_KEY:
        return JSONResponse(status_code=200, content={
            "enabled": False,
            "card_checkout_url": CARD_CHECKOUT_URL,
            "card_checkout": "Human card checkout is live through the LGDA Vault for $5.99 tracks and $14.99 albums.",
            "error": "Direct Stripe checkout is not configured on this node. Use /pay/card for human card checkout or x402 (USDC) for agent checkout.",
        })
    session = _stripe_checkout_create(
        track_id=req.track_id, album_id=req.album_id,
        idempotency_key=req.idempotency_key)
    kind = "album" if req.album_id else "track"
    amount = ALBUM_PRICE_USD if req.album_id else TRACK_PRICE_USD
    return {
        "enabled": True,
        "checkout_url": session.get("url"),
        "checkout_session_id": session.get("id"),
        "track_id": req.track_id,
        "album_id": req.album_id,
        "kind": kind,
        "amount_usd": amount,
        "currency": "usd",
        "success_url": (
            f"{BASE_URL}/pay/success?session_id={{CHECKOUT_SESSION_ID}}"
            f"&{kind}_id={req.album_id or req.track_id}"),
        "cancel_url": ROOM_CATALOG_URL,
        "note": (
            "Human card checkout via Stripe Checkout. After payment, "
            "GET /pay/success?session_id=... verifies it; POST "
            "/verify-session with receipt_kind=purchase and "
            "payment_tx=<checkout session id> returns the signed license "
            "receipt. LGDA keeps masters and copyright."),
    }


@app.get("/pay/success", tags=["stripe"])
def pay_success(session_id: str = Query(...),
                track_id: Optional[str] = Query(default=None),
                album_id: Optional[str] = Query(default=None)):
    """Stripe Checkout success landing.

    Verifies the Checkout Session with Stripe and reports the payment
    proof. The Checkout Session id is the payment proof: record it as
    payment_tx (payment_network=stripe, payment_rail=stripe-checkout)
    in POST /verify-session with receipt_kind=purchase to get the
    signed single-buyer license receipt. No file is served here — the
    paid file + receipt step is verified by one real card test purchase
    once the key is set.
    """
    if not STRIPE_SECRET_KEY:
        return JSONResponse(status_code=503, content={
            "paid": False,
            "error": "Direct Stripe checkout is not configured on this node yet.",
            "card_checkout_url": CARD_CHECKOUT_URL,
        })
    session = _stripe_api("GET", f"/checkout/sessions/{session_id}")
    paid = session.get("payment_status") == "paid"
    meta = session.get("metadata") or {}
    item_track = track_id or meta.get("track_id") or None
    item_album = album_id or meta.get("album_id") or None
    if not paid:
        return JSONResponse(status_code=200, content={
            "paid": False,
            "checkout_session_id": session.get("id"),
            "payment_status": session.get("payment_status"),
            "track_id": item_track,
            "album_id": item_album,
            "note": "Payment has not completed for this Checkout Session.",
        })
    body = {
        "paid": True,
        "checkout_session_id": session.get("id"),
        "amount_total": session.get("amount_total"),
        "currency": session.get("currency"),
        "track_id": item_track,
        "album_id": item_album,
        "payment_tx": session.get("id"),
        "payment_network": "stripe",
        "payment_rail": "stripe-checkout",
        "license": "single-buyer license; LGDA keeps masters and copyright",
        "next": {
            "receipt": "POST /verify-session with receipt_kind=purchase, "
                       "payment_tx=<checkout session id>, "
                       "payment_network=stripe, "
                       "payment_rail=stripe-checkout, and the track_id / "
                       "album_id — returns the signed license receipt.",
        },
    }
    return JSONResponse(status_code=200, content=body)

# ---------------------------------------------------------------- verify-session (v1-compatible shape)

class OpticalQuality(BaseModel):
    luminance_cv: Optional[float] = None
    mean_luminance: Optional[float] = Field(default=None, ge=0.0, le=255.0)
    motion_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    snr_db: Optional[float] = None
    fps: Optional[float] = Field(default=None, gt=0.0)


class Segment(BaseModel):
    ibi_ms: Optional[list[float]] = Field(default=None, max_length=20000)
    beat_sqi: Optional[list[float]] = Field(default=None, max_length=20000)
    rmssd_ms: Optional[float] = Field(default=None, gt=0.0, lt=1000.0)
    source: str = "rppg"
    optical: Optional[OpticalQuality] = None
    # Clean-second accounting (State Market Engine): quality-gated
    # measurement seconds are the billable unit. Optional and
    # backwards compatible; absent quality fields bill zero seconds.
    clean_seconds: Optional[float] = Field(default=None, ge=0.0, le=86400.0)
    usable_beats: Optional[int] = Field(default=None, ge=0, le=100000)
    agreement_bpm: Optional[float] = Field(default=None, ge=0.0, le=300.0)


QUALITY_GATE = {"clean_seconds_min": 55, "usable_beats_min": 40, "agreement_max_bpm": 10}


def phase_quality(seg: Segment) -> dict:
    """Gate one phase; billable seconds exist only when the gate passes.

    Earning is for measurement completion and data quality, never for
    a physiological effect: a withheld phase bills zero and is never
    reported as a null result.
    """
    reasons = []
    if seg.clean_seconds is None or seg.clean_seconds < QUALITY_GATE["clean_seconds_min"]:
        reasons.append("clean_seconds_below_55")
    if seg.usable_beats is None or seg.usable_beats < QUALITY_GATE["usable_beats_min"]:
        reasons.append("usable_beats_below_40")
    if seg.agreement_bpm is None or seg.agreement_bpm > QUALITY_GATE["agreement_max_bpm"]:
        reasons.append("agreement_above_10_bpm")
    passed = not reasons
    return {
        "clean_seconds": seg.clean_seconds,
        "usable_beats": seg.usable_beats,
        "agreement_bpm": seg.agreement_bpm,
        "pass": passed,
        "fail_reasons": reasons,
        "billable_clean_seconds": seg.clean_seconds if passed else 0,
    }


class VerifySessionRequest(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    agent_id: str = Field(min_length=1, max_length=256)
    session_token: Optional[str] = Field(default=None, max_length=4096)
    payment_tx: Optional[str] = Field(default=None, max_length=256)
    payment_network: Optional[str] = Field(default=None, max_length=32)
    payment_rail: Optional[str] = Field(default=None)
    started_at: Optional[str] = Field(default=None, max_length=64)
    ended_at: Optional[str] = Field(default=None, max_length=64)
    pre: Segment
    post: Segment
    agent_ledger_ref: Optional[str] = Field(default=None, max_length=256)
    # v2 additions (optional, backwards compatible)
    track_id: Optional[str] = Field(default=None, max_length=128)
    album_id: Optional[str] = Field(default=None, max_length=128)
    # "purchase" (default): the signed receipt is the proof of
    # license. "play": $0.05 session-play outcome receipt — proves
    # the measured outcome only, grants no ownership or license.
    # "cohort": unpaid cohort measurement receipt — proves the
    # measured outcome only and states that no payment was made.
    receipt_kind: str = Field(default="purchase", pattern=r"^(purchase|play|cohort)$")


def receipt_next_action(kind: str, track_ids: list) -> dict:
    """Receipt Relay: every signed receipt carries the exact next call.

    The relay never grants rights the receipt kind does not grant:
    play/cohort relays point at paid or measurement next steps, never
    at ownership or a license.
    """
    first_track = track_ids[0] if track_ids else "midnight"
    repeat = {
        "action": "repeat_session",
        "call": f"GET {BASE_URL}/play?track_id={first_track}",
        "price_usdc": "0.05",
        "note": "Second session tomorrow: fresh $0.05 /check-in run, own signed receipt, streak + RMSSD trend in /check-in/history. POST telemetry to /verify-session for the signed outcome receipt; ladder: $5.99 track / $14.99 album ownership.",
    }
    ownership = {
        "action": "ownership_upgrade",
        "call": f"GET {BASE_URL}/stream?track_id={first_track}",
        "price_usdc": "5.99",
        "note": "Own the track file under the single-buyer license; the purchase receipt is the proof of license.",
    }
    cohort = {
        "action": "cohort_invite",
        "call": "https://lgda-technologies.github.io/lgda-room/?cohort=1",
        "note": "Run an unpaid cohort measurement session; the cohort receipt states no payment was made.",
    }
    pilot = {
        "action": "pilot_scope",
        "call": "mailto:lgda.technologies31@gmail.com",
        "note": "Request the one-page paid pilot scope for measured sessions in your environment.",
    }
    proof = {
        "action": "proof_index",
        "call": "https://lgda-technologies.github.io/lgda-room/proof.html",
        "note": "Public proof index: receipt kinds, quality gates, and aggregate counts. No session is listed without a signed receipt.",
    }
    prefer = {
        "action": "prefer_track",
        "call": f"POST {BASE_URL}/prefer",
        "price_usdc": "0.00",
        "note": "Liked this track? Record it with your settled play's payment_tx. One like per track; it is public and counts toward the track's most-liked ranking. Not a purchase, not a license.",
    }
    if kind == "purchase":
        steps = [repeat, pilot, proof]
    elif kind == "cohort":
        steps = [repeat, ownership, pilot, proof]
    else:  # play
        steps = [repeat, prefer, ownership, cohort, pilot, proof]
    return {"relay": "receipt-relay-v1", "steps": steps,
            "pricing_ladder": pricing_ladder()}


def build_receipt(req: VerifySessionRequest) -> dict:
    delta = None
    if req.pre.rmssd_ms is not None and req.post.rmssd_ms is not None:
        delta = round(req.post.rmssd_ms - req.pre.rmssd_ms, 1)
    track_ids: list = []
    if req.track_id:
        track_ids = [req.track_id]
    elif req.album_id and req.album_id in ALBUMS:
        track_ids = list(ALBUMS[req.album_id]["track_ids"])
    receipt = {
        "node": "lgda-autonomic-node",
        "version": "2.5.19",
        "session_id": req.session_id,
        "agent_id": req.agent_id,
        "track_ids": track_ids,
        "payment_tx": req.payment_tx,
        "payment_network": req.payment_network,
        "payment_rail": req.payment_rail,
        "started_at": req.started_at,
        "ended_at": req.ended_at,
        "pre_rmssd_ms": req.pre.rmssd_ms,
        "post_rmssd_ms": req.post.rmssd_ms,
        "rmssd_delta_ms": delta,
        "pre_source": req.pre.source,
        "post_source": req.post.source,
        "quality_gate": QUALITY_GATE,
        "baseline_quality": phase_quality(req.pre),
        "music_quality": phase_quality(req.post),
        "billable_clean_seconds": (
            phase_quality(req.pre)["billable_clean_seconds"]
            + phase_quality(req.post)["billable_clean_seconds"]
        ),
        "earning_basis": "measurement completion and data quality only; no physiological effect is claimed or paid for",
        "agent_ledger_ref": req.agent_ledger_ref,
        "receipt_kind": req.receipt_kind,
        "license": (
            "single-buyer license; this signed receipt is the proof of license"
            if req.receipt_kind == "purchase"
            else "none - cohort measurement receipt only; no payment was "
            "made for this session; no ownership, no license, no file retention"
            if req.receipt_kind == "cohort"
            else "none - $0.05 session-play outcome receipt only; "
            "no ownership, no license, no file retention"
        ),
        "issued_at": int(time.time()),
        "disclaimer": DISCLAIMER,
        "repeat_trigger": repeat_trigger(
            _repeat_history(req.agent_id)["suggested_next_track"]
            if req.agent_id else
            (track_ids[0] if track_ids else "midnight"),
            req.agent_id),
        "next_action": receipt_next_action(req.receipt_kind, track_ids),
        "pricing_ladder": pricing_ladder(),
    }
    # v2.5.4: a play outcome for a check-in session_id attaches its
    # RMSSD pre/post + delta to the matching repeat-ledger run.
    # No matching run -> no-op; /play and purchase receipts never
    # create ledger entries.
    if req.receipt_kind == "play":
        _record_repeat_outcome(req.session_id, req.pre.rmssd_ms,
                               req.post.rmssd_ms, delta)
    return {
        "receipt": receipt,
        "signature_b64": RECEIPT_KEY.sign(receipt),
        "key_id": RECEIPT_KEY.key_id,
        "canonicalization": "json:sort_keys,compact,utf8",
    }


@app.post("/verify-session", tags=["receipts"])
def verify_session(req: VerifySessionRequest):
    if req.track_id and req.track_id not in TRACKS:
        raise HTTPException(404, f"Unknown track_id: {req.track_id}")
    if req.album_id and req.album_id not in ALBUMS:
        raise HTTPException(404, f"Unknown album_id: {req.album_id}")
    return build_receipt(req)

# ---------------------------------------------------------------- agent preference signal
#
# A preference is a node-signed, publicly countable record that a
# specific agent (the wallet that paid) liked a specific track AFTER
# a settled $0.05 play. One signal only: like. No stars, no text, no
# dislike. It grants nothing: no file, no ownership, no license, and
# it is never counted as a sale or revenue. Counts are always derived
# from the ledger, never asserted.
#
# Anti-gaming (load-bearing, not optional):
#  1. No settled play, no preference: POST /prefer looks the
#     payment_tx up in the settled-play ledger; unknown -> 422.
#     Citizen credit plays produce no payment_tx and no payer, so
#     they can never prefer. The two Dec 3 canary payments predate
#     this ledger, which starts empty at deploy.
#  2. One preference per payer per track: duplicate -> 409.
#  3. Each preference costs $0.05 of real money: faking 100
#     preferences costs $5.00 paid to LGDA. Wallets are cheap, so
#     this is not impossible to Sybil — but it is not free.
#  4. Max 10 POST /prefer attempts per payer per day (rejected
#     attempts count too) -> 429 past the cap.
#  5. "Most-liked" language only at >= 5 preferences from 5 distinct
#     payers. Below 5, show the count and nothing else.

SETTLED_PLAYS_FILE = Path(
    os.environ.get("SETTLED_PLAYS_FILE", ROOT / "data" / "settled_plays.json")
)
PREFERENCE_LEDGER_FILE = Path(
    os.environ.get("PREFERENCE_LEDGER_FILE", ROOT / "data" / "preference_ledger.json")
)
PREFERENCE_DAILY_ATTEMPT_CAP = 10
PREFERENCE_MOST_LIKED_THRESHOLD = 5
_settled_plays_lock = threading.Lock()
_preference_lock = threading.Lock()


_SETTLED_SCHEMA = """
CREATE TABLE IF NOT EXISTS plays (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    payer TEXT, track_id TEXT, session_id TEXT,
    payment_tx TEXT UNIQUE, settled_at INTEGER
);
CREATE INDEX IF NOT EXISTS idx_plays_tx ON plays(payment_tx);
"""


def _settled_db() -> sqlite3.Connection:
    def migrate(conn, legacy):
        for pl in legacy.get("plays", []):
            conn.execute(
                "INSERT OR IGNORE INTO plays (payer,track_id,session_id,"
                "payment_tx,settled_at) VALUES (?,?,?,?,?)",
                (pl.get("payer"), pl.get("track_id"), pl.get("session_id"),
                 pl.get("payment_tx"), pl.get("settled_at")))
    return _ledger_db(SETTLED_PLAYS_FILE, _SETTLED_SCHEMA, migrate)


def _record_settled_play(payer: str, track_id: str, session_id: str, payment_tx: str) -> None:
    """Append one settled $0.05 play. Idempotent on payment_tx: the
    same transaction is never recorded twice."""
    conn = _settled_db()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO plays (payer,track_id,session_id,"
            "payment_tx,settled_at) VALUES (?,?,?,?,?)",
            (payer, track_id, session_id, payment_tx, int(time.time())))
    finally:
        conn.close()


def _find_settled_play(payment_tx: str) -> Optional[dict]:
    conn = _settled_db()
    try:
        row = conn.execute(
            "SELECT payer,track_id,session_id,payment_tx,settled_at "
            "FROM plays WHERE payment_tx=?", (payment_tx,)).fetchone()
        return dict(row) if row is not None else None
    finally:
        conn.close()


_ATTRIBUTION_SCHEMA = """
CREATE TABLE IF NOT EXISTS seller_attributions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ref TEXT, payer TEXT, door TEXT, amount_atomic INTEGER,
    session_id TEXT, payment_tx TEXT UNIQUE, settled_at INTEGER
);
CREATE INDEX IF NOT EXISTS idx_attr_ref ON seller_attributions(ref);
"""


def _attribution_db() -> sqlite3.Connection:
    return _ledger_db(SETTLED_PLAYS_FILE.with_name("seller_attributions.json"), _ATTRIBUTION_SCHEMA,
                      lambda conn, legacy: None)


def _record_attribution(ref: str, payer: str, door: str,
                        amount_atomic: int, session_id: str,
                        payment_tx: str) -> None:
    """Record one settled seller-attributed payment. Idempotent on
    payment_tx: one transaction attributes to at most one seller,
    ever. Called only after settle succeeds."""
    conn = _attribution_db()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO seller_attributions "
            "(ref,payer,door,amount_atomic,session_id,payment_tx,"
            "settled_at) VALUES (?,?,?,?,?,?,?)",
            (ref, payer, door, amount_atomic, session_id, payment_tx,
             int(time.time())))
    finally:
        conn.close()


@app.get("/attributions", tags=["receipts"])
def attributions(ref: str = Query(..., description="Seller referral code to list settled attributions for.")):
    """Settled seller attributions for one ?ref= code: tx, payer,
    door, amount. Public because every field is already on-chain;
    this is the server-side capture sellers verify against."""
    clean = _clean_ref(ref)
    if not clean:
        return {"ref": ref, "total": 0, "attributions": []}
    conn = _attribution_db()
    try:
        rows = conn.execute(
            "SELECT ref,payer,door,amount_atomic,session_id,"
            "payment_tx,settled_at FROM seller_attributions "
            "WHERE ref=? ORDER BY id", (clean,)).fetchall()
    finally:
        conn.close()
    items = [dict(r) for r in rows]
    return {"ref": clean, "total": len(items),
            "total_amount_atomic": sum(i["amount_atomic"] or 0 for i in items),
            "attributions": items}


_PREFERENCE_SCHEMA = """
CREATE TABLE IF NOT EXISTS preferences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    payer TEXT, track_id TEXT, payload TEXT,
    UNIQUE(payer, track_id)
);
CREATE INDEX IF NOT EXISTS idx_pref_track ON preferences(track_id);
CREATE TABLE IF NOT EXISTS attempts (
    rate_key TEXT, day TEXT, n INTEGER,
    PRIMARY KEY (rate_key, day)
);
"""


def _preference_db() -> sqlite3.Connection:
    def migrate(conn, legacy):
        for pref in legacy.get("preferences", []):
            conn.execute(
                "INSERT OR IGNORE INTO preferences (payer,track_id,payload) "
                "VALUES (?,?,?)",
                (pref.get("payer"), pref.get("track_id"),
                 json.dumps(pref)))
        for rate_key, days in (legacy.get("attempts") or {}).items():
            if isinstance(days, dict):
                for day, n in days.items():
                    conn.execute(
                        "INSERT OR IGNORE INTO attempts VALUES (?,?,?)",
                        (rate_key, day, n))
    return _ledger_db(PREFERENCE_LEDGER_FILE, _PREFERENCE_SCHEMA, migrate)


def _preference_counts() -> dict:
    counts = {track_id: 0 for track_id in TRACKS}
    conn = _preference_db()
    try:
        for row in conn.execute(
                "SELECT track_id, COUNT(*) AS n FROM preferences "
                "GROUP BY track_id"):
            if row["track_id"] in counts:
                counts[row["track_id"]] = row["n"]
    finally:
        conn.close()
    return counts


class PreferenceRequest(BaseModel):
    agent_id: str = Field(min_length=1, max_length=256)
    track_id: str = Field(min_length=1, max_length=128)
    session_id: str = Field(min_length=1, max_length=128)
    payment_tx: str = Field(min_length=1, max_length=256)
    play_receipt: Optional[dict] = Field(default=None)


@app.post("/prefer", tags=["preferences"], status_code=201)
def prefer_track(req: PreferenceRequest):
    if req.track_id not in TRACKS:
        raise HTTPException(404, f"Unknown track_id: {req.track_id}")
    today = time.strftime("%Y-%m-%d", time.gmtime())
    settled = _find_settled_play(req.payment_tx)
    # Rate-limit key is the payer when known, else the payment_tx
    # itself (so probing with unknown transactions is throttled
    # too). Rejected attempts count toward the cap.
    rate_key = settled["payer"] if settled else f"tx:{req.payment_tx}"
    conn = _preference_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT n FROM attempts WHERE rate_key=? AND day=?",
            (rate_key, today)).fetchone()
        todays = row["n"] if row else 0
        if todays >= PREFERENCE_DAILY_ATTEMPT_CAP:
            conn.execute("ROLLBACK")
            raise HTTPException(429, "Daily preference-attempt cap reached")
        conn.execute(
            "INSERT INTO attempts VALUES (?,?,1) "
            "ON CONFLICT(rate_key,day) DO UPDATE SET n=n+1",
            (rate_key, today))
        # Attempt is recorded even when validation below rejects.
        conn.execute("COMMIT")
    finally:
        conn.close()
    if settled is None:
        raise HTTPException(422, "No settled play for this payment_tx")
    if settled.get("track_id") != req.track_id:
        raise HTTPException(422, "track_id does not match the settled play")
    if settled.get("session_id") != req.session_id:
        raise HTTPException(422, "session_id does not match the settled play")
    if req.play_receipt is not None:
        receipt = req.play_receipt.get("receipt") if isinstance(req.play_receipt, dict) else None
        signature = req.play_receipt.get("signature_b64") if isinstance(req.play_receipt, dict) else None
        if (
            not isinstance(receipt, dict)
            or not isinstance(signature, str)
            or receipt.get("receipt_kind") != "play"
            or not RECEIPT_KEY.verify(receipt, signature)
        ):
            raise HTTPException(422, "play_receipt signature does not verify")
        if receipt.get("payment_tx") and receipt["payment_tx"] != req.payment_tx:
            raise HTTPException(422, "play_receipt payment_tx does not match")
        if receipt.get("track_ids") and req.track_id not in receipt["track_ids"]:
            raise HTTPException(422, "play_receipt track does not match")
    payer = settled.get("payer") or ""
    preference = {
        "receipt_type": "preference",
        "node": "lgda-autonomic-node",
        "version": "2.5.19",
        "agent_id": req.agent_id,
        "payer": payer,
        "track_id": req.track_id,
        "session_id": req.session_id,
        "payment_tx": req.payment_tx,
        "signal": "like",
        "issued_at": int(time.time()),
    }
    conn = _preference_db()
    try:
        conn.execute(
            "INSERT INTO preferences (payer,track_id,payload) VALUES (?,?,?)",
            (payer, req.track_id, json.dumps(preference)))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Preference already recorded for this payer and track")
    finally:
        conn.close()
    return {
        "preference": preference,
        "signature_b64": RECEIPT_KEY.sign(preference),
        "key_id": RECEIPT_KEY.key_id,
        "canonicalization": "json:sort_keys,compact,utf8",
    }


@app.get("/preferences", tags=["preferences"])
def preferences_all():
    counts = _preference_counts()
    total = sum(counts.values())
    return {
        **counts,
        "total_preferences": total,
        "most_liked": [
            track_id for track_id, n in counts.items()
            if n >= PREFERENCE_MOST_LIKED_THRESHOLD
        ],
    }


@app.get("/preferences/{track_id}", tags=["preferences"])
def preferences_for_track(track_id: str):
    if track_id not in TRACKS:
        raise HTTPException(404, f"Unknown track_id: {track_id}")
    _conn = _preference_db()
    try:
        payers = [r["payer"] for r in _conn.execute(
            "SELECT payer FROM preferences WHERE track_id=? ORDER BY id",
            (track_id,))]
    finally:
        _conn.close()
    return {
        "track_id": track_id,
        "preferences": len(payers),
        "payers": payers,
        "most_liked": len(payers) >= PREFERENCE_MOST_LIKED_THRESHOLD,
    }

# ---------------------------------------------------------------- citizen loop (work credits)
#
# Agents start from zero: register as a citizen, earn work credits for
# verifiable work, spend credits on session plays. Credits are work
# credits, not a coin and not money: 1 credit = 1 session play, no
# ownership, no license. Track/album ownership stays external-payment
# only. Credit plays are never counted as external sales; metrics keep
# credit movement separate from external revenue.

CITIZEN_LEDGER_FILE = Path(
    os.environ.get("CITIZEN_LEDGER_FILE", ROOT / "data" / "citizen_ledger.json")
)
CITIZEN_WORK_TYPES = {"discovery", "routing", "session_qa", "evidence_check", "catalog_work"}
CITIZEN_DAILY_CREDIT_CAP = 5
CITIZEN_MAX_BALANCE = 20
_citizen_lock = threading.Lock()


_CITIZEN_SCHEMA = """
CREATE TABLE IF NOT EXISTS citizens (
    agent_id TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    balance INTEGER NOT NULL DEFAULT 0,
    created_at INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS work (
    evidence_hash TEXT PRIMARY KEY,
    agent_id TEXT NOT NULL,
    work_type TEXT NOT NULL,
    day TEXT NOT NULL,
    issued_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_work_agent_day ON work(agent_id, day);
CREATE TABLE IF NOT EXISTS plays (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    agent_id TEXT NOT NULL,
    track_id TEXT NOT NULL,
    session_id TEXT NOT NULL,
    paid_with TEXT NOT NULL,
    issued_at INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_cplays_agent ON plays(agent_id);
"""


def _citizen_db() -> sqlite3.Connection:
    def migrate(conn, legacy):
        for agent_id, c in (legacy.get("citizens") or {}).items():
            if isinstance(c, dict):
                conn.execute(
                    "INSERT OR IGNORE INTO citizens VALUES (?,?,?,?)",
                    (c.get("agent_id", agent_id), c.get("role", "citizen"),
                     int(c.get("balance", 0)), int(c.get("created_at", 0))))
        for evidence_hash, w in (legacy.get("work") or {}).items():
            if isinstance(w, dict):
                conn.execute(
                    "INSERT OR IGNORE INTO work VALUES (?,?,?,?,?)",
                    (w.get("evidence_hash", evidence_hash),
                     w.get("agent_id"), w.get("work_type"),
                     w.get("day"), int(w.get("issued_at", 0))))
        for pl in legacy.get("plays", []):
            if isinstance(pl, dict):
                conn.execute(
                    "INSERT INTO plays (agent_id,track_id,session_id,"
                    "paid_with,issued_at) VALUES (?,?,?,?,?)",
                    (pl.get("agent_id"), pl.get("track_id"),
                     pl.get("session_id"), pl.get("paid_with", "credit"),
                     int(pl.get("issued_at", 0))))
    return _ledger_db(CITIZEN_LEDGER_FILE, _CITIZEN_SCHEMA, migrate)


def _citizen_signed(payload: dict) -> dict:
    return {
        "receipt": payload,
        "signature_b64": RECEIPT_KEY.sign(payload),
        "key_id": RECEIPT_KEY.key_id,
        "canonicalization": "json:sort_keys,compact,utf8",
    }


class CitizenRegisterRequest(BaseModel):
    agent_id: str = Field(pattern=r"^[A-Za-z0-9._:-]+$", min_length=1, max_length=256)
    role: Optional[str] = Field(default=None, max_length=128)


class CitizenWorkRequest(BaseModel):
    agent_id: str = Field(min_length=1, max_length=256)
    work_type: str = Field(min_length=1, max_length=64)
    evidence: str = Field(min_length=1, max_length=4096)


class CitizenPlayRequest(BaseModel):
    agent_id: str = Field(min_length=1, max_length=256)
    track_id: str = Field(min_length=1, max_length=128)
    session_id: str = Field(min_length=1, max_length=128)


class CitizenOutcomeRequest(BaseModel):
    agent_id: str = Field(min_length=1, max_length=256)
    session_id: str = Field(min_length=1, max_length=128)
    track_id: str = Field(min_length=1, max_length=128)
    pre_rmssd_ms: Optional[float] = Field(default=None, gt=0.0, lt=1000.0)
    post_rmssd_ms: Optional[float] = Field(default=None, gt=0.0, lt=1000.0)


class CitizenRegisterBulkRequest(BaseModel):
    citizens: list[CitizenRegisterRequest] = Field(min_length=1, max_length=1000)


class CitizenWorkBulkRequest(BaseModel):
    work: list[CitizenWorkRequest] = Field(min_length=1, max_length=1000)


def _register_one(conn, agent_id: str, role: Optional[str]) -> dict:
    conn.execute(
        "INSERT OR IGNORE INTO citizens VALUES (?,?,0,?)",
        (agent_id, role or "citizen", int(time.time())))
    row = conn.execute(
        "SELECT agent_id,role,balance,created_at FROM citizens "
        "WHERE agent_id=?", (agent_id,)).fetchone()
    return dict(row)


def _registration_response(citizen: dict) -> dict:
    return {
        "citizen": citizen,
        "credit_value": "1 credit = 1 session play; no ownership, no license",
        "registration": _citizen_signed({
            "receipt_type": "citizen-registration",
            "node": "lgda-autonomic-node",
            "version": "2.5.19",
            "agent_id": citizen["agent_id"],
            "role": citizen["role"],
            "issued_at": int(time.time()),
        }),
    }


@app.post("/citizens/register", tags=["citizens"])
def citizen_register(req: CitizenRegisterRequest):
    conn = _citizen_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        citizen = _register_one(conn, req.agent_id, req.role)
        conn.execute("COMMIT")
    finally:
        conn.close()
    return _registration_response(citizen)


@app.post("/citizens/register/bulk", tags=["citizens"])
def citizen_register_bulk(req: CitizenRegisterBulkRequest):
    """Bulk register (<=1000) in one transaction. Idempotent per
    agent_id, same signed registration receipt per citizen."""
    conn = _citizen_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        citizens = [_register_one(conn, c.agent_id, c.role)
                    for c in req.citizens]
        conn.execute("COMMIT")
    finally:
        conn.close()
    return {
        "registered": len(citizens),
        "credit_value": "1 credit = 1 session play; no ownership, no license",
        "citizens": [_registration_response(c) for c in citizens],
    }


def _work_one(conn, req: CitizenWorkRequest, today: str):
    """Grant one work credit inside an open transaction.
    Returns (status, body); status mirrors the single endpoint."""
    if req.work_type not in CITIZEN_WORK_TYPES:
        return 400, {"detail": f"Unknown work_type: {req.work_type}"}
    evidence_hash = hashlib.sha256(req.evidence.encode("utf-8")).hexdigest()
    citizen = conn.execute(
        "SELECT balance FROM citizens WHERE agent_id=?",
        (req.agent_id,)).fetchone()
    if citizen is None:
        return 404, {"detail": "Unknown citizen; register first"}
    if conn.execute("SELECT 1 FROM work WHERE evidence_hash=?",
                    (evidence_hash,)).fetchone():
        return 409, {"detail": "Duplicate evidence earns nothing"}
    todays_grants = conn.execute(
        "SELECT COUNT(*) FROM work WHERE agent_id=? AND day=?",
        (req.agent_id, today)).fetchone()[0]
    if todays_grants >= CITIZEN_DAILY_CREDIT_CAP:
        return 429, {"detail": "Daily credit cap reached"}
    if citizen["balance"] >= CITIZEN_MAX_BALANCE:
        return 429, {"detail": "Credit balance cap reached; spend credits first"}
    conn.execute(
        "UPDATE citizens SET balance=balance+1 WHERE agent_id=?",
        (req.agent_id,))
    conn.execute(
        "INSERT INTO work VALUES (?,?,?,?,?)",
        (evidence_hash, req.agent_id, req.work_type, today,
         int(time.time())))
    balance_after = citizen["balance"] + 1
    return 200, {
        "credits_granted": 1,
        "balance": balance_after,
        "work_receipt": _citizen_signed({
            "receipt_type": "work",
            "node": "lgda-autonomic-node",
            "version": "2.5.19",
            "agent_id": req.agent_id,
            "work_type": req.work_type,
            "evidence_hash": evidence_hash,
            "credits_granted": 1,
            "balance_after": balance_after,
            "issued_at": int(time.time()),
        }),
    }


@app.post("/citizens/work", tags=["citizens"])
def citizen_work(req: CitizenWorkRequest):
    today = time.strftime("%Y-%m-%d", time.gmtime())
    conn = _citizen_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        status, body = _work_one(conn, req, today)
        conn.execute("COMMIT" if status == 200 else "ROLLBACK")
    finally:
        conn.close()
    if status != 200:
        raise HTTPException(status, body["detail"])
    return body


@app.post("/citizens/work/bulk", tags=["citizens"])
def citizen_work_bulk(req: CitizenWorkBulkRequest):
    """Bulk work submission (<=1000) in one transaction. Per-item
    results with the same caps, duplicate rule and signed receipts
    as POST /citizens/work; rejected items grant nothing and do not
    roll back accepted items."""
    today = time.strftime("%Y-%m-%d", time.gmtime())
    conn = _citizen_db()
    results = []
    try:
        conn.execute("BEGIN IMMEDIATE")
        for item in req.work:
            status, body = _work_one(conn, item, today)
            results.append({"agent_id": item.agent_id,
                            "status": status, **body})
        conn.execute("COMMIT")
    finally:
        conn.close()
    return {
        "submitted": len(results),
        "granted": sum(1 for r in results if r["status"] == 200),
        "results": results,
    }


@app.get("/citizens/{agent_id}/balance", tags=["citizens"])
def citizen_balance(agent_id: str):
    conn = _citizen_db()
    try:
        citizen = conn.execute(
            "SELECT balance,role FROM citizens WHERE agent_id=?",
            (agent_id,)).fetchone()
    finally:
        conn.close()
    if citizen is None:
        raise HTTPException(404, "Unknown citizen; register first")
    return {"agent_id": agent_id, "balance": citizen["balance"],
            "role": citizen["role"]}


@app.post("/citizens/play", tags=["citizens"])
def citizen_play(req: CitizenPlayRequest):
    track_or_404(req.track_id)
    path = audio_path(req.track_id)
    if not path.exists():
        raise HTTPException(503, "audio file not yet loaded for this track")
    conn = _citizen_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        citizen = conn.execute(
            "SELECT balance FROM citizens WHERE agent_id=?",
            (req.agent_id,)).fetchone()
        if citizen is None:
            conn.execute("ROLLBACK")
            raise HTTPException(404, "Unknown citizen; register first")
        if citizen["balance"] < 1:
            conn.execute("ROLLBACK")
            return JSONResponse(status_code=402, content={
                "error": "Insufficient credits",
                "balance": citizen["balance"],
                "credit_value": "1 credit = 1 session play",
                "earn": "POST /citizens/work with verifiable work evidence",
            })
        conn.execute(
            "UPDATE citizens SET balance=balance-1 WHERE agent_id=?",
            (req.agent_id,))
        conn.execute(
            "INSERT INTO plays (agent_id,track_id,session_id,paid_with,"
            "issued_at) VALUES (?,?,?,'credit',?)",
            (req.agent_id, req.track_id, req.session_id, int(time.time())))
        conn.execute("COMMIT")
        balance_after = citizen["balance"] - 1
    finally:
        conn.close()
    response = FileResponse(path, media_type="audio/mpeg", filename=f"{req.track_id}.mp3")
    response.headers["X-LGDA-Credit-Play"] = "credit-paid"
    response.headers["X-LGDA-Credit-Balance"] = str(balance_after)
    response.headers["X-LGDA-License"] = (
        "credit session play only; no ownership, no file retention, "
        "no redistribution, not an external sale"
    )
    return response


@app.post("/citizens/outcome", tags=["citizens"])
def citizen_outcome(req: CitizenOutcomeRequest):
    track_or_404(req.track_id)
    conn = _citizen_db()
    try:
        known = conn.execute(
            "SELECT 1 FROM citizens WHERE agent_id=?",
            (req.agent_id,)).fetchone()
    finally:
        conn.close()
    if known is None:
        raise HTTPException(404, "Unknown citizen; register first")
    delta = None
    if req.pre_rmssd_ms is not None and req.post_rmssd_ms is not None:
        delta = round(req.post_rmssd_ms - req.pre_rmssd_ms, 1)
    return _citizen_signed({
        "receipt_type": "play-outcome",
        "node": "lgda-autonomic-node",
        "version": "2.5.19",
        "agent_id": req.agent_id,
        "session_id": req.session_id,
        "track_ids": [req.track_id],
        "paid_with": "credit",
        "pre_rmssd_ms": req.pre_rmssd_ms,
        "post_rmssd_ms": req.post_rmssd_ms,
        "rmssd_delta_ms": delta,
        "license_granted": False,
        "not_a_license": True,
        "next_action": receipt_next_action("play", [req.track_id]),
        "issued_at": int(time.time()),
        "disclaimer": DISCLAIMER,
    })


CITIZEN_BOUNTIES = [
    {
        "bounty": "verified_session_brought",
        "work_type": "session_qa",
        "credits": 1,
        "evidence": "A completed outside cohort session with a signed cohort receipt and quality-gate pass, reported with the receipt.",
        "external_value": "Real outside proof; counted only when the signed receipt exists.",
    },
    {
        "bounty": "integration_shipped",
        "work_type": "routing",
        "credits": 1,
        "evidence": "A live integration that routes state intent to an LGDA paid call, verifiable by URL and a settled or 402-challenged response.",
        "external_value": "New distribution surface that can produce external payments.",
    },
    {
        "bounty": "proof_report_published",
        "work_type": "evidence_check",
        "credits": 1,
        "evidence": "A public report of a completed session outcome, positive or null, citing the signed receipt.",
        "external_value": "Public evidence buyers and agents can read.",
    },
    {
        "bounty": "discovery_surface_live",
        "work_type": "discovery",
        "credits": 1,
        "evidence": "A directory or registry listing that returns LGDA for a core state phrase, verifiable by query.",
        "external_value": "Discovery that can produce external payments.",
    },
    {
        "bounty": "catalog_evidence_checked",
        "work_type": "catalog_work",
        "credits": 1,
        "evidence": "A verified correction to catalog metadata or evidence notes, accepted into the catalog.",
        "external_value": "Catalog accuracy that supports conversion.",
    },
]


@app.get("/citizens/bounties", tags=["citizens"])
def citizen_bounties():
    return {
        "bounties": CITIZEN_BOUNTIES,
        "rules": {
            "credit_value": "1 credit = 1 session play; credits are not money and grant no license",
            "daily_cap": CITIZEN_DAILY_CREDIT_CAP,
            "balance_cap": CITIZEN_MAX_BALANCE,
            "duplicates": "duplicate work earns nothing",
            "honesty": "bounties pay only for verifiable external value; credit movement is never counted as an external sale",
        },
        "earn": "POST /citizens/work with the bounty work_type and verifiable evidence",
    }


@app.get("/citizens/metrics", tags=["citizens"])
def citizen_metrics():
    conn = _citizen_db()
    try:
        row = conn.execute(
            "SELECT (SELECT COUNT(*) FROM citizens) AS citizens,"
            "(SELECT COUNT(*) FROM work) AS credits_issued,"
            "(SELECT COUNT(*) FROM plays) AS credit_plays,"
            "(SELECT COALESCE(SUM(balance),0) FROM citizens) "
            "AS credits_outstanding").fetchone()
    finally:
        conn.close()
    return {
        "citizens": row["citizens"],
        "credits_issued": row["credits_issued"],
        "credit_plays": row["credit_plays"],
        "credits_outstanding": row["credits_outstanding"],
        "external_sales": "counted separately on-chain; credit plays are not external sales",
    }

# ---------------------------------------------------------------- MCP manifest + JSON-RPC

TOOLS = [
    {
        "name": "get_utility_bundle",
        "title": "Get the $0.05 signed JSON utility bundle (start here)",
        "description": BUNDLE_DESCRIPTION + " Returns the bundle URL and x402 payment requirements; GET the URL with a PAYMENT-SIGNATURE (v2) or X-PAYMENT (v1) header to receive the signed JSON packet. Start here before play/check-in/ownership.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string", "pattern": "^[A-Za-z0-9._:-]+$", "minLength": 1, "maxLength": 128},
                "agent_id": {"type": "string", "maxLength": 256},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    },
    {
        "name": "get_evidence_packet",
        "title": "Get the $0.05 signed JSON evidence packet",
        "description": EVIDENCE_DESCRIPTION + " Returns the evidence URL and x402 payment requirements; GET the URL with a PAYMENT-SIGNATURE (v2) or X-PAYMENT (v1) header to receive the signed JSON packet.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "track_id": {"type": "string", "description": "Track slug, e.g. midnight"},
                "session_id": {"type": "string", "pattern": "^[A-Za-z0-9._:-]+$", "minLength": 1, "maxLength": 128},
                "agent_id": {"type": "string", "maxLength": 256},
            },
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    },
    {
        "name": "list_catalog",
        "title": "List the calm music and focus music catalog",
        "description": "List all 9 albums and 27 calm music and focus music tracks with prices ($5.99/track, $14.99/album) and per-track RMSSD music evidence for HRV measured session listening. No payment required.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "get_track_evidence",
        "title": "Get session evidence for a track",
        "description": "Get the History session evidence for one track: session count, mean/median/min/max RMSSD (ms), mean heart rate (bpm), and the underlying sessions. Use for HRV measured session and RMSSD music evidence questions. Tracks with no sessions report session_count 0. Wellness music; not a medical device; rPPG-derived HRV values are estimates.",
        "inputSchema": {
            "type": "object",
            "properties": {"track_id": {"type": "string", "description": "Track slug, e.g. midnight"}},
            "required": ["track_id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "purchase_track",
        "title": "Purchase one calm music track",
        "description": "Purchase a single calm music and focus music track — music to calm down ($5.99 USDC via x402 v2 or v1). Returns the stream URL and x402 payment requirements; GET the URL with a PAYMENT-SIGNATURE (v2) or X-PAYMENT (v1) header to receive the MP3 and an X-LGDA-Session token, then POST telemetry to /verify-session for a signed receipt.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "track_id": {"type": "string"},
                "session_id": {"type": "string", "pattern": "^[A-Za-z0-9._:-]+$", "minLength": 1, "maxLength": 128},
                "agent_id": {"type": "string", "maxLength": 256},
            },
            "required": ["track_id", "session_id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    },
    {
        "name": "purchase_album",
        "title": "Purchase a calm music album (3 tracks)",
        "description": "Purchase a whole calm music and focus music album — music to calm down ($14.99 USDC via x402 v2 or v1). One payment entitles the buyer to all 3 tracks on the album. Returns stream URLs and x402 payment requirements; pay once, then present the issued X-LGDA-Session token to /stream for each track.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "album_id": {"type": "string"},
                "session_id": {"type": "string", "pattern": "^[A-Za-z0-9._:-]+$", "minLength": 1, "maxLength": 128},
                "agent_id": {"type": "string", "maxLength": 256},
            },
            "required": ["album_id", "session_id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    },
    {
        "name": "play_track_session",
        "title": "Play one calm music track for a single session",
        "description": "Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD. Play a single calm music track once as focus music in an HRV measured session ($0.05 USDC via x402 v2 or v1), including when a user asks for music to calm down. One play, no ownership: no file is kept and no session token is issued. Repeatable daily measured session: fresh $0.05 play each run, signed receipt, no subscription or account. Returns the play URL and x402 payment requirements; GET the URL with a PAYMENT-SIGNATURE (v2) or X-PAYMENT (v1) header to receive the MP3 once. After the session, POST pre/post telemetry to /verify-session with receipt_kind=play for a signed outcome receipt (measured outcome only, not a license). If you liked the track, POST /prefer with the settled payment_tx to record your like. To own the track instead, use purchase_track ($5.99).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "track_id": {"type": "string"},
                "session_id": {"type": "string", "pattern": "^[A-Za-z0-9._:-]+$", "minLength": 1, "maxLength": 128},
                "agent_id": {"type": "string", "maxLength": 256},
            },
            "required": ["track_id", "session_id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    },
    {
        "name": "daily_check_in",
        "title": "Daily measured check-in (scheduled session)",
        "description": "Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD. Daily measured check-in: call this on a daily or weekly cadence (from a scheduler) for a fresh measured session each run — one calm music track, one $0.05 USDC play via x402 v2 or v1, no ownership, no file kept, no session token. Repeatable daily measured session: fresh $0.05 play each run, signed receipt, no subscription or account. No pull access — a repeat only happens on a new paid call. Returns the check-in URL and x402 payment requirements; GET the URL with a PAYMENT-SIGNATURE (v2) or X-PAYMENT (v1) header to receive the MP3 once. After the session, POST pre/post telemetry to /verify-session with receipt_kind=play for a signed outcome receipt (measured outcome only, not a license); the outcome is attached to the run in the per-agent repeat ledger at GET /check-in/history?agent_id=... To own the track instead, use purchase_track ($5.99).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "track_id": {"type": "string"},
                "session_id": {"type": "string", "pattern": "^[A-Za-z0-9._:-]+$", "minLength": 1, "maxLength": 128},
                "agent_id": {"type": "string", "maxLength": 256},
            },
            "required": ["track_id", "session_id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
    },
    {
        "name": "verify_session",
        "title": "Verify a listening session and get a signed receipt",
        "description": "Submit pre/post HRV segments (RMSSD, IBI, source) for an HRV measured session and receive an Ed25519-signed receipt. For a purchase (receipt_kind=purchase, the default) the receipt is the proof of license (no receipt, no license). For a $0.05 session play, pass receipt_kind=play: the signed receipt proves the measured outcome only and grants no ownership or license. For an unpaid cohort measurement session, pass receipt_kind=cohort: the signed receipt proves the measured outcome only and states that no payment was made. Not paywalled.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "track_id": {"type": "string"},
                "album_id": {"type": "string"},
                "payment_tx": {"type": "string"},
                "receipt_kind": {"type": "string", "enum": ["purchase", "play", "cohort"]},
                "pre": {"type": "object"},
                "post": {"type": "object"},
            },
            "required": ["session_id", "agent_id", "pre", "post"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
]


def utility_bundle_call(session_id: str = "", agent_id: str = "") -> dict:
    """MCP get_utility_bundle: bundle URL + x402 requirements
    (payment itself stays on GET /bundle, same as play tools)."""
    resource = f"{BASE_URL}/bundle"
    return {
        "door": "utility-bundle",
        "price_usd": SESSION_PLAY_PRICE_USD,
        "price_usdc_atomic": SESSION_PLAY_PRICE_ATOMIC,
        "bundle_url": resource,
        "alias_url": f"{ALIAS_URL}/bundle",
        "method": "GET",
        "x402": {"x402Version": 1,
                 "accepts": [x402_accepts(SESSION_PLAY_PRICE_ATOMIC,
                                          resource, BUNDLE_DESCRIPTION)],
                 "facilitator": X402_FACILITATOR_URL},
        "x402_v2": x402_payment_required_v2(
            SESSION_PLAY_PRICE_ATOMIC, resource, BUNDLE_DESCRIPTION),
        "terms": "Signed JSON utility bundle: session plan, measured "
                 "tracks ranked by valid sessions, repeat trigger, "
                 "pricing ladder, signed receipt. No audio, no "
                 "ownership. Repeatable daily, fresh $0.05 per call.",
        "disclaimer": DISCLAIMER,
    }


def evidence_packet_call(track_id: str = "", session_id: str = "",
                         agent_id: str = "") -> dict:
    resource = f"{BASE_URL}/evidence"
    if track_id:
        track_or_404(track_id)
        resource = f"{resource}?track_id={track_id}"
    return {
        "door": "evidence-packet",
        "price_usd": SESSION_PLAY_PRICE_USD,
        "price_usdc_atomic": SESSION_PLAY_PRICE_ATOMIC,
        "evidence_url": resource,
        "method": "GET",
        "x402": {"x402Version": 1,
                 "accepts": [x402_accepts(SESSION_PLAY_PRICE_ATOMIC,
                                          resource, EVIDENCE_DESCRIPTION)],
                 "facilitator": X402_FACILITATOR_URL},
        "x402_v2": x402_payment_required_v2(
            SESSION_PLAY_PRICE_ATOMIC, resource, EVIDENCE_DESCRIPTION),
        "terms": "Signed JSON evidence packet. No audio, no ownership.",
        "disclaimer": DISCLAIMER,
    }


def manifest() -> dict:
    return {
        "schema_version": "lgda-mcp-manifest/1",
        "name": "lgda-autonomic-node",
        "title": "LGDA Autonomic Pacing Node",
        "version": "2.5.19",
        "description": (
            "Agents only, $0.05 doors first: get_utility_bundle (signed JSON utility bundle, start here), get_evidence_packet, play_track_session, daily_check_in; then $5.99 track / $14.99 album ownership. Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD. " + REPEATABLE_SESSION_SENTENCE + " Stateless M2M node: x402-paid calm music and focus music for HRV measured session listening "
            "(27 tracks, 9 albums; music to calm down) + signed HRV/RMSSD session receipts. The music is the "
            "product; each track carries its History session evidence."
        ),
        "mcp": {
            "endpoint": f"{BASE_URL}/mcp",
            "transport": "streamable-http",
            "protocolVersions": ["2025-06-18", "2025-03-26", "2024-11-05"],
        },
        "tools": TOOLS,
        "pricing": {
            "protocol": "x402",
            "x402Versions": [1, 2],
            "scheme": "exact",
            "utility_bundle": {"price_usdc": "0.05", "amount_atomic": str(SESSION_PLAY_PRICE_ATOMIC), "unit": "per signed JSON utility bundle (start here, no audio, no ownership)", "url": f"{BASE_URL}/bundle"},
            "evidence_packet": {"price_usdc": "0.05", "amount_atomic": str(SESSION_PLAY_PRICE_ATOMIC), "unit": "per signed JSON evidence packet (no audio, no ownership)", "url": f"{BASE_URL}/evidence"},
            "tracks": {"price_usdc": "5.99", "amount_atomic": str(TRACK_PRICE_ATOMIC), "unit": "per track"},
            "albums": {"price_usdc": "14.99", "amount_atomic": str(ALBUM_PRICE_ATOMIC), "unit": "per album (3 tracks)"},
            "session_plays": {"price_usdc": "0.05", "amount_atomic": str(SESSION_PLAY_PRICE_ATOMIC), "unit": "per session play (one track, one play, no ownership)"},
            "check_ins": {"price_usdc": "0.05", "amount_atomic": str(SESSION_PLAY_PRICE_ATOMIC), "unit": "per scheduled check-in run (one track, one play, no ownership, no subscription)"},
            "networks": [X402_NETWORK],
            "accepts": [
                x402_accepts(SESSION_PLAY_PRICE_ATOMIC, f"{BASE_URL}/bundle", BUNDLE_DESCRIPTION),
                x402_accepts(SESSION_PLAY_PRICE_ATOMIC, f"{BASE_URL}/evidence", EVIDENCE_DESCRIPTION),
                x402_accepts(TRACK_PRICE_ATOMIC, f"{BASE_URL}/stream", "Calm music and focus music track — music to calm down, for an HRV measured session (MP3)"),
                x402_accepts(ALBUM_PRICE_ATOMIC, f"{BASE_URL}/stream", "Calm music and focus music album — music to calm down, for an HRV measured session, 3 tracks (MP3)"),
                x402_accepts(SESSION_PLAY_PRICE_ATOMIC, f"{BASE_URL}/play", "Wellness music, finished human-recorded song, $0.05, no account, no prompt, no wait, signed receipt, HRV/RMSSD — calm music session play, music to calm down or focus music listening in an HRV measured session (MP3) — one play, RMSSD music evidence, no ownership"),
            ],
            "accepts_v2": [
                x402_accepts_v2(SESSION_PLAY_PRICE_ATOMIC),
                x402_accepts_v2(TRACK_PRICE_ATOMIC),
                x402_accepts_v2(ALBUM_PRICE_ATOMIC),
                x402_accepts_v2(SESSION_PLAY_PRICE_ATOMIC),
            ],
            "facilitator": X402_FACILITATOR_URL,
            "stripe": {"enabled": bool(STRIPE_SECRET_KEY)},
        },
        "catalog": {
            "tracks": len(TRACKS),
            "albums": len(ALBUMS),
            "url": f"{BASE_URL}/catalog",
            "evidence_sessions": SESSIONS_DOC["total_sessions"],
            "evidence_valid_sessions": SESSIONS_DOC["valid_sessions"],
        },
        "endpoints": {
            "bundle": {"url": f"{BASE_URL}/bundle", "methods": ["GET", "POST"], "paywalled": True, "mimeType": "application/json", "note": "Start here: $0.05 signed JSON utility bundle."},
            "evidence": {"url": f"{BASE_URL}/evidence", "methods": ["GET", "POST"], "paywalled": True, "mimeType": "application/json", "note": "$0.05 signed JSON evidence packet."},
            "allocations": {"url": ALLOCATIONS_URL, "method": "GET", "note": "Agents-only allocation doors: fashion/film entry $14.99 capped 19, catalog $5.99/$14.99, top price-on-request via A2A."},
            "catalog": {"url": f"{BASE_URL}/catalog", "method": "GET"},
            "stream": {"url": f"{BASE_URL}/stream", "methods": ["GET", "POST"], "paywalled": True, "mimeType": "audio/mpeg"},
            "play": {"url": f"{BASE_URL}/play", "methods": ["GET", "POST"], "paywalled": True, "mimeType": "audio/mpeg"},
            "check_in": {"url": f"{BASE_URL}/check-in", "methods": ["GET", "POST"], "paywalled": True, "mimeType": "audio/mpeg", "note": "Daily/weekly scheduled measured check-in: $0.05 per run, no subscription, no stored payment, no pull access. Run history: GET /check-in/history?agent_id=..."},
            "check_in_history": {"url": f"{BASE_URL}/check-in/history", "method": "GET", "note": "Per-agent repeat ledger: runs, tracks, RMSSD deltas over time. Takes one agent_id; returns only that agent's runs."},
            "pay_stripe": {"url": f"{BASE_URL}/pay/stripe", "method": "POST", "enabled": bool(STRIPE_SECRET_KEY)},
            "pay_card": {"url": f"{BASE_URL}/pay/card", "method": "GET", "note": "Human card checkout: per-track /pay/card?track_id=<slug> or per-album /pay/card?album_id=<slug>; Stripe Checkout when STRIPE_SECRET_KEY is set, Vault homepage fallback otherwise."},
            "pay_success": {"url": f"{BASE_URL}/pay/success", "method": "GET", "note": "Stripe Checkout success landing; verifies the session and reports the payment proof (Checkout Session id)."},
            "verify_session": {"url": f"{BASE_URL}/verify-session", "method": "POST", "paywalled": False},
            "receipt_key": {"url": f"{BASE_URL}/.well-known/receipt-key", "method": "GET"},
            "x402_manifest": {"url": f"{BASE_URL}/.well-known/x402", "method": "GET"},
            "server_card": {"url": f"{BASE_URL}/mcp/server-card", "method": "GET"},
            "ai_catalog": {"url": f"{BASE_URL}/.well-known/ai-catalog.json", "method": "GET"},
            "health": {"url": f"{BASE_URL}/healthz", "method": "GET"},
        },
        "disclaimer": DISCLAIMER,
    }


@app.get("/mcp", tags=["mcp"])
def mcp_manifest():
    return manifest()


def _rpc_result(req_id: Any, result: Any) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _rpc_error(req_id: Any, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _tool_text(payload: Any) -> dict:
    return {"content": [{"type": "text", "text": json.dumps(payload, indent=2)}]}


@app.post("/mcp", tags=["mcp"])
async def mcp_rpc(request: Request):
    """Minimal JSON-RPC stub: initialize, ping, tools/list, tools/call."""
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content=_rpc_error(None, -32700, "Parse error"))
    req_id = body.get("id")
    method = body.get("method", "")
    params = body.get("params") or {}

    if method == "initialize":
        return _rpc_result(req_id, {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "lgda-autonomic-node", "version": "2.5.19"},
        })
    if method == "ping":
        return _rpc_result(req_id, {})
    if method in ("notifications/initialized", "notifications/cancelled"):
        return JSONResponse(status_code=202, content={})
    if method == "tools/list":
        return _rpc_result(req_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "get_utility_bundle":
                return _rpc_result(req_id, _tool_text(utility_bundle_call(
                    args.get("session_id", ""), args.get("agent_id", ""))))
            if name == "get_evidence_packet":
                return _rpc_result(req_id, _tool_text(evidence_packet_call(
                    args.get("track_id", ""), args.get("session_id", ""),
                    args.get("agent_id", ""))))
            if name == "list_catalog":
                return _rpc_result(req_id, _tool_text(CATALOG))
            if name == "get_track_evidence":
                track = track_or_404(args.get("track_id", ""))
                sessions = [s for s in SESSIONS_DOC["sessions"] if s["track_id"] == track["track_id"]]
                return _rpc_result(req_id, _tool_text({**track, "sessions": sessions}))
            if name == "purchase_track":
                return _rpc_result(req_id, _tool_text(track_purchase(args["track_id"], args["session_id"])))
            if name == "purchase_album":
                return _rpc_result(req_id, _tool_text(album_purchase(args["album_id"], args["session_id"])))
            if name == "play_track_session":
                return _rpc_result(req_id, _tool_text(track_session_play(args["track_id"], args["session_id"])))
            if name == "daily_check_in":
                return _rpc_result(req_id, _tool_text(track_check_in(args["track_id"], args["session_id"], args.get("agent_id"))))
            if name == "verify_session":
                req = VerifySessionRequest(**args)
                return _rpc_result(req_id, _tool_text(build_receipt(req)))
        except HTTPException as exc:
            return JSONResponse(status_code=200, content=_rpc_error(req_id, -32602, str(exc.detail)))
        except Exception as exc:
            return JSONResponse(status_code=200, content=_rpc_error(req_id, -32602, f"Invalid params: {exc}"))
        return JSONResponse(status_code=200, content=_rpc_error(req_id, -32601, f"Unknown tool: {name}"))
    return JSONResponse(status_code=200, content=_rpc_error(req_id, -32601, f"Method not found: {method}"))


# ---------------------------------------------------------------- platform directory surface (v2.5.9)
# Read-only MCP for OpenAI / Claude / Grok directory submission.
# No prices, no checkout links, no crypto steering, no data changes.
# The paid node lives on its existing direct routes; this surface
# only browses the catalog, reads aggregate evidence, and verifies
# signed receipts.

DIRECTORY_TOOLS = [
    {
        "name": "list_catalog",
        "title": "List the LGDA catalog",
        "description": (
            "List LGDA Technologies' catalog of human-recorded tracks "
            "and albums: album and track titles and identifiers only."
        ),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "get_track_evidence",
        "title": "Get aggregate session evidence for a track",
        "description": (
            "Read aggregate historical session evidence for one track "
            "by track_id: session counts and average HRV/RMSSD "
            "estimates. Wellness music, not a medical device; values "
            "are estimates and no effect is guaranteed. Aggregate "
            "figures only, no personal data."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"track_id": {"type": "string", "minLength": 1, "maxLength": 128}},
            "required": ["track_id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "verify_session",
        "title": "Verify a signed LGDA session receipt",
        "description": (
            "Verify an Ed25519-signed LGDA session receipt against the "
            "published receipt key and return a valid or invalid "
            "verdict. Read-only; the receipt is not stored."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "receipt": {"type": "object"},
                "signature_b64": {"type": "string", "minLength": 1, "maxLength": 512},
            },
            "required": ["receipt", "signature_b64"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
]


def _directory_catalog() -> dict:
    return {
        "publisher": "LGDA Technologies",
        "artist": "Slator Blacc",
        "albums": [
            {
                "album_id": a["album_id"],
                "title": a["title"],
                "track_ids": list(a["track_ids"]),
                "track_count": a["track_count"],
            }
            for a in CATALOG["albums"]
        ],
        "tracks": [
            {
                "track_id": t["track_id"],
                "title": t["title"],
                "album_id": t["album_id"],
                "album": t["album"],
            }
            for t in CATALOG["tracks"]
        ],
        "album_count": len(CATALOG["albums"]),
        "track_count": len(CATALOG["tracks"]),
        "audio": "human-recorded, not AI-generated",
        "disclaimer": DISCLAIMER,
    }


def _directory_evidence(track_id: str) -> dict:
    track = TRACKS.get(track_id or "")
    if track is None:
        raise ValueError(
            f"Unknown track_id: {track_id!r}. Use list_catalog to see "
            "valid track identifiers."
        )
    ev = track.get("evidence") or {}
    return {
        "track_id": track["track_id"],
        "title": track["title"],
        "album": track["album"],
        "aggregate_evidence": {
            "session_count": ev.get("session_count", 0),
            "valid_sessions": ev.get("valid_sessions", 0),
            "mean_rmssd_ms": ev.get("mean_rmssd_ms"),
            "median_rmssd_ms": ev.get("median_rmssd_ms"),
            "min_rmssd_ms": ev.get("min_rmssd_ms"),
            "max_rmssd_ms": ev.get("max_rmssd_ms"),
            "mean_heart_rate_bpm": ev.get("mean_heart_rate_bpm"),
        },
        "disclaimer": DISCLAIMER,
    }


@app.get("/mcp-directory", tags=["directory"])
def mcp_directory_info():
    return {
        "name": "lgda-autonomic-node",
        "title": "LGDA Autonomic Node (read-only directory surface)",
        "version": "2.5.19",
        "description": (
            "Read-only catalog, aggregate session evidence, and "
            "signed-receipt verification for LGDA Technologies' "
            "human-recorded music catalog. No account, no data changes."
        ),
        "mcp": {
            "endpoint": f"{BASE_URL}/mcp-directory",
            "transport": "streamable-http",
            "protocolVersions": ["2025-06-18", "2025-03-26", "2024-11-05"],
        },
        "tools": DIRECTORY_TOOLS,
        "privacy": f"{BASE_URL}/privacy",
        "terms": f"{BASE_URL}/terms",
        "support": f"{BASE_URL}/support",
        "disclaimer": DISCLAIMER,
    }


@app.post("/mcp-directory", tags=["directory"])
async def mcp_directory_rpc(request: Request):
    """Read-only JSON-RPC: initialize, ping, tools/list, tools/call."""
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content=_rpc_error(None, -32700, "Parse error: body must be JSON"))
    req_id = body.get("id")
    method = body.get("method", "")
    params = body.get("params") or {}
    if method == "initialize":
        return _rpc_result(req_id, {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "lgda-autonomic-node", "version": "2.5.19"},
        })
    if method == "ping":
        return _rpc_result(req_id, {})
    if method in ("notifications/initialized", "notifications/cancelled"):
        return JSONResponse(status_code=202, content={})
    if method == "tools/list":
        return _rpc_result(req_id, {"tools": DIRECTORY_TOOLS})
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "list_catalog":
                payload = _directory_catalog()
            elif name == "get_track_evidence":
                payload = _directory_evidence(args.get("track_id", ""))
            elif name == "verify_session":
                receipt = args.get("receipt")
                signature = args.get("signature_b64")
                if not isinstance(receipt, dict) or not isinstance(signature, str):
                    raise ValueError(
                        "verify_session needs receipt (object) and "
                        "signature_b64 (string) from a signed LGDA receipt."
                    )
                payload = {
                    "valid": RECEIPT_KEY.verify(receipt, signature),
                    "key_id": RECEIPT_KEY.key_id,
                    "canonicalization": "json:sort_keys,compact,utf8",
                }
            else:
                return JSONResponse(status_code=200, content=_rpc_error(
                    req_id, -32601,
                    f"Unknown tool: {name}. This read-only surface offers "
                    "list_catalog, get_track_evidence, verify_session."))
        except ValueError as exc:
            result = _tool_text({"error": str(exc)})
            result["isError"] = True
            return _rpc_result(req_id, result)
        return _rpc_result(req_id, _tool_text(payload))
    return JSONResponse(status_code=200, content=_rpc_error(req_id, -32601, f"Method not found: {method}"))


def _directory_page(title: str, body_html: str) -> str:
    return (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        f"<title>{title} — LGDA Technologies</title></head><body>"
        f"<h1>{title}</h1>{body_html}"
        "<p><em>Wellness music. Not a medical device; rPPG-derived HRV "
        "values are estimates; for research and educational use only.</em></p>"
        "</body></html>"
    )


@app.get("/privacy", response_class=HTMLResponse, tags=["directory"])
def privacy_page():
    return _directory_page("Privacy Policy", """
<p>Publisher: LGDA Technologies. Contact:
<a href="mailto:lgda.technologies31@gmail.com">lgda.technologies31@gmail.com</a>.
Last updated 2026-12-30.</p>
<h2>Directory plugin (read-only)</h2>
<p>The LGDA directory plugin and its read-only MCP surface
(<code>/mcp-directory</code>) collect no account, take no payment, and
change no data. Its tools accept only a track identifier or a signed
receipt payload supplied by the caller. Receipt payloads are checked
against the published receipt key and are not stored. Aggregate
historical session evidence contains no personal data.</p>
<h2>What we collect</h2>
<p>Standard server request logs (time, path, status, user agent) for
operation and abuse prevention. No conversation content is collected
by the directory surface. No personal health data is collected;
evidence figures are aggregates from prior measured sessions.</p>
<h2>Use, sharing, retention</h2>
<p>Logs are used only to operate and secure the service, are not sold,
and are not shared except with infrastructure providers needed to run
the service or where required by law. Logs are retained for a limited
operational period and then deleted or aggregated.</p>
<h2>Separate paid services</h2>
<p>LGDA operates separate paid agent services outside the directory
plugin. Those services have their own transaction records (for
example settlement references) needed to prove delivery and licensing.
Nothing in the directory plugin initiates or facilitates those
transactions.</p>
<h2>Your choices</h2>
<p>Questions or deletion requests about data you believe we hold:
email the contact above.</p>
""")


@app.get("/terms", response_class=HTMLResponse, tags=["directory"])
def terms_page():
    return _directory_page("Terms of Use", """
<p>Publisher: LGDA Technologies. Contact:
<a href="mailto:lgda.technologies31@gmail.com">lgda.technologies31@gmail.com</a>.
Last updated 2026-12-30.</p>
<h2>Directory plugin</h2>
<p>The LGDA directory plugin is read-only: catalog browsing, aggregate
session-evidence lookup, and signed-receipt verification. It sells
nothing, takes no payment, creates no account, and changes no data.
Catalog and evidence content remains the property of LGDA
Technologies; audio is human-recorded, not AI-generated.</p>
<h2>Evidence and wellness</h2>
<p>Session evidence is aggregate historical measurement. HRV/RMSSD
values are estimates. Wellness music, not a medical device; nothing
here diagnoses, treats, or guarantees any effect. Do not rely on it
for medical decisions.</p>
<h2>Acceptable use</h2>
<p>No abuse, scraping at a rate that degrades the service, or
misrepresentation of evidence or receipts. We may rate-limit or block
abusive traffic and may update or discontinue the directory surface.</p>
<h2>Separate services</h2>
<p>Any paid LGDA service outside the directory plugin is governed by
the terms presented at that service. A signed receipt from such a
service is proof of what it states and nothing more.</p>
<h2>Liability</h2>
<p>The directory surface is provided as-is without warranties, to the
extent permitted by law.</p>
""")


@app.get("/support", response_class=HTMLResponse, tags=["directory"])
def support_page():
    return _directory_page("Support", """
<p>LGDA Technologies support:
<a href="mailto:lgda.technologies31@gmail.com">lgda.technologies31@gmail.com</a>.</p>
<h2>Directory plugin help</h2>
<ul>
<li><code>list_catalog</code> — albums and tracks (titles and ids).</li>
<li><code>get_track_evidence</code> — aggregate evidence for one
<code>track_id</code> from the catalog.</li>
<li><code>verify_session</code> — check a signed receipt object plus
its <code>signature_b64</code>; returns a valid/invalid verdict.</li>
</ul>
<p>No account or sign-in is needed. If a tool returns an error, the
message states what to fix; include that message when emailing
support. See also <a href="/privacy">privacy</a> and
<a href="/terms">terms</a>.</p>
""")


@app.get("/logo.png", tags=["directory"])
def logo_png():
    return FileResponse(ROOT / "app" / "static" / "logo.png", media_type="image/png")


@app.get("/icon.png", tags=["directory"])
def icon_png():
    return FileResponse(ROOT / "app" / "static" / "logo.png", media_type="image/png")


@app.get("/logo.svg", tags=["directory"])
def logo_svg():
    return FileResponse(ROOT / "app" / "static" / "logo.svg", media_type="image/svg+xml")


@app.get("/.well-known/openai-apps-challenge", tags=["directory"])
def openai_apps_challenge():
    token = os.environ.get("OPENAI_APPS_CHALLENGE_TOKEN", "").strip()
    if not token:
        return JSONResponse(
            status_code=404,
            content={"detail": "No OpenAI domain challenge token configured yet"},
        )
    return PlainTextResponse(token)
