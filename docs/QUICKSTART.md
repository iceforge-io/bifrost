# Local synthetic demonstration

The implementation is a working local MVP, not a production-ready control boundary.
Use Python 3.12+, Git, and an environment permitted to install the pinned direct dependencies.
The SDK adapter was tested against MCP Python SDK 1.29.0. Transitive dependency lock and container build are pending.

## Install

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
```

## Start two independent processes

Generate a temporary **local** bare requests repository, two Ed25519 keypairs and restrictive synthetic configurations:

```sh
python scripts/bootstrap_demo.py /tmp/bifrost-demo
```

In terminal A (external worker simulation):

```sh
bifrost gateway --config /tmp/bifrost-demo/gateway.yaml
```

In terminal B (client simulation):

```sh
bifrost list --config /tmp/bifrost-demo/client.yaml --server demo
bifrost call --config /tmp/bifrost-demo/client.yaml --server demo --tool echo --args '{"text":"synthetic"}'
```

Both sides poll every 30 seconds by default. The client prints the request ID before it waits.
The synthetic echo server runs as a separate local MCP stdio process via the official SDK.
Each request creates a branch with three append-only commits (request, claim, response).
Inspect the branch with Git, using the printed request ID:

```sh
git --git-dir=/tmp/bifrost-demo/requests.git log --oneline feature/REQ-<UUID>
git --git-dir=/tmp/bifrost-demo/requests.git show feature/REQ-<UUID>:response.json
```

To test asynchronous use, add the --async flag to call. Use status, wait or resume with the same ID and config. 
A timed-out call is not necessarily canceled. Never resubmit a new ID to retry an uncertain external operation.

## Claude local stdio configuration

Only in a Claude environment that supports the local subprocess feature, configure the generated client file:

```json
{
  "mcpServers": {
    "bifrost": {
      "type": "stdio",
      "command": "/absolute/path/to/.venv/bin/bifrost",
      "args": ["proxy", "--config", "/tmp/bifrost-demo/client.yaml"]
    }
  }
}
```

The proxy exposes demo__echo, validates its local catalog, and invokes the Git transport asynchronously.
The gateway independently checks signed identity, allowlisted tool policy, schema and response correlation.
No credential is included in the request repo. In a real isolated runtime, client and gateway private keys
must never be co-located; the bootstrap script co-locates them solely for local testing.

## External gateway configuration (not enabled by the demo)

A gateway operator may configure a fixed named stdio service or a fixed HTTPS Streamable HTTP MCP
endpoint only after the environment owner has approved the endpoint, allowed tools, data classifications,
and transport. The gateway supports an operator-local authorization reference and a token environment
variable, but neither is a substitute for formal policy, egress controls, secret storage or review.
The remote tool must be read-only and explicitly granted to a client, with constrained input and full result schemas.
The client cannot supply URLs, commands or credentials. The default synthetic mode rejects everything
except the bundled demo module.

The current MVP filters out non-text MCP content, arbitrary metadata and schema-invalid outputs.
tools/list returns the approved local contract rather than unfiltered upstream tool inventory. The client
catalog is locally configured, not a dynamic signed catalog refresh. Both are intentional MVP limits.

## Operations

- Stop the daemon to disable new dispatch. A canceled in-flight execution is UNCERTAIN on restart.
- Keep the SQLite ledger and its WAL on durable local storage. Run exactly one active gateway per ledger.
- A failed response push leaves the response in SQLite; restart to republish without executing again.
- A lost ledger combined with a signed claim is treated as UNCERTAIN, never automatically replayed.
- Log messages contain request IDs and error types, not payload contents. Review all claim and result commits
  before manual interventions. Do not delete active branches or claim secure erasure from branch deletion.
- Use private repositories with appropriate access, protected main, no force pushes, restricted Git identities,
  no request-branch CI, and independent egress controls.

## Current limitations / release blockers

The local integration suite exercises real Git and real MCP stdio, including proxy, denial, signatures,
concurrent claims and injected failures. The network-separated Docker topology, real Claude Code,
live HTTPS service, full dependency lock, CI workflows, metrics, robust cross-host coordination,
key rotation and production security review are not validated here. The provided Dockerfile is an
unverified packaging starting point. Do not deploy to a managed network until the authorization and
security/release tasks are complete.
