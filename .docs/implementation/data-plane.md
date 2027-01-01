# Data plane

```mermaid
flowchart TB
  Apps["apps and agents"]
  NATS["NATS JetStream namespace data"]
  CH["ClickHouse clickhouse-data.data"]
  Migrate["clickhouse-migrate"]
  Export["clickhouse-export 06:30 UTC"]
  Backup["clickhouse-backup 05:30 UTC"]
  Rehearse["restore rehearsal day 1 09:00 UTC"]
  EnvB["Environment bucket"]
  BakB["Backup bucket prefix clickhouse"]

  Apps --> NATS
  Apps --> CH
  Migrate --> CH
  CH --> Export --> EnvB
  CH --> Backup --> BakB
  BakB --> Rehearse --> CH
```

| Service | Current profile |
| --- | --- |
| NATS | One JetStream node, cluster disabled, 20Gi `red-rover-gp3`, `max_payload` 1048576, HTTP monitor port 8222, Prometheus exporter and PodMonitor labeled `red-rover.io/metrics: "true"` |
| ClickHouse | Operator plus installation `data`, one shard, one replica, 100Gi, native `BACKUP` disk `s3_backup` |
| Knowledge | Three Deployments in `foundations`. See [knowledge.md](knowledge.md) |
| Harness | Six Deployments in `foundations`. See [harness.md](harness.md) |
| RBAC | One Deployment in `foundations`. See [identity.md](identity.md) |
| Document hub | One Deployment in `foundations`. Service port 4177 |
| Foundation | One Deployment in `foundations`. See [foundation.md](foundation.md) |

NATS comment: products create streams. A three-node cluster waits on a third Availability Zone.

## ClickHouse installation

Source: `platform/instances/clickhouse.yaml`.

ServiceAccount `clickhouse` in namespace `data`. ClickHouseInstallation `data`:

- cluster name `data`
- `shardsCount: 1`, `replicasCount: 1`
- volume claim 100Gi `red-rover-gp3` ReadWriteOnce
- pod labels `red-rover.io/aws-api: s3` and `app.kubernetes.io/name: clickhouse`
- annotation `backup.velero.io/backup-volumes-excludes: data`
- node selector `workload: app`
- requests 500m CPU and 2Gi
- env `CLICKHOUSE_S3_BACKUP_ENDPOINT` from ConfigMap `clickhouse-backup` key `endpoint`

Config file `config.d/backup_disk.xml` defines disk `s3_backup` of type S3. Endpoint comes from env. `use_environment_credentials: true`. Backups allow disk `s3_backup` and path `/`.

Readonly profile sets `readonly: 1`.

The native Service used by Grafana and the collector is `clickhouse-data.data`.

Comment in the manifest: the server role can reach only the `clickhouse/` prefix of the backup bucket, and only through the `s3_backup` disk. Other users have no BACKUP grant, and the `s3()` table function has no credentials.

## Users

Passwords come from Secret `clickhouse-users`. Every user allows networks `0.0.0.0/0`.

| User | Profile | Used by |
| --- | --- | --- |
| `product_writer` | default | product writers |
| `telemetry_writer` | default | collector telemetry exporter |
| `audit_writer` | default | collector audit exporter |
| `exporter` | readonly | daily Parquet export |
| `grafana` | readonly | Grafana datasources |
| `loom_writer` | default | knowledge projector |
| `knowledge_writer` | default | semantic runtime |
| `knowledge_reader` | readonly | semantic gateway |
| `agents_writer` | default | registry, session, orchestrator |
| `agents_reader` | readonly | harness control |
| `evals_writer` | default | eval |
| `evals_reader` | readonly | named in the installation. No Deployment in this repository currently mounts it |
| `rbac_writer` | default | rbac |
| `rbac_reader` | readonly | named in the installation. No Deployment in this repository currently mounts it |
| `backup` | default | backup and restore rehearsal CronJobs |
| `schema_migrator` | access management `1` | migrate Job only |

## Migrations

Job `clickhouse-migrate` in namespace `data`. Annotation `kustomize.toolkit.fluxcd.io/force: enabled` so Flux recreates the immutable Job when the migration ConfigMap changes. Image `red-rover/clickhouse-export:pin-at-release`. User `schema_migrator`. Host `clickhouse-data.data.svc.cluster.local`. Backoff limit 6. Node selector `workload: app`.

`migrate.sh`:

1. Wait up to 60 attempts, 5 seconds apart, for `SELECT 1`
2. Create `default.schema_migrations` if missing
3. Apply each `*.sql` file that is not already recorded
4. Insert the filename and `now()` after a successful apply

Applied files are append-only. A later schema change is a new numbered file.

| File | What it applies |
| --- | --- |
| `001_databases.sql` | Databases `telemetry`, `audit`, `product`, `loom`, `loom_telemetry`, `knowledge`. Comment: collector `create_schema` still owns otel tables. Product tables stay with the product writer |
| `002_loom.sql` | `loom.records`, `loom.edges`, `loom.chunks`, `loom.code_index` |
| `003_knowledge.sql` | `knowledge.assertions`, `knowledge.observations` TTL 90 days, `knowledge.findings`, `knowledge.validations` |
| `004_grants.sql` | Grants listed below |
| `005_agents.sql` | Database `agents` and tables `sessions`, `runs`, `turns` TTL 90 days, `plans`, `checkpoints` TTL 90 days, `facts` TTL 90 days, `registry` |
| `006_agents_grants.sql` | `agents_writer` write on `agents.*`. `agents_reader` SELECT |
| `007_evals.sql` | Database `evals` and tables `definitions`, `cases_def`, `fixtures`, `executions` TTL 365 days, `case_results` TTL 365 days |
| `008_evals_grants.sql` | `evals_writer` write on `evals.*`. `evals_reader` SELECT |
| `009_otel_writer_select.sql` | `audit_writer` SELECT on `audit.*`. `telemetry_writer` SELECT on `telemetry.*`. Comment: collector `create_schema` reads lookup tables such as `otel_traces_trace_id_ts` |
| `010_run_events.sql` | `agents.run_events` TTL 90 days |
| `011_rbac.sql` | Database `rbac` and tables `users`, `groups`, `roles`, `group_grants`, `group_denies`, `user_groups`, `user_roles`, `user_grants`, `user_denies` |
| `012_rbac_grants.sql` | `rbac_writer` write on `rbac.*`. `rbac_reader` SELECT |
| `013_rbac_seed.sql` | Roles `ROL-reader`, `ROL-author`, `ROL-runner`, `ROL-operator`. Groups `GRP-product-a-discovery`, `GRP-product-a-architecture`, `GRP-foundation-operator`, `GRP-product-a-runner`. Group grants for those groups. No `rbac.users` rows |

### Grants from `004_grants.sql`

| Grantee | Grant |
| --- | --- |
| `grafana` | SELECT on `audit.*` and `telemetry.*` |
| `exporter` | SELECT on `audit.*` and `telemetry.*` |
| `audit_writer` | CREATE DATABASE, CREATE TABLE, INSERT, SELECT on `audit.*` |
| `telemetry_writer` | CREATE DATABASE, CREATE TABLE, INSERT, SELECT on `telemetry.*` |
| `product_writer` | CREATE DATABASE, CREATE TABLE, INSERT, SELECT, ALTER DELETE on `product.*` |
| `loom_writer` | CREATE DATABASE, CREATE TABLE, INSERT, SELECT, ALTER DELETE on `loom.*` and `loom_telemetry.*` |
| `knowledge_writer` | CREATE DATABASE, CREATE TABLE, INSERT, SELECT, ALTER DELETE on `knowledge.*`. SELECT on `loom.*` and `audit.*` |
| `knowledge_reader` | SELECT on `loom.*`, `loom_telemetry.*`, and `knowledge.*` |
| `backup` | BACKUP on `*.*`. CREATE DATABASE, DROP DATABASE, SELECT, INSERT on `audit_restore.*` |

### Grants from `012_rbac_grants.sql`

| Grantee | Grant |
| --- | --- |
| `rbac_writer` | CREATE DATABASE, CREATE TABLE, INSERT, SELECT, ALTER DELETE on `rbac.*` |
| `rbac_reader` | SELECT on `rbac.*` |

Knowledge, harness, and rbac processes do not create schema on startup.

## Export

CronJob `clickhouse-export` schedule `30 6 * * *`. Concurrency `Forbid`. History 3 successful and 3 failed. Image `red-rover/clickhouse-export:pin-at-release`. ServiceAccount `clickhouse-export`. Label `red-rover.io/aws-api: s3`. User `exporter`.

It computes yesterday UTC, then for each of `audit.otel_logs`, `telemetry.otel_logs`, and `telemetry.otel_traces` selects rows whose `Timestamp` date equals that day, writes Parquet, and copies to:

- `s3://${ENVIRONMENT_BUCKET}/audit/parquet/day=${DAY}/otel_logs.parquet`
- `s3://${ENVIRONMENT_BUCKET}/telemetry/parquet/day=${DAY}/otel_logs.parquet`
- `s3://${ENVIRONMENT_BUCKET}/telemetry/parquet/day=${DAY}/otel_traces.parquet`

Bucket name comes from ConfigMap `clickhouse-export`. Current overlay value is `REPLACE_WITH_ENVIRONMENT_BUCKET`.

Comment: analyst Parquet. Database restore uses native BACKUP, not these files.

## Backup and restore rehearsal

CronJob `clickhouse-backup` schedule `30 5 * * *`. User `backup`. It lists existing databases among `audit`, `telemetry`, `product`, `loom`, `loom_telemetry`, `knowledge`, `agents`, `evals`, and `rbac`. If none exist, it exits 0. Otherwise it issues `BACKUP DATABASE ... TO Disk('s3_backup', '<today UTC>/')`.

CronJob `clickhouse-restore-rehearsal` schedule `0 9 1 * *`. It drops `audit_restore` if present, restores yesterday’s `audit` as `audit_restore` from disk `s3_backup`, counts `audit_restore.otel_logs`, and drops `audit_restore`. Live `audit`, `telemetry`, and `product` stay in place.

Velero writes Kubernetes metadata to prefix `velero/` of the backup bucket. ClickHouse volume `data` is excluded from Velero snapshots.

## Network

Namespace `data` has no default-deny NetworkPolicy in the example overlay. Policy `allow-data-clients` admits:

- NATS 4222 from `foundations`
- NATS 4222 and 8222 from `keda`
- ClickHouse 9000 and 8123 from `observability` and `foundations`

Policy `allow-data-s3` lets pods labeled `red-rover.io/aws-api: s3` egress DNS, ClickHouse 9000, Pod Identity, and TCP 443 to `0.0.0.0/0`.
