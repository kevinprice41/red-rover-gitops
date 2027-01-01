# 002 Namespace traffic

| Field | Value |
| --- | --- |
| sequence | `002` |
| date | 2027-01-01 |
| title | Namespace traffic |
| supersedes | none |
| baseline | [`001`](../001/README.md) accepted design, plus the current namespaces, NetworkPolicy, harness DNS, and Flux waves after the `001` implementation |
| repository | `red-rover-gitops` |
| status | implemented |

Repository history: [`../README.md`](../README.md).

## Requirements artifacts

- Grill of enhancement `001`, accepted recommendations for cluster traffic:
  - client egress to `foundations` reaches only the interface backend
  - harness worker may call client MCP in the client application namespace
  - storefront example stays on foundation NATS for this enhancement
- Grill of enhancement `002`:
  - a fresh cluster never creates `apps`, `agents`, `knowledge`, or `inference`
  - leftover-namespace retirement is out of scope because there is no running environment to tear down
- Kubernetes tab of [`red-rover-foundation/.docs/red-rover-foundation.drawio`](/Users/kevinprice41/Development/RedRover/red-rover-foundation/.docs/red-rover-foundation.drawio)
- Companion `001` designs in `red-rover-platform` and `red-rover-local`

## Documents

| Document | Contents |
| --- | --- |
| [design.md](design.md) | Current policy gaps, target traffic, fresh-start namespaces, tests, lint |

Companion enhancements for the same change:

- `red-rover-platform/.docs/tech-design/002/`
- `red-rover-local/.docs/tech-design/002/`

This repository owns NetworkPolicy and the harness MCP path. Platform waves keep `prune: false`. A fresh cluster creates only the current namespace set.
