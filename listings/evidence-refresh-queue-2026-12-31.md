# Evidence catalog refresh — QUEUED, do not send Dec 30

Cap: re-register ≤1/route/day, used Dec 30, 2026. Next refresh
only after 24h spacing (Dec 31, 2026), free routes only, one per
route. Node v2.5.12 carries the canonical text below; stale
catalog copies (evidence ~#70-81 on evidence terms) refresh from
the live manifest/402, so the refresh is a re-register/re-index
per route, not new copy per catalog.

Canonical evidence description (417 chars, <500), identical on
manifest resources/tools/endpoints, agent-card skill, /evidence
402 (v1+v2), bazaar output, OpenAPI:

> Signed JSON evidence packet, $0.05, no account, no wait:
> HRV/RMSSD evidence for calm music, music to calm down, focus
> music, sleep music, stress relief — per-track session evidence,
> catalog proof (27 tracks, 9 albums, sha256), pricing ladder,
> settlement baseline and Ed25519 signed payment receipt to cite.
> JSON for agents that cannot consume audio. Repeatable daily,
> one packet per paid call, no audio, no ownership.

Packet proof fields (v2.5.12): evidence_coverage (6/27 tracks
with valid sessions, 24 valid of 28 sessions, method + source),
catalog sha256 proof, settlement_baseline ($0.30/6tx/3 verifier,
0 organic, dated 2026-12-30), verification (Ed25519, canonical
JSON sorted-keys compact UTF-8, receipt-key URL), how_to_cite,
next_actions ($0.05 play / $0.05 check-in / $5.99 own-track).

Refresh order Dec 31 (after spacing, ≤1/route):
1. Routes that index /evidence description for evidence terms
   (the #70-81 placements) — re-register once each.
2. Verify each refreshed listing shows: evidence first among
   $0.05 doors, $0.05 price, canonical description, no stale
   $5.99-first ordering.
3. Re-check ranks on evidence terms after refresh; record
   before/after. Position is not demand; settlement stays the
   headline.
