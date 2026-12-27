# Protocol v1 (draft)

## Repository contract

Runtime main contains protocol bootstrap documentation only. A request branch follows feature/REQ-<UUID>, with one request object created at initial branch publication from an approved base revision. The remote request commit is immutable. New branch allocation is collision-safe, and a collision fails rather than modifying an existing request. Client and gateway attach subsequent commits only to the same branch. Never merge branches or force-push. No request can carry an executable file or routing endpoint.

## Files and roles

| Path | Author | Purpose |
|---|---|---|
| request.json | client | Immutable signed envelope |
| claim.json | gateway | Signed claim referencing initial request commit |
| response.json | gateway | Single signed terminal result tied to same request |
| acknowledgement.json | client | Optional signed consumption acknowledgement |

MVP uses JSON only; do not accept arbitrary attachments or Git submodules. Define strict schemas as implementation artifacts, with unknown top-level fields rejected. Signature envelope format and canonical serialization must be specified and independently tested before real data is permitted.

## Illustrative envelope (unsigned example)

```json
{
  "protocol_version": "1.0",
  "request_id": "REQ-550e8400-e29b-41d4-a716-446655440000",
  "client_id": "claude-test",
  "created_at": "2026-12-27T12:00:00Z",
  "expires_at": "2026-12-27T12:10:00Z",
  "operation": "tools/call",
  "server": "demo",
  "tool": "echo",
  "arguments": {"text": "synthetic"},
  "timeout_seconds": 60
}
```

```json
{
  "protocol_version": "1.0",
  "request_id": "REQ-550e8400-e29b-41d4-a716-446655440000",
  "request_commit_sha": "<original commit object ID>",
  "status": "SUCCESS",
  "completed_at": "2026-12-27T12:00:25Z",
  "result": {"content": [{"type": "text", "text": "synthetic"}], "isError": false},
  "error": null
}
```

Production signatures cover canonical payload bytes and role/context, including request ID; the response signature also covers original request commit ID. Validate schema, signature, branch identity, commit lineage, timestamps, trust policy and size before action. Read-only tool catalog output is filtered to approved tools. Preserve allowed typed MCP content; reject unsupported or oversized results without publishing raw data. Distinguish gateway transport errors from MCP tool isError outcomes; a gateway-successful invocation may contain an MCP error.

## Lifecycle

```mermaid
stateDiagram-v2
  [*] --> SUBMITTED
  SUBMITTED --> CLAIMED
  CLAIMED --> EXECUTING
  EXECUTING --> RESPONSE_STORED
  RESPONSE_STORED --> SUCCESS
  RESPONSE_STORED --> FAILED
  EXECUTING --> UNCERTAIN
  SUBMITTED --> REJECTED
  SUBMITTED --> EXPIRED
  SUCCESS --> ACKNOWLEDGED
  FAILED --> ACKNOWLEDGED
  UNCERTAIN --> ACKNOWLEDGED
```

SUBMITTED/CLAIMED are durable Git states; EXECUTING and RESPONSE_STORED are durable ledger states. Terminal statuses are SUCCESS, FAILED, REJECTED, EXPIRED and UNCERTAIN. Reject invalid or untrusted artifacts without publishing sensitive details; quarantine branches whose identity is unverifiable. Deadline checks occur before execution; client wait expiry is distinct from request expiry and does not imply cancellation.

## Recovery and races

Claim commits must refer to the observed request head and be published before execution. Two workers attempting sibling claim commits cannot both fast-forward the same ref. Losing a race means re-read remote state, not rebase the losing claim. MVP runs one daemon with bounded workers, durable per-request uniqueness and no automatic claim takeover. Record execution intent before issuing the upstream call. Persist response before pushing, then record publication; if push outcome is ambiguous, fetch and validate remote terminal state before retrying publication. Never retry upstream merely because Git fails. For ambiguous upstream outcomes, mark UNCERTAIN unless explicitly approved safe retry semantics apply. A durable ledger is not a distributed transaction with the MCP server.

## Limits (initial proposal)

Request cap 1 MiB, response cap 10 MiB subject to lower environment/data-policy limits, default poll interval 30s, configurable bounded timeout, rate/concurrency limits per client and tool. Reject before deserialization where possible; validate arguments against approved tool schema. Error object uses bounded machine-readable error code and sanitized message. No raw traces, tokens or secrets. Binary types and artifacts can be introduced later only under explicit policy and size controls.
