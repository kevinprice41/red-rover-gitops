# Secrets

`ClusterSecretStore/environment-secrets` reads AWS Secrets Manager in `us-east-1`. The store has no `auth` block. The comment says ambient credentials come from Pod Identity on the External Secrets ServiceAccount, and that an IRSA jwt block would point at the wrong mechanism.

```mermaid
flowchart LR
  ESO[External Secrets]
  CSS[ClusterSecretStore environment-secrets]
  SM[Secrets Manager]
  Pods[Workloads]
  ESO --> CSS --> SM
  ESO --> Pods
```

HelmRelease `external-secrets` installs the operator into namespace `external-secrets`, ServiceAccount `external-secrets`, CRDs on, one replica. Chart comment: default AWS credential chain, Pod Identity, no IRSA role annotation.

Current CloudFormation Pod Identity associations do not include `external-secrets/external-secrets`. See [aws.md](aws.md).

## ExternalSecrets in the example overlay

Source: `environments/acme-primary/secrets/external-secrets.yaml`. Refresh interval on every object is `1h`. Store ref is ClusterSecretStore `environment-secrets`.

| Secret | Namespace | Remote key | Mapping |
| --- | --- | --- | --- |
| `keycloak-db` | `identity` | `/red-rover/acme/primary/identity/keycloak-db` | `username`, `password` |
| `keycloak-admin` | `identity` | `/red-rover/acme/primary/identity/keycloak-admin` | `username`, `password` |
| `grafana-admin` | `observability` | `/red-rover/acme/primary/observability/grafana-admin` | `username`, `password` |
| `grafana-oauth` | `observability` | `/red-rover/acme/primary/identity/grafana-oauth` | `client_secret` |
| `alertmanager-config` | `observability` | `/red-rover/acme/primary/observability/alertmanager` | `alertmanager.yaml` |
| `clickhouse-users` | `data` | `/red-rover/acme/primary/data/clickhouse-users` | extract all keys |
| `clickhouse-users` | `observability` | same | extract all keys |
| `clickhouse-users` | `foundations` | same | extract all keys |
| `foundation-admin` | `foundations` | `/red-rover/acme/primary/identity/foundation-admin` | `client_secret` |
| `litellm` | `foundations` | `/red-rover/acme/primary/inference/litellm` | `master-key` |

`clickhouse-users` is copied into three namespaces because ClickHouse, Grafana, the collector gateway, knowledge, harness, and rbac each mount the local Secret. Remote keys include `rbac_writer` and `rbac_reader`. Foundations pods read `rbac_writer`.

## GitHub status token

`clusters/acme-primary/flux-system/github-status.yaml` adds ExternalSecret `github-status-token` in `flux-system` from `/red-rover/acme/primary/gitops/github-status-token` property `token`. That file is applied after External Secrets is Ready. The first sync does not include it.

## Product example

The storefront example ExternalSecret extracts `/red-rover/acme/primary/apps/storefront` into Secret `storefront` in namespace `acme`. That object is not applied. `products/kustomization.yaml` is empty. The remote key path still contains `apps`.

## Who consumes each Secret

| Secret | Consumer |
| --- | --- |
| `keycloak-db` | CloudNativePG bootstrap and Keycloak database password |
| `keycloak-admin` | Keycloak `KEYCLOAK_ADMIN` and `KEYCLOAK_ADMIN_PASSWORD` |
| `grafana-admin` | Grafana admin user |
| `grafana-oauth` | Grafana OAuth client secret file mount |
| `alertmanager-config` | Alertmanager `configSecret` |
| `clickhouse-users` | ClickHouseInstallation user passwords, collector gateway, Grafana, knowledge, harness, rbac, migrate, export, backup |
| `litellm` | LiteLLM master key |
| `github-status-token` | Flux GitHub Provider |
| `gitops-git-read` | `GitRepository/gitops`. Seeded by the runner. Not an ExternalSecret in Git |

Secret values are not in Git. Current CloudFormation creates the tenant CMK `alias/red-rover-tenant-<client>-<environment>` and secrets prefix `/red-rover/<clientId>/<environmentId>/`. Git names Secret `gitops-git-read` and says it is seeded from Secrets Manager. Platform handoff docs name `/red-rover/<clientId>/<environmentId>/gitops/deploy-key`. Current CloudFormation does not create that secret.
