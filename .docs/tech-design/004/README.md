# 004 Foundation admin application deploy

| Field | Value |
| --- | --- |
| sequence | `004` |
| date | 2027-01-01 |
| title | Foundation admin application deploy |
| supersedes | none |
| baseline | [`003`](../003/README.md) accepted design, plus the current Acme Keycloak realm, RBAC Deployment, and client traffic contract |
| repository | `red-rover-gitops` |
| status | accepted |

Repository history: [`../README.md`](../README.md).

## Requirements artifacts

- User request, 2027-01-01: deploy the foundation administrative application so Acme can run it
- Grill, 2027-01-01: client apps call hub, graph, and harness on each service’s own interface; each service restricts the caller
- Grill, 2027-01-01: retire Service `interface`; keep the foundation admin UI off the client call path
- Grill, 2027-01-01: laptop overlay `acme-local` uses `:latest` images; Keycloak admin setup is manual
- Foundation companion [`red-rover-foundation/.docs/tech-design/001/`](/Users/kevinprice41/Development/RedRover/red-rover-foundation/.docs/tech-design/001/design.md)
- Local companion [`red-rover-local/.docs/tech-design/004/`](/Users/kevinprice41/Development/RedRover/red-rover-local/.docs/tech-design/004/design.md)
- Setup manual [`.docs/setup/keycloak-admin.md`](../../setup/keycloak-admin.md)

## Documents

| Document | Contents |
| --- | --- |
| [design.md](design.md) | Hub install, foundation deploy, client traffic, `acme-local`, manuals, tests, lint |
| [plan.md](plan.md) | Implementation plan |

Companion enhancements for the same change:

- `red-rover-foundation/.docs/tech-design/001/`
- `red-rover-local/.docs/tech-design/004/`

This repository deploys hub, graph, harness, RBAC, and the foundation admin application through Flux, opens the client interfaces those services already restrict, and documents hand Keycloak setup.
