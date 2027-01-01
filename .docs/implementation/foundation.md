# Foundation admin application

Source: `platform/foundation/foundation.yaml`. Flux wave `foundation` depends on `identity` and health-checks Deployment `foundation` in namespace `foundations`.

The process image is `red-rover/foundation:pin-at-release`. One replica. ServiceAccount `foundation`. Token automount is false. Node selector `workload: app`. User `65532`. Read-only root, emptyDir `/tmp`. Port 8080. Readiness `/readyz`. Liveness `/healthz`. Requests 100m CPU and 256Mi.

`REQUIRE_AUTH` is `true`. ConfigMap `foundation`:

| Key | Current value |
| --- | --- |
| `clientId` | `acme` |
| `environmentId` | `acme-primary` |
| `issuerUrl` | `https://auth.primary.acme.platform.example/realms/red-rover` |
| `publicIssuerUrl` | same as `issuerUrl` |
| `jwksUrl` | `http://keycloak.identity.svc:8080/realms/red-rover/protocol/openid-connect/certs` |
| `rbacUrl` | `http://rbac.foundations.svc:8080` |
| `keycloakAdminUrl` | `http://keycloak.identity.svc:8080` |

Admin client id is `foundation-admin`. Secret `foundation-admin` key `client_secret` is optional on the Deployment so the pod can become Ready before the operator writes the secret. Add-user fails until that secret exists.

Ingress class `alb-internal`, host `foundation.internal.primary.acme.platform.example`, certificate placeholder `REPLACE_WITH_FOUNDATION_CERTIFICATE_ARN`.

NetworkPolicy `allow-foundation-ingress` admits TCP 8080 from CIDR `10.64.0.0/16` and from `observability`. It does not admit namespace `acme`. Client egress `allow-app-peers` does not select foundation pods.

Hand setup is [`.docs/setup/keycloak-admin.md`](../../setup/keycloak-admin.md). Realm import contains no users. The operator assigns `realm-management` roles on client `foundation-admin`, writes the client secret, creates user `rr-admin` with attribute `environment=acme-primary`, and writes the matching RBAC operator row.

This repository does not contain a laptop overlay. Laptop chart install and the foundation NodePort live in `red-rover-local`.
