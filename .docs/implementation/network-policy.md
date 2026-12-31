# Network policy

VPC CNI network policy has to be enabled on the addon before these objects enforce anything. Current CloudFormation installs addon `vpc-cni` with no configuration values. The environment file is `environments/acme-primary/prerequisites/network-policies.yaml`. The template copy is the same file.

The example file uses review CIDR `10.64.0.0/16`. Comments say to replace that CIDR with the public-edge subnet CIDRs on public Ingress pods, and with the workload subnet CIDRs on Grafana, before promotion.

AWS API egress to S3 stays on pods labeled `red-rover.io/aws-api: s3`. The file comment says the route table has no NAT, so that wide 443 rule still cannot reach the internet. Platform network documentation says an environment that lists `eks` uses NAT so Flux can read GitHub. Product policy still has no general internet egress.

Namespaces with a default-deny policy: `apps`, `agents`, `inference`, `knowledge`. Namespaces `data`, `identity`, and `observability` have allow policies and no default-deny object in this file. Namespaces `observability-node`, `external-dns`, `external-secrets`, `velero`, `keda`, `cnpg-system`, `clickhouse-operator`, `flux-system`, and `kube-system` have no NetworkPolicy in this file.

```mermaid
flowchart TB
  Apps["apps"]
  Agents["agents"]
  Inf["inference"]
  Data["data"]
  Id["identity"]
  Obs["observability"]
  Know["knowledge"]

  Apps -->|"4222"| Data
  Apps -->|"8080"| Id
  Apps -->|"4317/4318"| Obs
  Apps -->|"8080"| Know
  Agents -->|"8080/4177"| Apps
  Agents -->|"4000"| Inf
  Agents -->|"4222/8123/9000"| Data
  Agents -->|"8080"| Know
  Inf -->|"4317"| Obs
  Obs -->|"8123/9000"| Data
  Know -->|"8123/9000"| Data
  Know -->|"8080"| Id
```

## apps

| Policy | Types | Rule |
| --- | --- | --- |
| `default-deny` | Ingress, Egress | empty pod selector |
| `allow-dns-and-identity` | Egress | kube-system DNS UDP and TCP 53. Pod Identity `169.254.170.23/32` TCP 80. TCP 443 to `10.64.0.0/16` |
| `allow-public-ingress` | Ingress | pods labeled `red-rover.io/exposure: ingress` accept TCP 8080 from `10.64.0.0/16` |
| `allow-app-peers` | Ingress, Egress | see below |

`allow-app-peers` comment: the peer list is the review allow set. Split it by component before promotion so a shell pod cannot open the domain port itself.

Ingress:

- component `shell`, `bff`, or `mcp` to TCP 8080
- namespace `observability` to TCP 8080
- namespace `agents` to TCP 8080 and 4177

Egress:

- component `bff` or `domain` to TCP 8080
- namespace `data` to TCP 4222
- namespace `identity` to TCP 8080
- namespace `observability` to TCP 4317 and 4318
- namespace `knowledge` to TCP 8080
- namespace `agents` to TCP 8080

This repository has no `document-hub` Deployment. Port 4177 is still allowed from `agents` into `apps` and from `apps` as an agents destination.

## agents

| Policy | Types | Rule |
| --- | --- | --- |
| `default-deny` | Ingress, Egress | empty pod selector |
| `allow-agent-calls` | Egress | DNS. `apps` 8080 and 4177. `inference` 4000. `data` 4222, 8123, 9000. `observability` 4317. `knowledge` 8080. other `agents` pods 8080 |
| `allow-harness-ingress` | Ingress | TCP 8080 from `apps`, from other `agents` pods, and from `observability` |

## inference

| Policy | Types | Rule |
| --- | --- | --- |
| `default-deny` | Ingress, Egress | empty pod selector |
| `allow-from-agents` | Ingress, Egress | Ingress TCP 4000 from `agents`. Egress DNS, Pod Identity, TCP 443 to `10.64.0.0/16`, OTLP 4317 to `observability` |

## data

| Policy | Types | Rule |
| --- | --- | --- |
| `allow-data-clients` | Ingress | NATS 4222 from `apps` and `agents`. NATS 4222 and 8222 from `keda`. ClickHouse 9000 and 8123 from `observability`, `knowledge`, and `agents` |
| `allow-data-s3` | Egress | pods labeled `red-rover.io/aws-api: s3`: DNS, ClickHouse 9000 to other pods in `data`, Pod Identity, TCP 443 to `0.0.0.0/0` |

There is no default-deny in `data`. ClickHouse and NATS pods that lack the S3 label have no egress policy in this file.

## identity

| Policy | Types | Rule |
| --- | --- | --- |
| `allow-identity-clients` | Ingress | TCP 8080 from `10.64.0.0/16` and from namespaces `apps`, `observability`, and `knowledge` |

There is no default-deny and no egress policy in `identity`. Keycloak talks to `keycloak-db-rw.identity.svc.cluster.local` on 5432 inside the namespace.

## observability

| Policy | Types | Rule |
| --- | --- | --- |
| `allow-s3-writers` | Egress | pods labeled `red-rover.io/aws-api: s3`: TCP 443 to `0.0.0.0/0` and Pod Identity TCP 80 |
| `allow-collector-ingest` | Ingress | collector-gateway TCP 4317 and 4318 from namespaces labeled `red-rover.io/metrics: "true"` |
| `allow-grafana-ingress` | Ingress | Grafana TCP 3000 from `10.64.0.0/16` |

There is no default-deny in `observability`. Loki and Tempo pods carry `red-rover.io/aws-api: s3`. Collector-gateway does not.

## knowledge

| Policy | Types | Rule |
| --- | --- | --- |
| `default-deny` | Ingress, Egress | empty pod selector |
| `allow-dns-identity-and-vpc` | Egress | DNS, Pod Identity, TCP 443 to `10.64.0.0/16`, ClickHouse 8123 and 9000 |
| `allow-s3` | Egress | pods labeled `red-rover.io/aws-api: s3` TCP 443 to `0.0.0.0/0` |
| `allow-gateway-ingress` | Ingress, Egress | Ingress 8080 from `apps`, `agents`, `observability`. Egress to runtime 8080 and identity 8080 |
| `allow-runtime-from-gateway` | Ingress | runtime TCP 8080 from gateway and from `observability` |
| `allow-scrape` | Ingress | TCP 8080 from `observability` to pods labeled `app.kubernetes.io/part-of: knowledge` |

Projector has no dedicated Ingress allow. With default deny, only policies that select the projector pod can admit traffic. `allow-scrape` selects `app.kubernetes.io/part-of: knowledge`, so Prometheus can scrape projector `/metrics` on 8080.
