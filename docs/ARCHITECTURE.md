# Architecture

## Logical topology

```mermaid
flowchart LR
  subgraph C["Restricted container"]
    A["Claude"]
    P["Local stdio MCP proxy / CLI"]
    A --> P
  end
  subgraph G["Approved private Git transport"]
    R["bifrost-requests: feature/REQ-id"]
  end
  subgraph E["Approved external environment"]
    W["Python gateway watcher"]
    D["Validation and policy"]
    L[("SQLite execution ledger")]
    M["MCP executor"]
    S["Allowlisted MCP service"]
    W --> D --> M --> S
    W <--> L
    M <--> L
  end
  P -->|Submit via Git| R
  P -->|Poll every 30s| R
  W -->|Poll every 30s| R
  W -->|Publish signed response| R
```

The Git host is the sole shared transport. The upstream service may use a separately approved MCP transport (stdio or Streamable HTTP), but the container cannot reach it directly. Neither the client nor request payload configures upstream destinations. The proxy terminates local MCP independently of the upstream session. MVP is stateless tool discovery and invocations, not a transparent transport for arbitrary sessions or bidirectional notifications.

## Request journey

```mermaid
sequenceDiagram
  participant C as Claude
  participant P as Local proxy
  participant G as Git repository
  participant W as Gateway
  participant L as Durable ledger
  participant M as Approved MCP server
  C->>P: tools/call
  P->>G: Commit request and push new branch
  loop Every 30 seconds until deadline
    P->>G: Fetch exact branch
  end
  W->>G: Discover matching branches (30s cadence)
  G-->>W: Request commit
  W->>W: Verify identity, schema, policy
  W->>G: Fast-forward signed claim
  W->>L: Record execution intent
  W->>M: Execute permitted operation
  M-->>W: MCP result
  W->>L: Persist terminal response
  W->>G: Fast-forward signed response
  P->>G: Fetch exact branch
  G-->>P: Correlated response
  P->>P: Verify signature and original request identity
  P-->>C: MCP result or error
```

## Responsibilities

| Component | Responsibility |
|---|---|
| Local proxy | MCP tool naming/mapping, cached approved tool metadata, request correlation |
| Client CLI | Submit, wait, status; save request ID and resume on process restart |
| Git transport | Isolated work area, immutable commit reads, compare before append, bounded command outputs/timeouts |
| Watcher | Poll, discover new/changed heads, reconcile claims/results, bounded queue |
| Dispatcher | Verify authorization and policy; route only to an approved configured alias |
| Executor | Use pinned MCP SDK, establish supported session, invoke approved tool with deadline |
| Ledger | Durable intent, result, publication state, quarantine and reconciliation |
| Admin | Health, inventory, audit, controlled retention and resolution |

## Planned CLI contract

- bifrost proxy --config client.yaml
- bifrost call --server demo --tool echo --args '{"text":"synthetic"}'
- bifrost call ... --async
- bifrost wait REQ-id
- bifrost status REQ-id
- bifrost gateway --config gateway.yaml
- bifrost health

No arbitrary command execution tool is included. Use namespaced allowlisted tools; detect naming collisions deterministically. Cache signed catalog metadata with expiry, not credentials. The CLI fallback is necessary if Claude does not permit local stdio or ends a tool call before the Git polling cycle completes.

## Deployment

Separate client and gateway images, separate Git identities, gateway-only upstream credentials. Docker Compose test topology: client and Git share one isolated network; gateway joins Git and a second test network containing a synthetic MCP server. Client has no route to the second network. This topology is a local acceptance test, not authorization to deploy into a managed environment.

Operational indicators: queue depth/age, poll success and age, invocation latency, publication lag, terminal outcome counts, uncertainty/quarantine counts. Log IDs and timing rather than payloads. Health checks distinguish Git connectivity and upstream readiness. Preserve a ledger and alert on backlog growth or signature failures.
