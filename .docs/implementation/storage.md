# Storage

How the cluster uses EBS, ClickHouse, and S3, and which audit records stay in the account stores CloudFormation already creates.

## Planes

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
    Tel[Telemetry bucket Loki and Tempo]
  end
  subgraph app [Application records]
    CH[ClickHouse volume]
    Env[Environment bucket Parquet]
  end
  subgraph rec [Recovery]
    Velero[Velero prefix velero]
    CHB[ClickHouse prefix clickhouse]
  end
```

| Plane | Hot store | Object store named by this repository |
| --- | --- | --- |
| Metrics | Prometheus TSDB, 50Gi gp3, 15 days or 45GB | none |
| Grafana | 2Gi gp3 | none |
| Logs | Loki 20Gi plus S3 | `REPLACE_WITH_TELEMETRY_BUCKET` |
| Traces | Tempo 10Gi plus S3 | `REPLACE_WITH_TELEMETRY_BUCKET` |
| Analytical copy | ClickHouse database `telemetry` | environment bucket `telemetry/parquet/` |
| Application audit | ClickHouse database `audit` | environment bucket `audit/parquet/` |
| Product | ClickHouse database `product` | product writers. No platform export |
| Knowledge | ClickHouse `loom`, `loom_telemetry`, `knowledge` | document buckets named in ConfigMap `knowledge-storage` |
| Harness | ClickHouse `agents` and `evals` | none in this repository |
| RBAC | ClickHouse `rbac` | none in this repository |
| NATS | 20Gi gp3 JetStream file store | none |
| Keycloak database | 20Gi gp3 | none |
| Kubernetes metadata | Velero | backup bucket prefix `velero/` |
| ClickHouse backup | native `BACKUP` to disk `s3_backup` | backup bucket prefix `clickhouse/` |

## StorageClass

`environments/acme-primary/prerequisites/storage-class.yaml` creates default StorageClass `red-rover-gp3`:

| Field | Value |
| --- | --- |
| provisioner | `ebs.csi.aws.com` |
| volumeBindingMode | `WaitForFirstConsumer` |
| allowVolumeExpansion | true |
| reclaimPolicy | `Delete` |
| type | `gp3` |
| encrypted | `true` |
| kmsKeyId | `REPLACE_WITH_EKS_STORAGE_KEY_ARN` |
| tag | `red-rover:backup=daily` |

CloudFormation creates KMS alias `alias/red-rover-eks-storage-<client>-<environment>` and the EKS mount and backup buckets. The overlay still carries the key ARN placeholder.

## Volumes requested by this repository

| Workload | Size | StorageClass |
| --- | --- | --- |
| Prometheus | 50Gi | `red-rover-gp3` |
| Grafana | 2Gi | `red-rover-gp3` |
| Loki | 20Gi | `red-rover-gp3` |
| Tempo | 10Gi | `red-rover-gp3` |
| NATS JetStream | 20Gi | `red-rover-gp3` |
| ClickHouse | 100Gi | `red-rover-gp3` |
| Keycloak database | 20Gi | `red-rover-gp3` |

Knowledge and harness pods use emptyDir only. Semantic runtime scratch is emptyDir with `sizeLimit: 2Gi`. ClickHouse export scratch is emptyDir with `sizeLimit: 2Gi`.

## Buckets named by this repository

| Placeholder | Writers in this repository |
| --- | --- |
| `REPLACE_WITH_TELEMETRY_BUCKET` | Loki and Tempo |
| `REPLACE_WITH_ENVIRONMENT_BUCKET` | ClickHouse export CronJob |
| `REPLACE_WITH_BACKUP_BUCKET` | Velero prefix `velero/`, ClickHouse backup prefix `clickhouse/` |
| `REPLACE_WITH_FOUNDATION_DOCS_BUCKET` | Knowledge projector, runtime, and gateway |
| `REPLACE_WITH_PRODUCT_DOCS_BUCKET` | Knowledge projector, runtime, and gateway |

Velero chart values set prefix `velero`. ClickHouse backup ConfigMap endpoint is `https://s3.us-east-1.amazonaws.com/REPLACE_WITH_BACKUP_BUCKET/clickhouse/`. ClickHouse pods set `backup.velero.io/backup-volumes-excludes: data`.

CloudFormation currently creates:

- EKS mount bucket `red-rover-<client>-<environment>-eks-mount-<account>`
- EKS backup bucket `red-rover-<client>-<environment>-eks-backup-<account>`
- environment and design-assets buckets from the tenant platform stack

This repository does not name the mount bucket. Loki and Tempo name a telemetry bucket that the current CloudFormation templates do not emit as a dedicated output. Overlay values remain `REPLACE_WITH_TELEMETRY_BUCKET`.

## Velero schedule

Schedule `cluster-metadata` runs at `0 7 * * *`. TTL `720h`. Included namespaces: `foundations`, `data`, `identity`, `acme`, `acme-data`, `observability`. Volume snapshots on. Node agent deployed with all-taint toleration.

## What stays out of ClickHouse

| Record | Where it stays |
| --- | --- |
| Organization CloudTrail | Log archive account |
| EKS control-plane logs | CloudWatch Logs |
| Resolver query logs | CloudWatch Logs |
| WAF logs | CloudWatch Logs |
| VPC flow logs | Flow-log bucket |
| GuardDuty, Security Hub, Inspector, Access Analyzer | Those services |

This repository does not subscribe those streams into ClickHouse.
