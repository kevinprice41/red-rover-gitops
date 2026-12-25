# Audit and observability storage

How the cluster uses ClickHouse and S3, and which audit records stay where the tenant platform already put them.

The platform design splits account audit from the cluster. Control Tower keeps organization CloudTrail in the log archive account and Config in the audit account. The environment account keeps EKS control-plane logs, Resolver query logs, and WAF logs in CloudWatch, VPC flow logs in the flow-log bucket, and object-level CloudTrail on the environment and design-assets buckets. GuardDuty, Security Hub, Inspector, and Access Analyzer stay in those services. This repository does not copy those streams into ClickHouse.

The cluster stores two kinds of records those services cannot see: the application decision log, and the operational signals an operator follows across a release. They use different buckets on purpose.

## Three planes

```mermaid
flowchart TB
  subgraph account [Account audit]
    CT[CloudTrail]
    CW[CloudWatch]
    FL[Flow-log bucket]
    Sec[Security services]
  end
  subgraph ops [Operational signals]
    Prom[Prometheus volume]
    Tel[Telemetry bucket<br/>Loki and Tempo]
  end
  subgraph app [Application records]
    CH[ClickHouse volume]
    Env[Environment bucket<br/>Parquet]
  end
```

```text
Account audit          stays in CloudTrail, CloudWatch, the flow-log bucket, and the security services
Operational signals    Prometheus on a volume; Loki and Tempo blocks in the telemetry bucket
Application records    ClickHouse on a volume, then Parquet on the environment bucket
```

| Plane | Hot store | Object store | Who expires it |
| --- | --- | --- | --- |
| Metrics | Prometheus TSDB, 50Gi gp3, 15 days or 45GB | None. A metrics tier in S3 would be a later system. | Prometheus |
| Logs | Loki, 20Gi volume for the recent window | Telemetry bucket prefix `loki/` | Loki compactor, 31 days. The bucket lifecycle does not delete this prefix. |
| Traces | Tempo, 10Gi volume | Telemetry bucket prefix `tempo/` | Tempo, 7 days. Same lifecycle rule as Loki. |
| Analytical copy | ClickHouse database `telemetry`, 30 days | Environment bucket `telemetry/parquet/day=YYYY-MM-DD/` | ClickHouse TTL for the hot rows. S3 lifecycle for the Parquet, set on the bucket, longer than 30 days. |
| Application audit | ClickHouse database `audit`, 90 days | Environment bucket `audit/parquet/day=YYYY-MM-DD/` | ClickHouse TTL. S3 lifecycle longer than 90 days. |
| Product projections | ClickHouse database `product` | Environment bucket `product/parquet/`, written by the projection worker | The product's retention class |
| Knowledge graph | ClickHouse databases `loom`, `loom_telemetry`, and `knowledge` | Document buckets under `documentation/`. The projection cache is `documentation/projections/`. Bytes stay in the buckets; `loom` stores the projection | Asserted rows follow the hub generation retention. Observations expire at 90 days. Derived rows for a dropped generation are dropped with it |
| Agent harness | ClickHouse database `agents` | Environment bucket prefix `agents/` for registry documents and large session artifacts | Session rows expire at 90 days. Registry rows follow publication |
| Evaluations | ClickHouse database `evals` | Environment bucket prefix `agents/eval/` for definitions, fixtures, and large artifacts | Executions expire at 365 days. Definitions follow publication |

Ninety days matches the Resolver query-log window in the account baseline. The environment bucket is already versioned, SSE-KMS, blocked from public access, covered by object-level CloudTrail, and tagged `red-rover:backup=daily` (35-day AWS Backup). Parquet written there inherits that. The export job does not delete objects. AWS Backup remains the 35-day restore copy. The prefix lifecycle is the longer retention, and it is set on the bucket rather than in the chart.

## Why two buckets

Loki and Tempo need `DeleteObject` so the compactor can expire blocks. Those objects are internal chunks and blocks, not files an analyst opens. The environment bucket is the opposite: versioned exports, data-event logged, and included in the daily backup. Mixing compaction deletes into that bucket would put high-churn keys on the data-event trail and on the backup plan.

| Bucket | Prefix | Writer | Already on the S3 gateway allow |
| --- | --- | --- | --- |
| Telemetry, new | `loki/`, `tempo/` | Loki and Tempo service accounts. Multipart, list, and compactor delete on its own prefix only. | No. The gateway policy has to allow it. |
| Environment | `audit/parquet/`, `telemetry/parquet/` | CronJob `clickhouse-export`. `PutObject` and multipart only. No `DeleteObject`. | Yes. |
| Environment | `product/parquet/`, `source/` | Projection workers and the source connector, each with its own role. | Yes. |
| Document buckets | `documentation/foundation/`, `documentation/products/`, `documentation/projections/` | Platform publisher and product document service write the source prefixes. The knowledge projector writes `documentation/projections/` only. | The design-assets bucket is already allowed. Foundation and product document buckets join that allow list when the install uses them. |
| Backup | `velero/` | Existing Velero role, narrowed to that prefix | Yes. Kubernetes metadata. |
| Backup | `clickhouse/` | ClickHouse server role. Native `BACKUP`/`RESTORE` only. | Yes. Same bucket, separate prefix. |
| Mount | Mountpoint volumes | Existing Mountpoint role | Yes. |
| Flow-log bucket | VPC flow logs | The network stack | Outside the cluster. |
| Log archive account | Organization trail | Control Tower | The tenant cluster has no role there. |

The design-assets bucket, and the foundation and product document buckets when those are the install, stay documentation. Audit Parquet does not go there.

## What stays out of ClickHouse

| Record | Where an operator reads it |
| --- | --- |
| Organization CloudTrail, and the customer-owned management trail | Log archive, or the local trail bucket |
| Object-level events on the environment bucket, including the Parquet writes | That same trail |
| EKS API, audit, authenticator, controller manager, and scheduler logs | CloudWatch Logs |
| Resolver query logs, 90 days | CloudWatch Logs |
| WAF logs | CloudWatch Logs |
| VPC flow logs | Flow-log bucket |
| GuardDuty, Security Hub, Inspector, Access Analyzer | Those consoles, or the audit account when it is the delegated administrator |

A later tag can subscribe the EKS audit log group into ClickHouse if an investigation needs API-server events beside Cedar decisions. This profile leaves that log in CloudWatch, which is the destination the EKS stack already configures.
