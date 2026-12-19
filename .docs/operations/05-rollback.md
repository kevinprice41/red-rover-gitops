# Roll back

Rollback is a Git revert. Flux applies the previous desired state.

## Product

Revert the digest commit under `environments/<id>/products/<service>/`. Flux applies the previous HelmRelease.

## Platform

Revert the platform commit, or point the cluster `GitRepository` at the previous tag.

## What a revert does not restore

- Prometheus TSDB
- ClickHouse volume or a CRD that already changed shape
- DuckDB file
- Loki or Tempo blocks already expired

Database restore uses the ClickHouse `BACKUP` path in [data-plane.md](../data-plane.md#clickhouse-backup-and-restore). Kubernetes metadata restore uses Velero.
