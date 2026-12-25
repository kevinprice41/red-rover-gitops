# Data plane

```mermaid
flowchart TB
  Apps["apps and agents"]
  NATS["NATS JetStream<br/>namespace data"]
  CH["ClickHouse<br/>namespace data"]
  Export["clickhouse-export<br/>Parquet"]
  Backup["clickhouse-backup<br/>native BACKUP"]
  EnvB["Environment bucket"]
  BakB["Backup bucket"]

  Apps -->|"publish / consume"| NATS
  Apps -->|"product_writer"| CH
  CH --> Export --> EnvB
  CH --> Backup --> BakB
```

| Service | Review profile | Product contract |
| --- | --- | --- |
| NATS | One JetStream node, 20Gi file store, `max_payload` 1MiB | Domain services publish committed outbox events. Products create streams. KEDA scales consumers from consumer lag. |
| ClickHouse | Operator plus one installation, 100Gi, native `BACKUP` to `s3://<backup-bucket>/clickhouse/` | See the user table below. |
| Knowledge engine | Three Deployments in `knowledge`, no chart operator | Documented in [knowledge.md](knowledge.md). |
| DuckDB | Not a platform chart | Each domain Deployment uses one PVC on `red-rover-gp3` and `replicas: 1`. |

## ClickHouse databases

One installation in namespace `data`, run by the Altinity operator: one shard, one replica, 100Gi on `red-rover-gp3`. The server role can write one prefix. A SQL user reaches it only with the `BACKUP` grant, and only through the `s3_backup` disk. The `s3()` table function has no credentials.

| Database | What it stores | Writer | Readers |
| --- | --- | --- | --- |
| `telemetry` | Collector tables `otel_logs`, `otel_traces`. 10 percent sample | `telemetry_writer` | `grafana`, `exporter` |
| `audit` | Collector table `otel_logs`, every record with `red-rover.record=audit` | `audit_writer` | `grafana` (datasource `clickhouse-audit`), `exporter`, `knowledge_writer` (select) |
| `product` | Product schema, not the collector | `product_writer` | `product_writer` |
| `loom` | Hub records, asserted edges, chunks, code-index registrations | `loom_writer` | `knowledge_reader`, `knowledge_writer` (select) |
| `loom_telemetry` | Projector operational telemetry | `loom_writer` | `knowledge_reader` |
| `knowledge` | Observations, SHACL reports, inferred triples, findings | `knowledge_writer` | `knowledge_reader` |
| `agents` | Sessions, runs, plans, checkpoints, session facts, registry metadata | `agents_writer` | `agents_reader` |
| `evals` | Evaluation definitions, executions, case scores, pin sets | `evals_writer` | `evals_reader` |

`grafana` and the export user `exporter` use the readonly profile and have no grant on `product`, `loom`, `loom_telemetry`, or `knowledge`. `knowledge_writer` can select from `loom` and `audit` and cannot write them. User `backup` is the only principal that can run `BACKUP` or `RESTORE`. User `schema_migrator` has access management and is used only by Job `clickhouse-migrate`. Passwords, including the `backup` key, the three knowledge keys, `evals_writer`, `evals_reader`, and `schema_migrator`, are on the Secrets Manager secret `/red-rover/<clientId>/<environmentId>/data/clickhouse-users`.

Passwords come from ExternalSecret `clickhouse-users`. They are not in the ClickHouseInstallation. The same secret is materialized into `data`, `observability`, `knowledge`, and `agents`.

`loom` is the asserted graph. `knowledge` is the derived and observed graph. A signal document cites a measure in `product`. The measure’s rows stay in `product`. The daily export does not read `loom` or `knowledge`. An empty `loom` is rebuilt from the document buckets, then the runtime recomputes `knowledge`.

## ClickHouse migrations

Job `clickhouse-migrate` runs in the `instances` wave after the installation is Ready. It uses the same ClickHouse client image as the export and backup jobs. Numbered files in `platform/instances/clickhouse/migrations/` create the documented databases, the `loom` and `knowledge` tables, and the grants. Applied versions are recorded in `default.schema_migrations`. A later schema change is a new numbered file. The knowledge processes wait until those tables exist. They do not create schema on startup.

The collector still creates `telemetry` and `audit` tables with `create_schema`. Product tables stay with `product_writer`.

## What becomes an audit row

A log record is an audit row when it carries `red-rover.record=audit`. The collector keeps those records out of the 10 percent sample and writes them to database `audit`. The same line still goes to Loki so an operator can pivot on trace id. Loki's 31 days are the investigation window. The Parquet under `audit/parquet/` is the copy that outlives it.

| Producer | Attributes | Left out |
| --- | --- | --- |
| Domain service, on the `authorize` span | `red-rover.subject`, `red-rover.actor`, `red-rover.resource`, `red-rover.action`, `red-rover.decision`, `red-rover.policy_version`, and the trace id | Bearer tokens, request bodies |
| LiteLLM | Model id, token counts, latency, throttle, client, product | Prompts and completions |
| Semantic runtime, on a policy finding | `red-rover.action=reconcile`, `red-rover.decision=violation`, the hub id, the factory release as the policy version, and no trace of a caller token | Document bodies |

The domain service, LiteLLM, and the semantic runtime set the attribute. The collector does not infer an audit row from an ordinary log line. The decision observer ignores lines whose action is `reconcile`.

## Export job

`platform/instances/clickhouse-export.yaml` runs daily at 06:30 UTC. The image `red-rover/clickhouse-export` is the ClickHouse client plus the AWS CLI, mirrored to the tenant ECR with the other images. The job reads yesterday through user `exporter`, writes a Parquet file to local disk, and uploads it with Pod Identity role `RedRoverClickHouseExport-<client>-<environment>`.

| Query | Object key |
| --- | --- |
| `audit.otel_logs` | `audit/parquet/day=YYYY-MM-DD/otel_logs.parquet` |
| `telemetry.otel_logs` | `telemetry/parquet/day=YYYY-MM-DD/otel_logs.parquet` |
| `telemetry.otel_traces` | `telemetry/parquet/day=YYYY-MM-DD/otel_traces.parquet` |

The environment bucket name comes from ConfigMap `clickhouse-export` in namespace `data`, supplied by the environment overlay. A failed day stays in ClickHouse until the TTL, and the next successful run rewrites that day's key. Versioning on the environment bucket keeps the previous object. The job does not export databases `product`, `loom`, `loom_telemetry`, or `knowledge`.

DuckDB, including an offline analyst session, reads these Parquet objects. It does not connect to the ClickHouse volume. Parquet is the analyst copy. It is not the restore path for the database.

## ClickHouse backup and restore

The recovery copy is a ClickHouse `BACKUP` to the backup bucket the EKS stack already creates. That bucket is CMK-encrypted, on the S3 gateway, and tagged `red-rover:backup=daily`, so AWS Backup keeps a 35-day recovery point of these objects as well. Velero keeps using the same bucket under the prefix `velero/`. ClickHouse uses `clickhouse/`. The two roles do not overlap.

A volume snapshot is a crash copy of one Availability Zone disk. The pod annotation `backup.velero.io/backup-volumes-excludes: data` keeps Velero from snapshotting the ClickHouse volume. Git holds the installation manifest. The S3 backup holds the rows.

| Piece | Choice |
| --- | --- |
| Command | `BACKUP DATABASE … TO Disk('s3_backup', 'YYYY-MM-DD/')`, daily at 05:30 UTC, for `audit`, `telemetry`, `product`, `loom`, `loom_telemetry`, and `knowledge` when each exists |
| Disk | Configured on the server. Endpoint comes from ConfigMap `clickhouse-backup`. Credentials are the pod's Pod Identity, on that disk only. |
| Who may run it | User `backup`. No other user has the `BACKUP` grant. |
| Retention | S3 lifecycle expires `clickhouse/` after 14 days. Each day is a full backup, so an expired day does not break another day. |
| Role | `RedRoverClickHouse-<client>-<environment>` on service account `clickhouse`. Object APIs on `clickhouse/*` only, including delete so a failed backup can be replaced, plus `kms:GenerateDataKey` and `kms:Decrypt` on the backup bucket key. |
| Image check | The server image must honor the Pod Identity credential URI. Hop limit 1 blocks the node role. The first rehearsal is the proof. |

Restore of a lost volume is an empty installation from Git, then:

```sql
RESTORE DATABASE audit, DATABASE telemetry, DATABASE product,
       DATABASE loom, DATABASE loom_telemetry, DATABASE knowledge
FROM Disk('s3_backup', 'YYYY-MM-DD/')
```

Restoring `loom` from this backup brings back yesterday’s projection. Rebuilding from the document buckets is the path when the backup is missing or the operator wants the bytes in the buckets to win. `knowledge` can be recomputed after either restore. The monthly rehearsal still proves `audit` only.

Readers stay on the live service until counts match. A partial check runs on the first day of each month: CronJob `clickhouse-restore-rehearsal` restores yesterday's `audit` as `audit_restore`, reads a count, and drops `audit_restore`. It does not replace the live database.

## Velero

Velero writes Kubernetes metadata to prefix `velero/` of the existing backup bucket and requests EBS snapshots through the CSI addon. A daily schedule includes `apps`, `data`, `identity`, `agents`, `inference`, `observability`, and `knowledge`. The knowledge pods have no graph volume. Their scratch directory is empty and is not a backup. The ClickHouse pod excludes its data volume from those snapshots.

Those copies are in the active Region. Surviving loss of that Region is the platform recovery mode. `red-rover-gp3` tags new volumes `red-rover:backup=daily` so the vault selects them.

DuckDB recovery follows the product contract. The domain service exports a consistent database file, or the writer is quiesced, before a snapshot is treated as good. Restoring a running volume is a crash copy. Restore lands in an isolated namespace. Traffic stays on the live pods until row counts, the published knowledge generation, and JetStream consumer offsets have been compared.

Grafana dashboards, alert rules, and datasource manifests are restored by reverting Git. The Grafana volume is not the source of those objects.
