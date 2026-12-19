# Promote the platform

A platform change is a pull request on `platform/`, `charts/`, or `versions.yaml`, then a release tag.

## Steps

1. Change the chart values, HelmRelease, or instance manifest.
2. Open a pull request. Required checks parse the manifests.
3. After merge, create a release tag.
4. The platform release workflow pins chart versions, vendors charts, renders with environment values, rejects images without `linux/arm64`, and mirrors images to the tenant ECR `platform` repository.
5. Confirm Flux reconciles the new revision on each cluster that tracks `main`, or pin a cluster `GitRepository` to the tag when that cluster should move later.

## Grafana

Build `red-rover/grafana` with `grafana-clickhouse-datasource` already installed. Mirror it. Pin the digest in the environment monitoring values.

## Verify

```sh
flux get helmreleases -n flux-system
```

A failed HelmRelease marks the promotion check failed once GitHub status is installed.
