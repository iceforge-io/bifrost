# Claude Code instructions

Bifrost is at the architecture and planning stage. Follow [AGENTS.md](AGENTS.md) and [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

Implement tasks in dependency order according to [the backlog](docs/IMPLEMENTATION_TASKS.md). Prioritize a reproducible local demo: a simulated Claude client, Git remote, Python gateway and synthetic MCP server. Use only authorized Git connectivity and safe local fixtures. Do not deploy to a managed network or use real upstream credentials without separate documented approval.

Before coding, read protocol and security docs. Confirm the chosen MCP SDK supports the local stdio workflow and the caller timeout. Keep the wire protocol independent of Git hosting vendor. Run tests and lint, report evidence, and keep response publication separate from upstream execution. Default deny any tool not explicitly approved. Never implement a general external-access tunnel.
