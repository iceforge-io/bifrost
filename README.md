# Bifrost

**Iceforge · Git-based MCP gateway**

Bifrost is a proposed, explicitly authorized gateway for AI agents whose only permitted external transport is Git. A container-local client submits one MCP operation per request branch; an external Python worker polls the request repository, validates and executes approved operations, then commits a correlated response to the same branch. Both sides poll every 30 seconds.

## Project status

Design baseline only; no application code or deployment yet. Production use requires approval for the network boundary, data classifications, destinations and credentials.

## Documentation

- [Implementation plan](IMPLEMENTATION_PLAN.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Protocol](docs/PROTOCOL.md)
- [Security](docs/SECURITY.md)
- [Testing](docs/TEST_STRATEGY.md)
- [Implementation tasks](docs/IMPLEMENTATION_TASKS.md)
- [Agent instructions](AGENTS.md) and [Claude instructions](CLAUDE.md)

The code repository is `iceforge-io/bifrost`. The planned private runtime repository is `iceforge-io/bifrost-requests` (configurable). Request branches are named `feature/REQ-<unique-id>` and never merged into main.
