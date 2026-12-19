# Bootstrap Flux

Use this after [Install tenant EKS](https://github.com/kevinprice41/red-rover-platform/blob/main/.docs/modules/tenant-platform/runbooks/09-install-tenant-eks.md) has written the handoff outputs.

## Before you start

- You are on the private runner, with a path to the cluster API.
- The short-lived GitOps access entry is available.
- `environments/acme-primary/` has no remaining `REPLACE_*` values.
- The deploy key is in Secrets Manager.
- NAT is on.

## Steps

1. Export the pinned Flux install from the mirrored registry.

```sh
flux install --export --version="$FLUX_VERSION" --registry="$MIRRORED_FLUX_REGISTRY" \
  --components=source-controller,kustomize-controller,helm-controller,notification-controller \
  > flux-install.yaml
kubectl apply --server-side -f flux-install.yaml
```

2. Keep the controllers on the system node group.

```sh
kubectl apply -f clusters/acme-primary/flux-system/system-node-patch.yaml
```

3. Seed the Git read key into `flux-system` Secret `gitops-git-read`. Do not write the key to Git.

4. Apply the helm service account and the cluster sync.

```sh
kubectl apply -f clusters/acme-primary/flux-system/platform-helm-service-account.yaml
kubectl apply -f clusters/acme-primary/flux-system/git-repository.yaml
kubectl apply -f clusters/acme-primary/flux-system/kustomizations.yaml
```

5. Wait for the waves.

```sh
flux get kustomizations -n flux-system
flux get helmreleases -n flux-system
```

6. After External Secrets is Ready and the GitHub status token exists, apply `github-status.yaml`.

7. Confirm a metric, a log, a trace, and a ClickHouse row are queryable before the first product promotion.

## Stop conditions

- A HelmRelease stays failed because a values ConfigMap is missing.
- `source-controller` cannot reach GitHub. Check NAT and the system node group.
- Image pulls fail. Confirm the digest exists in the tenant ECR and the pod is not referencing a public registry.
