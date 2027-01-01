# Network policy

VPC CNI network policy has to be enabled on the addon before these objects enforce anything. Current CloudFormation installs addon `vpc-cni` with no configuration values. The environment file is `environments/acme-primary/prerequisites/network-policies.yaml`. The template copy is the same file.

The example file uses review CIDR `10.64.0.0/16`. Comments say to replace that CIDR with the public-edge subnet CIDRs on public Ingress pods, and with the workload subnet CIDRs on Grafana, before promotion.

AWS API egress to S3 stays on pods labeled `red-rover.io/aws-api: s3`. The file comment says the route table has no NAT, so that wide 443 rule still cannot reach the internet. Platform network documentation says an environment that lists `eks` uses NAT so Flux can read GitHub. Product policy still has no general internet egress.

Namespaces with a default-deny policy: `foundations`, `acme`, `acme-data`. Namespaces `data`, `identity`, and `observability` have allow policies and no default-deny object in this file. Namespaces `observability-node`, `external-dns`, `external-secrets`, `velero`, `keda`, `cnpg-system`, `clickhouse-operator`, `flux-system`, and `kube-system` have no NetworkPolicy in this file.

```mermaid
flowchart LR
  Acme[acme pods]
  Hub[document-hub]
  Rbac[rbac]
  Worker[harness worker]
  MCP[mcp in acme]
  Data[data]
  AcmeData[acme-data]
  Identity[identity]

  Acme -->|"4177"| Hub
  Acme -->|"8080"| GW[semantic-gateway]
  Acme -->|"8080"| Harness[harness control]
  Acme -->|"8080"| Rbac
  Acme --> AcmeData
  Worker -->|"8080"| MCP
  Hub --> Data
  Rbac --> Data
  Rbac -->|"8080"| Identity
```

## foundations

| Policy | Types | Rule |
| --- | --- | --- |
| `default-deny` | Ingress, Egress | empty pod selector |
| `allow-dns-identity-and-vpc` | Egress | DNS, Pod Identity, TCP 443 to `10.64.0.0/16`, `data` 4222/8123/9000, `observability` 4317/4318, `identity` 8080, intra-namespace 8080/4177/4000 |
| `allow-s3` | Egress | pods labeled `red-rover.io/aws-api: s3` TCP 443 to `0.0.0.0/0` |
| `allow-interface-ingress` | Ingress | document-hub TCP 4177 from `acme`, from other foundations pods, and from `observability`. The policy name is unchanged. Service `interface` is retired |
| `allow-gateway-ingress` | Ingress, Egress | gateway TCP 8080 from `acme`, from other foundations pods, and from `observability`. Egress to runtime 8080 and identity 8080 |
| `allow-runtime-from-gateway` | Ingress | runtime TCP 8080 from gateway and from `observability` |
| `allow-harness-ingress` | Ingress | TCP 8080 from other foundations pods and from `observability`. Pod selector is empty, so this policy selects every foundations pod for those two sources |
| `allow-harness-control-ingress` | Ingress | pods labeled `app.kubernetes.io/name: harness` TCP 8080 from `acme`, from other foundations pods, and from `observability` |
| `allow-foundation-ingress` | Ingress | pods labeled `app.kubernetes.io/name: foundation` TCP 8080 from `10.64.0.0/16` and from `observability`. `acme` is not a source |
| `allow-litellm-ingress` | Ingress | TCP 4000 from other foundations pods and from `observability` |
| `allow-rbac-ingress` | Ingress | rbac TCP 8080 from other foundations pods, from `observability`, and from `acme` |
| `allow-rbac-egress` | Egress | rbac DNS, ClickHouse 8123 and 9000, identity 8080, OTLP 4317 and 4318 |
| `allow-scrape` | Ingress | TCP 8080 from `observability` to pods labeled `app.kubernetes.io/part-of: knowledge` |
| `allow-worker-to-mcp` | Egress | worker pods TCP 8080 to namespace `acme` |

`platform/instances/hub.yaml` installs Deployment `document-hub`. Service `interface` is retired. Client egress to foundations selects document-hub on TCP 4177, semantic-gateway on 8080, harness control on 8080, and rbac on 8080. It does not select foundation, projector, semantic-runtime, or LiteLLM.

## acme

| Policy | Types | Rule |
| --- | --- | --- |
| `default-deny` | Ingress, Egress | empty pod selector |
| `allow-dns` | Egress | kube-system DNS UDP and TCP 53 |
| `allow-public-ingress` | Ingress | pods labeled `red-rover.io/exposure: ingress` accept TCP 8080 from `10.64.0.0/16` |
| `allow-app-peers` | Ingress, Egress | see below |
| `allow-mcp-from-foundations` | Ingress | pods labeled `red-rover.io/component: mcp` accept TCP 8080 from foundations pods labeled `app.kubernetes.io/name: worker` |

`allow-app-peers` comment: the peer list is the review allow set. Split it by component before promotion so a shell pod cannot open the domain port itself.

Ingress:

- component `shell`, `bff`, or `mcp` to TCP 8080
- namespace `observability` to TCP 8080

Egress:

- component `bff` or `domain` to TCP 8080
- foundations pods labeled `app.kubernetes.io/name: document-hub` to TCP 4177
- foundations pods labeled `app.kubernetes.io/name: semantic-gateway` to TCP 8080
- foundations pods labeled `app.kubernetes.io/name: harness` to TCP 8080
- foundations pods labeled `app.kubernetes.io/name: rbac` to TCP 8080
- namespace `acme-data` to TCP 8080, 4222, 8123, and 9000
- namespace `observability` to TCP 4317 and 4318

`acme` has no egress to `data`, LiteLLM, projector, semantic runtime, foundation admin, harness internals, Keycloak, S3, or Bedrock.

## acme-data

| Policy | Types | Rule |
| --- | --- | --- |
| `default-deny` | Ingress, Egress | empty pod selector |
| `allow-from-client` | Ingress | TCP 8080, 4222, 8123, and 9000 from `acme`. TCP 8080 from `observability` |

## data

| Policy | Types | Rule |
| --- | --- | --- |
| `allow-data-clients` | Ingress | NATS 4222 and ClickHouse 9000 and 8123 from `foundations`. NATS 4222 and 8222 from `keda`. ClickHouse 9000 and 8123 from `observability` |
| `allow-data-s3` | Egress | pods labeled `red-rover.io/aws-api: s3`: DNS, ClickHouse 9000 to other pods in `data`, Pod Identity, TCP 443 to `0.0.0.0/0` |

There is no default-deny in `data`. ClickHouse and NATS pods that lack the S3 label have no egress policy in this file.

## identity

| Policy | Types | Rule |
| --- | --- | --- |
| `allow-identity-clients` | Ingress | TCP 8080 from namespaces `foundations` and `observability` |

There is no default-deny and no egress policy in `identity`. Keycloak talks to `keycloak-db-rw.identity.svc.cluster.local` on 5432 inside the namespace.

## observability

| Policy | Types | Rule |
| --- | --- | --- |
| `allow-s3-writers` | Egress | pods labeled `red-rover.io/aws-api: s3`: TCP 443 to `0.0.0.0/0` and Pod Identity TCP 80 |
| `allow-collector-ingest` | Ingress | collector-gateway TCP 4317 and 4318 from namespaces labeled `red-rover.io/metrics: "true"` |
| `allow-grafana-ingress` | Ingress | Grafana TCP 3000 from `10.64.0.0/16` |

There is no default-deny in `observability`. Loki and Tempo pods carry `red-rover.io/aws-api: s3`. Collector-gateway does not.
