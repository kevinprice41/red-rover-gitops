# Keycloak JWT and RBAC deployment

## Requirements overview

Foundation applications must verify the JWT in `Authorization` with Keycloak, then resolve grants from the RBAC service. Keycloak is already installed in namespace `identity`. The RBAC application is new and deploys to `foundations`.

This enhancement pins Keycloak `26.8.4`, imports realm `red-rover`, deploys `rbac`, creates the ClickHouse `rbac` store, and points hub, graph, and harness at both services.

## Current state

HelmRelease `keycloak` targets namespace `identity`. `versions.yaml` still says `pin-at-release`. There is no realm import. Issuer URLs still contain `REPLACE_WITH_ENVIRONMENT_DOMAIN`. Hub cluster manifests do not set `ISSUER_URL`. There is no `rbac` Deployment, Service, ClickHouse database, or NetworkPolicy.

Client namespace `acme` can call only `document-hub` in foundations. Foundations pods can already reach `identity` on 8080 and ClickHouse in `data`.

## Target contract

| Item | Target |
| --- | --- |
| Keycloak namespace | `identity`, unchanged |
| Keycloak version | `26.8.4` |
| Realm | `red-rover` |
| Token claims | `sub`, `environment` |
| RBAC namespace | `foundations` |
| RBAC Service | `rbac.foundations.svc:8080` |
| RBAC audience | `rbac` |
| ClickHouse | database `rbac`, users `rbac_writer` and `rbac_reader` |
| Foundation callers | hub, semantic-gateway, harness control, eval, registry |
| Client callers | namespace `acme` may call `rbac` |

```mermaid
flowchart LR
  User[User or client app]
  ALB[ALB auth host]
  KC[Keycloak identity]
  RBAC[rbac foundations]
  Hub[document-hub]
  GW[semantic-gateway]
  Harness[harness]
  CH[ClickHouse data]

  User --> ALB --> KC
  User -->|"Bearer JWT"| Hub
  User -->|"Bearer JWT"| RBAC
  Hub --> RBAC
  GW --> RBAC
  Harness --> RBAC
  Hub -->|"JWKS"| KC
  RBAC -->|"JWKS"| KC
  RBAC --> CH
```

```mermaid
sequenceDiagram
  participant App as Foundation or client app
  participant KC as Keycloak
  participant RBAC as rbac

  App->>KC: verify JWT
  App->>RBAC: GET /v1/subjects/{sub}/access
  RBAC-->>App: actions, grants, denies
```

## Realm import

Add `platform/identity/realm-red-rover.yaml`:

- realm `red-rover`
- clients `document-hub`, `semantic-gateway`, `agent-harness`, `rbac`, plus Grafana
- protocol mapper that copies environment to claim `environment`
- audiences for those clients
- review users whose Keycloak ids match RBAC seed subjects `user-184` through `user-187`

Keycloak groups are sign-in groups only. Grant bundles live in the RBAC store.

## RBAC deploy

Add `platform/instances/rbac.yaml`:

- ServiceAccount `rbac`
- ConfigMap `rbac` with `issuerUrl`, `jwksUrl`, ClickHouse host, bootstrap admins
- Deployment `rbac`, one replica, namespace `foundations`, port 8080
- Service `rbac`
- ClickHouse migrate additions for database `rbac` and grants

Image comes from the `red-rover-rbac` promotion path, the same pattern as graph and harness.

ClickHouse migrate Job gains SQL for `rbac.*` tables named in the RBAC design, plus `rbac_writer` and `rbac_reader`. Secret `clickhouse-users` gains those passwords in `data` and `foundations`.

## Issuer and caller env

```yaml
issuerUrl: https://auth.primary.acme.platform.example/realms/red-rover
jwksUrl: http://keycloak.identity.svc:8080/realms/red-rover/protocol/openid-connect/certs
rbacUrl: http://rbac.foundations.svc:8080
```

Apply issuer and JWKS to knowledge, harness, hub, and rbac ConfigMaps. Apply `rbacUrl` to hub, gateway, and harness.

## NetworkPolicy

- Foundations default-deny stays
- Add ingress to `rbac` from other foundations pods, from `observability`, and from `acme`
- Add `acme` egress to pods labeled `app.kubernetes.io/name: rbac` on TCP 8080
- Keep `acme` blocked from graph, harness internals, ClickHouse, and Keycloak
- RBAC egress allows DNS, ClickHouse 8123/9000 in `data`, identity 8080, and OTLP

Client products obtain tokens from the public auth host, then call hub or rbac with the bearer token.

## New and enhanced

### New

- Realm import for `red-rover`
- RBAC Deployment, Service, ConfigMap, and image pin
- ClickHouse `rbac` schema and users
- NetworkPolicy for `rbac`
- `RBAC_URL` on foundation callers

### Enhanced

- Keycloak version pin to `26.8.4`
- Issuer URLs
- Hub, knowledge, and harness environment
- Client egress allow list

### Unchanged

- Keycloak namespace `identity`
- Keycloak database and admin secrets
- Grafana OAuth URLs
- Foundations default-deny

## Data model

Realm JSON is identity desired state. RBAC ClickHouse tables are the grant catalog. Token claim names shrink to identity. Access is resolved at request time.

## References needed for implementation

| Artifact | Why |
| --- | --- |
| [`red-rover-rbac/.docs/tech-design/001/design.md`](/Users/kevinprice41/Development/RedRover/red-rover-rbac/.docs/tech-design/001/design.md) | Service, schema, seed users |
| [`platform/identity/keycloak.yaml`](../../../platform/identity/keycloak.yaml) | HelmRelease |
| [`platform/instances/clickhouse.yaml`](../../../platform/instances/clickhouse.yaml) | Store |
| [`environments/acme-primary/prerequisites/network-policies.yaml`](../../../environments/acme-primary/prerequisites/network-policies.yaml) | Traffic |
| Hub, graph, harness companions | Caller env |

## Tests

1. Keycloak still targets namespace `identity` and pins `26.8.4`.
2. Realm document contains audiences `document-hub`, `semantic-gateway`, `agent-harness`, and `rbac`.
3. `rbac` Deployment is in `foundations` and sets `JWKS_URL` and ClickHouse host.
4. Hub, gateway, and harness set `RBAC_URL=http://rbac.foundations.svc:8080`.
5. ClickHouse migrate creates database `rbac`.
6. From a foundations pod, JWKS and `GET /healthz` on `rbac` succeed.
7. From `acme`, `rbac` is reachable and `semantic-gateway` is not.
8. Resolve for `user-184` returns discovery grants and reader actions.

## Lint and related checks

- Parse changed YAML
- Extend `scripts/check-manifests.py` to require the realm document, rbac manifests, JWKS keys, and `RBAC_URL`
- Confirm `acme` still cannot call Keycloak or ClickHouse

The useful check is that foundation and client pods can resolve RBAC access, and that grant data stays in ClickHouse `rbac`.
