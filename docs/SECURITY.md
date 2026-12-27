# Security and authorization

Bifrost is a deliberate cross-boundary data channel. Git being reachable does not imply permission to relay arbitrary traffic, queries or data externally. A documented approval from the environment owner and security authority is a release gate, not a runtime workaround. The initial implementation and test suite use synthetic data and a locally isolated demo server only.

## Trust boundaries and policy

- Separate private code and runtime repositories. Limit collaborators, protect main and forbid force-pushes to request refs where supported. Never trigger CI or execute workflow files from request branches.
- Use distinct least-privilege service identities for clients and gateway. Git author names are not identities. Verify signed client requests and signed gateway responses against configured trust roots. Establish key rotation and revocation procedures; secrets are never in Git.
- Enforce default-deny per-client server/tool policy on the gateway. Maintain approved destinations and transport parameters locally. Do not accept URLs, proxy directives, commands, scripts, server configuration or credentials in an envelope. Reject arbitrary web fetch, shell and generic forwarding tools.
- Permit only specific approved read-only operations initially. Treat tool annotations and model-generated requests as untrusted; independently approve server/tool semantics and argument restrictions. Side-effecting operations require separate design and approval with idempotency/confirmation.
- Validate arguments and responses with strict schemas and policy; block unapproved data classifications, sensitive identifiers, secrets and unexpected nested content. A deny decision must not echo unsafe material.
- Ensure any approved data flow is permitted in both directions: upstream receives arguments, Git host retains results, container consumes results. Apply output filtering and treat returned text as untrusted tool data, not higher-priority instructions.
- Use separate approved network egress policy on the gateway, restricted to known Git host and MCP endpoints. No arbitrary destination resolution from client input. Keep credentials local, redacted, scoped and rotated.
- Safely inspect Git blobs by immutable object ID; no checkout of untrusted trees, hooks, filters or submodule execution. Bound sizes, queue lengths, parsing resources and Git command timeouts. Validate filename, branch and object format. Never interpolate input in shell commands.

## Threat model

| Threat | Control |
|---|---|
| Spoofed request/response | Role-specific signature validation and request/commit binding |
| Replayed or edited requests | Durable unique identity, expiry, immutable request digest/ancestry check |
| Concurrent execution | Atomic fast-forward claim, unique ledger key, one active gateway |
| Prompt injection in result | Return data with trust labels; never reinterpret as orchestration instructions |
| Arbitrary egress or SSRF | Default deny; fixed configured destinations and constrained tool arguments |
| Credential leakage | Gateway-only secret store, redacted logs and validated payloads |
| Denial of service | Bounds, quotas, deadlines, limited workers, quarantine and alerts |
| Inappropriate persistence | Approved retention, encryption where required, minimal payloads, no sensitive data by default |

## Retention and audit

Git history can retain objects after ref deletion. Archive/prune only according to approved retention and repository provider guarantees; do not claim branch deletion is secure erasure. Record request ID, client identity, approved tool, policy version, timestamps, outcome, request/result digests and commit references in audit metadata. Do not log raw payloads. Access to Git and the local ledger must be audited.

## Production gate

Before connecting to any real endpoint, document the authorized Git repository, approved identities, tool allowlist, data classification, network and retention rules, incident owner, and explicit environment-owner/security approval. Provide a kill switch disabling dispatch while preserving safe diagnostic metadata. Stop on suspected tampering, unauthorized policy changes, or unknown side effects.
