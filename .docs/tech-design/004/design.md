# Foundation admin application deploy

## Requirements overview

Acme is already the GitOps client. Flux installs the same foundation solution the laptop will run. After setup, an operator creates Keycloak admin credentials and the first Red Rover admin by hand, then that admin signs in to the foundation application and creates users.

This enhancement:

1. Adds Keycloak public client `foundation` and confidential client `foundation-admin`. The client secret is set by hand after setup.
2. Adds the missing `document-hub` Deployment so Flux can install hub. GitOps currently names that Service and has no hub workload.
3. Deploys `foundation` after the `identity` wave, when Keycloak is Ready.
4. Publishes the admin UI on the internal ALB.
5. Lets `acme` call document-hub, semantic-gateway, and harness control. Each of those services already restricts the caller with JWT and RBAC.
6. Retires Service `interface`. Client apps use the real Service names.
7. Keeps `acme` blocked from the foundation admin Service, projector, runtime, LiteLLM, and harness internals.
8. Adds laptop overlay `acme-local` with the same waves and `:latest` image tags.
9. Adds the tenant Keycloak setup manual.

Companion [`red-rover-foundation` `001`](/Users/kevinprice41/Development/RedRover/red-rover-foundation/.docs/tech-design/001/design.md) owns the admin process. Companion [`red-rover-local` `004`](/Users/kevinprice41/Development/RedRover/red-rover-local/.docs/tech-design/004/design.md) owns laptop Flux, image builds, and the laptop manual.

Grill decisions:

| Question | Decision |
| --- | --- |
| Client interfaces | Hub, graph gateway, and harness control are the client-facing foundation interfaces |
| Service `interface` | Retire it |
| Foundation admin Service | `acme` cannot call it |
| Admin credentials | Hand-created after setup |
| Foundation start | After Keycloak is Ready |
| Laptop overlay | `acme-local`, images `:latest` |
| Certificate | Placeholder ARN, same pattern as Grafana |

## Current state

Realm import has clients `document-hub`, `semantic-gateway`, `agent-harness`, `rbac`, and `grafana`. `users` is `[]`.

[`platform/instances/interface.yaml`](../../../platform/instances/interface.yaml) aliases document-hub. Hub harness URLs already use `document-hub.foundations.svc:4177`. This repository has no `document-hub` Deployment.

`acme` egress currently selects document-hub and rbac. `allow-gateway-ingress` and `allow-harness-ingress` omit `acme`. [`scripts/check-manifests.py`](../../../scripts/check-manifests.py) currently requires `acme` to stay blocked from semantic-gateway.

Chart wrappers under `charts/` have `Chart.yaml` and `values.yaml` only. Flux cannot install those HelmReleases until the upstream charts are vendored.

```mermaid
flowchart LR
  Acme["acme pods"]
  Hub["document-hub"]
  GW["semantic-gateway"]
  Harness["harness"]
  RBAC["rbac"]

  Acme --> Hub
  Acme --> RBAC
  Acme -.->|"blocked today"| GW
  Acme -.->|"blocked today"| Harness
```

## Target contract

| Item | Target |
| --- | --- |
| Client interfaces | `document-hub.foundations.svc:4177`, `semantic-gateway.foundations.svc:8080`, `harness.foundations.svc:8080`, `rbac.foundations.svc:8080` |
| Service `interface` | removed |
| Foundation admin | Deployment `foundation`, internal host `foundation.internal.primary.acme.platform.example` |
| Laptop overlay | `clusters/acme-local`, `environments/acme-local` |
| Laptop images | `red-rover/document-hub:latest`, `red-rover/graph:latest`, `red-rover/harness:latest`, `red-rover/rbac:latest`, `red-rover/foundation:latest` |
| Tenant images | existing promotion pins |
| Admin credentials | created by hand. See [`.docs/setup/keycloak-admin.md`](../../setup/keycloak-admin.md) |

```mermaid
flowchart LR
  Client["acme client app"]
  Admin["Red Rover admin"]
  Hub["document-hub"]
  GW["semantic-gateway"]
  Harness["harness"]
  RBAC["rbac"]
  Found["foundation admin UI"]
  KC["Keycloak"]

  Client --> Hub
  Client --> GW
  Client --> Harness
  Client --> RBAC
  Admin --> Found
  Admin --> KC
  Found --> KC
  Found --> RBAC
```

Each client-facing service authenticates the JWT and applies RBAC. NetworkPolicy only decides reachability.

## Realm clients

Add public client `foundation` with PKCE, environment mapper, and audiences `foundation` and `rbac`. Direct access grants stay enabled so the setup manual can password-grant the first admin.

Add confidential client `foundation-admin` with service accounts enabled. Realm import does not carry the live secret. The operator sets that secret by hand and copies it into Secret `foundation-admin`.

Keep `users: []`.

## Hub and foundation instances

Add `platform/instances/hub.yaml` from the hub deploy contract: ServiceAccount `document-hub`, ConfigMap, Deployment on port 4177, Service `document-hub` port 4177. Tenant overlay pins the hub image. Laptop overlay uses `red-rover/document-hub:latest`.

Add `platform/instances/foundation.yaml`. Image pin on tenant, `:latest` on laptop. ConfigMap carries client `acme`, environment `acme-primary` or `acme-local`, issuer, JWKS, RBAC, and Keycloak admin URL.

Add a Flux Kustomization `foundation` that depends on `identity`, path `./platform/foundation` or the foundation instance plus Ingress. Foundation `/readyz` needs Keycloak.

Vendor every Helm chart wrapper so Flux can install the same waves on tenant and laptop.

## Ingress

Tenant foundation Ingress: class `alb-internal`, host `foundation.internal.primary.acme.platform.example`, certificate `REPLACE_WITH_FOUNDATION_CERTIFICATE_ARN`.

Laptop overlay publishes foundation, hub, gateway, harness, Keycloak, and RBAC with NodePorts that match the current local host ports, plus foundation host port 8085.

## NetworkPolicy

Update `acme-primary`, `_template`, and the new `acme-local` overlay:

- `acme` egress to document-hub TCP 4177, semantic-gateway TCP 8080, harness control TCP 8080, and rbac TCP 8080
- matching ingress on those pods from `acme`
- no `acme` ingress or egress for foundation admin pods
- `acme` stays blocked from projector, runtime, LiteLLM, Keycloak, ClickHouse, and harness registry/session/worker/orchestrator
- foundation admin ingress from the internal ALB CIDR `10.64.0.0/16` on tenant, and from the laptop NodePort path locally

Change `scripts/check-manifests.py`: `acme` may reach semantic-gateway and harness control. `acme` must stay blocked from foundation admin pods.

Retire `platform/instances/interface.yaml`. Point the storefront example `knowledgeGateway` at `http://semantic-gateway.foundations.svc:8080` if that example is naming the graph read path, or at `http://document-hub.foundations.svc:4177` when it is naming hub. The current example value is `http://interface.foundations.svc:8080`. Replace it with `http://document-hub.foundations.svc:4177` only if the example is a hub caller. The field name is `knowledgeGateway`, so the replacement is `http://semantic-gateway.foundations.svc:8080`.

## Secrets

Tenant: ExternalSecret `foundation-admin` may exist as an empty placeholder. The live client secret is written by hand after setup, matching the manual.

Laptop: `up.sh` creates local Secrets for Keycloak admin, ClickHouse, and the other values GitOps currently reads from Secrets Manager. External Secrets and AWS Pod Identity stay tenant-only.

## New and enhanced

### New

- Realm clients `foundation` and `foundation-admin`
- Hub Deployment in GitOps
- Foundation Deployment, Service, and Ingress
- `acme-local` cluster and environment overlay
- Tenant Keycloak setup manual
- Vendored Helm charts

### Enhanced

- NetworkPolicy so `acme` can call hub, gateway, and harness control
- Storefront example gateway URL
- Manifest check script
- Flux waves: foundation after identity

### Unchanged

- Keycloak namespace and version
- RBAC Deployment and ClickHouse `rbac` schema
- Grafana internal Ingress
- Projector and runtime remain internal

## Data model

No new ClickHouse tables. Keycloak holds hand-created users and the `foundation-admin` secret. RBAC holds the hand-created operator row and later users created through the admin UI.

## References needed for implementation

| Artifact | Why |
| --- | --- |
| [`red-rover-foundation/.docs/tech-design/001/design.md`](/Users/kevinprice41/Development/RedRover/red-rover-foundation/.docs/tech-design/001/design.md) | Admin process |
| [`platform/instances/interface.yaml`](../../../platform/instances/interface.yaml) | Service to retire |
| [`environments/acme-primary/prerequisites/network-policies.yaml`](../../../environments/acme-primary/prerequisites/network-policies.yaml) | Current client allow list |
| [`red-rover-hub/deploy/kustomize/base/`](/Users/kevinprice41/Development/RedRover/red-rover-hub/deploy/kustomize/base) | Hub workload shape |
| [`.docs/setup/keycloak-admin.md`](../../setup/keycloak-admin.md) | Hand setup |
| [`scripts/check-manifests.py`](../../../scripts/check-manifests.py) | Current gateway block check |

## Tests

1. Realm document contains `foundation` and `foundation-admin` and still has `users: []`.
2. Deployment `document-hub` exists in `foundations`.
3. Service `interface` is absent.
4. From `acme`, document-hub, semantic-gateway, harness control, and rbac are reachable.
5. From `acme`, foundation admin, projector, runtime, and LiteLLM are not reachable.
6. Foundation Deployment becomes Ready after Keycloak.
7. Tenant Ingress host is `foundation.internal.primary.acme.platform.example`.
8. `acme-local` overlay installs `:latest` images.

## Lint and related checks

- Parse changed YAML
- Extend `scripts/check-manifests.py` for the new realm clients, hub and foundation manifests, and the new `acme` allow list
- Confirm `acme` still cannot call Keycloak, ClickHouse, or the foundation admin Service

The useful check is that client apps can call hub, graph, and harness on those services’ own interfaces, and that Red Rover admins reach the foundation UI on the operator path.
