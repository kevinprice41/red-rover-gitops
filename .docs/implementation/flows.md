# Flows

Current flows as implemented. Operator steps below are the procedure the manifests and workflows currently support.

## Bootstrap

```mermaid
sequenceDiagram
  participant Runner as Private runner
  participant API as Cluster API
  participant Git as gitops main
  Runner->>API: Install Flux controllers
  Runner->>API: Apply system-node-patch and platform-helm
  Runner->>API: Seed gitops-git-read
  Runner->>API: Apply GitRepository and Kustomizations
  API->>Git: Clone and reconcile waves
  Runner->>API: Apply github-status after External Secrets is ready
```

There is no `flux install` manifest in Git. The runner generates that install.

`GitRepository/gitops` points at `ssh://git@github.com/kevinprice41/red-rover-gitops.git` on `main` and reads `secretRef: gitops-git-read`.

Platform EKS install stops at the handoff in [red-rover-platform](https://github.com/kevinprice41/red-rover-platform/blob/main/.docs/setup/modules/tenant-platform/runbooks/09-install-tenant-eks.md). Current CloudFormation does not emit the GitOps access entry or the deploy-key secret. See [aws.md](aws.md).

### Before the runner starts

| Check | Current state |
| --- | --- |
| Path to the private cluster API | Required. The runner is outside this repository |
| EKS network with a GitHub path for `source-controller` | Required by Flux. Product pods still have no general internet egress |
| ECR repositories | Emitted by the EKS stack as `red-rover/<client>/<environment>/platform` and `/app` |
| Git read Secret `gitops-git-read` | Named by `git-repository.yaml`. Comment says it is seeded from Secrets Manager. Git does not name the Secrets Manager path. Platform handoff docs name `/red-rover/<clientId>/<environmentId>/gitops/deploy-key`. Current CloudFormation does not emit that secret |
| `REPLACE_*` values filled | `acme-primary` still has placeholders |
| VPC CNI network policy | Required for the environment NetworkPolicy objects to enforce. Current `eks-addons-aws.yaml` installs `vpc-cni` with no network-policy configuration values |
| Pod Identity for GitOps ServiceAccounts | CloudFormation currently associates LBC, Velero, knowledge, Bedrock gateway, CSI, and named solution accounts. See [aws.md](aws.md) |

### Runner sequence

```sh
flux install --export --version="$FLUX_VERSION" --registry="$MIRRORED_FLUX_REGISTRY" \
  --components=source-controller,kustomize-controller,helm-controller,notification-controller \
  > flux-install.yaml
kubectl apply --server-side -f flux-install.yaml
kubectl apply -f clusters/acme-primary/flux-system/system-node-patch.yaml
kubectl apply -f clusters/acme-primary/flux-system/platform-helm-service-account.yaml
kubectl apply -f clusters/acme-primary/flux-system/git-repository.yaml
kubectl apply -f clusters/acme-primary/flux-system/kustomizations.yaml
```

Seed Secret `gitops-git-read` in `flux-system`. Do not write the key to Git.

After External Secrets is Ready, apply `clusters/acme-primary/flux-system/github-status.yaml`.

```sh
flux get sources git -n flux-system
flux get kustomizations -n flux-system
flux get helmreleases -n flux-system
```

Stop when a HelmRelease stays failed because a values ConfigMap is missing, `source-controller` cannot reach GitHub, a vendored chart is missing, or image pulls fail.

## Add an environment

```sh
cp -R clusters/_template clusters/<client>-<environment>
cp -R environments/_template environments/<client>-<environment>
```

Replace `<client>`, `<environment>`, `<environmentDomain>`, and `REPLACE_*` values. Point `clusters/<client>-<environment>/flux-system/kustomizations.yaml` at the new environment path. Set the GitHub status Provider address if needed. Add a `CODEOWNERS` line for `environments/<client>-<environment>/products/`.

`acme-primary` currently includes the `identity`, `foundation`, and `bedrock` waves. Add `private-ca` only when that wave should reconcile. Do not copy platform charts into the environment directory. Do not put secret values in Git. Do not point two clusters at the same environment overlay.

## Reconcile a change

```mermaid
flowchart TD
  Merge[Merge to main]
  Git[GitRepository gitops]
  Wave[Matching Flux Kustomization]
  Helm[HelmRelease or raw objects]
  Merge --> Git --> Wave --> Helm
```

A merge to `main` is the deploy. Flux applies the matching wave with ServiceAccount `platform-helm`. Product removal is pruned. Platform object retirement is a reviewed change because platform waves set `prune: false`.

`GitRepository/gitops` polls every `5m`. Wave Kustomizations poll every `10m`. HelmReleases poll every `15m`.

## Secrets

```mermaid
flowchart LR
  SV[services wave]
  ESO[External Secrets Operator]
  ES[environment-secrets wave]
  CSS[ClusterSecretStore environment-secrets]
  SM[AWS Secrets Manager]
  Pods[Workloads]
  SV --> ESO
  ES --> CSS
  ES --> ESO
  ESO --> SM
  ESO --> Pods
```

Details are in [secrets.md](secrets.md).

## Platform promotion

A platform change is a pull request on `platform/`, `charts/`, or `versions.yaml`, then a `v*` tag.

`.github/workflows/platform-release.yaml` currently checks that `versions.yaml` exists and echoes:

1. Pin chart versions in `versions.yaml`
2. Vendor each chart into `charts/<name>/`
3. Render with the environment values and record every image
4. Fail when an image has no `linux/arm64` digest
5. Mirror images to the environment ECR `platform` repository
6. Generate the `platform-helm` ClusterRole from the rendered objects
7. Publish the immutable tag

The workflow requests `contents: write` and `id-token: write`. It does not vendor, render, scan, or mirror today. Charts in the working tree are already vendored. Application images stay `pin-at-release` until promotion fills them.

Required pull-request checks currently parse YAML, reject a leftover prior-product name in `.yaml`, `.yml`, `.md`, `CODEOWNERS`, and `.gitignore`, and check the auth contract in `scripts/check-manifests.py`.

## Product promotion

`.github/workflows/product-promotion.yaml` is `workflow_dispatch` with inputs `environment` and `service`. It uses GitHub Environment `${{ inputs.environment }}` and requests `contents: read`, `id-token: write`, and `pull-requests: write`. It echoes:

1. Test, build `linux/arm64`, scan, and push the digest
2. Vendor the product chart into `environments/<id>/products/<service>/chart`
3. Pin the HelmRelease digest. Do not write a Kubernetes Secret
4. Open a pull request. Flux applies the merge

The intended record under `environments/<id>/products/<service>/` is a HelmRelease, ServiceAccount, ExternalSecret, and ServiceMonitor. A service that calls AWS needs a Pod Identity association from CloudFormation.

`CODEOWNERS` assigns `*` and `/environments/acme-primary/products/` to `@kevinprice41`.

The storefront example under `products/examples/` is not listed in the products kustomization. Its HelmRelease points at a chart directory that is not in the tree.

## Status back to GitHub

`github-status.yaml` creates:

- ExternalSecret `github-status-token` in `flux-system` from `/red-rover/acme/primary/gitops/github-status-token` property `token`, refresh `1h`
- Provider `github-status` type `github`, address `https://github.com/kevinprice41/red-rover-gitops`, secret `github-status-token`
- Alert `promotion-status` severity `info` for Kustomization `products` and HelmRelease `*`, excluding events matching `upgrade has started` and `is not ready`

Those objects stay out of the first sync apply.

## Rollback

Rollback is a Git revert. Flux applies the previous desired state.

A revert does not restore a Prometheus TSDB, a ClickHouse volume, Loki or Tempo blocks already expired, or a CRD that already changed shape. Database restore uses the ClickHouse `BACKUP` path in [data-plane.md](data-plane.md). Kubernetes metadata restore uses Velero.

## Retire a platform component

1. Confirm Velero has a current backup.
2. Delete the HelmRelease or instance manifest in Git.
3. After merge, explicitly prune that object. Platform waves do not prune.
4. Leave PersistentVolumeClaims, buckets, and CRDs until a separate reviewed delete.
