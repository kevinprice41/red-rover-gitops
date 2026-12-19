# Document map

```mermaid
flowchart TB
  Hub[".docs/README.md"]
  Arch["architecture.md"]
  Layout["repository-layout.md"]
  Waves["waves.md"]
  Boot["bootstrap.md"]
  Cat["catalog.md"]
  Promo["promotion.md"]
  Ops["operations/"]
  Caps["capability pages"]
  AWS["aws-follow-ons.md"]

  Hub --> Arch
  Hub --> Layout
  Arch --> Waves
  Arch --> Boot
  Layout --> Waves
  Waves --> Cat
  Cat --> Caps
  Boot --> Ops
  Promo --> Ops
  Caps --> AWS
```

| Document | What it decides |
| --- | --- |
| [architecture.md](architecture.md) | How CloudFormation, this repository, Flux, and the cluster fit together |
| [repository-layout.md](repository-layout.md) | What lives in `clusters/`, `environments/`, `platform/`, and `charts/` |
| [waves.md](waves.md) | Reconcile order, prune policy, and values overlays |
| [bootstrap.md](bootstrap.md) | One-time Flux install and the Git read key |
| [catalog.md](catalog.md) | Every HelmRelease and instance manifest |
| [ingress.md](ingress.md) | Public and internal ALBs, DNS, certificates |
| [observability.md](observability.md) | Metrics, logs, traces, Grafana, alerts |
| [storage.md](storage.md) | ClickHouse, S3 prefixes, and what stays in CloudTrail |
| [data-plane.md](data-plane.md) | NATS, ClickHouse users, backup, export |
| [identity.md](identity.md) | Keycloak, Grafana sign-in, LiteLLM |
| [knowledge.md](knowledge.md) | Projector, runtime, gateway |
| [harness.md](harness.md) | Control plane, registry, session service, worker |
| [network-policy.md](network-policy.md) | Default deny and allowed peers |
| [promotion.md](promotion.md) | GitHub Actions, ECR, pull requests, rollback |
| [environments.md](environments.md) | How a new environment is added |
| [aws-follow-ons.md](aws-follow-ons.md) | Buckets, Pod Identity, and queues CloudFormation still needs |
| [operations/](operations/README.md) | Bootstrap, add environment, promote, roll back, retire |

Implementation sits beside the docs:

```text
clusters/<id>/                 Flux entry
environments/<id>/             tenant overlay
platform/                      shared waves
charts/                        chart wrappers
versions.yaml                  catalog
```
