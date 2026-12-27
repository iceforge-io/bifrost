# Bifrost implementation plan

Status: proposed design, not implemented  
Owner: Iceforge  
Objective: provide an authorized MCP gateway where an isolated Claude runtime has Git as its only approved external communication channel.

## Scope and requirements

- Source repository: iceforge-io/bifrost; private runtime repository: iceforge-io/bifrost-requests (configurable).
- One immutable request per feature/REQ-<unique-id> branch. Response committed to the same branch. No merging or rewriting history.
- Client and gateway independently poll remote Git every 30 seconds by default, configurable for tests.
- A Python service outside the container invokes approved external MCP servers using a server-side registry. A container-local stdio MCP proxy is preferred; CLI submit/wait is the fallback.
- MVP supports tools/list and tools/call for approved read-only tools in an authorized test setting. Mutating tools, resource/prompt forwarding, batching, streaming, HA and general internet access are out of scope.
- Git is the only inter-environment transport. Never establish a new route around the isolation policy. Deployment is contingent on explicit environment-owner approval of this transport and data flow.

## Proposed technical stack

Python 3.12+, official Python MCP SDK, asyncio, Pydantic, PyYAML, SQLite (durable gateway ledger), native Git via subprocess, Typer CLI, pytest, Ruff, uv and Docker. Verify supported MCP SDK and Claude Code configuration against current official documentation at implementation time; pin tested dependencies and build images before entering any offline container.

## Repository layout (planned)

    src/bifrost/
      client/        proxy, tool_catalog, request_manager, response_poller
      gateway/       daemon, watcher, dispatcher, executor, recovery, ledger
      transport/     git_api, branch_store
      protocol/      models, validation, signing
      security/      authorization, data_policy
      cli.py
      config.py
    schemas/         request, response, claim, ack schemas
    config/          client.example.yaml, gateway.example.yaml, policy.example.yaml
    tests/           unit, integration, e2e, recovery
    deployment/      Dockerfiles, compose sandbox, service template
    docs/            architecture, protocol, security, tests, operations
    pyproject.toml
    uv.lock
    Makefile

## Phases and gates

| Phase | Work | Acceptance gate |
|---|---|---|
| 0 | Verify authorization, Git host capabilities, identities, retention, offline packaging and Claude local MCP support | Written owner approval for deployment; synthetic data only before approval |
| 1 | Package, schema and examples, config parsing, fake MCP server | Build reproducibly; validate positive and negative fixtures |
| 2 | Git branch transport and client CLI against local bare remote | Request and response on same branch, no collisions, resume and timeouts |
| 3 | Gateway polling, claim/ledger, read-only fake upstream | Discovery and invocation work, no duplicate execution on publication retry |
| 4 | Local stdio MCP proxy, approved cached tool catalog, CLI fallback | End-to-end call in isolated test network; measured caller timeout sufficient |
| 5 | Security and failure recovery | Invalid signatures, tampering, unknown tools, oversize payloads and unauthorized routes fail closed |
| 6 | Packaging, operational runbook, staging deployment | Reproducible images, runbook and full acceptance suite; security review before any live endpoint |

## Latency and concurrency

Two independent 30-second polling phases contribute roughly 30 seconds mean, up to 60 seconds nominal total wait, excluding Git operations, queueing and execution. Set end-to-end deadlines to accommodate that plus the permitted upstream timeout. Use a monotonic client wait deadline, UTC timestamps in messages, bounded worker concurrency, a single daemon initially, and backoff on repository outages. A timeout stops local waiting but is not proof of upstream cancellation. The CLI must retain a request ID for later retrieval.

## Implementation decisions

- Separate immutable identity (request ID and original commit) from transport head and runtime state.
- Each request has a globally unique UUID; do not create a shared counter.
- Git is durable but not a queue with exactly-once guarantees. Persist completed output before publishing; never replay an uncertain non-idempotent operation. MVP prohibits mutations.
- Use a local SQLite ledger on persistent storage; reconcile it against remote signed artifacts on restart. Explicitly quarantine inconsistent requests.
- Do not accept endpoint URLs, shell commands, executable configs, credentials or new tools from requests. Approve each destination and tool explicitly.
- Git transport is provider-neutral; hosting must support private repositories, suitable access controls and audit.
- Initial targets: client and gateway Python packages in one repo; distinct deployment profiles and credentials. No live external service configuration in Git.

## Definition of done

A reproducible synthetic end-to-end demo proves Claude (or simulator) can submit an allowlisted MCP operation via Git, receive a signed result on the same branch with no direct route to the upstream server, and recover from transport failures. Test evidence, supported version pins, a threat review and operational instructions are required. No production enablement without separate approval.

See [architecture](docs/ARCHITECTURE.md), [protocol](docs/PROTOCOL.md), [security](docs/SECURITY.md), [tests](docs/TEST_STRATEGY.md) and [task backlog](docs/IMPLEMENTATION_TASKS.md).
