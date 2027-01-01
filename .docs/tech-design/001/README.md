# 001 Kubernetes namespace structure

| Field | Value |
| --- | --- |
| sequence | `001` |
| date | 2027-01-01 |
| title | Kubernetes namespace structure |
| supersedes | none |
| baseline | [`.docs/implementation/`](../../implementation/README.md) |
| repository | `red-rover-gitops` |
| status | implemented |

Repository history: [`../README.md`](../README.md).

## Requirements artifacts

- Kubernetes tab of [`red-rover-foundation/.docs/red-rover-foundation.drawio`](/Users/kevinprice41/Development/RedRover/red-rover-foundation/.docs/red-rover-foundation.drawio)
- Reference Architecture tab of the same file, for the Foundation Applications that occupy the foundations namespace

## Documents

| Document | Contents |
| --- | --- |
| [design.md](design.md) | Requirements, current cluster namespaces, target contract, manifests, NetworkPolicy, DNS, tests, lint |

Companion enhancements for the same change:

- `red-rover-platform/.docs/tech-design/001/`
- `red-rover-local/.docs/tech-design/001/`

This repository creates the tenant namespaces and places every platform and product workload. The GitOps design is the cluster desired-state half of the same enhancement.
