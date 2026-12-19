# Reconcile waves

Flux applies this repository in waves. A later wave waits until the earlier wave is Ready. Platform waves set `prune: false`, so deleting a manifest is a reviewed retirement. The products wave sets `prune: true`.

## Order

```mermaid
flowchart TB
  P1["1 platform-prerequisites<br/>namespaces"]
  P2["2 environment-prerequisites<br/>storage class, values, network policy"]
  P3["3 services<br/>controllers, Grafana stack, operators"]
  P4["4 environment-secrets<br/>ClusterSecretStore and ExternalSecrets"]
  P5["5 instances<br/>ingress, ClickHouse, knowledge, Keycloak DB"]
  P6["6 identity<br/>Keycloak"]
  P7["7 bedrock<br/>LiteLLM"]
  P8["8 products<br/>product HelmReleases"]
  PCA["private-ca<br/>when privateCa is true"]

  P1 --> P2 --> P3 --> P4 --> P5 --> P6 --> P8
  P3 --> P8
  P4 --> P7
  P2 --> PCA
```

| Wave | Path | Depends on | When |
| --- | --- | --- | --- |
| `platform-prerequisites` | `./platform/prerequisites` | — | Always. Namespaces. |
| `environment-prerequisites` | `./environments/<id>/prerequisites` | platform-prerequisites | Always. Storage class, values ConfigMaps, network policies. |
| `services` | `./platform/services` | environment-prerequisites | Always. Controllers, Grafana stack, data-plane operators. |
| `environment-secrets` | `./environments/<id>/secrets` | services | Always. After the External Secrets CRDs exist. |
| `instances` | `./platform/instances` | services, environment-secrets | Always. Ingress classes, ClickHouse, backup, export, knowledge, Keycloak database, dashboards, rules. |
| `identity` | `./platform/identity` | instances | When `identity` is on the deployment record. The example cluster includes it. |
| `private-ca` | `./platform/private-ca` | environment-prerequisites | When `certificates.privateCa` is true. The example cluster leaves this wave off. |
| `bedrock` | `./platform/bedrock` | environment-secrets | When `bedrock` is on the record. |
| `products` | `./environments/<id>/products` | identity, services | Product HelmReleases. The first product promotion waits until a metric, a log, a trace, and a ClickHouse row are queryable. |

HelmReleases inside `services` use `dependsOn` so the OpenTelemetry gateway waits for Loki and Tempo, and the node agent waits for the gateway.

## Values overlay

```mermaid
flowchart LR
  Chart["charts/name<br/>structure for every tenant"]
  CM["flux-system ConfigMap<br/>name-values"]
  HR["HelmRelease"]
  Env["environments/id/prerequisites/values"]

  Env -->|"kustomize configMapGenerator"| CM
  Chart --> HR
  CM -->|"valuesFrom"| HR
```

The chart holds the structural defaults. The ConfigMap holds the environment override. Releases that contain account data require that ConfigMap, so a missing overlay fails the release. Releases whose chart defaults are complete omit `valuesFrom`.

| HelmRelease | Requires environment ConfigMap |
| --- | --- |
| `aws-load-balancer-controller` | `aws-load-balancer-controller-values` |
| `external-dns` | `external-dns-values` |
| `velero` | `velero-values` |
| `monitoring` | `monitoring-values` |
| `loki` | `loki-values` |
| `tempo` | `tempo-values` |
| `keycloak` | `keycloak-values` |
| `litellm` | `litellm-values` |
| `aws-privateca-issuer` | `aws-privateca-issuer-values` |

`monitoring` and `collector-gateway` skip the Helm wait. Their Secrets arrive in the `environment-secrets` wave, which cannot start until `services` is Ready. Pods start once the secrets exist.

## Health checks

The `instances` wave waits for:

- CloudNativePG `Cluster/keycloak-db` in `identity`
- `ClickHouseInstallation/data` in `data`
- Job `clickhouse-migrate` in `data`
- Deployments `projector`, `semantic-runtime`, and `semantic-gateway` in `knowledge`

## Labels

Flux `commonMetadata` labels the HelmRelease. It does not label pods the chart creates. Release CI renders the chart and fails the tag when a pod template is missing:

| Label | Value |
| --- | --- |
| `red-rover.io/client` | `clientId` |
| `red-rover.io/environment` | `environmentId` |
| `app.kubernetes.io/name` | Service name, such as `loki` or `grafana` |
| `app.kubernetes.io/part-of` | `red-rover-gitops` or the product name |

The same client and environment values are the AWS tags `red-rover:clientId` and `red-rover:environmentId`. Trace and request ids stay out of Prometheus labels and Loki stream labels.
