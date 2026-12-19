# Repository layout

The tree follows the deploy path: pick a cluster, apply shared platform waves, overlay one environment, then promote products.

```text
red-rover-gitops/
├── clusters/
│   ├── acme-primary/          Flux entry for the example cluster
│   └── _template/             copy this for the next cluster
├── environments/
│   ├── acme-primary/          hostnames, values, secrets, products
│   └── _template/
├── platform/
│   ├── prerequisites/         namespaces
│   ├── services/              HelmReleases for every tenant
│   ├── instances/             ingress classes, databases, ClickHouse migrations, dashboards, rules
│   ├── identity/              Keycloak, when the record lists identity
│   ├── private-ca/            cert-manager and the Private CA issuer
│   └── bedrock/               LiteLLM, when the record lists bedrock
├── charts/                    wrappers plus architecture values
├── versions.yaml              upstream chart and image catalog
├── .docs/                     this documentation
├── .github/workflows/         pull-request checks and promotion contracts
└── scripts/check-manifests.py
```

## Why these four roots

```mermaid
flowchart TB
  Cluster["clusters/id<br/>What Flux watches on this cluster"]
  Platform["platform/ and charts/<br/>Safe for every tenant"]
  Env["environments/id<br/>Account-specific overlay"]
  Products["environments/id/products<br/>Product releases"]

  Cluster -->|"reconciles"| Platform
  Cluster -->|"reconciles"| Env
  Env --> Products
```

| Root | Contains | Does not contain |
| --- | --- | --- |
| `clusters/<id>/` | GitRepository, Kustomization waves, Flux node patch, helm service account, GitHub status | Chart values, product digests |
| `platform/` | Namespaces, HelmReleases, instance manifests | Hostnames, ARNs, bucket names |
| `charts/` | Chart wrappers and values that are the same for every tenant | Tenant ECR URIs |
| `environments/<id>/` | Storage class, values ConfigMaps, network policy, ExternalSecrets, products | Platform HelmReleases |

## Cluster entry

`clusters/acme-primary/flux-system/` is applied once by the private runner, then reconciled.

| File | Role |
| --- | --- |
| `git-repository.yaml` | Read-only source for this repository |
| `kustomizations.yaml` | The waves and their dependencies |
| `system-node-patch.yaml` | Keep Flux controllers on `workload: system` |
| `platform-helm-service-account.yaml` | Service account the waves use |
| `github-status.yaml` | Report HelmRelease results after the status token exists |

## Environment overlay

```text
environments/acme-primary/
├── prerequisites/
│   ├── storage-class.yaml
│   ├── network-policies.yaml
│   ├── clickhouse-*-config.yaml
│   ├── knowledge-storage-config.yaml
│   └── values/                 ConfigMaps Flux mounts into HelmRelease valuesFrom
├── secrets/
│   ├── secret-store.yaml
│   └── external-secrets.yaml
└── products/
    ├── kustomization.yaml      empty until the first promotion
    └── examples/               promotion shape, not applied
```

Product charts are vendored under `products/<service>/chart` by the product workflow. Platform charts stay under `charts/`.

## Charts

Each `charts/<name>/` directory is a wrapper plus the values that carry an architecture decision. The GitHub Actions release workflow vendors the upstream chart named in `versions.yaml` and rewrites images to the environment ECR. Until that workflow is wired, the wrappers record the contract. They are not installable pins.

## Adding a cluster

Copy both templates, replace placeholders, and point the new cluster’s Kustomizations at the new environment path. The steps are in [operations/02-add-environment.md](operations/02-add-environment.md).
