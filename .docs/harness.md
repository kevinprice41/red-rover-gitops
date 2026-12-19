# Agent harness operations

Namespace `agents` runs the control plane, the capability registry, the session service, the orchestrator, and the review worker. All five processes come from image `red-rover/harness`. The process argument selects the role. The control plane is cluster DNS only.

```mermaid
flowchart LR
  Apps["apps · BFF and workbench"] --> Harness["harness.agents.svc:8080"]
  Harness --> Registry["registry"]
  Harness --> Session["session"]
  Harness --> Orch["orchestrator"]
  Orch --> Worker["worker"]
  Worker --> MCP["apps MCP"]
  Worker --> GW["semantic gateway"]
  Worker --> Lite["LiteLLM"]
  Session --> CH["ClickHouse agents"]
```

The control plane accepts `POST /v1/runs`. A run pins a generation and a workflow version before any step is dispatched. The worker reads product facts through MCP and knowledge through `semantic-gateway.knowledge.svc:8080`. It does not write Loom, and it has no AWS identity.

OpenShell joins on a later tag. Until then the worker is a restricted Deployment with the same allow-list.

| Signal | Where an operator reads it |
| --- | --- |
| Control plane, registry, session, orchestrator, worker up | Deployments in `agents`. Each serves `/healthz`, `/readyz`, and `/metrics` on port 8080 |
| Run accepted | `GET /v1/runs/{runId}` on `harness.agents.svc:8080` |
| Session checkpoint | Session service, or ClickHouse `agents.checkpoints` through `agents_reader` |
| Capability digest | `GET /v1/status` |

ClickHouse database `agents` and users `agents_writer` and `agents_reader` are applied by Job `clickhouse-migrate`. The processes do not create tables on startup.

Issuer and environment id come from ConfigMap `harness` in the environment overlay.
