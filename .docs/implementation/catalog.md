# Catalog

Releases and instance objects in the review profile. Chart repositories are in [`versions.yaml`](../../versions.yaml). Each `charts/<name>/` directory is a vendored upstream chart plus Red Rover values.

Node placement in chart values uses `workload: system` or `workload: app`.

## HelmRelease contract

Every platform HelmRelease:

- lives in namespace `flux-system`
- uses `serviceAccountName: platform-helm`
- sources chart `./charts/<name>` from `GitRepository/gitops`
- sets `reconcileStrategy: Revision`
- sets `driftDetection.mode: enabled`
- sets `interval: 15m`

## HelmReleases

| HelmRelease | Chart path | Target namespace | Timeout | valuesFrom | dependsOn | Wait |
| --- | --- | --- | --- | --- | --- | --- |
| `aws-load-balancer-controller` | `charts/aws-load-balancer-controller` | `kube-system` | 10m | yes | none | default |
| `external-dns` | `charts/external-dns` | `external-dns` | 10m | yes | none | default |
| `external-secrets` | `charts/external-secrets` | `external-secrets` | 10m | no | none | default |
| `metrics-server` | `charts/metrics-server` | `kube-system` | 10m | no | none | default |
| `keda` | `charts/keda` | `keda` | 10m | no | none | default |
| `velero` | `charts/velero` | `velero` | 10m | yes | none | default |
| `node-exporter` | `charts/node-exporter` | `observability-node` | 10m | no | none | default |
| `monitoring` | `charts/monitoring` | `observability` | 20m | yes | none | `disableWait` on install and upgrade |
| `loki` | `charts/loki` | `observability` | 15m | yes | none | default |
| `tempo` | `charts/tempo` | `observability` | 15m | yes | none | default |
| `collector-gateway` | `charts/collector-gateway` | `observability` | 10m | no | `loki`, `tempo` | `disableWait` on install and upgrade |
| `collector-agent` | `charts/collector-agent` | `observability-node` | 10m | no | `collector-gateway` | default |
| `nats` | `charts/nats` | `data` | 10m | no | none | default |
| `clickhouse-operator` | `charts/clickhouse-operator` | `clickhouse-operator` | 10m | no | none | default |
| `cloudnative-pg` | `charts/cloudnative-pg` | `cnpg-system` | 10m | no | none | default |
| `keycloak` | `charts/keycloak` | `identity` | 15m | yes | wave `instances` | default |
| `litellm` | `charts/litellm` | `foundations` | 10m | yes | wave `environment-secrets` | default |
| `cert-manager` | `charts/cert-manager` | `cert-manager` | 10m | no | none | wave unwired |
| `aws-privateca-issuer` | `charts/aws-privateca-issuer` | `cert-manager` | 10m | yes | `cert-manager` | wave unwired |

`versions.yaml` names the upstream chart and version for each of these. Application images stay `pin-at-release`. Image entries are `clickhouse-export`, `graph`, `rbac`, `foundation`, `document-hub`, and `harness`.

## Chart values that matter

| Chart | Current values |
| --- | --- |
| `aws-load-balancer-controller` | `replicaCount: 2`, ServiceAccount `aws-load-balancer-controller`, `defaultTargetType: ip`, Shield off, WAF and WAFv2 on, chart does not create IngressClass or IngressClassParams |
| `external-dns` | provider AWS, `policy: upsert-only`, `registry: txt`, sources `ingress`, ServiceAccount `external-dns` |
| `external-secrets` | ServiceAccount `external-secrets`, `installCRDs: true`, `replicaCount: 1`. Comment: Pod Identity, no IRSA annotation |
| `metrics-server` | `replicas: 1`, `--kubelet-preferred-address-types=InternalIP` |
| `keda` | operator and metrics server one replica each. Comment: JetStream scaler ships in this chart. ScaledObjects live with the product |
| `velero` | ServiceAccount `velero`, snapshots on, node agent on with all-taint toleration, schedule `cluster-metadata` at `0 7 * * *`, TTL `720h`, namespaces `foundations`, `data`, `identity`, `acme`, `acme-data`, `observability`, `snapshotVolumes: true`, plugin image `velero/velero-plugin-for-aws:pin-at-release` |
| `node-exporter` | all-taint toleration, ServiceMonitor labeled `red-rover.io/metrics: "true"` |
| `monitoring` | kube-prometheus-stack. Details in [observability.md](observability.md) |
| `loki` | monolithic. Details in [observability.md](observability.md) |
| `tempo` | single-binary. Details in [observability.md](observability.md) |
| `collector-gateway` | Deployment, one replica, contrib image. Pipelines in [observability.md](observability.md) |
| `collector-agent` | DaemonSet, file log only. Details in [observability.md](observability.md) |
| `nats` | JetStream on, cluster off, 20Gi, one replica. Details in [data-plane.md](data-plane.md) |
| `clickhouse-operator` | `workload: system` |
| `cloudnative-pg` | `clusterWide: true`, `workload: system` |
| `keycloak` | codecentric keycloakx, one replica, image tag `26.8.4`, `kc.sh start --import-realm`, realm ConfigMap mounted at `/opt/keycloak/data/import`, chart Ingress disabled. Overlay enables Ingress |
| `litellm` | one replica, ServiceAccount `model-gateway`, ClusterIP port 4000, `db.deployStandalone: false` |
| `cert-manager` | CRDs on, one replica each for controller, webhook, cainjector. Comment: in-cluster OTLP stays plaintext until this wave is on |
| `aws-privateca-issuer` | ServiceAccount `aws-privateca-issuer`. Overlay supplies issuer ARN |

## Instance manifests

| Manifest | Namespace | Creates |
| --- | --- | --- |
| `ingress-classes.yaml` | cluster | IngressClassParams and IngressClass `alb` and `alb-internal` |
| `clickhouse.yaml` | `data` | ServiceAccount `clickhouse`, ClickHouseInstallation `data` |
| `clickhouse/` | `data` | Job `clickhouse-migrate`, ConfigMap `clickhouse-migrations` |
| `clickhouse-export.yaml` | `data` | ServiceAccount and CronJob `clickhouse-export` |
| `clickhouse-backup.yaml` | `data` | CronJobs `clickhouse-backup` and `clickhouse-restore-rehearsal` |
| `knowledge.yaml` | `foundations` and `acme` | Three ServiceAccounts, three Deployments, three Services, PodMonitor, Role and RoleBinding `knowledge-runtime-observe` |
| `harness.yaml` | `foundations` | Six ServiceAccounts, six Deployments, six Services, PodMonitor |
| `hub.yaml` | `foundations` | ServiceAccount, ConfigMap, Deployment, and Service `document-hub` on port 4177 |
| `rbac.yaml` | `foundations` | ServiceAccount, ConfigMap, Deployment, and Service `rbac` |
| `keycloak-db.yaml` | `identity` | CloudNativePG Cluster `keycloak-db` |
| `dashboards.yaml` | `observability` | ConfigMaps `dashboard-offer-request` and `dashboard-audit` |
| `rules.yaml` | `observability` | PrometheusRule `platform` |

Identity wave objects:

| Manifest | Namespace | Creates |
| --- | --- | --- |
| `platform/identity/keycloak.yaml` | `flux-system` | HelmRelease `keycloak` targeting `identity` |
| `platform/identity/keycloak-service.yaml` | `identity` | Service `keycloak` on 8080 so DNS stays `keycloak.identity.svc` |
| `platform/identity/realm-red-rover.yaml` | `identity` | ConfigMap `realm-red-rover` with realm `red-rover`, clients `document-hub`, `semantic-gateway`, `agent-harness`, `rbac`, `foundation`, `foundation-admin`, and `grafana`, Grafana groups, and `"users": []` |

Foundation wave objects:

| Manifest | Namespace | Creates |
| --- | --- | --- |
| `platform/foundation/foundation.yaml` | `foundations` | Foundation admin Deployment, Service, and internal Ingress |

## Namespaces

```mermaid
flowchart TB
  subgraph restricted [restricted]
    foundations[foundations]
    acme[acme]
  end
  subgraph baseline [baseline]
    data[data]
    acmeData[acme-data]
    identity[identity]
    observability[observability]
    ops[keda velero external-dns external-secrets cnpg-system clickhouse-operator]
  end
  subgraph privileged [privileged]
    node[observability-node]
  end
```

`kube-system` is created by the cluster. The load balancer controller and metrics-server target it. `flux-system` is created by Flux install. `cert-manager` is created only if the `private-ca` wave is attached.

## Product attach point

`environments/<id>/products/kustomization.yaml` currently has `resources: []`. The review shape is `environments/acme-primary/products/examples/`.

The storefront example includes:

- ServiceAccount `storefront` in `acme` labeled `red-rover.io/client: acme` and `red-rover.io/environment: primary`
- ExternalSecret reading `/red-rover/acme/primary/apps/storefront`
- HelmRelease pointing at `./environments/acme-primary/products/storefront/chart`, which is not in the tree
- Image repository `123456789012.dkr.ecr.us-east-1.amazonaws.com/red-rover/acme/primary/app` and digest `sha256:replace-with-published-digest`
- Values `otlpEndpoint: http://collector-gateway.observability.svc:4317` and `knowledgeGateway: http://semantic-gateway.foundations.svc:8080`
- Contract file with Service `storefront` labeled `red-rover.io/component: domain`, ServiceMonitor on `/metrics`, and ScaledObject `storefront-consumer` in namespace `acme` using NATS JetStream trigger, stream `storefront`, consumer `projection`, lag 10, activation lag 1, replicas 0 to 5

A product chart is not vendored in the current tree. Flux would read it from `GitRepository/gitops` after a promotion writes that path.
