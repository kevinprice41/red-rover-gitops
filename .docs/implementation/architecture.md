# Architecture

CloudFormation in `red-rover-platform` builds the private cluster, node groups, ECR, backup and mount buckets, ACM, Route 53, WAF, and a subset of Pod Identity associations. This repository describes what runs on that cluster. Flux applies that description from `main`.

## Who does what

```mermaid
flowchart LR
  subgraph aws [Tenant AWS account]
    CFN["red-rover-platform"]
    ECR["Tenant ECR"]
    SM["Secrets Manager"]
    EKS["Private EKS"]
  end

  subgraph git [GitHub]
    GitOps["red-rover-gitops"]
    Product["Product repositories"]
    GHA["GitHub Actions"]
  end

  subgraph cluster [Cluster]
    Runner["Private runner"]
    Flux["Flux"]
    Work["Platform and product pods"]
  end

  CFN -->|"handoff outputs"| Runner
  Runner -->|"install Flux once"| EKS
  GitOps -->|"read-only SSH"| Flux
  Flux --> Work
  Product --> GHA
  GHA -->|"promotion contract"| GitOps
  Work -->|"pull images"| ECR
  SM -->|"External Secrets"| Work
```

| Owner | Owns |
| --- | --- |
| CloudFormation | Private EKS API, node groups `system`, `workload`, `admin`, `data`, VPC CNI, kube-proxy, CoreDNS, Pod Identity agent, EBS CSI, Mountpoint CSI, ECR, mount and backup buckets, load balancer controller role, Velero role, knowledge roles, ACM, Route 53, WAF, Bedrock when that solution is on |
| This repository | Controllers, platform workloads, environment overlays, product HelmReleases |
| Secrets Manager | Passwords, OAuth client secrets, Alertmanager receiver. Git names the paths |
| GitHub Actions in this repository | Pull-request YAML parse. Release and promotion workflows currently echo the intended steps |
| Flux | Reconcile this repository. Report HelmRelease and products status after `github-status.yaml` is applied |
| Private runner | One-time Flux install, Git key seed, first apply of `clusters/<id>/flux-system/` |

The Kubernetes API stays private. A hosted GitHub runner never receives a kubeconfig.

## One repository, one cluster source

```mermaid
flowchart TB
  subgraph repo [red-rover-gitops]
    Clusters["clusters/acme-primary"]
    Platform["platform/ and charts/"]
    Env["environments/acme-primary"]
  end

  Flux["Flux on red-rover-acme-primary"]
  Clusters --> Flux
  Platform --> Flux
  Env --> Flux
```

| Path | Changes when |
| --- | --- |
| `platform/` and `charts/` | A controller, chart, or instance contract changes for every tenant |
| `environments/<id>/` | A hostname, bucket, CIDR, secret name, or product digest changes for one environment |
| `clusters/<id>/` | The Flux waves or the Git ref for that cluster change |

`GitRepository/gitops` tracks `main` over SSH and reads Secret `gitops-git-read`. Interval is `5m`. Image automation is off. A digest moves when Git moves.

Platform HelmReleases take chart structure from `charts/`. Environment ConfigMaps in `flux-system` supply the overlay through `valuesFrom`. A missing overlay ConfigMap fails the release.

## What the cluster runs

```mermaid
flowchart TB
  subgraph fluxns [flux-system]
    Src[source-controller]
    Helm[helm-controller]
  end

  subgraph system [label workload system]
    LBC[AWS Load Balancer Controller]
    DNS[external-dns]
    ESO[external-secrets]
    KEDA[KEDA]
    MS[metrics-server]
    Velero[Velero]
  end

  subgraph obs [observability]
    Prom[Prometheus]
    Graf[Grafana]
    Loki[Loki]
    Tempo[Tempo]
    Gw[collector-gateway]
  end

  subgraph data [data]
    NATS[NATS JetStream]
    CH[ClickHouse]
  end

  subgraph foundations [foundations]
    Proj[projector]
    Rt[semantic-runtime]
    KGw[semantic-gateway]
    Harness[harness processes]
    Rbac[rbac]
    LLM[LiteLLM]
    Hub[document-hub]
    Found[foundation]
  end

  Src --> Helm
  Helm --> LBC
  Helm --> obs
  Helm --> data
  ALB[Public ALB class alb] --> KC[Keycloak]
  IALB[Internal ALB class alb-internal] --> Graf
  IALB --> Found
  Acme[namespace acme] --> Hub
  Acme --> KGw
  Acme --> Harness
  Harness --> Hub
  Harness --> KGw
  Harness --> LLM
  Harness --> Rbac
  KGw --> Rt
  KGw --> Rbac
  Hub --> Proj
  Acme --> Rbac
  Found --> KC
  Found --> Rbac
  Gw --> Loki
  Gw --> Tempo
  Gw --> CH
  Prom --> Graf
```

CloudFormation already created the private cluster and the AWS foundations. Flux installs the controller Deployments and every platform workload on top of that.

Knowledge, harness, document-hub, rbac, foundation, and LiteLLM run in namespace `foundations`. Client workloads run in `acme`. Client namespace `acme` can reach document-hub, semantic-gateway, harness control, and rbac. It cannot reach the foundation admin Service. There is no ScaledObject in `platform/`. The storefront example includes a ScaledObject shape that is not applied. This repository has no laptop overlay.

## Node placement

CloudFormation labels node groups:

| Node group | Label | Taint | Subnets |
| --- | --- | --- | --- |
| `system` | `workload: system` | none | application |
| `workload` | `workload: app` | none | application |
| `admin` | `workload: admin` | `workload=admin:NoSchedule` | application |
| `data` | `workload: data` | `workload=data:NoSchedule` | data |

This repository selects:

| Selector | Used by |
| --- | --- |
| `workload: system` | Flux controllers via `system-node-patch.yaml`. Chart values for load balancer controller, external-dns, external-secrets, metrics-server, KEDA, Velero, kube-state-metrics, collector-gateway, ClickHouse operator, CloudNativePG, cert-manager, aws-privateca-issuer |
| `workload: app` | Prometheus, Alertmanager, Grafana, Loki, Tempo, NATS, ClickHouse, ClickHouse migrate/export/backup, Keycloak, Keycloak database, LiteLLM, knowledge Deployments, harness Deployments, document-hub Deployment, foundation Deployment, rbac Deployment |

No manifest in this repository selects `workload: data` or `workload: admin`. ClickHouse, NATS, knowledge, and harness select `workload: app`, which is the label on the CloudFormation `workload` node group. Platform EKS documentation describes the `data` node group as the place for ClickHouse and the graph runtime. The GitOps manifests do not select that label.

`collector-agent` values set `mode: daemonset` and tolerate every taint. `node-exporter` values tolerate every taint and place the release in `observability-node`. The node-exporter chart does not set a workload mode.

## Deploy path after bootstrap

```mermaid
sequenceDiagram
  participant Dev as Platform or product change
  participant GHA as GitHub Actions
  participant PR as Pull request
  participant Flux as Flux
  participant GH as GitHub check

  Dev->>GHA: pull request or tag
  GHA->>GHA: parse YAML
  Dev->>PR: merge to main
  PR->>Flux: GitRepository interval 5m
  Flux->>Flux: reconcile the matching wave
  Flux->>GH: Ready or failed after github-status is applied
```

## Network path Flux needs

Flux controllers run on nodes labeled `workload: system`. Those controllers pull GitHub. Platform network documentation says an environment that lists `eks` uses `public-gateway` and NAT so Flux can read GitHub.

Product NetworkPolicy still allows application pods DNS, Pod Identity `169.254.170.23/32` TCP 80, TCP 443 to the review CIDR `10.64.0.0/16`, and the peers named in the environment policy. The NetworkPolicy file comment says the route table has no NAT, so the wide S3 443 rule still cannot reach the public internet.

## Review profile

Chart values in this repository are the first profile:

- one replica for Prometheus, Alertmanager, Grafana, Loki, Tempo, collector-gateway, Keycloak, LiteLLM, knowledge, harness, and rbac
- Prometheus retained on a 50Gi volume for 15 days or 45GB
- Loki monolithic, Tempo single-binary
- NATS as a single JetStream node
- ClickHouse one shard and one replica, 100Gi
- Keycloak database one CloudNativePG instance, 20Gi
