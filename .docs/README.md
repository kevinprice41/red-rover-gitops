# GitOps documentation

Current-state documentation for this repository. Pages are taken from the manifests, vendored charts, overlays, workflows, and check script.

| If you need to… | Open |
| --- | --- |
| Understand the current cluster desired state | [Implementation](implementation/README.md) |
| See how the pieces fit | [Architecture](implementation/architecture.md) |
| See every file in the tree | [Layout](implementation/layout.md) |
| See Flux wave order | [Waves](implementation/waves.md) |
| Look up a HelmRelease | [Catalog](implementation/catalog.md) |
| Bootstrap Flux, add an environment, promote, roll back, or retire | [Flows](implementation/flows.md) |
| See Ingress, DNS, and current hosts | [Ingress](implementation/ingress.md) |
| See collectors, Grafana, Loki, Tempo, and alerts | [Observability](implementation/observability.md) |
| See ClickHouse users, migrations, backup, and export | [Data plane](implementation/data-plane.md) |
| See Keycloak, realm import, RBAC, and LiteLLM | [Identity](implementation/identity.md) |
| See the foundation admin application | [Foundation](implementation/foundation.md) |
| See knowledge processes | [Knowledge](implementation/knowledge.md) |
| See harness processes | [Harness](implementation/harness.md) |
| See every NetworkPolicy | [Network policy](implementation/network-policy.md) |
| See every ExternalSecret | [Secrets](implementation/secrets.md) |
| See AWS handoff and Pod Identity | [AWS](implementation/aws.md) |
| Look up names and placeholders | [Data](implementation/data.md) |
| Create Keycloak admin credentials after setup | [Keycloak admin setup](setup/keycloak-admin.md) |

## Layout

```text
.docs/
  implementation/     current state of the repository
  setup/              operator manuals
```

The example cluster is `acme-primary`. Copy `clusters/_template/` and `environments/_template/` to add another environment.
