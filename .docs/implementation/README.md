# GitOps implementation

Current state of `red-rover-gitops`, taken from the manifests, chart wrappers, environment overlays, workflows, and `scripts/check-manifests.py` in this working tree.

This repository is the desired state for a tenant EKS cluster. Flux reconciles `main`. CloudFormation in `red-rover-platform` stops at the Flux handoff. The working tree is a review profile: cluster `acme-primary` plus `_template` copies. Chart wrappers are `0.0.0-review`. Many overlay values are still `REPLACE_*` or `pin-at-release`.

## Pages

| Page | Contents |
| --- | --- |
| [architecture.md](architecture.md) | Ownership, cluster shape, node placement, Git path Flux needs |
| [layout.md](layout.md) | Every root in the repository and what each file does |
| [waves.md](waves.md) | Flux Kustomization order, prune, values overlay, health checks |
| [catalog.md](catalog.md) | HelmReleases, chart wrappers, namespaces, product attach point |
| [flows.md](flows.md) | Bootstrap, add environment, reconcile, promote, roll back, retire |
| [ingress.md](ingress.md) | Ingress classes, DNS, certificates, current hosts |
| [observability.md](observability.md) | Collectors, Prometheus, Loki, Tempo, Grafana, alerts, dashboards |
| [storage.md](storage.md) | StorageClass, volumes, buckets named by overlays |
| [data-plane.md](data-plane.md) | NATS, ClickHouse users, migrations, backup, export |
| [identity.md](identity.md) | Keycloak, realm import, Keycloak database, RBAC, Grafana OAuth, LiteLLM |
| [knowledge.md](knowledge.md) | Projector, semantic runtime, semantic gateway |
| [harness.md](harness.md) | Control, registry, session, orchestrator, worker, eval |
| [network-policy.md](network-policy.md) | Every NetworkPolicy in the example overlay |
| [secrets.md](secrets.md) | ClusterSecretStore and every ExternalSecret |
| [aws.md](aws.md) | AWS pieces this repository names, and what CloudFormation currently emits |
| [data.md](data.md) | Names, placeholders, images, secret paths |

## Logical breakdown

| Path | What it is |
| --- | --- |
| `clusters/<id>/flux-system/` | GitRepository, eight wave Kustomizations, Flux node patch, `platform-helm` ServiceAccount, GitHub status objects |
| `environments/<id>/prerequisites/` | StorageClass, NetworkPolicies, runtime ConfigMaps, Helm values ConfigMaps |
| `environments/<id>/secrets/` | ClusterSecretStore and ExternalSecrets |
| `environments/<id>/products/` | Product attach point. Example overlay currently has `resources: []` |
| `platform/prerequisites/` | Eleven namespaces |
| `platform/services/` | Fifteen HelmReleases for controllers, observability, NATS, and operators |
| `platform/instances/` | Ingress classes, ClickHouse, migrate Job, export and backup CronJobs, knowledge, harness, rbac, Keycloak database, dashboards, rules |
| `platform/identity/` | Keycloak HelmRelease and realm import ConfigMap |
| `platform/bedrock/` | LiteLLM HelmRelease |
| `platform/private-ca/` | cert-manager and aws-privateca-issuer. Present in Git. Not attached to `acme-primary` |
| `charts/<name>/` | Wrapper with `Chart.yaml` and `values.yaml` only |
| `versions.yaml` | Upstream chart and image catalog. Keycloak is `26.8.4`. Other versions are `pin-at-release` |
| `.github/workflows/` | Pull-request parse check, platform-release contract, product-promotion contract |
| `scripts/check-manifests.py` | YAML parse, leftover-name check, and auth-contract check used by CI |

## How it works

A private runner installs Flux, seeds Secret `gitops-git-read`, and applies `clusters/acme-primary/flux-system/`. Flux then clones `ssh://git@github.com/kevinprice41/red-rover-gitops.git` on branch `main` and reconciles the waves.

```mermaid
flowchart TB
  P1[platform-prerequisites]
  P2[environment-prerequisites]
  P3[services]
  P4[environment-secrets]
  P5[instances]
  P6[identity]
  P7[bedrock]
  P8[products]
  P1 --> P2 --> P3 --> P4
  P3 --> P5
  P4 --> P5
  P5 --> P6
  P4 --> P7
  P6 --> P8
  P3 --> P8
```

| Wave | Path | Prune |
| --- | --- | --- |
| `platform-prerequisites` | `platform/prerequisites` | false |
| `environment-prerequisites` | `environments/acme-primary/prerequisites` | false |
| `services` | `platform/services` | false |
| `environment-secrets` | `environments/acme-primary/secrets` | false |
| `instances` | `platform/instances` | false |
| `identity` | `platform/identity` | false |
| `bedrock` | `platform/bedrock` | false |
| `products` | `environments/acme-primary/products` | true |

Platform waves wait for earlier waves. `products` waits for `identity` and `services`. `bedrock` waits for `environment-secrets` and can run in parallel with `instances` and `identity`. Platform object retirement is explicit because those waves set `prune: false`. Product removal is pruned.

## Runtime shape on `acme-primary`

Namespaces created by `platform/prerequisites/namespaces.yaml`: `foundations`, `data`, `identity`, `observability`, `observability-node`, `external-dns`, `external-secrets`, `velero`, `keda`, `cnpg-system`, `clickhouse-operator`. The environment overlay creates `acme` and `acme-data`.

HelmReleases live in `flux-system`. Chart path is `./charts/<name>`. Source is `GitRepository/gitops`. Drift detection is enabled. Interval is `15m`.

Knowledge Deployments: `projector`, `semantic-runtime`, `semantic-gateway`. Image: `red-rover/graph:pin-at-release`. Process argument selects the role.

Harness Deployments: `harness`, `registry`, `session`, `orchestrator`, `worker`, `eval`. Image: `red-rover/harness:pin-at-release`. Process argument selects the role.

RBAC Deployment: `rbac`. Image: `red-rover/rbac:pin-at-release`. Namespace `foundations`. Service `rbac.foundations.svc:8080`.

Secrets come from AWS Secrets Manager through External Secrets. The example tenant uses `/red-rover/acme/primary/...`.

The example record is client `acme`, environment `primary`. Cluster name `red-rover-acme-primary`. Domain `primary.acme.platform.example`. Auth host `auth.primary.acme.platform.example`. Grafana host `grafana.internal.primary.acme.platform.example`.

ConfigMaps `harness` and `knowledge-storage` set `environmentId: acme-primary`. Monitoring overlay labels use `red-rover.io/environment: primary`.

Harness manifests set `DOCUMENT_HUB_URL` to `http://document-hub.foundations.svc:4177` and worker `MCP_BASE_URL` to `http://mcp.acme.svc:8080`. This repository has no `document-hub` or `mcp` Deployment.

Issuer URL on `acme-primary` is `https://auth.primary.acme.platform.example/realms/red-rover`. JWKS URL is `http://keycloak.identity.svc:8080/realms/red-rover/protocol/openid-connect/certs`. RBAC URL is `http://rbac.foundations.svc:8080`. Semantic gateway and every harness process set `REQUIRE_AUTH=true`. Projector and semantic runtime set `REQUIRE_AUTH=false`.

## Current limits

- Chart wrappers have `Chart.yaml` and `values.yaml` only. They have no `templates/` and no `dependencies`. A HelmRelease that points at `./charts/<name>` cannot install until a release vendors the upstream chart.
- `versions.yaml` pins Keycloak at `26.8.4`. Other charts, Flux, and listed images stay at `pin-at-release`.
- `acme-primary` still contains `REPLACE_*` values for buckets, certificates, zone ids, VPC id, and the storage key. Knowledge and harness issuer URLs use `auth.primary.acme.platform.example`.
- `environments/acme-primary/products/kustomization.yaml` has `resources: []`.
- The storefront example HelmRelease points at `./environments/acme-primary/products/storefront/chart`, which is not in the tree.
- `platform-helm` is a ServiceAccount. Git contains no Role or ClusterRole for it.
- `versions.yaml` lists images `clickhouse-export`, `graph`, and `rbac`. The harness image is absent. Grafana is pinned only in the monitoring overlay.
- The optional `private-ca` wave is not attached to `acme-primary`. In-cluster OTLP stays plaintext.
- `platform-release.yaml` and `product-promotion.yaml` echo contracts. They do not vendor charts, push images, or open promotion pull requests.
- CI parses YAML, rejects a leftover prior-product name in `.yaml`, `.yml`, `.md`, `CODEOWNERS`, and `.gitignore`, and checks the auth contract: Keycloak `26.8.4`, realm import, rbac manifests, JWKS and RBAC URLs, ClickHouse `rbac`, identity ingress from `foundations` and `observability`, and backup including `rbac`. It does not run kubeconform or helm lint.
- No Flux Kustomization path is `./clusters/...`. Wave objects under `clusters/acme-primary/flux-system/` are applied at bootstrap. Later edits to that directory are not reconciled by the current wave list.
- CloudFormation in `red-rover-platform` currently emits Pod Identity for the load balancer controller, Velero, knowledge ServiceAccounts, Bedrock `model-gateway`, CSI drivers, and named solution ServiceAccounts. It does not emit GitHub OIDC, the image-publisher role, the GitOps access entry, the deploy-key secret, or Pod Identity for `external-dns`, `external-secrets`, `loki`, `tempo`, `clickhouse`, or `clickhouse-export`.

## Code

- Waves: `clusters/acme-primary/flux-system/kustomizations.yaml`
- Services: `platform/services/`
- Instances: `platform/instances/`
- Identity: `platform/identity/`
- Environment overlay: `environments/acme-primary/`
- Catalog: `versions.yaml`
- CI: `.github/workflows/pull-request-checks.yaml`
