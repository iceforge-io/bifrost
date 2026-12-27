# Implementation backlog

Use these IDs for GitHub issues or task tracking. Tasks are not marked complete merely because the design exists.

| ID | Task | Depends on | Acceptance |
|---|---|---|---|
| [BIF-001](https://github.com/iceforge-io/bifrost/issues/1) | Capture deployment authorization and environment constraints | — | Approved boundary and synthetic demo scope documented; verify local MCP support and Git identity controls |
| [BIF-002](https://github.com/iceforge-io/bifrost/issues/2) | Bootstrap Python package and CI, pinned dependencies | — | Clean reproducible build, Ruff and pytest run |
| [BIF-003](https://github.com/iceforge-io/bifrost/issues/3) | Define versioned protocol models, JSON Schemas and fixtures | 002 | Validate canonical examples, reject malformed envelopes |
| [BIF-004](https://github.com/iceforge-io/bifrost/issues/4) | Define signature/canonicalization contract and test keys | 003 | Verify signatures and reject tamper, replay and wrong-role input |
| [BIF-005](https://github.com/iceforge-io/bifrost/issues/5) | Implement safe Git transport abstraction with a local test remote | 003 | Branch creation, immutable reads, safe append, collision handling |
| [BIF-006](https://github.com/iceforge-io/bifrost/issues/6) | Implement client CLI submit/wait/status and persisted request IDs | 004,005 | Round-trip fixtures and resume on restart |
| [BIF-007](https://github.com/iceforge-io/bifrost/issues/7) | Implement SQLite execution ledger and state transitions | 003 | Durable uniqueness, crash recovery and schema migration tests |
| [BIF-008](https://github.com/iceforge-io/bifrost/issues/8) | Implement gateway watcher, signed claim and bounded dispatcher | 004,005,007 | Real Git polling and no double claim execution |
| [BIF-009](https://github.com/iceforge-io/bifrost/issues/9) | Implement fail-closed tool/data policy | 001,003,004 | Deny all unless explicitly allowlisted; safe synthetic policy |
| [BIF-010](https://github.com/iceforge-io/bifrost/issues/10) | Integrate official MCP SDK with synthetic server | 002,008,009 | Read-only discovery/call with timeout and structured output |
| [BIF-011](https://github.com/iceforge-io/bifrost/issues/11) | Implement result persistence and signed publication | 007,008,010 | No duplicate invocation on retry; response validates on client |
| [BIF-012](https://github.com/iceforge-io/bifrost/issues/12) | Implement proxy with namespaced cached approved catalog | 006,010,011 | Claude simulator calls synthetic tool via stdio |
| [BIF-013](https://github.com/iceforge-io/bifrost/issues/13) | Add isolated Docker test topology | 005,010,012 | No direct client route to upstream; full Git round trip |
| [BIF-014](https://github.com/iceforge-io/bifrost/issues/14) | Add failure injection, metrics and runbook | 011,013 | Recovery suite passes, UNCERTAIN observable |
| [BIF-015](https://github.com/iceforge-io/bifrost/issues/15) | Security/release review and approved staging | 001,013,014 | Review signoff and reproducible artifacts; no live endpoint before approval |

## Execution order

1. Foundation: 001–004.
2. Transport, client and ledger: 005–007.
3. Gateway, security, MCP: 008–011.
4. Proxy and end-to-end test: 012–013.
5. Hardening and release: 014–015.

Use small reviewable branches and tests alongside each implementation task. A later release may add authorized batch operations and HA; neither is in the MVP. All 15 backlog issues have been created in GitHub. The linked issues are the execution backlog; this document remains the dependency graph.
