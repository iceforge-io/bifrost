# Test strategy

## Unit

- Strict protocol validation: version, UUID branch correlation, schema, timestamps, expiry, unknown fields and size limits.
- Signature verification, revoked keys, tampering, invalid lineage and cross-role forgery.
- Policy deny tests: unknown client, server, tool, destinations, unsupported mutation, arguments outside schema, data classification violations.
- Deadline and retry behavior with injected virtual clock; bounded workers, deterministic namespace mapping, catalog expiry.
- Ledger transitions and uniqueness; result persisted before publication.

## Git integration

Use temporary bare Git repository, separate client and gateway clones, real git executable. No network or production credentials.
- A request creates exactly one branch with request.json; main remains unchanged.
- Response appears in a descendant commit on exactly the same branch; original request bytes remain unchanged.
- Concurrent branch allocation and conflicting gateway claims; loser cannot execute.
- Ambiguous push result, rejected non-fast-forward update and changed request after submission; no force pushes or automatic merge.
- Client process restart, resume existing request ID, wait timeout and subsequent retrieval.
- Malicious path, symlink, oversized object, unexpected mode, submodule and repo checkout safety tests.

## MCP integration

Use a synthetic local MCP server and approved echo/read-only tool. Validate tools/list, tools/call, structured success and upstream isError response; test unavailable server, handshake errors and deadline. Test malformed/unsupported content and redaction. Do not include generic execution or external-access tools.

## End-to-end

Compose isolated networks: client has connectivity only to Git; gateway reaches Git and separately hosted test MCP server. Confirm by negative connectivity test from client. Start daemon and client independently; poll every 30 seconds in a representative test, use short configurable intervals for other tests. Verify request/response commits and signature/correlation, and verify upstream invocation count exactly matches intended synthetic calls.

## Failure injection

| Fault point | Expected outcome |
|---|---|
| Before request push | Local retry with same ID |
| After push, before client confirmation | Reconcile existing identical commit |
| After claim, before durable execution intent | Safe reconciliation; no unverified dispatch |
| During upstream call | UNCERTAIN unless approved retry semantics are known |
| After result persisted, before push | Publish stored result, no second call |
| After response push, before ledger update | Verify remote response and mark published |
| Git down | Retain durable state, back off, do not repeat upstream work |
| Expired request | No dispatch |
| Invalid signature or altered request | Quarantine; fail closed |

## Release checks

Automated tests green, Python package and images build reproducibly, no secrets committed, lint and type checks, dependency vulnerability review, documented expected 30-second polling overhead, operational recovery exercised, traceable test evidence and security approval before any live deployment. Test fixtures contain synthetic data only.
