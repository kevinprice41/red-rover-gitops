# Observability

The four signals stay independent. A gap in ClickHouse is not a healthy period in Loki.

```mermaid
flowchart LR
  Pods["Pods"]
  Agent["collector-agent<br/>DaemonSet"]
  GW["collector-gateway"]
  Prom["Prometheus"]
  Loki["Loki"]
  Tempo["Tempo"]
  CH["ClickHouse"]
  Graf["Grafana"]

  Pods -->|"scrape"| Prom
  Pods -->|"OTLP"| GW
  Pods -->|"stdout"| Agent
  Agent --> GW
  GW --> Loki
  GW --> Tempo
  GW -->|"sample and audit"| CH
  Prom --> Graf
  Loki --> Graf
  Tempo --> Graf
  CH --> Graf
```

```text
pod metrics     --> Prometheus scrape --> gp3 volume --> Grafana PromQL
OTLP spans      --> collector gateway --> Tempo blocks in the telemetry bucket --> Grafana TraceQL
stdout          --> collector agent --> gateway --> Loki chunks in the telemetry bucket --> Grafana LogQL
sampled OTLP    --> gateway --> ClickHouse database telemetry --> daily Parquet on the environment bucket
audit attribute --> gateway --> ClickHouse database audit --> daily Parquet on the environment bucket
```

Account audit does not appear on this path. CloudTrail, Config, EKS control-plane logs, Resolver query logs, WAF logs, flow logs, and the security services stay in the stores named in [storage.md](storage.md).

| Signal | Release choice |
| --- | --- |
| Metrics | kube-prometheus-stack. Grafana and Alertmanager enabled. Prometheus retention 15 days and a size cap under the 50Gi volume. Exemplar storage on, so a histogram bucket can open a Tempo trace. Scrape limited to namespaces labeled `red-rover.io/metrics`. |
| Logs | Loki `deploymentMode: SingleBinary`, TSDB schema v13, chunks and index in the telemetry bucket prefix `loki/`, compactor retention 31 days. One replica. The gateway is the only writer. Stream labels are `service_name`, `namespace`, and `service_version`. Trace id is a filter, not a label. |
| Traces | Tempo single-binary, telemetry bucket prefix `tempo/`, 7 day retention. Applications export OTLP to `collector-gateway.observability.svc:4317`. They export to the gateway rather than to Tempo, so redaction happens once. |
| Analytics | ClickHouse database `telemetry`, 30-day TTL, 10 percent of logs and traces. The daily export writes Parquet to the environment bucket prefix `telemetry/parquet/`. |
| Application audit | ClickHouse database `audit`, 90-day TTL, every log with `red-rover.record=audit`. Cedar decisions and LiteLLM usage. The daily export writes Parquet to `audit/parquet/`. Recovery of the database is the native `BACKUP` on the backup bucket, not this Parquet. |
| Collection | DaemonSet tails `/var/log/pods`, skips its own namespace, and checkpoints offsets. The gateway enriches with namespace, pod, and service version, drops `authorization` headers, and batches. Both collectors set a memory limiter. |
| Grafana | Generic OAuth against the Keycloak realm `red-rover`. Group `grafana-admins` maps to Admin, `grafana-editors` to Editor, everyone else who can sign in is Viewer. Dashboards and datasources come from labeled ConfigMaps. The 2Gi volume stores Grafana's own sqlite, not dashboards. |
| Alerts | Alertmanager config is the Secret `alertmanager-config` from Secrets Manager. The sample rule watches `http_server_request_duration_seconds` for the storefront offer route. A watchdog alert must be firing in a healthy cluster so a silent Prometheus is visible. |

Domain services export OTLP to the gateway and expose that histogram. Spans follow the design-system names `verify`, `authorize`, `write`, and `publish`. W3C trace context crosses HTTP. JetStream headers carry it to consumers. A retried delivery uses a span link.

In-cluster OTLP is plaintext in this profile. Network policy is the boundary. When `privateCa` is on, the private-ca wave issues the collector certificate and the gateway receiver switches to TLS.

Grafana plugins are baked into a platform image. The pod cannot download them from the internet at startup. The review image is `red-rover/grafana`, based on the upstream Grafana version, with `grafana-clickhouse-datasource` installed. The environment overlay pins that image to the tenant ECR.
