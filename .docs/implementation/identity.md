# Identity and inference

```mermaid
flowchart LR
  User["User"]
  ALB["Public ALB class alb"]
  KC["Keycloak auth.primary.acme.platform.example"]
  PG["keycloak-db"]
  Graf["Grafana"]
  LLM["LiteLLM foundations:4000"]
  BR["Bedrock"]

  User --> ALB --> KC
  KC --> PG
  Graf -->|"OAuth"| KC
  LLM --> BR
```

## Keycloak database

Source: `platform/instances/keycloak-db.yaml`. Applied in the `instances` wave. The wave health-checks this Cluster.

| Field | Value |
| --- | --- |
| Kind | CloudNativePG `Cluster` |
| Name | `keycloak-db` |
| Namespace | `identity` |
| Instances | 1 |
| Image | `ghcr.io/cloudnative-pg/postgresql:17` |
| Superuser access | false |
| Storage | 20Gi `red-rover-gp3` |
| Bootstrap database | `keycloak` |
| Owner | `keycloak` |
| Secret | `keycloak-db` |
| Node selector | `workload: app` |
| `max_connections` | `100` |

Comment: one instance is the review profile. Two Availability Zones cannot keep a quorum if either zone is lost.

CloudNativePG operator is HelmRelease `cloudnative-pg` in `cnpg-system`, cluster-wide.

Secret `keycloak-db` is projected from `/red-rover/acme/primary/identity/keycloak-db` properties `username` and `password`.

## Keycloak

HelmRelease `keycloak` is in the `identity` wave and depends on `instances`. Target namespace `identity`. Timeout 15m. Values come from ConfigMap `keycloak-values`.

Chart `charts/keycloak/values.yaml`:

- codecentric keycloakx
- one replica
- command `/opt/keycloak/bin/kc.sh start`
- `KC_PROXY_HEADERS=xforwarded`
- `KC_HTTP_ENABLED=true`
- `KC_HOSTNAME_STRICT=true`
- `KC_HEALTH_ENABLED=true`
- admin username and password from Secret `keycloak-admin`
- database vendor postgres, existing Secret `keycloak-db` key `password`, username `keycloak`, database `keycloak`, hostname `keycloak-db-rw.identity.svc.cluster.local`, port 5432
- ServiceAccount `keycloak`
- node selector `workload: app`
- requests 200m CPU and 1Gi
- chart Ingress disabled

Environment overlay `environments/acme-primary/prerequisites/values/keycloak.yaml` replaces `extraEnv` as a whole and keeps the proxy, health, and secret entries. It adds `KC_HOSTNAME=auth.primary.acme.platform.example` and enables Ingress on class `alb` for host `auth.primary.acme.platform.example`. Certificate and Web ACL ARNs are still `REPLACE_*`. Details in [ingress.md](ingress.md).

ExternalSecrets project:

- `/red-rover/acme/primary/identity/keycloak-db`
- `/red-rover/acme/primary/identity/keycloak-admin`
- `/red-rover/acme/primary/identity/grafana-oauth`

This repository does not contain a realm import file. Realm `red-rover` is named by issuer URLs in Grafana, knowledge, and harness ConfigMaps.

NetworkPolicy `allow-identity-clients` admits TCP 8080 from CIDR `10.64.0.0/16` and from namespaces `foundations` and `observability`.

## Grafana sign-in

Grafana OAuth URLs in the monitoring overlay use realm `red-rover` on `auth.primary.acme.platform.example`. Anonymous access is off in `charts/monitoring/values.yaml`. The OAuth client secret is Secret `grafana-oauth`. Group mapping is in [observability.md](observability.md).

Knowledge and harness ConfigMaps still set issuer URL `https://auth.REPLACE_WITH_ENVIRONMENT_DOMAIN/realms/red-rover`. Grafana overlay already uses the example domain.

## LiteLLM

HelmRelease `litellm` is in the `bedrock` wave and depends on `environment-secrets`. Target namespace `foundations`. Timeout 10m. Values come from ConfigMap `litellm-values`.

Chart values:

- one replica
- ServiceAccount `model-gateway`
- node selector `workload: app`
- requests 100m CPU and 256Mi
- ClusterIP port 4000
- `db.deployStandalone: false`
- comment: invoke application inference profile ARNs from the Bedrock stack, and send that stack’s guardrail ARN and published version on every call. Prompts and bearer tokens are not logged

Environment overlay:

| Key | Current value |
| --- | --- |
| `masterkeySecretName` | `litellm` |
| `masterkeySecretKey` | `master-key` |
| model name | `anthropic.claude-3-5-sonnet` |
| Bedrock model | `bedrock/anthropic.claude-3-5-sonnet-20241022-v2:0` |
| region | `us-east-1` |

The overlay does not currently set inference profile ARNs or a guardrail ARN.

Secret `litellm` is projected from `/red-rover/acme/primary/inference/litellm` property `master-key`.

The Bedrock stack in `red-rover-platform` creates Pod Identity role `RedRoverBedrockGateway-<client>-<environment>` for ServiceAccount `model-gateway` in namespace `foundations` when Bedrock is installed.

NetworkPolicy in `foundations`: default deny, then allow TCP 4000 from other foundations pods and from `observability`. Foundations egress allows DNS, Pod Identity, TCP 443 to `10.64.0.0/16`, and OTLP 4317 to `observability`.

Harness control and worker set `LITELLM_URL=http://litellm.foundations.svc:4000`.
