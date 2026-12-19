# Cluster template

Copy this directory to `clusters/<client>-<environment>/`. Point `flux-system/kustomizations.yaml` at `./environments/<client>-<environment>/...`. The private runner applies `flux-system/` once during bootstrap.

See [`.docs/operations/02-add-environment.md`](../../.docs/operations/02-add-environment.md).
