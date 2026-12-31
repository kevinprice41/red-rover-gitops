# AWS boundary

These AWS pieces sit outside this repository. Chart and instance ServiceAccount names have to match Pod Identity associations created by CloudFormation.

## What CloudFormation currently emits for the handoff

From `red-rover-platform` current templates:

| Output | Use in this repository |
| --- | --- |
| Cluster name, endpoint, ARN | Private kubeconfig. Overlay cluster name `red-rover-acme-primary` |
| ECR repository URIs | Image mirror target. Overlay Grafana and storefront images use account `123456789012` and path `red-rover/acme/primary/platform` or `/app` |
| Certificate ARNs, hosted zone ids | Ingress TLS and DNS. Overlay still has `REPLACE_*` |
| Web ACL ARN | Keycloak Ingress annotation. Overlay still has `REPLACE_WITH_WEB_ACL_ARN` |
| Tenant key ARN, secrets prefix | Account configuration store `/red-rover/<client>/<environment>/` |
| Environment and design-assets bucket names | Overlay placeholders for environment, foundation docs, and product docs |
| EKS storage key, mount bucket, backup bucket | StorageClass KMS placeholder and Velero / ClickHouse backup bucket placeholder |
| Bedrock outputs | Present only when Bedrock is installed. LiteLLM overlay currently names a foundation model id |
| Load balancer controller role and Velero role | Existing Pod Identity associations |
| Knowledge roles | Associations for `projector`, `semantic-runtime`, `semantic-gateway` in namespace `knowledge` |
| Bedrock gateway role | Association for `model-gateway` in namespace `inference` when Bedrock is on |
| Solution role | Present when a solution ServiceAccount is named |

Node groups CloudFormation creates: `system` labeled `workload: system`, `workload` labeled `workload: app`, `admin` labeled and tainted `workload: admin`, `data` labeled and tainted `workload: data`. This repository selects `system` and `app` only.

## Pod Identity this repository expects

| Namespace | ServiceAccount | Created by this repository | Current CloudFormation association |
| --- | --- | --- | --- |
| `kube-system` | `aws-load-balancer-controller` | Helm chart | yes |
| `velero` | `velero` | Helm chart | yes |
| `knowledge` | `projector` | `knowledge.yaml` | yes |
| `knowledge` | `semantic-runtime` | `knowledge.yaml` | yes |
| `knowledge` | `semantic-gateway` | `knowledge.yaml` | yes |
| `inference` | `model-gateway` | LiteLLM chart | yes when Bedrock is on |
| `external-dns` | `external-dns` | Helm chart | no |
| `external-secrets` | `external-secrets` | Helm chart | no |
| `observability` | `loki` | Helm chart | no |
| `observability` | `tempo` | Helm chart | no |
| `data` | `clickhouse` | `clickhouse.yaml` | no |
| `data` | `clickhouse-export` | `clickhouse-export.yaml` | no |
| `cert-manager` | `aws-privateca-issuer` | issuer chart, wave unwired | no |
| `apps` | product ServiceAccount | product promotion | only when that name is a CloudFormation solution account. `eks-root.yaml` defaults `SolutionNamespace` to `solutions`. The storefront example ServiceAccount is in `apps` |

CSI drivers `ebs-csi-controller-sa` and `s3-csi-driver-sa` are associated by CloudFormation. This repository does not create those ServiceAccounts.

## What this handoff needs and CloudFormation does not emit

| Item | Where it is named |
| --- | --- |
| GitHub OIDC provider and `RedRoverGitHubImage-<client>-<environment>` | Platform handoff docs. GitOps workflows request `id-token: write` |
| GitOps access entry | Platform handoff docs. Private runner bootstrap |
| Deploy-key secret | Git names Secret `gitops-git-read` and says it is seeded from Secrets Manager. Platform handoff docs name `/red-rover/<clientId>/<environmentId>/gitops/deploy-key` |
| GitHub status token `/red-rover/<clientId>/<environmentId>/gitops/github-status-token` | `github-status.yaml` |
| Telemetry bucket | Loki and Tempo overlays still say `REPLACE_WITH_TELEMETRY_BUCKET` |

Document store does create queue `red-rover-knowledge-<client>-<environment>`. The overlay queue URL uses that name with `REPLACE_ACCOUNT`.

Until the missing handoff items exist, a finished EKS stack is a private cluster with AWS foundations. The runner still needs a bootstrap principal and a Git read key from outside the current templates.

## Other AWS pieces this repository assumes

| Item | Current GitOps reference |
| --- | --- |
| ACM name for Grafana | Overlay host `grafana.internal.primary.acme.platform.example`, certificate still `REPLACE_WITH_GRAFANA_CERTIFICATE_ARN`. Current `edge-certificate.yaml` issues one regional certificate for `AppHostname`, plus `auth.<environmentDomain>` when identity is on. That certificate does not include the Grafana internal host |
| VPC CNI network policy | Required for NetworkPolicy enforcement. Current `eks-addons-aws.yaml` installs addon `vpc-cni` with no configuration values |
| S3 gateway endpoint | Bucket policies in CloudFormation deny object APIs unless the request arrives on the VPC S3 gateway |
| Interface endpoints | Secrets Manager, ECR, STS, and related APIs. ClusterSecretStore uses Secrets Manager in `us-east-1` |
| Bedrock endpoints | LiteLLM calls Bedrock in `us-east-1`. Endpoints exist only when Bedrock is installed |

Pod Identity associations stay in CloudFormation. This repository creates the Kubernetes ServiceAccounts.
