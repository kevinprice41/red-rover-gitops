# Promotion

GitHub Actions builds a service and records the result in Git and in the tenant ECR. Flux applies that record to the private cluster. The Kubernetes API stays private. A hosted runner never receives a kubeconfig.

## What each principal does

```mermaid
flowchart LR
  Hosted["GitHub-hosted runner"]
  Private["Private runner"]
  Flux["Flux"]
  CFN["CloudFormation"]

  Hosted -->|"test, build, scan, push, open PR"| ECR["Tenant ECR"]
  Hosted --> Git["This repository"]
  Private -->|"Flux install once"| Cluster["Private EKS"]
  Flux -->|"reconcile"| Cluster
  CFN -->|"OIDC, publisher role, ECR, access entry"| Hosted
```

| Principal | Network | Owns |
| --- | --- | --- |
| GitHub-hosted runner | Public GitHub and the public ECR and STS APIs | Test, build `linux/arm64`, scan, push the image, open the promotion pull request |
| Private runner | VPC path to the private EKS API, plus the GitHub path in [architecture.md](architecture.md#network-path-flux-needs) | One-time Flux install, deploy-key seed, cluster sync |
| Flux | In cluster | Reconcile this repository and report HelmRelease status |
| CloudFormation | Tenant account | OIDC provider, image-publisher role, ECR, GitOps access entry, deploy-key secret |

After the private runner finishes bootstrap, promotion is a pull request. Image automation stays off. A digest moves when Git moves.

```text
product repository
  GitHub Actions: test, build arm64, scan, push digest
        |
        +--> tenant ECR  red-rover/<client>/<environment>/app
        |
        +--> pull request on this repository
                 environments/<id>/products/<service>/  pins that digest
                        |
                        v
                 Flux wave products applies the HelmRelease
                        |
                        v
                 notification-controller reports Ready or failed
```

## Repositories and workflows

| Repository | Workflow | Writes |
| --- | --- | --- |
| Product repository, one per service or one product monorepo | On the default branch, and on a version tag | Image in the tenant `app` repository. Pull request that vendors the chart into `environments/<id>/products/<service>/chart` and pins the digest |
| This repository | On a release tag | Vendored charts, mirrored platform images, immutable Git tag |
| This repository | Required checks on the pull request | Digest, chart, ExternalSecret names, ServiceAccount, ServiceMonitor, and the network-policy peers for that service |

This repository stays the environment source of truth. A product repository does not apply manifests. `CODEOWNERS` assigns product paths to the product owners and the rest of the repository to the platform owners.

GitHub Environments match tenant environments. The example record is `acme-primary`. A job that publishes an image assumes the publisher role for that environment only.

## AWS identity for the workflow

The cluster uses Pod Identity for pods. GitHub Actions uses an IAM OIDC provider for `token.actions.githubusercontent.com`. The workflow calls `aws-actions/configure-aws-credentials` and receives temporary credentials. Long-lived access keys stay out of GitHub secrets.

`eks-root` creates the provider and the publisher role when `eks` is on the record. The trust policy names the GitHub organization, the repository, and the GitHub Environment. A customer-owned install creates the same provider and role in the customer account.

| Role | Trust | Allows |
| --- | --- | --- |
| `RedRoverGitHubImage-<client>-<environment>` | The listed product repositories and this repository, GitHub Environment `<client>-<environment>` | `ecr:GetAuthorizationToken` on the account. Push and describe on `red-rover/<client>/<environment>/platform` and `.../app` |
| GitHub App installation | This repository | Open and update the promotion pull request. This permission lives in GitHub |
| Private runner role | The bootstrap principal already named `gitopsAccessEntry` | Short-lived cluster admin for Flux install only |

The publisher role is limited to ECR authorization and image push or describe on the two tenant repositories. Git writes stay on the GitHub App. The private runner publishes no images.

## Image contract

Node groups are Graviton. The workflow fails when the image has no `linux/arm64` digest. ECR scan-on-push and Inspector are required checks. A finding at the configured severity fails the job before the pull request opens.

Both tenant repositories use immutable tags. Git pins the digest. Charts and HelmReleases rewrite `image.repository` to the tenant ECR URI:

| Workload | Repository |
| --- | --- |
| Platform controllers, operators, Grafana, collectors, knowledge images | `red-rover/<client>/<environment>/platform` |
| Shell, BFF, domain APIs, MCP servers, product workers | `red-rover/<client>/<environment>/app` |

The `app` repository holds every product image. The tag is `<service>-<git-sha>`. The HelmRelease records `repository` and `digest`. Pods pull through the ECR interface endpoints and the S3 gateway. A public registry reference does not pull, because the workload has no route to that registry.

## Product promotion

The product contract is [catalog.md](catalog.md#product-attach-point). The workflow may change these objects under `environments/<id>/products/<service>/`:

| Object | Rule |
| --- | --- |
| Chart | Vendored into this repository. Flux reads it from `GitRepository/gitops` |
| HelmRelease | Namespace `apps`. Image repository is the tenant `app` URI. Image is a digest |
| ServiceAccount | Named for that service. No AWS annotation |
| ExternalSecret | Names a Secrets Manager key. The workflow does not write a Kubernetes Secret |
| ServiceMonitor | Present, so Prometheus can scrape the histogram |
| NetworkPolicy peers | Added in the same pull request when the service needs a peer the review allow-list does not already name |

The workflow leaves namespaces, platform HelmReleases, ingress classes, and CloudFormation alone. Namespace `apps` already exists and enforces restricted Pod Security. The first product promotion still waits until a metric, a log, a trace, and a ClickHouse row are queryable.

A service that calls AWS needs a Pod Identity association for that service account in namespace `apps`. The association is CloudFormation, listed in [aws-follow-ons.md](aws-follow-ons.md).

Required pull-request checks:

1. Chart render succeeds with the environment values.
2. Every pod template carries the labels in [waves.md](waves.md#labels).
3. Image digest exists in the tenant ECR and has a `linux/arm64` manifest.
4. Scan gate passed.
5. Product owner review from `CODEOWNERS`.

The current pull-request workflow parses YAML and rejects names left over from the earlier design review. Chart render, digest, and scan gates are wired when release CI is connected.

## Platform promotion

The platform workflow is the release CI list in [architecture.md](architecture.md). It also renders each chart, generates the `platform-helm` ClusterRole from the objects those charts create, and stores that Role in the platform tag.

Grafana plugins stay inside `red-rover/grafana`. The platform workflow builds that image, mirrors it, and pins the digest.

## Status back to GitHub

Flux installs `notification-controller`. The cluster directory adds a GitHub Provider and an Alert for the `products` Kustomization and for platform HelmReleases. The token is a Secrets Manager secret under the GitOps prefix, projected by External Secrets after that operator is Ready. A failed HelmRelease marks the promotion check failed. A Ready HelmRelease marks it passed.

Those objects stay out of the first sync apply until the token secret exists.

## Rollback

Rollback is a revert of the digest commit. Flux applies the previous HelmRelease. That restores the desired image. It does not roll back a Prometheus TSDB, a ClickHouse volume, a DuckDB file, or a CRD that already changed shape.

## Bootstrap versus promotion

The private runner still performs the Flux handoff. That runner uses the short-lived access entry. It does not remain as a deploy path for product releases.

A later job that must read rollout status from inside the VPC is a self-hosted runner: application subnets, NAT or the same GitHub path Flux uses, a security-group rule to the cluster API on 443, and an access entry with read-only Kubernetes RBAC. This profile does not add that runner. Hosted promotion plus Flux status is the deploy path.
