# Repository layout

The tree follows the deploy path: pick a cluster, apply shared platform waves, overlay one environment, then promote products.

```text
red-rover-gitops/
├── clusters/
│   ├── acme-primary/flux-system/
│   └── _template/flux-system/
├── environments/
│   ├── acme-primary/
│   └── _template/
├── platform/
│   ├── prerequisites/namespaces.yaml
│   ├── services/                 fifteen HelmReleases
│   ├── instances/                raw objects, hub, rbac, and ClickHouse migrations
│   ├── identity/                 Keycloak HelmRelease, contract Service, realm import
│   ├── foundation/               foundation admin Deployment and Ingress
│   ├── bedrock/litellm.yaml
│   └── private-ca/               cert-manager and issuer, unwired
├── charts/                       vendored Helm charts
├── versions.yaml
├── scripts/check-manifests.py
├── .github/workflows/
├── CODEOWNERS
└── .docs/implementation/
```

## Four roots

```mermaid
flowchart TB
  Cluster["clusters/id"]
  Platform["platform/ and charts/"]
  Env["environments/id"]
  Products["environments/id/products"]

  Cluster -->|"reconciles"| Platform
  Cluster -->|"reconciles"| Env
  Env --> Products
```

| Root | Contains | Leaves to another root |
| --- | --- | --- |
| `clusters/<id>/` | GitRepository, Kustomization waves, Flux node patch, helm ServiceAccount, GitHub status | Chart values, product digests |
| `platform/` | Namespaces, HelmReleases, instance manifests | Hostnames, ARNs, bucket names |
| `charts/` | Vendored Helm charts and values that are the same for every tenant | Tenant ECR URIs, except Grafana which is overlay-only |
| `environments/<id>/` | StorageClass, values ConfigMaps, NetworkPolicy, ExternalSecrets, products | Platform HelmReleases |

## Cluster entry

`clusters/acme-primary/flux-system/` is applied by the private runner at bootstrap. The wave Kustomizations reconcile `platform/` and `environments/acme-primary/`. No wave path is `./clusters/acme-primary`.

| File | Role |
| --- | --- |
| `git-repository.yaml` | `GitRepository/gitops`. URL `ssh://git@github.com/kevinprice41/red-rover-gitops.git`, branch `main`, interval `5m`, secret `gitops-git-read` |
| `kustomizations.yaml` | Nine waves and their dependencies. Comment describes the optional `private-ca` wave |
| `system-node-patch.yaml` | Strategic merge that sets `nodeSelector: workload: system` on `source-controller`, `kustomize-controller`, `helm-controller`, and `notification-controller` |
| `platform-helm-service-account.yaml` | ServiceAccount `platform-helm` in `flux-system`. Comment says the platform release workflow generates the ClusterRole. Git currently has the ServiceAccount only |
| `github-status.yaml` | ExternalSecret `github-status-token`, Provider `github-status`, Alert `promotion-status`. Applied after External Secrets is Ready |

`clusters/_template/` is the same file set with `<client>-<environment>` in the environment paths and the GitHub status secret path.

`clusters/acme-primary/README.md` records when each flux-system file is applied.

## Environment overlay

```text
environments/acme-primary/
├── prerequisites/
│   ├── kustomization.yaml
│   ├── storage-class.yaml
│   ├── network-policies.yaml
│   ├── clickhouse-export-config.yaml
│   ├── clickhouse-backup-config.yaml
│   ├── knowledge-storage-config.yaml
│   ├── harness-config.yaml
│   └── values/
│       ├── aws-load-balancer-controller.yaml
│       ├── external-dns.yaml
│       ├── velero.yaml
│       ├── monitoring.yaml
│       ├── loki.yaml
│       ├── tempo.yaml
│       ├── keycloak.yaml
│       ├── litellm.yaml
│       └── aws-privateca-issuer.yaml
├── secrets/
│   ├── kustomization.yaml
│   ├── secret-store.yaml
│   └── external-secrets.yaml
└── products/
    ├── kustomization.yaml
    └── examples/
        ├── storefront-release.yaml
        └── storefront-contract.yaml
```

`environments/acme-primary/prerequisites/kustomization.yaml` lists the StorageClass, NetworkPolicies, and four runtime ConfigMaps. It generates nine ConfigMaps in `flux-system` with `disableNameSuffixHash: true`:

| Generated ConfigMap | Source file |
| --- | --- |
| `aws-load-balancer-controller-values` | `values/aws-load-balancer-controller.yaml` |
| `external-dns-values` | `values/external-dns.yaml` |
| `velero-values` | `values/velero.yaml` |
| `monitoring-values` | `values/monitoring.yaml` |
| `loki-values` | `values/loki.yaml` |
| `tempo-values` | `values/tempo.yaml` |
| `keycloak-values` | `values/keycloak.yaml` |
| `litellm-values` | `values/litellm.yaml` |
| `aws-privateca-issuer-values` | `values/aws-privateca-issuer.yaml` |

`acme-primary` and `_template` have the same file set. `acme-primary` fills client, environment, domain, and cluster names. Remaining placeholders are listed in [data.md](data.md).

`harness-config.yaml` and `knowledge-storage-config.yaml` set `environmentId: acme-primary`. Monitoring overlay labels use `red-rover.io/environment: primary`.

## Platform waves

| Directory | Kustomization resources |
| --- | --- |
| `platform/prerequisites/` | `namespaces.yaml` |
| `platform/services/` | `aws-load-balancer-controller`, `external-dns`, `external-secrets`, `metrics-server`, `keda`, `velero`, `node-exporter`, `monitoring`, `loki`, `tempo`, `collector-gateway`, `collector-agent`, `nats`, `clickhouse-operator`, `cloudnative-pg` |
| `platform/instances/` | `ingress-classes.yaml`, `clickhouse.yaml`, `clickhouse/` migrate package, `clickhouse-export.yaml`, `clickhouse-backup.yaml`, `knowledge.yaml`, `harness.yaml`, `hub.yaml`, `rbac.yaml`, `keycloak-db.yaml`, `dashboards.yaml`, `rules.yaml` |
| `platform/foundation/` | `foundation.yaml` ServiceAccount, ConfigMap, Deployment, Service, Ingress |
| `platform/identity/` | `keycloak.yaml`, `keycloak-service.yaml`, `realm-red-rover.yaml` |
| `platform/bedrock/` | `litellm.yaml` |
| `platform/private-ca/` | `namespace.yaml` (`cert-manager`), `cert-manager.yaml`, `aws-privateca-issuer.yaml` |

`platform/instances/clickhouse/kustomization.yaml` includes Job `clickhouse-migrate` and generates ConfigMap `clickhouse-migrations` from `migrate.sh` and SQL files `001` through `013`.

## Charts

Each `charts/<name>/` directory is a vendored upstream chart. Chart versions match `versions.yaml`. Keycloak chart `keycloakx` is `7.4.1`. Chart values pin image tag `26.8.4`. Chart `appVersion` on the vendored Keycloak chart is `26.8.3`. Chart default `http.relativePath` is `/auth`. Tenant overlays do not change that path. Local overlays set it to `/`.

Charts present:

`aws-load-balancer-controller`, `external-dns`, `external-secrets`, `metrics-server`, `keda`, `velero`, `node-exporter`, `monitoring`, `loki`, `tempo`, `collector-gateway`, `collector-agent`, `nats`, `clickhouse-operator`, `cloudnative-pg`, `keycloak`, `litellm`, `cert-manager`, `aws-privateca-issuer`.

## Catalog and CI

`versions.yaml` is kind `ChartCatalog`. Kubernetes is `pin-to-environment-eks-version`. Flux components are `source-controller`, `kustomize-controller`, `helm-controller`, `notification-controller`. Chart versions are the vendored upstream versions. Images listed: `red-rover/clickhouse-export`, `red-rover/graph`, `red-rover/rbac`, `red-rover/foundation`, `red-rover/document-hub`, and `red-rover/harness`. Application image tags stay `pin-at-release`.

`scripts/check-manifests.py` walks the tree, parses every `.yaml` and `.yml` outside `charts/` when PyYAML is installed, rejects a leftover prior-product name, and checks the auth contract. Skip directories: `.git`, `.venv`, `__pycache__`. YAML parse runs only when PyYAML imports. Laptop overlay directories are rejected if they reappear.

`.github/workflows/pull-request-checks.yaml` runs that script on pull requests and on pushes to `main`.

`CODEOWNERS` assigns `*` and `/environments/acme-primary/products/` to `@kevinprice41`.

## Adding a cluster

Copy `clusters/_template/` and `environments/_template/`, replace placeholders, and point the new cluster’s Kustomizations at the new environment path. The current steps are in [flows.md](flows.md).
