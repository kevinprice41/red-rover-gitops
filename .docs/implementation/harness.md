# Harness

Namespace `foundations` runs `harness`, `registry`, `session`, `orchestrator`, `worker`, and `eval`. All six use image `red-rover/harness:pin-at-release`. The process argument selects the role. Each Deployment has one replica. There is no ScaledObject in `platform/`.

Comment in `platform/instances/harness.yaml`: one replica of each control process. Workers scale later with KEDA. The evaluation service stores definitions and scores. Callers use the harness `/v1/evals` routes.

```mermaid
flowchart LR
  Caller["foundations"]
  Harness["harness.foundations.svc:8080"]
  Registry["registry"]
  Session["session"]
  Orch["orchestrator"]
  Worker["worker"]
  Eval["eval"]
  GW["semantic-gateway.foundations.svc:8080"]
  Hub["document-hub.foundations.svc:4177"]
  MCP["mcp.acme.svc:8080"]
  LLM["litellm.foundations.svc:4000"]
  CH["clickhouse-data.data"]

  Caller --> Harness
  Harness --> Registry
  Harness --> Session
  Harness --> Eval
  Harness --> GW
  Harness --> Hub
  Harness --> LLM
  Orch --> Session
  Worker --> GW
  Worker --> Hub
  Worker --> LLM
  Worker --> Session
  Worker --> MCP
  Eval --> Harness
  Eval --> GW
  Registry --> CH
  Session --> CH
  Orch --> CH
  Harness --> CH
  Eval --> CH
```

This repository has no `document-hub` or `mcp` Deployment. Those URLs are still set on the control and worker processes.

## Shared pod shape

Each process has its own ServiceAccount. Token automount is false. Node selector `workload: app`. Run as user and group 65534, non-root, RuntimeDefault seccomp. Drop all capabilities, no privilege escalation, read-only root filesystem, emptyDir `/tmp`. Listen on 8080. Readiness `/readyz`. Liveness `/healthz`. ClusterIP Service on 8080. Label `app.kubernetes.io/part-of: harness`.

| Process | Argument | Component label | Requests |
| --- | --- | --- | --- |
| `harness` | `control` | `harness-control` | 100m CPU, 256Mi |
| `registry` | `registry` | `harness-registry` | 50m CPU, 128Mi |
| `session` | `session` | `harness-session` | 50m CPU, 128Mi |
| `orchestrator` | `orchestrator` | `harness-orchestrator` | 50m CPU, 128Mi |
| `worker` | `worker` | `harness-worker` | 100m CPU, 256Mi |
| `eval` | `eval` | `harness-eval` | 50m CPU, 128Mi |

## Environment by process

### harness control

| Env | Value |
| --- | --- |
| `STORE_BACKEND` | `clickhouse` |
| `REQUIRE_AUTH` | `true` |
| `GATEWAY_URL` | `http://semantic-gateway.foundations.svc:8080` |
| `DOCUMENT_HUB_URL` | `http://document-hub.foundations.svc:4177` |
| `LITELLM_URL` | `http://litellm.foundations.svc:4000` |
| `REGISTRY_URL` | `http://registry.foundations.svc:8080` |
| `SESSION_URL` | `http://session.foundations.svc:8080` |
| `EVAL_URL` | `http://eval.foundations.svc:8080` |
| `CLICKHOUSE_HOST` | `clickhouse-data.data.svc.cluster.local` |
| `CLICKHOUSE_USER` | `agents_reader` |
| `ENVIRONMENT_ID` | ConfigMap `harness` key `environmentId` |
| `ISSUER_URL` | ConfigMap `harness` key `issuerUrl` |

### registry, session, orchestrator

All three set `STORE_BACKEND=clickhouse`, host `clickhouse-data.data.svc.cluster.local`, user `agents_writer`. Orchestrator also sets `SESSION_URL=http://session.foundations.svc:8080`.

### worker

Worker does not set ClickHouse credentials or `STORE_BACKEND`. It sets:

| Env | Value |
| --- | --- |
| `GATEWAY_URL` | `http://semantic-gateway.foundations.svc:8080` |
| `DOCUMENT_HUB_URL` | `http://document-hub.foundations.svc:4177` |
| `LITELLM_URL` | `http://litellm.foundations.svc:4000` |
| `SESSION_URL` | `http://session.foundations.svc:8080` |
| `MCP_BASE_URL` | `http://mcp.acme.svc:8080` |

### eval

| Env | Value |
| --- | --- |
| `STORE_BACKEND` | `clickhouse` |
| `REQUIRE_AUTH` | `true` |
| `HARNESS_URL` | `http://harness.foundations.svc:8080` |
| `GATEWAY_URL` | `http://semantic-gateway.foundations.svc:8080` |
| `CLICKHOUSE_HOST` | `clickhouse-data.data.svc.cluster.local` |
| `CLICKHOUSE_USER` | `evals_writer` |
| `ENVIRONMENT_ID` | ConfigMap `harness` key `environmentId` |
| `ISSUER_URL` | ConfigMap `harness` key `issuerUrl` |

Passwords come from Secret `clickhouse-users` projected into namespace `foundations`.

## ConfigMap `harness`

`environments/acme-primary/prerequisites/harness-config.yaml`:

| Key | Current value |
| --- | --- |
| `clientId` | `acme` |
| `environmentId` | `acme-primary` |
| `issuerUrl` | `https://auth.REPLACE_WITH_ENVIRONMENT_DOMAIN/realms/red-rover` |

## Schema

ClickHouse migrate Job applies databases `agents` and `evals` and tables:

- `agents.sessions`, `agents.runs`, `agents.turns`, `agents.plans`, `agents.checkpoints`, `agents.facts`, `agents.registry`, `agents.run_events`
- `evals.definitions`, `evals.cases_def`, `evals.fixtures`, `evals.executions`, `evals.case_results`

Turns, checkpoints, facts, and run events TTL 90 days. Eval executions and case results TTL 365 days.

## Observability and health

PodMonitor `harness` scrapes `/metrics` on port `http` for pods labeled `app.kubernetes.io/part-of: harness`.

The `instances` wave includes these Deployments. They are not in the health-check list.

## Network

Namespace `foundations` default-denies Ingress and Egress.

Foundations egress from `allow-dns-identity-and-vpc`:

- DNS in `kube-system`
- Pod Identity
- TCP 443 to `10.64.0.0/16`
- `data` TCP 4222, 8123, and 9000
- `observability` TCP 4317 and 4318
- `identity` TCP 8080
- other foundations pods TCP 8080, 4177, and 4000

`allow-worker-to-mcp` lets worker pods egress to `acme` on TCP 8080.

`allow-harness-ingress` admits TCP 8080 from other foundations pods and from `observability`. Client namespace `acme` cannot reach harness control.

## Versions and products

`versions.yaml` does not list the harness image.

The storefront contract example includes ScaledObject `storefront-consumer` in namespace `acme` targeting a Deployment named `storefront-consumer`. That Deployment is not in this repository. KEDA is installed. Product ScaledObjects are not applied.

There is no OpenShell HelmRelease in this repository.
