# 003 Keycloak JWT and RBAC deployment

| Field | Value |
| --- | --- |
| sequence | `003` |
| date | 2027-01-01 |
| title | Keycloak JWT and RBAC deployment |
| supersedes | none |
| baseline | [`002`](../002/README.md) accepted design, plus the current Keycloak HelmRelease, identity namespace, and issuer ConfigMaps |
| repository | `red-rover-gitops` |
| status | implemented |

Repository history: [`../README.md`](../README.md).

## Requirements artifacts

- User request, 2027-01-01: validate foundation JWTs with Keycloak on the cluster; if Keycloak is not deployed, install it through GitOps on the latest version
- User clarification, 2027-01-01: deploy the new RBAC application and store grants outside Keycloak
- RBAC companion design [`red-rover-rbac/.docs/tech-design/001/`](/Users/kevinprice41/Development/RedRover/red-rover-rbac/.docs/tech-design/001/design.md)
- Hub companion design [`red-rover-hub/.docs/tech-design/001/`](/Users/kevinprice41/Development/RedRover/red-rover-hub/.docs/tech-design/001/design.md)
- Kubernetes namespace contract from [`001`](../001/design.md): Keycloak stays in `identity`
- Current identity, knowledge, and harness pages under [`.docs/implementation/`](../../implementation/README.md)

## Documents

| Document | Contents |
| --- | --- |
| [design.md](design.md) | Keycloak realm, RBAC deploy, ClickHouse store, issuer wiring, NetworkPolicy, tests, lint |
| [plan.md](plan.md) | Execution order for this design |

Companion enhancements for the same change:

- `red-rover-rbac/.docs/tech-design/001/`
- `red-rover-hub/.docs/tech-design/001/`
- `red-rover-graph/.docs/tech-design/001/`
- `red-rover-agent-harness/.docs/tech-design/001/`
- `red-rover-local/.docs/tech-design/003/`

Keycloak stays in `identity`. This enhancement pins Keycloak, imports realm `red-rover`, deploys `rbac` to `foundations`, and points foundation callers at both services.
