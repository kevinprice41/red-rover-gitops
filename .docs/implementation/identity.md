# Identity and inference

```mermaid
flowchart LR
  User["User"]
  ALB["Public ALB class alb"]
  KC["Keycloak auth.primary.acme.platform.example"]
  PG["keycloak-db"]
  Realm["realm-red-rover"]
  Graf["Grafana"]
  RBAC["rbac.foundations.svc:8080"]
  Callers["gateway and harness"]
  LLM["LiteLLM foundations:4000"]
  BR["Bedrock"]

  User --> ALB --> KC
  KC --> PG
  Realm --> KC
  Graf -->|"OAuth"| KC
  Callers -->|"JWKS"| KC
  Callers --> RBAC
  RBAC -->|"JWKS"| KC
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

HelmRelease `keycloak` is in the `identity` wave and depends on `instances`. Target namespace `identity`. Timeout 15m. Values come from ConfigMap `keycloak-values`. Service `keycloak` in `platform/identity/keycloak-service.yaml` keeps cluster DNS `keycloak.identity.svc:8080`. The chart Service name is `keycloak-http`.

`versions.yaml` pins chart `keycloakx` at `7.4.1`. Chart `charts/keycloak/Chart.yaml` sets `version: 7.4.1` and `appVersion: 26.8.3`. Chart values set image tag `26.8.4`. Chart default `http.relativePath` is `/auth`. The tenant overlay does not change that path. Issuer URLs in this overlay are `https://auth.primary.acme.platform.example/realms/red-rover`.

Chart `charts/keycloak/values.yaml`:

- codecentric keycloakx
- one replica
- command `/opt/keycloak/bin/kc.sh start --import-realm`
- volume `realm-red-rover` from ConfigMap `realm-red-rover`, mounted read-only at `/opt/keycloak/data/import`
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

## Realm import

Source: `platform/identity/realm-red-rover.yaml`. Included by `platform/identity/kustomization.yaml` with the Keycloak HelmRelease.

ConfigMap `realm-red-rover` in namespace `identity` holds `red-rover-realm.json`. Keycloak imports every `*-realm.json` file from `/opt/keycloak/data/import`.

| Field | Current value |
| --- | --- |
| Realm | `red-rover` |
| Enabled | true |
| `sslRequired` | `external` |
| Registration | false |
| Login with email | true |
| Duplicate emails | false |
| Reset password | true |
| Edit username | false |
| Users | `[]` |
| Groups | `grafana-admins`, `grafana-editors` |

Comment: users are created in Keycloak, not imported here. Groups here are sign-in groups only. Grant bundles live in ClickHouse `rbac`.

Clients:

| Client | Public | Standard flow | Direct access grants | Redirects |
| --- | --- | --- | --- | --- |
| `document-hub` | true | true | true | `*` |
| `semantic-gateway` | true | true | true | `*` |
| `agent-harness` | true | true | true | `*` |
| `rbac` | true | true | true | `*` |
| `foundation` | true | true | true | `*` |
| `foundation-admin` | false | false | false | none. Service accounts enabled |
| `grafana` | false | true | false | `https://grafana.internal.primary.acme.platform.example/*` |

Each public client maps user attribute `environment` to claim `environment` on the ID token, access token, and userinfo. `document-hub`, `semantic-gateway`, `agent-harness`, and `rbac` also map their own audience and audience `rbac`. Client `foundation` maps audiences `foundation` and `rbac`. Grafana maps audience `grafana`. Public clients set PKCE method `S256`. `foundation-admin` is confidential, has service accounts enabled, and has no redirect URIs. Its service-account roles are assigned by hand after setup. See [foundation.md](foundation.md).

NetworkPolicy `allow-identity-clients` admits TCP 8080 from namespaces `foundations` and `observability`.

## Grafana sign-in

Grafana OAuth URLs in the monitoring overlay use realm `red-rover` on `auth.primary.acme.platform.example`. Anonymous access is off in `charts/monitoring/values.yaml`. The OAuth client secret is Secret `grafana-oauth`. Group mapping is in [observability.md](observability.md).

Knowledge ConfigMap `knowledge-storage`, harness ConfigMap `harness`, and RBAC ConfigMap `rbac` set issuer URL `https://auth.primary.acme.platform.example/realms/red-rover` and JWKS URL `http://keycloak.identity.svc:8080/realms/red-rover/protocol/openid-connect/certs`. Grafana overlay uses the same example domain.

## RBAC

Source: `platform/instances/rbac.yaml`. Applied in the `instances` wave. Namespace `foundations`. Image `red-rover/rbac:pin-at-release`. One replica. ServiceAccount `rbac`. Token automount is false.

Comment: image comes from the `red-rover-rbac` promotion path.

ConfigMap `rbac` in `foundations`:

| Key | Current value |
| --- | --- |
| `issuerUrl` | `https://auth.primary.acme.platform.example/realms/red-rover` |
| `jwksUrl` | `http://keycloak.identity.svc:8080/realms/red-rover/protocol/openid-connect/certs` |
| `clickhouseHost` | `clickhouse-data.data.svc.cluster.local` |
| `bootstrapAdmins` | `user-187` |
| `rbacUrl` | `http://rbac.foundations.svc:8080` |

Process env:

| Env | Value |
| --- | --- |
| `REQUIRE_AUTH` | `true` |
| `ISSUER_URL` | ConfigMap `rbac` key `issuerUrl` |
| `JWKS_URL` | ConfigMap `rbac` key `jwksUrl` |
| `TOKEN_AUDIENCE` | `rbac` |
| `STORE_BACKEND` | `clickhouse` |
| `CLICKHOUSE_HOST` | ConfigMap `rbac` key `clickhouseHost` |
| `CLICKHOUSE_USER` | `rbac_writer` |
| `CLICKHOUSE_PASSWORD` | Secret `clickhouse-users` key `rbac_writer` |
| `RBAC_BOOTSTRAP_ADMINS` | ConfigMap `rbac` key `bootstrapAdmins` |

Pod shape matches the other foundations processes: node selector `workload: app`, user 65534, non-root, RuntimeDefault seccomp, drop all capabilities, read-only root, emptyDir `/tmp`, port 8080, readiness `/readyz`, liveness `/healthz`. Requests 50m CPU and 128Mi. Labels `app.kubernetes.io/name: rbac`, `app.kubernetes.io/part-of: rbac`, `red-rover.io/component: rbac`. ClusterIP Service `rbac` on 8080.

ClickHouse database `rbac` is created by migrate files `011` through `013`. Seed rows cover roles, groups, and group grants. User rows stay empty. Details in [data-plane.md](data-plane.md).

NetworkPolicy `allow-rbac-ingress` admits TCP 8080 from other foundations pods, from `observability`, and from `acme`. `allow-rbac-egress` allows DNS, ClickHouse 8123 and 9000, identity 8080, and OTLP 4317 and 4318.

Gateway and harness ConfigMaps set `rbacUrl: http://rbac.foundations.svc:8080`. Semantic gateway sets `REQUIRE_AUTH=true` and reads `JWKS_URL` and `RBAC_URL`. Projector and semantic runtime set `REQUIRE_AUTH=false`. All six harness processes set `REQUIRE_AUTH=true`, `JWKS_URL`, and `RBAC_URL`.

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
