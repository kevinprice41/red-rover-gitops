# Architecture

CloudFormation builds the private cluster. This repository describes what runs on it. Flux applies that description. GitHub Actions writes the next revision.

## Who does what

```mermaid
flowchart LR
  subgraph aws [Tenant AWS account]
    CFN["red-rover-platform<br/>CloudFormation"]
    ECR["Tenant ECR"]
    SM["Secrets Manager"]
    EKS["Private EKS"]
  end

  subgraph git [GitHub]
    Plat["red-rover-platform"]
    GitOps["red-rover-gitops<br/>this repository"]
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
  GitOps -->|"read-only"| Flux
  Flux --> Work
  Product --> GHA
  GHA -->|"push digest"| ECR
  GHA -->|"promotion pull request"| GitOps
  Work -->|"pull images"| ECR
  SM -->|"External Secrets"| Work
```

| Owner | Owns |
| --- | --- |
| CloudFormation | Private EKS API, node groups, VPC CNI, kube-proxy, CoreDNS, Pod Identity agent, EBS CSI, Mountpoint CSI, ECR, backup and mount buckets, load balancer controller role, Velero role, ACM, Route 53, WAF, GitHub OIDC, image-publisher role, GitOps access entry, deploy-key secret |
| This repository | Controllers, platform workloads, environment overlays, product HelmReleases |
| Secrets Manager | Passwords, OAuth client secrets, Alertmanager receiver, Git deploy key, GitHub status token |
| GitHub Actions | Test, `linux/arm64` build, scan, ECR push, promotion pull request |
| Flux | Reconcile this repository and report HelmRelease status |
| Private runner | One-time Flux install. It is not a product deploy path |

The Kubernetes API stays private. A hosted runner never receives a kubeconfig.

## One repository

The earlier design used two GitHub repositories: a platform repository pinned to a tag, and a per-environment repository. Official deployment uses this one repository.

```mermaid
flowchart TB
  subgraph repo [red-rover-gitops]
    Clusters["clusters/acme-primary<br/>Flux entry"]
    Platform["platform/ and charts/<br/>shared by every cluster"]
    Env["environments/acme-primary<br/>hostnames, secrets, products"]
  end

  Flux["Flux on acme-primary"]
  Clusters --> Flux
  Platform --> Flux
  Env --> Flux
```

| Path | Changes when |
| --- | --- |
| `platform/` and `charts/` | A controller, chart, or instance contract changes for every tenant |
| `environments/<id>/` | A hostname, bucket, CIDR, secret name, or product digest changes for one environment |
| `clusters/<id>/` | The Flux waves or the Git ref for that cluster change |

A cluster reads one `GitRepository` named `gitops`. Platform HelmReleases take chart structure from `charts/`. Environment ConfigMaps in `flux-system` supply the overlay. A missing overlay fails the release.

## What the cluster runs

```mermaid
flowchart TB
  subgraph fluxns [flux-system]
    Src[source-controller]
    Helm[helm-controller]
  end

  subgraph system [node group system]
    LBC[AWS Load Balancer Controller]
    DNS[external-dns]
    ESO[external-secrets]
    KEDA[KEDA and metrics-server]
  end

  subgraph obs [observability]
    Prom[Prometheus]
    Graf[Grafana]
    Loki[Loki]
    Tempo[Tempo]
    Gw[OpenTelemetry gateway]
  end

  subgraph data [data]
    NATS[NATS JetStream]
    CH[ClickHouse]
  end

  subgraph know [knowledge]
    Proj[Projector]
    Rt[Semantic runtime]
    KGw[Semantic gateway]
  end

  subgraph edge [public edge]
    ALB[Internet-facing ALB]
  end

  subgraph internal [internal ALB]
    IALB[Grafana]
  end

  Src --> Helm
  Helm --> LBC
  Helm --> obs
  ALB --> KC[Keycloak]
  ALB --> Apps[namespace apps]
  IALB --> Graf
  Apps --> Gw
  Apps --> KGw
  Apps --> NATS
  KGw --> Rt
  Proj --> Rt
  Gw --> Loki
  Gw --> Tempo
  Gw --> CH
  Prom --> Graf
```

CloudFormation already created the private cluster, the node groups, ECR, the load balancer controller role, the Velero role, and the EBS and Mountpoint drivers. Flux installs the controller Deployments and every platform workload on top of that.

## Deploy path after bootstrap

```mermaid
sequenceDiagram
  participant Dev as Product or platform change
  participant GHA as GitHub Actions
  participant ECR as Tenant ECR
  participant PR as Pull request
  participant Flux as Flux
  participant GH as GitHub check

  Dev->>GHA: merge or tag
  GHA->>GHA: test, build arm64, scan
  GHA->>ECR: push digest
  GHA->>PR: pin digest in this repository
  PR->>Flux: merge to main
  Flux->>Flux: reconcile the wave
  Flux->>GH: Ready or failed
```

Image automation stays off. A digest moves when Git moves.

## Network path Flux needs

The data and endpoint route tables have no default route. Flux controllers run on the system node group in the application subnets. Those controllers pull GitHub, so an environment that lists `eks` sets the EKS network to `exposure: public-gateway` and `EnableNat: true`. NAT is the GitHub path for `source-controller`. Product network policy still allows application pods only DNS, Pod Identity, VPC endpoints, and the peers named in the environment policy. Images come from the tenant ECR through the VPC endpoints.

## Review profile

Chart values in this repository are the first profile: one replica, Prometheus retained on a volume, Loki and Tempo in monolithic and single-binary modes, NATS as a single JetStream node. A later tag raises replicas only after a capacity pass and, for quorum-based services, after the network gains a third Availability Zone. Two Availability Zones cannot hold a three-member quorum after the loss of either zone.

The harness processes run in namespace `agents` from image `red-rover/harness`. OpenShell is a later platform tag. The KEDA JetStream scaler is already in place for the workers.
