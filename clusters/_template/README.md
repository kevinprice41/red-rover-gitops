# Cluster template

Copy this directory to `clusters/<client>-<environment>/`. Point `flux-system/kustomizations.yaml` at `./environments/<client>-<environment>/...`. The private runner applies `flux-system/` once during bootstrap.

See [`.docs/implementation/flows.md`](../../.docs/implementation/flows.md).
