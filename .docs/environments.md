# Environments

One cluster maps to one environment directory and one cluster directory. The example is `acme-primary`.

```mermaid
flowchart LR
  Record["Deployment record<br/>clientId + environmentId"]
  Cluster["clusters/acme-primary"]
  Env["environments/acme-primary"]
  CFN["CloudFormation outputs"]

  Record --> Cluster
  Record --> Env
  CFN -->|"REPLACE_* values"| Env
  Cluster -->|"Kustomization paths"| Env
```

## What the overlay supplies

| File | Filled from |
| --- | --- |
| `prerequisites/values/aws-load-balancer-controller.yaml` | Cluster name, Region, VPC id |
| `prerequisites/values/external-dns.yaml` | Cluster name, public and private zone ids, environment domain |
| `prerequisites/values/velero.yaml` | Backup bucket |
| `prerequisites/values/loki.yaml` and `tempo.yaml` | Telemetry bucket |
| `prerequisites/values/monitoring.yaml` | Grafana image, Keycloak URLs, Grafana hostname, certificate ARN |
| `prerequisites/values/keycloak.yaml` | Auth hostname, certificate ARN, Web ACL ARN |
| `prerequisites/values/litellm.yaml` | Model ids and Region |
| `prerequisites/clickhouse-export-config.yaml` | Environment bucket |
| `prerequisites/clickhouse-backup-config.yaml` | Backup bucket endpoint |
| `prerequisites/knowledge-storage-config.yaml` | Client, environment, document buckets, queue URL, issuer |
| `prerequisites/network-policies.yaml` | VPC and subnet CIDRs |
| `prerequisites/storage-class.yaml` | EKS storage key ARN |
| `secrets/external-secrets.yaml` | Secret names under `/red-rover/<client>/<environment>/` |

## Optional waves

| Record field | Wave to add on the cluster |
| --- | --- |
| `identity` | `identity` — already on for the example |
| `bedrock` | `bedrock` — already on for the example |
| `certificates.privateCa` | `private-ca` |

## Products

Product pipelines write only under `environments/<id>/products/`. Namespaces stay on the platform waves. A product release uses the contract in [catalog.md](catalog.md#product-attach-point).

The steps to add an environment are in [operations/02-add-environment.md](operations/02-add-environment.md).
