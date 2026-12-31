# Observability

```mermaid
flowchart LR
  Pods["Pods"]
  Agent["collector-agent DaemonSet"]
  GW["collector-gateway"]
  Prom["Prometheus"]
  Loki["Loki"]
  Tempo["Tempo"]
  CH["ClickHouse"]
  Graf["Grafana"]

  Pods -->|"scrape"| Prom
  Pods -->|"OTLP 4317/4318"| GW
  Pods -->|"stdout"| Agent
  Agent -->|"OTLP 4317"| GW
  GW --> Loki
  GW --> Tempo
  GW --> CH
  Prom --> Graf
  Loki --> Graf
  Tempo --> Graf
  CH --> Graf
```

In-cluster OTLP is plaintext in this profile. The `private-ca` wave is not attached to `acme-primary`.

## Collection

### collector-agent

HelmRelease `collector-agent` targets `observability-node`. Mode `daemonset`. Image repository `otel/opentelemetry-collector-contrib`. Tolerates every taint. Requests 50m CPU and 128Mi. Limit 256Mi.

Receivers: `file_log` only. Include `/var/log/pods/*/*/*.log`. Exclude `/var/log/pods/observability-node_*/*/*.log`. `start_at: end`. Operators: container parser, then JSON parser when the body matches `^\s*\{`. JSON stdout, including audit lines, becomes log attributes. The gateway later routes `red-rover.record=audit` from those attributes.

Processors: `memory_limiter` at 75 percent with 15 percent spike, then `k8s_attributes` extracting namespace, pod, and deployment name.

Exporter: `otlp_grpc` to `collector-gateway.observability.svc.cluster.local:4317` with insecure TLS and a sending queue.

OTLP, Jaeger, Zipkin, and Prometheus receivers are disabled. Trace and metric pipelines are null.

### collector-gateway

HelmRelease `collector-gateway` targets `observability`. Mode `deployment`. One replica. Node selector `workload: system`. Label `red-rover.io/component: collector-gateway`. `dependsOn` Loki and Tempo. `disableWait: true` because ClickHouse passwords arrive later.

Receivers: OTLP gRPC `0.0.0.0:4317` and HTTP `0.0.0.0:4318`. Jaeger, Zipkin, and Prometheus receivers are null.

Processors:

| Processor | Behavior |
| --- | --- |
| `memory_limiter` | 75 percent, 15 percent spike, 1s check |
| `attributes/redact` | delete `http.request.header.authorization` and `url.query` |
| `transform/sample_key` | set `red-rover.sample_key` to SHA256 of observed time, time, and body |
| `probabilistic_sampler` | 10 percent for traces |
| `probabilistic_sampler/logs` | 10 percent from `red-rover.sample_key` |
| `attributes/drop_sample_key` | delete the sample key |
| `filter/only_audit` | keep logs where `red-rover.record == audit` |
| `filter/drop_audit` | drop logs where `red-rover.record == audit` |

Exporters:

| Exporter | Destination | TTL / notes |
| --- | --- | --- |
| `otlp_http/loki` | `http://loki-gateway.observability.svc.cluster.local/otlp` | sending queue, batch min 1024, flush 5s |
| `otlp_grpc/tempo` | `tempo.observability.svc.cluster.local:4317` insecure | same queue |
| `clickhouse/telemetry` | `tcp://clickhouse-data.data.svc.cluster.local:9000` database `telemetry` user `telemetry_writer` | `create_schema: true`, TTL `720h` |
| `clickhouse/audit` | same host database `audit` user `audit_writer` | `create_schema: true`, TTL `2160h` |

Passwords come from Secret `clickhouse-users` keys `telemetry_writer` and `audit_writer`.

Pipelines:

| Pipeline | Path |
| --- | --- |
| `logs` | OTLP → memory limiter → redact → Loki |
| `traces` | OTLP → memory limiter → redact → Tempo |
| `logs/analytics` | OTLP → limiter → redact → drop audit → sample key → 10 percent sample → drop sample key → ClickHouse `telemetry` |
| `traces/analytics` | OTLP → limiter → redact → 10 percent sample → ClickHouse `telemetry` |
| `logs/audit` | OTLP → limiter → redact → only audit → ClickHouse `audit` |

Metrics pipeline is null. Every accepted log and trace goes to Loki or Tempo. ClickHouse `telemetry` receives a 10 percent sample of non-audit logs and of traces. ClickHouse `audit` receives every log with `red-rover.record=audit`.

NetworkPolicy `allow-collector-ingest` admits TCP 4317 and 4318 from namespaces labeled `red-rover.io/metrics: "true"`.

## Metrics

HelmRelease `monitoring` installs kube-prometheus-stack into `observability`. `fullnameOverride: monitoring`. Node-exporter inside this chart is disabled. Default rules are created. Prometheus Operator uses EndpointSlice kubelet endpoints.

Prometheus:

- one replica
- retention `15d` and `45GB`
- exemplar storage on
- remote write receiver on
- out-of-order window `5m`
- ServiceMonitor and PodMonitor discovery limited to namespaces labeled `red-rover.io/metrics: "true"`
- `serviceMonitorSelectorNilUsesHelmValues: false` and the PodMonitor equivalent, so unlabeled monitors are ignored
- `ruleSelectorNilUsesHelmValues: false` and `ruleNamespaceSelector: {}`, so rules from any namespace are selected
- volume 50Gi `red-rover-gp3` ReadWriteOnce
- node selector `workload: app`
- requests 200m CPU and 1Gi
- security context runAsNonRoot, user 1000, fsGroup 2000

Alertmanager: one replica, config Secret `alertmanager-config`, node selector `workload: app`.

kube-state-metrics: node selector `workload: system`.

`disableWait: true` because Grafana admin, Grafana OAuth, Alertmanager config, and ClickHouse grafana password arrive in `environment-secrets`.

Node exporter is HelmRelease `node-exporter` in `observability-node`.

Knowledge PodMonitor `knowledge` and harness PodMonitor `harness` scrape `/metrics` on port `http` and carry label `red-rover.io/metrics: "true"`.

## Logs

Loki `deploymentMode: Monolithic`. Auth disabled. Replication factor 1. Schema from `2024-04-01`, store `tsdb`, object store `s3`, schema `v13`, index prefix `loki_index_`, period 24h.

Chart defaults and the environment overlay both set chunks, ruler, and admin buckets to `REPLACE_WITH_TELEMETRY_BUCKET` in region `us-east-1`.

Retention `744h`. Max 15 label names. Reject old samples older than `168h`. Structured metadata allowed. Compaction every 10m. Retention enabled. Delete request store S3.

Single binary: one replica, 20Gi `red-rover-gp3`, requests 100m CPU and 512Mi, label `red-rover.io/aws-api: s3`. Read, write, and backend replicas are 0. Caches off. Gateway enabled, one replica.

ServiceAccount name `loki`.

## Traces

Tempo `fullnameOverride: tempo`. Retention `168h`. Reporting disabled. OTLP gRPC and HTTP receivers on 4317 and 4318. Metrics generator enabled, remote write to `http://monitoring-prometheus.observability.svc.cluster.local:9090/api/v1/write`, processors `service-graphs` and `span-metrics`.

Storage backend S3. Chart default and overlay bucket `REPLACE_WITH_TELEMETRY_BUCKET`, endpoint `s3.us-east-1.amazonaws.com`.

One replica, 10Gi `red-rover-gp3`, requests 100m CPU and 512Mi, memory limit 1Gi, label `red-rover.io/aws-api: s3`. ServiceAccount name `tempo`.

Applications export to the collector gateway. Tempo is not the application receiver.

## Grafana

Chart values enable Grafana, one replica, Recreate strategy, persistence 2Gi `red-rover-gp3`. Admin credentials come from Secret `grafana-admin` keys `username` and `password`. Anonymous auth is off. XSS protection header is off. Content security policy is on.

OAuth:

- enabled, name Keycloak, sign-up allowed
- scopes `openid email profile groups`
- client id `grafana`
- client secret from file `/etc/secrets/auth_generic_oauth/client_secret` mounted from Secret `grafana-oauth`
- role path: `grafana-admins` → Admin, `grafana-editors` → Editor, otherwise Viewer

Environment overlay pins image `123456789012.dkr.ecr.us-east-1.amazonaws.com/red-rover/acme/primary/platform/grafana:pin-at-release`. Chart comment: the mirrored image already contains `grafana-clickhouse-datasource`. Plugins list is empty. The pod has no route to grafana.com.

OAuth URLs in the overlay:

- `https://auth.primary.acme.platform.example/realms/red-rover/protocol/openid-connect/auth`
- `.../token`
- `.../userinfo`

Sidecar loads dashboards labeled `red-rover.io/dashboard` and datasources labeled `red-rover.io/datasource` from namespace `observability`.

Additional datasources:

| Name | UID | URL or host |
| --- | --- | --- |
| Loki | `loki` | `http://loki-gateway.observability.svc.cluster.local`. Derived field TraceID links to Tempo |
| Tempo | `tempo` | `http://tempo.observability.svc.cluster.local:3200`. Traces to logs, Loki search, traces to metrics |
| ClickHouse | `clickhouse` | native protocol host `clickhouse-data.data.svc.cluster.local` port 9000, user `grafana`, database `telemetry` |
| ClickHouse audit | `clickhouse-audit` | same host, database `audit` |

ClickHouse password comes from env `CLICKHOUSE_GRAFANA_PASSWORD` sourced from Secret `clickhouse-users` key `grafana`.

NetworkPolicy `allow-grafana-ingress` admits TCP 3000 from `10.64.0.0/16`.

## Dashboards

`platform/instances/dashboards.yaml` creates two ConfigMaps labeled `red-rover.io/dashboard: "1"`:

| Dashboard | UID | Query |
| --- | --- | --- |
| Offer request | `offer-request` | Prometheus p95 of `http_server_request_duration_seconds_bucket` for `service_name="storefront"` and `http_route="/v1/offers"` |
| Authorization decisions | `audit-decisions` | ClickHouse audit: hourly count of `attributes['red-rover.decision']` from `otel_logs` for today |

The storefront Deployment is not applied. The offer dashboard is present for the product shape.

## Alerts

PrometheusRule `platform` in `observability`, label `release: monitoring`:

| Alert | Expression | For | Severity |
| --- | --- | --- | --- |
| `OfferLatencyHigh` | p95 of storefront `/v1/offers` duration above `0.3` | 10m | page |
| `Watchdog` | `vector(1)` | none | none |
| `KnowledgeHydrationBound` | `increase(knowledge_hydration_bound_total[15m]) > 0` | 1m | page |

Alertmanager config is Secret `alertmanager-config` from `/red-rover/acme/primary/observability/alertmanager` property `alertmanager.yaml`.

Account audit stays in CloudTrail, CloudWatch, the flow-log bucket, and the security services. This repository does not copy those streams into ClickHouse. See [storage.md](storage.md).
