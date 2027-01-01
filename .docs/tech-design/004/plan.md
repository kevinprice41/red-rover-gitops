# Implementation plan: 004 Foundation admin application deploy

This plan executes [`design.md`](design.md). It does not replace that design.

Branch: `tech-design/004`

Companion plans: `red-rover-foundation/.docs/tech-design/001/plan.md`, `red-rover-local/.docs/tech-design/004/plan.md`.

## Order

1. Vendor Helm chart wrappers so Flux can install the waves.
2. Add realm clients `foundation` and `foundation-admin`.
3. Add hub and foundation instances. Retire Service `interface`.
4. Open `acme` to hub, gateway, and harness control. Keep foundation admin closed.
5. Add overlay `acme-local` with `:latest` images.
6. Extend manifest checks.

Do this after the foundation image contract exists. Local `004` reconciles this overlay.

## Work

Vendor every chart named in `versions.yaml`. Keep existing values overlays.

Add public client `foundation` with PKCE, environment mapper, audiences `foundation` and `rbac`, and direct access grants. Add confidential client `foundation-admin` with service accounts. Keep `users: []`.

Add `platform/instances/hub.yaml` with Service `document-hub` port 4177. Add `platform/instances/foundation.yaml`. Include both. Delete `platform/instances/interface.yaml`. Add Flux Kustomization `foundation` that depends on `identity`.

Tenant Ingress host is `foundation.internal.primary.acme.platform.example`.

Update NetworkPolicy in `acme-primary`, `_template`, and `acme-local`. Replace storefront `knowledgeGateway` with `http://semantic-gateway.foundations.svc:8080`.

Laptop overlay uses `:latest` images, NodePorts, local Secrets, MinIO, browser issuer `http://127.0.0.1:8088/realms/red-rover`, and Keycloak hostname strict off. External Secrets and AWS Pod Identity stay tenant-only.

## Tests

Cover the eight design tests through YAML parse and `scripts/check-manifests.py`.

## Checks

- Parse changed YAML
- Run the extended `scripts/check-manifests.py`

## Close-out

After implementation: grill, update `.docs/implementation/`, then open the pull request with sequence `004`, date `2027-01-01`, and title `Foundation admin application deploy`.
