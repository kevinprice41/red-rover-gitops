# Implementation plan: 003 Keycloak JWT and RBAC deployment

This plan executes [`design.md`](design.md). It does not replace that design.

Branch: `tech-design/003`

## Order

1. Pin Keycloak `26.8.4` and import realm `red-rover`.
2. Add ClickHouse `rbac` schema, users, and secrets.
3. Add `rbac` manifests in `foundations`.
4. Wire issuer, JWKS, and `RBAC_URL` on callers.
5. Update NetworkPolicy.
6. Extend manifest checks.

RBAC image promotion can land after the `red-rover-rbac` image exists. Manifests may use `pin-at-release` until then.

## Work

### Keycloak

- Record `26.8.4` in the release catalog that fills [`versions.yaml`](../../../versions.yaml)
- Keep HelmRelease target namespace `identity`
- Add `platform/identity/realm-red-rover.yaml` with clients `document-hub`, `semantic-gateway`, `agent-harness`, `rbac`, Grafana, environment mapper, and review users `user-184` through `user-187`

### ClickHouse

Extend the migrate package used by [`platform/instances/clickhouse.yaml`](../../../platform/instances/clickhouse.yaml) with `rbac` tables and users `rbac_writer` / `rbac_reader`. Add those passwords to `clickhouse-users` in `data` and `foundations`.

### RBAC

Add `platform/instances/rbac.yaml` with ServiceAccount, ConfigMap, Deployment, and Service. Include it in the instances kustomization. Set image through the same pin path as graph and harness.

### Callers

Update:

- [`environments/acme-primary/prerequisites/knowledge-storage-config.yaml`](../../../environments/acme-primary/prerequisites/knowledge-storage-config.yaml)
- [`environments/acme-primary/prerequisites/harness-config.yaml`](../../../environments/acme-primary/prerequisites/harness-config.yaml)
- template copies
- knowledge and harness instance env for `JWKS_URL` and `RBAC_URL`
- hub ConfigMap when hub promotion writes it

Use the issuer, JWKS, and RBAC URLs from the design.

### NetworkPolicy

Update [`environments/acme-primary/prerequisites/network-policies.yaml`](../../../environments/acme-primary/prerequisites/network-policies.yaml) and the template copy:

- foundations ingress to `rbac` from foundations, observability, and `acme`
- `acme` egress to `rbac` on 8080
- `rbac` egress to DNS, ClickHouse, identity 8080, OTLP
- keep `acme` blocked from gateway, harness internals, ClickHouse, and Keycloak

## Tests

Run the eight design checks, including `acme` can reach `rbac` and cannot reach `semantic-gateway`.

## Checks

- Parse changed YAML
- Extend `scripts/check-manifests.py`

## Close-out

After implementation: grill, update `.docs/implementation/`, then open the pull request with sequence `003`, date `2027-01-01`, and title `Keycloak JWT and RBAC deployment`.
