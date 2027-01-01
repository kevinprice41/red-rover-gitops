# Reconcile waves

Flux applies this repository in waves. A later wave waits until the earlier wave is Ready. Platform waves set `prune: false`. The products wave sets `prune: true`.

Source file: `clusters/acme-primary/flux-system/kustomizations.yaml`. The template copy uses the same waves with `./environments/<client>-<environment>/...` paths.

## Order

```mermaid
flowchart TB
  P1["1 platform-prerequisites"]
  P2["2 environment-prerequisites"]
  P3["3 services"]
  P4["4 environment-secrets"]
  P5["5 instances"]
  P6["6 identity"]
  P7["7 foundation"]
  P8["8 bedrock"]
  P9["9 products"]
  PCA["private-ca unwired"]

  P1 --> P2 --> P3 --> P4 --> P5 --> P6 --> P7 --> P9
  P3 --> P9
  P4 --> P8
  P2 -.-> PCA
```

| Wave | Path | Depends on | Interval | Timeout | Wait | Prune |
| --- | --- | --- | --- | --- | --- | --- |
| `platform-prerequisites` | `./platform/prerequisites` | none | 10m | 5m | true | false |
| `environment-prerequisites` | `./environments/acme-primary/prerequisites` | `platform-prerequisites` | 10m | 10m | true | false |
| `services` | `./platform/services` | `environment-prerequisites` | 10m | 30m | true | false |
| `environment-secrets` | `./environments/acme-primary/secrets` | `services` | 10m | 10m | true | false |
| `instances` | `./platform/instances` | `services`, `environment-secrets` | 10m | 30m | true | false |
| `identity` | `./platform/identity` | `instances` | 10m | 20m | true | false |
| `foundation` | `./platform/foundation` | `identity` | 10m | 15m | true | false |
| `bedrock` | `./platform/bedrock` | `environment-secrets` | 10m | 15m | true | false |
| `products` | `./environments/acme-primary/products` | `identity`, `foundation`, `services` | 10m | 15m | true | true |

Every wave uses `sourceRef` `GitRepository/gitops` and `serviceAccountName: platform-helm`. Namespace is `flux-system`.

`private-ca` is present under `platform/private-ca/`. The Kustomization comment says to add a wave named `private-ca` with path `./platform/private-ca` and `dependsOn: environment-prerequisites` when `certificates.privateCa` is true. `acme-primary` leaves that wave absent.

`products` does not wait for `bedrock`. LiteLLM can still be reconciling while a product wave starts.

## What each wave applies

### platform-prerequisites

Creates namespaces:

| Namespace | Pod Security enforce | Metrics label |
| --- | --- | --- |
| `foundations` | restricted, audit restricted, warn restricted | `red-rover.io/metrics: "true"` |
| `data` | baseline | yes |
| `identity` | baseline | yes |
| `observability` | baseline | yes |
| `observability-node` | privileged | yes |
| `keda` | baseline | yes |
| `external-dns` | baseline | no |
| `external-secrets` | baseline | no |
| `velero` | baseline | no |
| `cnpg-system` | baseline | no |
| `clickhouse-operator` | baseline | no |

### environment-prerequisites

Applies namespaces `acme` and `acme-data`, StorageClass `red-rover-gp3`, the NetworkPolicy set, ConfigMaps `clickhouse-export`, `clickhouse-backup`, `knowledge-storage`, and `harness`, and the nine Helm values ConfigMaps in `flux-system`.

### services

Installs the fifteen HelmReleases in `platform/services/`. Inside that wave:

- `collector-gateway` `dependsOn` `loki` and `tempo`
- `collector-agent` `dependsOn` `collector-gateway`
- `monitoring` sets `install.disableWait` and `upgrade.disableWait` because Grafana and Alertmanager Secrets arrive in `environment-secrets`
- `collector-gateway` sets the same disableWait because ClickHouse password Secret `clickhouse-users` arrives in `environment-secrets`

### environment-secrets

Applies `ClusterSecretStore/environment-secrets` and the ExternalSecrets listed in [secrets.md](secrets.md).

### instances

Applies Ingress classes, ClickHouse, the migrate Job, export and backup CronJobs, knowledge, harness, document-hub, rbac, Keycloak database, dashboards, and rules. Service `interface` is not in this wave.

Health checks on this wave:

- CloudNativePG `Cluster/keycloak-db` in `identity`
- `ClickHouseInstallation/data` in `data`
- Job `clickhouse-migrate` in `data`
- Deployments `projector`, `semantic-runtime`, and `semantic-gateway` in `foundations`

Harness Deployments, the document-hub Deployment, the rbac Deployment, CronJobs, Ingress classes, dashboards, and rules are in the wave. They are not in the health-check list.

### identity

Installs HelmRelease `keycloak` into namespace `identity`, with `valuesFrom` ConfigMap `keycloak-values`, applies ConfigMap `realm-red-rover`, and applies Service `keycloak` so in-cluster DNS stays `keycloak.identity.svc:8080`. The chart Service name is `keycloak-http`.

Health check: StatefulSet `keycloak` in `identity`.

### foundation

Applies `platform/foundation`: ServiceAccount, ConfigMap, Deployment, Service, and internal Ingress for the foundation admin UI. Health check: Deployment `foundation` in `foundations`. Secret `foundation-admin` is optional on the Deployment. Details in [foundation.md](foundation.md).

### bedrock

Installs HelmRelease `litellm` into namespace `foundations`, with `valuesFrom` ConfigMap `litellm-values`.

### products

Applies `environments/acme-primary/products`. The current kustomization has `resources: []`.

## Values overlay

```mermaid
flowchart LR
  Chart["charts/name/values.yaml"]
  CM["flux-system ConfigMap name-values"]
  HR["HelmRelease"]
  Env["environments/id/prerequisites/values"]

  Env -->|"kustomize configMapGenerator"| CM
  Chart --> HR
  CM -->|"valuesFrom values.yaml"| HR
```

| HelmRelease | Requires environment ConfigMap |
| --- | --- |
| `aws-load-balancer-controller` | `aws-load-balancer-controller-values` |
| `external-dns` | `external-dns-values` |
| `velero` | `velero-values` |
| `monitoring` | `monitoring-values` |
| `loki` | `loki-values` |
| `tempo` | `tempo-values` |
| `keycloak` | `keycloak-values` |
| `litellm` | `litellm-values` |
| `aws-privateca-issuer` | `aws-privateca-issuer-values` |

HelmReleases with no `valuesFrom`: `external-secrets`, `metrics-server`, `keda`, `node-exporter`, `collector-gateway`, `collector-agent`, `nats`, `clickhouse-operator`, `cloudnative-pg`, `cert-manager`.

Every HelmRelease sets `driftDetection.mode: enabled`, `reconcileStrategy: Revision`, and `interval: 15m`.

## Labels

Environment monitoring values set:

| Label | `acme-primary` value |
| --- | --- |
| `red-rover.io/client` | `acme` |
| `red-rover.io/environment` | `primary` |

Knowledge Deployments set `app.kubernetes.io/part-of: knowledge`. Harness Deployments set `app.kubernetes.io/part-of: harness`. Current CI does not render charts or fail a tag for missing pod labels.
