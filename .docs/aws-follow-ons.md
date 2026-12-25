# AWS follow-ons

These are outside this repository. Loki and Tempo cannot write until they exist. The S3 gateway endpoint policy currently allows the environment bucket, the design-assets bucket, and the EKS mount and backup buckets.

Pod Identity associations stay in CloudFormation. The ServiceAccount name in the chart must match the association.

| Follow-on | Why |
| --- | --- |
| Telemetry bucket, CMK, and a gateway-policy allow | Loki prefix `loki/` and Tempo prefix `tempo/`, with multipart, list, and compactor delete. Separate roles `RedRoverLoki-<client>-<environment>` and `RedRoverTempo-<client>-<environment>`. Bucket lifecycle does not expire those prefixes. |
| Pod Identity for external-dns | Service account `external-dns` in `external-dns`. `ChangeResourceRecordSets` on the public and private zone only. |
| Pod Identity for external-secrets | Service account `external-secrets` in `external-secrets`. `GetSecretValue` and `DescribeSecret` on the environment prefix. |
| Pod Identity for Bedrock | Installed by the Bedrock stack: service account `model-gateway` in namespace `inference`. |
| Pod Identity for the Private CA issuer | Only when `certificates.privateCa` is true. Scoped to that subordinate CA. |
| ACM name for Grafana | `grafana.internal.<environmentDomain>` on the private zone. |
| Git deploy key | `/red-rover/<clientId>/<environmentId>/gitops/deploy-key` for this repository. |
| GitOps access entry and deploy-key secret | `eks-root` creates the short-lived bootstrap access entry and the Secrets Manager placeholder. |
| GitHub OIDC provider and image-publisher role | `token.actions.githubusercontent.com` and `RedRoverGitHubImage-<client>-<environment>`. Trust names the product repositories, this repository, and GitHub Environment `<client>-<environment>`. |
| GitHub path for Flux | EKS network `exposure: public-gateway` and `EnableNat: true`, so `source-controller` on the system node group can read GitHub. Product network policy still denies application-pod internet. |
| GitHub status token | `/red-rover/<clientId>/<environmentId>/gitops/github-status-token`. External Secrets projects it for the notification Provider. |
| Pod Identity for a product service in `apps` | One association per service account that calls AWS. Namespace `apps`. |
| VPC CNI `enableNetworkPolicy` | Turns the network policies from documentation into enforcement. |
| ClickHouse export role | `RedRoverClickHouseExport-<client>-<environment>` on service account `clickhouse-export` in `data`. `PutObject`, multipart, and `List` on `audit/parquet/*` and `telemetry/parquet/*` of the environment bucket. No `DeleteObject`. |
| ClickHouse backup role | `RedRoverClickHouse-<client>-<environment>` on service account `clickhouse` in `data`. Object APIs, including delete, only on `clickhouse/*` of the backup bucket, plus the backup CMK. Lifecycle expires that prefix after 14 days. Narrow the existing Velero role to `velero/*` on the same bucket. |
| Knowledge change queue | SQS queue `red-rover-knowledge-<client>-<environment>` and a dead-letter queue. S3 event notifications on `documentation/foundation/` and `documentation/products/` of the foundation and product document buckets. No notification on `documentation/projections/`. A CloudWatch alarm on dead-letter depth. |
| Pod Identity for the projector | `RedRoverKnowledgeProjector-<client>-<environment>` on service account `projector` in `knowledge`. Queue consume, document read, projection write. |
| Pod Identity for the semantic runtime | `RedRoverKnowledgeRuntime-<client>-<environment>` on service account `semantic-runtime` in `knowledge`. Read `documentation/projections/` only. |
| Pod Identity for the semantic gateway | `RedRoverKnowledgeGateway-<client>-<environment>` on service account `semantic-gateway` in `knowledge`. Read the document prefixes. No `PutObject`. |
| Document buckets on the S3 gateway | When the install uses the foundation and product document buckets, those bucket ARNs join the same allow list. |
| ClickHouse users `agents_writer` and `agents_reader` | Passwords on `/red-rover/<clientId>/<environmentId>/data/clickhouse-users`. |
| ClickHouse users `evals_writer` and `evals_reader` | Passwords on the same `clickhouse-users` secret. |
| Pod Identity for the session service and registry publisher | S3 on prefix `agents/` of the environment bucket, scoped to `agents/sessions/` and `agents/registry/`. The worker has no AWS identity. |
| Pod Identity for the evaluation service | S3 on prefix `agents/eval/` of the environment bucket. Seed fixtures also ship in the harness image. |

Grafana, Prometheus, Keycloak, NATS, KEDA, and the controllers that only call AWS through an existing role need no new association.
