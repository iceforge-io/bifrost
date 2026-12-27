# Agent instructions

This repository defines Bifrost, an explicitly authorized Git-based MCP gateway. Read README.md, IMPLEMENTATION_PLAN.md and docs/ before modifying anything.

- Work incrementally on the ordered backlog in docs/IMPLEMENTATION_TASKS.md. Preserve one request per branch and the 30-second default polling interval on both ends.
- Never create additional network routes, circumvent environment policies, or deploy without authorization. Development and integration tests use a local synthetic MCP server and temporary bare Git remote. Never send real data or credentials into test fixtures or Git.
- Default-deny policy, signed envelopes, strict validation, least privilege and durable execution state are mandatory release conditions. No arbitrary endpoints, commands, generic forwarding or mutable tool operations in the MVP.
- Use native Git with argument lists, timeouts and isolated object reads. Never execute untrusted Git tree content or use force pushes. Keep stdout reserved for MCP protocol messages in stdio mode; diagnostics to stderr.
- Preserve request IDs and correlate against original request commit. Separate execution from publication retries. Do not claim exactly-once semantics for an external operation.
- Verify official SDK versions before choosing implementation APIs; pin dependencies. Use Python 3.12+, Ruff and pytest; add type hints and tests. Keep changes reviewable and report test outcomes and open risks.
- Do not store secrets, real endpoints, corporate details or classified data in the repo. Example configs use fictitious aliases. Do not enable any real MCP server by default.
- Update architecture/protocol docs and tests when changing a contract. Do not silently broaden scope. Ask for missing policy/authorization decisions before implementation requiring them.
