# Data

Current names, placeholders, and secret paths in the example overlay.

## Example environment

| Item | Value |
| --- | --- |
| Client | `acme` |
| Environment label | `primary` |
| Cluster | `red-rover-acme-primary` |
| Domain | `primary.acme.platform.example` |
| Auth host | `auth.primary.acme.platform.example` |
| Grafana host | `grafana.internal.primary.acme.platform.example` |
| Foundation host | `foundation.internal.primary.acme.platform.example` |
| Internal DNS filter | `internal.primary.acme.platform.example` |
| GitRepository URL | `ssh://git@github.com/kevinprice41/red-rover-gitops.git` |
| Git ref | `main` |
| GitHub Provider address | `https://github.com/kevinprice41/red-rover-gitops` |
| ECR account in overlays | `123456789012` |
| Region in stores and overlays | `us-east-1` |
| Review VPC CIDR | `10.64.0.0/16` |
| Pod Identity link-local | `169.254.170.23/32` |

ConfigMaps `harness` and `knowledge-storage` set `environmentId: acme-primary`. Monitoring labels use `red-rover.io/environment: primary`.

## Remaining `REPLACE_*` values in `acme-primary`

| File | Placeholder |
| --- | --- |
| `prerequisites/values/aws-load-balancer-controller.yaml` | `REPLACE_WITH_VPC_ID` |
| `prerequisites/values/external-dns.yaml` | `REPLACE_WITH_PUBLIC_ZONE_ID`, `REPLACE_WITH_PRIVATE_ZONE_ID` |
| `prerequisites/values/velero.yaml` | `REPLACE_WITH_BACKUP_BUCKET` |
| `prerequisites/values/loki.yaml` | `REPLACE_WITH_TELEMETRY_BUCKET` |
| `prerequisites/values/tempo.yaml` | `REPLACE_WITH_TELEMETRY_BUCKET` |
| `prerequisites/values/monitoring.yaml` | `REPLACE_WITH_GRAFANA_CERTIFICATE_ARN` |
| `prerequisites/values/keycloak.yaml` | `REPLACE_WITH_AUTH_CERTIFICATE_ARN`, `REPLACE_WITH_WEB_ACL_ARN` |
| `platform/foundation/foundation.yaml` | `REPLACE_WITH_FOUNDATION_CERTIFICATE_ARN` |
| `prerequisites/values/aws-privateca-issuer.yaml` | `REPLACE_WITH_SUBORDINATE_CA_ARN` |
| `prerequisites/storage-class.yaml` | `REPLACE_WITH_EKS_STORAGE_KEY_ARN` |
| `prerequisites/clickhouse-export-config.yaml` | `REPLACE_WITH_ENVIRONMENT_BUCKET` |
| `prerequisites/clickhouse-backup-config.yaml` | `REPLACE_WITH_BACKUP_BUCKET` |
| `prerequisites/knowledge-storage-config.yaml` | `REPLACE_WITH_FOUNDATION_DOCS_BUCKET`, `REPLACE_WITH_PRODUCT_DOCS_BUCKET`, `REPLACE_ACCOUNT` |

Chart default values for Loki and Tempo still contain `REPLACE_WITH_TELEMETRY_BUCKET`. Chart default values for Velero still contain `REPLACE_WITH_BACKUP_BUCKET`.

## Other pins that are not release values

| Item | Current value |
| --- | --- |
| Chart versions in `versions.yaml` | vendored upstream versions, including Keycloak chart `7.4.1` |
| Flux version | `pin-at-release` |
| Keycloak image tag in chart values | `26.8.4` |
| Keycloak chart `appVersion` | `26.8.3` |
| Knowledge `embeddingModel` | `pin-at-release` |
| Storefront digest | `sha256:replace-with-published-digest` |

## Secret paths

Prefix in the example overlay is `/red-rover/acme/primary/`. Full list is in [secrets.md](secrets.md).

| Path | Purpose |
| --- | --- |
| `/red-rover/acme/primary/identity/keycloak-db` | Keycloak database |
| `/red-rover/acme/primary/identity/keycloak-admin` | Keycloak admin |
| `/red-rover/acme/primary/identity/grafana-oauth` | Grafana OAuth client secret |
| `/red-rover/acme/primary/identity/foundation-admin` | Foundation admin client secret |
| `/red-rover/acme/primary/observability/grafana-admin` | Grafana admin |
| `/red-rover/acme/primary/observability/alertmanager` | Alertmanager config |
| `/red-rover/acme/primary/data/clickhouse-users` | ClickHouse users, including `rbac_writer` and `rbac_reader` |
| `/red-rover/acme/primary/inference/litellm` | LiteLLM master key |
| `/red-rover/acme/primary/gitops/github-status-token` | Flux GitHub status |
| `/red-rover/acme/primary/apps/storefront` | Storefront example only |
| `/red-rover/<clientId>/<environmentId>/gitops/deploy-key` | Named by platform handoff docs. GitOps comments name Secret `gitops-git-read` and say it is seeded from Secrets Manager. This path is not an ExternalSecret in Git |

## Images named in Git

| Image | Where |
| --- | --- |
| `red-rover/graph:pin-at-release` | Knowledge Deployments |
| `red-rover/harness:pin-at-release` | Harness Deployments |
| `red-rover/rbac:pin-at-release` | RBAC Deployment |
| `red-rover/document-hub:pin-at-release` | Document hub Deployment |
| `red-rover/foundation:pin-at-release` | Foundation admin Deployment |
| `red-rover/clickhouse-export:pin-at-release` | ClickHouse export, backup, restore rehearsal, migrate |
| `123456789012.dkr.ecr.us-east-1.amazonaws.com/red-rover/acme/primary/platform/grafana:pin-at-release` | Monitoring overlay |
| `123456789012.dkr.ecr.us-east-1.amazonaws.com/red-rover/acme/primary/app` digest placeholder | Storefront example |
| `ghcr.io/cloudnative-pg/postgresql:17` | Keycloak database |
| `otel/opentelemetry-collector-contrib` | Collector chart values |
| `velero/velero-plugin-for-aws:pin-at-release` | Velero init container |

`versions.yaml` lists `red-rover/clickhouse-export`, `red-rover/graph`, `red-rover/rbac`, `red-rover/foundation`, `red-rover/document-hub`, and `red-rover/harness`. Grafana is pinned only in the monitoring overlay.

## In-cluster DNS names used by manifests

| Name | Port | Used by |
| --- | --- | --- |
| `clickhouse-data.data.svc.cluster.local` | 9000 in workload manifests. NetworkPolicy also allows 8123 | Grafana, collectors, knowledge, harness, rbac, migrate, export, and backup use host `clickhouse-data.data.svc.cluster.local`. Those manifests name port 9000 or omit the port. Port 8123 appears only in NetworkPolicy |
| `keycloak-db-rw.identity.svc.cluster.local` | 5432 | Keycloak |
| `keycloak.identity.svc` | 8080 | JWKS for gateway, harness, and rbac |
| `loki-gateway.observability.svc.cluster.local` | HTTP | Grafana, collector gateway |
| `tempo.observability.svc.cluster.local` | 3200 query, 4317 OTLP | Grafana, collector gateway |
| `monitoring-prometheus.observability.svc.cluster.local` | 9090 | Tempo metrics generator |
| `collector-gateway.observability.svc.cluster.local` | 4317 | collector-agent |
| `collector-gateway.observability.svc` | 4317 | storefront example |
| `semantic-gateway.foundations.svc` | 8080 | harness |
| `rbac.foundations.svc` | 8080 | semantic gateway, harness, and `acme` |
| `foundation.foundations.svc` | 8080 | internal Ingress `foundation.internal.primary.acme.platform.example`. `acme` is blocked |
| `semantic-runtime.foundations.svc` | 8080 | semantic gateway |
| `litellm.foundations.svc` | 4000 | harness control and worker |
| `registry.foundations.svc` | 8080 | harness control |
| `session.foundations.svc` | 8080 | harness control, orchestrator, worker |
| `eval.foundations.svc` | 8080 | harness control |
| `harness.foundations.svc` | 8080 | eval |
| `document-hub.foundations.svc` | 4177 | harness control, worker, and namespace `acme`. Deployment `document-hub` |
| `mcp.acme.svc` | 8080 | harness worker. No Deployment in this repository |
| `nats.data.svc.cluster.local` | 8222 | storefront ScaledObject example |

## Schedules

| Job | Schedule UTC |
| --- | --- |
| ClickHouse backup | `30 5 * * *` |
| ClickHouse export | `30 6 * * *` |
| Velero cluster metadata | `0 7 * * *` |
| ClickHouse restore rehearsal | `0 9 1 * *` |
