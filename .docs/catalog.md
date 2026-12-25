# Platform catalog

Releases in the review profile. Chart repositories and the pin step are in [`versions.yaml`](../versions.yaml). Upstream charts are not copied here. Each `charts/<name>/` directory is a wrapper plus the values that carry an architecture decision.

Node placement uses labels that already exist on the managed node groups: `workload: system` and `workload: app`. The admin group is tainted `workload=admin:NoSchedule`. DaemonSets tolerate that taint. Other platform pods do not.

## Waves and charts

| HelmRelease | Upstream chart | Namespace | Nodes | AWS identity |
| --- | --- | --- | --- | --- |
| `aws-load-balancer-controller` | eks-charts `aws-load-balancer-controller` | `kube-system` | system | Existing role `RedRoverAwsLbc-<client>-<environment>` on `aws-load-balancer-controller` |
| `external-dns` | external-dns | `external-dns` | system | New. Route 53 change on the public and private zones |
| `external-secrets` | external-secrets | `external-secrets` | system | New. `GetSecretValue` on the environment secrets prefix |
| `metrics-server` | metrics-server | `kube-system` | system | None |
| `keda` | kedacore `keda` | `keda` | system | None. JetStream scaler is built in |
| `velero` | velero | `velero` | system, node agent on all nodes | Existing role on `velero` |
| `node-exporter` | prometheus-node-exporter | `observability-node` | all nodes | None |
| `monitoring` | kube-prometheus-stack | `observability` | app | None |
| `loki` | grafana-community `loki` | `observability` | app | New. Telemetry bucket prefix `loki/` |
| `tempo` | grafana-community `tempo` | `observability` | app | New. Telemetry bucket prefix `tempo/` |
| `collector-gateway` | opentelemetry-collector | `observability` | system | None. Writes to Loki, Tempo, and ClickHouse over the cluster network |
| `collector-agent` | opentelemetry-collector | `observability-node` | all nodes | None |
| `nats` | nats | `data` | app | None |
| `clickhouse-operator` | altinity clickhouse-operator | `clickhouse-operator` | system | None |
| `cloudnative-pg` | cloudnative-pg | `cnpg-system` | system | None |
| `keycloak` | codecentric `keycloakx` | `identity` | app | None. Database password from External Secrets |
| `cert-manager` | cert-manager | `cert-manager` | system | None until the Private CA issuer |
| `aws-privateca-issuer` | aws-privateca-issuer | `cert-manager` | system | New, only when `privateCa` is true |
| `litellm` | litellm | `inference` | app | Existing `RedRoverBedrockGateway` on `model-gateway`, namespace `inference` |

Instance manifests, applied after the operators are Ready:

| Manifest | Namespace | Creates |
| --- | --- | --- |
| `clickhouse.yaml` | `data` | One shard, one replica. Users `product_writer`, `telemetry_writer`, `audit_writer`, `exporter`, `grafana`, `loom_writer`, `knowledge_writer`, `knowledge_reader`, `agents_writer`, `agents_reader`, `evals_writer`, `evals_reader`, `schema_migrator` |
| `clickhouse/` | `data` | Job `clickhouse-migrate`. Applies numbered SQL files and records them in `default.schema_migrations` |
| `clickhouse-export.yaml` | `data` | Daily CronJob. Reads `audit` and `telemetry`, writes Parquet to the environment bucket |
| `clickhouse-backup.yaml` | `data` | Daily `BACKUP` to the backup bucket, and a monthly restore rehearsal. Includes `loom`, `loom_telemetry`, `knowledge`, `agents`, and `evals` |
| `knowledge.yaml` | `knowledge` | Projector, semantic runtime, and semantic gateway from image `red-rover/graph`. One replica each |
| `harness.yaml` | `agents` | Control plane, registry, session service, orchestrator, review worker, and evaluation service from image `red-rover/harness` |
| `keycloak-db.yaml` | `identity` | CloudNativePG `Cluster` `keycloak-db`, one instance, database `keycloak` |
| `dashboards.yaml` | `observability` | Offer-latency dashboard and the authorization-decision table |
| `rules.yaml` | `observability` | Offer-latency alert and a watchdog |

## Namespaces

```mermaid
flowchart TB
  subgraph restricted [restricted]
    apps[apps]
    agents[agents]
    inference[inference]
    knowledge[knowledge]
  end
  subgraph baseline [baseline]
    data[data]
    identity[identity]
    observability[observability]
    ops[keda velero external-dns external-secrets cnpg-system clickhouse-operator]
  end
  subgraph privileged [privileged]
    node[observability-node]
  end
```

| Namespace | Admission | What runs there |
| --- | --- | --- |
| `apps` | restricted | Experience shell, BFF, domain APIs, MCP servers. Product path |
| `agents` | restricted | Harness control plane, registry, session service, orchestrator, review workers, and evaluation service. OpenShell joins on a later tag |
| `inference` | restricted | LiteLLM |
| `data` | baseline | NATS JetStream, ClickHouse |
| `knowledge` | restricted | Document projector, semantic runtime, semantic gateway |
| `identity` | baseline | Keycloak and its Postgres cluster |
| `observability` | baseline | Prometheus, Alertmanager, Grafana, Loki, Tempo, collector gateway |
| `observability-node` | privileged | Log agent and node-exporter. They mount host paths. The privileged label is limited to this namespace |
| `keda`, `velero`, `external-dns`, `external-secrets`, `cnpg-system`, `clickhouse-operator` | baseline | Operators |

`kube-system` stays on the EKS baseline. The load balancer controller and metrics-server join it because their Pod Identity associations and chart defaults already use that namespace.

A namespace without `red-rover.io/metrics: "true"` is outside the Prometheus namespace selector.

## Product attach point

The environment path `products/` is where a product HelmRelease lives. The platform waves do not contain the shell, the BFF, or the domain services. GitHub Actions vendors the product chart into `products/<service>/chart`, pins the environment ECR digest, and opens the pull request. Flux applies the merge. The review shape is [`environments/acme-primary/products/examples/`](../environments/acme-primary/products/examples/).

| Item | Value |
| --- | --- |
| Namespace | `apps` |
| Chart | Vendored in this repository. HelmRelease `sourceRef` is `GitRepository/gitops` |
| Image | `red-rover/<client>/<environment>/app`, digest pin, `linux/arm64` |
| Service account | Per service. Configuration comes from an ExternalSecret. A pod receives its own Pod Identity only when it calls AWS. That association is namespace `apps`. |
| Domain replicas | `1` while that service holds the DuckDB writer |
| Probes | `GET /healthz` live, `GET /readyz` only while the writer holds the file lock |
| Metrics | ServiceMonitor in a namespace labeled `red-rover.io/metrics`, histogram `http_server_request_duration_seconds` |
| Traces and logs | `OTEL_EXPORTER_OTLP_ENDPOINT=http://collector-gateway.observability.svc:4317` |
| Audit log | The authorize decision sets `red-rover.record=audit` plus subject, actor, resource, action, decision, and policy version. Tokens stay off the record. The resource is a hub id when the decision should become an observation. |
| Knowledge | `http://semantic-gateway.knowledge.svc:8080`. Read tools only. Label `red-rover.io/knowledge-id` with the hub id the workload implements, when the cluster observer should record it. |
| Ingress | Class `alb`, paths `/` and `/api` only |
| Scale | A ScaledObject in `agents` names the JetStream consumer. Workers ack after success |
| Network policy | The promotion pull request adds any peer the review allow-list does not already name |

OpenShell joins `platform/services` on a later tag: CRDs and the controller first, the gateway HelmRelease second, both mirrored to ECR. Namespace `agents` is already created so that tag does not invent a new place for workers.

## Pod security and scheduling

Restricted namespaces force non-root, a read-only root filesystem, and dropped capabilities on product pods. Platform charts set the same on Grafana, Prometheus, Loki, and Tempo even though their namespace is baseline.

The collector agent and node-exporter need host log mounts, so they run in `observability-node` with privileged admission. Their mounts are read-only and limited to the log path and the proc and sys paths the node-exporter chart requires.

Review-profile requests are small and one replica, except the load balancer controller at two replicas so an Ingress change survives a single system-node drain. Two `t4g.medium` system nodes are the current default. Sum the rendered requests and confirm a drain still fits before the first install. Raise the system instance type in the EKS stack if it does not.

Stateful pods use `nodeSelector: workload: app` in this profile. A later `data` node group, tainted and larger, is the right home for ClickHouse, NATS, Prometheus, Loki, and Tempo. The knowledge processes are stateless and stay on the app group until that move. This profile does not add that group.
