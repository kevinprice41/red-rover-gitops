# Bootstrap

The private runner installs Flux once, seeds the Git read key, and applies the cluster sync. After that, promotion is a pull request.

## Before the runner starts

CloudFormation in `red-rover-platform` has already created the cluster and the handoff outputs. Confirm:

| Check | Why |
| --- | --- |
| EKS network is `public-gateway` with NAT on | `source-controller` must read GitHub |
| ECR repositories exist | Pods pull only from the tenant ECR |
| Deploy-key secret exists | `/red-rover/<clientId>/<environmentId>/gitops/deploy-key` |
| `REPLACE_*` values in the environment overlay are filled | A placeholder hostname or bucket fails closed or installs the wrong target |
| VPC CNI network policy is enabled | The environment policies otherwise stay documentation |

This repository uses one Git read key. The earlier two-repository design also stored `gitops/platform-deploy-key`. That second key is unused here.

## Runner sequence

```mermaid
sequenceDiagram
  participant Runner as Private runner
  participant SM as Secrets Manager
  participant API as Private EKS API
  participant Git as red-rover-gitops

  Runner->>API: assume short-lived GitOps access entry
  Runner->>API: flux install from mirrored ECR
  Runner->>API: apply system-node-patch
  Runner->>SM: read deploy key
  Runner->>API: create Secret gitops-git-read
  Runner->>API: apply platform-helm ServiceAccount
  Runner->>API: apply git-repository and kustomizations
  API->>Git: source-controller clones main
  API->>API: waves reconcile in order
```

The runner uses a short-lived access entry. It does not leave a cluster-admin kubeconfig in Git.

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

Components are source, kustomize, helm, and notification. Image automation is out of this profile. Version moves happen in Git.

After External Secrets is Ready, apply `github-status.yaml` so a HelmRelease result returns to the promotion check. The token is projected from Secrets Manager. It is not stored in Git.

## What Ready looks like

```sh
flux get sources git -n flux-system
flux get kustomizations -n flux-system
flux get helmreleases -n flux-system
```

The first product promotion waits until a metric, a log, a trace, and a ClickHouse row are queryable.

The runbook is [operations/01-bootstrap-flux.md](operations/01-bootstrap-flux.md).
