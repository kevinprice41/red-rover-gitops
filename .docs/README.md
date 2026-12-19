# GitOps documentation

This is the operator record for deploying the cluster platform. Read the hub pages first. Open a capability page when you need the contract for one path.

## Start here

| If you need to… | Open |
| --- | --- |
| See how the pieces fit | [Architecture](architecture.md) |
| Find a document | [Document map](document-map.md) |
| Understand the tree | [Repository layout](repository-layout.md) |
| Bootstrap Flux on a new cluster | [Bootstrap](operations/01-bootstrap-flux.md) |
| Add a client environment | [Add an environment](operations/02-add-environment.md) |
| Promote a platform or product change | [Promotion](promotion.md) |
| Look up a HelmRelease | [Catalog](catalog.md) |

## Reading order

1. [Architecture](architecture.md) — CloudFormation handoff, this repository, Flux, and the cluster.
2. [Repository layout](repository-layout.md) — why the tree is split by cluster, environment, and platform.
3. [Reconcile waves](waves.md) — the order Flux applies, and what each wave waits for.
4. [Bootstrap](bootstrap.md) — the one-time runner install.
5. [Catalog](catalog.md) — every release, namespace, and AWS identity.
6. Capability pages: [ingress](ingress.md), [observability](observability.md), [storage](storage.md), [data plane](data-plane.md), [identity and inference](identity.md), [knowledge](knowledge.md), [harness](harness.md), [network policy](network-policy.md).
7. [Promotion](promotion.md) — GitHub Actions, ECR, and status back from Flux.
8. [Operations](operations/README.md) — the ordered runbooks.
9. [AWS follow-ons](aws-follow-ons.md) — work that stays outside Git.

## What this repository owns

| Owns | Does not own |
| --- | --- |
| Flux waves, HelmReleases, chart values, instance manifests | VPC, EKS control plane, node groups, ECR, ACM, WAF |
| Environment hostnames, bucket names, secret references | Secret values. Those stay in Secrets Manager |
| Product HelmReleases under `environments/<id>/products/` | Product source code and image builds |
| Network policy and the storage class | Pod Identity associations. Those stay in CloudFormation |

## Example environment

The review record is client `acme`, environment `primary`. Cluster name `red-rover-acme-primary`. Domain `primary.acme.platform.example`. Replace the `REPLACE_*` values with that environment’s CloudFormation outputs before the first reconcile.
