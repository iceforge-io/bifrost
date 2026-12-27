# Bifrost

**Iceforge · Git-based MCP gateway**

Bifrost is a proposed, explicitly authorized gateway for AI agents whose only permitted external transport is Git. A container-local client submits one MCP operation per request branch; an external Python worker polls the request repository, validates and executes approved operations, then commits a correlated response to the same branch. Both sides poll every 30 seconds.

## Project status

A local synthetic MVP is implemented on this branch. It includes a signed Git protocol, client CLI, Python gateway, policy, SQLite execution ledger and local stdio MCP proxy. The integration suite uses a real local Git remote and synthetic MCP server. Production use requires approval for the network boundary, data classifications, destinations and credentials. See [Quickstart](docs/QUICKSTART.md) for setup and known limits.

## Run the local demo

See [Quickstart](docs/QUICKSTART.md) for installation, key generation, sample call, Claude configuration and recovery.

## Documentation

- [Implementation plan](IMPLEMENTATION_PLAN.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Protocol](docs/PROTOCOL.md)
- [Security](docs/SECURITY.md)
- [Testing](docs/TEST_STRATEGY.md)
- [Implementation tasks](docs/IMPLEMENTATION_TASKS.md)
- [Agent instructions](AGENTS.md) and [Claude instructions](CLAUDE.md)

The code repository is `iceforge-io/bifrost`. The planned private runtime repository is `iceforge-io/bifrost-requests` (configurable). Request branches are named `feature/REQ-<unique-id>` and never merged into main.
