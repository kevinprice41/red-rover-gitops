# Kubernetes namespaces: tenant cluster desired state

## Requirements overview

The Kubernetes tab requires this tenant cluster shape:

1. Foundational deployments run in a **foundations** namespace that is highly protected and reachable from the client application namespace only through the foundations interface.
2. Client applications access foundations, including AWS services, through that interface.
3. Client applications split into a running-product namespace and a data namespace.
4. Client applications have no direct AWS access.

This repository creates namespaces, NetworkPolicy, HelmRelease target namespaces, instance manifests, secrets placement, and product attach points. It is the cluster half of enhancement `001`, Kubernetes namespace structure.

## Current state

[`platform/prerequisites/namespaces.yaml`](../../../platform/prerequisites/namespaces.yaml) creates fourteen namespaces. Workload namespaces today:

| Namespace | Workloads |
| --- | --- |
| `apps` | Product attach point. Hub is documented at `document-hub.apps.svc:4177` and is absent from this tree. Runtime observe Role lives here |
| `agents` | Harness control, registry, session, orchestrator, worker, eval |
| `knowledge` | Projector, semantic-runtime, semantic-gateway |
| `inference` | LiteLLM |
| `data` | ClickHouse, NATS |
| `identity` | Keycloak and Keycloak database |
| `observability` | Prometheus, Grafana, Loki, Tempo, collector-gateway |
| `observability-node` | node-exporter, collector-agent |

Operator namespaces stay: `external-dns`, `external-secrets`, `velero`, `keda`, `cnpg-system`, `clickhouse-operator`. `flux-system` and `kube-system` stay.

Current NetworkPolicy lets `apps` call `semantic-gateway` in `knowledge` on 8080, and lets `agents` call hub, gateway, LiteLLM, ClickHouse, and NATS. Client products are expected to call the gateway directly. Storefront example values set `knowledgeGateway: http://semantic-gateway.knowledge.svc:8080`.

Velero schedule `cluster-metadata` includes `apps`, `data`, `identity`, `agents`, `inference`, `observability`, and `knowledge`.

## Target namespace contract

For environment `acme-primary`, client `acme`:

| Namespace | Contents | Pod Security |
| --- | --- | --- |
| `foundations` | document-hub, graph processes, harness processes, LiteLLM, Service `interface` | restricted |
| `data` | Foundation ClickHouse and NATS | baseline |
| `acme` | Client product Deployments | restricted |
| `acme-data` | Client product data stores | baseline |
| `identity` | Keycloak | baseline, unchanged |
| `observability`, `observability-node` | Telemetry | unchanged |
| operator, `flux-system`, `kube-system`, `velero` | Cluster platform | unchanged |

A second client on the same cluster would add that client's application namespace and `<clientId>-data`. The review profile has one client.

Retire `apps`, `agents`, `knowledge`, and `inference`.

```mermaid
flowchart TB
  subgraph cluster [acme-primary]
    Foundations[foundations]
    Data[data]
    Acme[acme]
    AcmeData[acme-data]
    Identity[identity]
    Obs[observability]
  end

  Interface[interface.foundations.svc]
  Hub[document-hub]
  Graph[graph]
  Harness[harness]
  LLM[LiteLLM]
  Products[client products]
  ProductData[client data stores]
  CH[ClickHouse]
  NATS[NATS]

  Hub --> Foundations
  Graph --> Foundations
  Harness --> Foundations
  LLM --> Foundations
  Interface --> Foundations
  CH --> Data
  NATS --> Data
  Products --> Acme
  ProductData --> AcmeData

  Acme -->|"only interface"| Interface
  Acme --> AcmeData
  Foundations --> Data
  Foundations --> Identity
  Foundations --> Obs
  Acme --> Obs
```

Namespace labels for the new objects:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: foundations
  labels:
    red-rover.io/metrics: "true"
    red-rover.io/plane: foundations
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: v1
kind: Namespace
metadata:
  name: acme
  labels:
    red-rover.io/metrics: "true"
    red-rover.io/client: acme
    red-rover.io/environment: primary
    red-rover.io/plane: client-application
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
---
apiVersion: v1
kind: Namespace
metadata:
  name: acme-data
  labels:
    red-rover.io/metrics: "true"
    red-rover.io/client: acme
    red-rover.io/environment: primary
    red-rover.io/plane: client-data
    pod-security.kubernetes.io/enforce: baseline
```

`environments/_template/` uses `<clientId>` and `<clientId>-data` in place of `acme` and `acme-data`.

## Traffic rules

```mermaid
flowchart LR
  Client[acme pods]
  Iface[interface.foundations.svc]
  Found[foundations workloads]
  Data[data]
  ClientData[acme-data]
  AWS[AWS APIs]

  Client --> Iface
  Client --> ClientData
  Iface --> Found
  Found --> Data
  Found --> AWS
```

Required NetworkPolicy behavior:

- Default deny in `foundations`, `acme`, and `acme-data`
- `acme` egress to DNS, Pod Identity endpoint only if a later design grants it, OTLP to `observability`, `acme-data` data ports, and `foundations` TCP on the interface Service port
- `acme` has no egress to `data`, LiteLLM, graph, harness internals, S3, or Bedrock
- `foundations` egress to DNS, Pod Identity, S3, `data` ClickHouse and NATS, `observability` OTLP, `identity` if a foundations process still validates tokens
- `acme-data` ingress from `acme` on the product data ports, and from `foundations` only if a foundations process is the approved data path
- `data` ingress from `foundations` and `observability`. Remove current `agents` and `apps` sources
- `knowledge` and `inference` policies are rewritten as `foundations` policies
- `apps` policies are rewritten as `acme` policies, with gateway access replaced by interface access

Until the Foundation Interface Application design lands, Service `interface` in `foundations` is the only client ingress. The first implementation may select document-hub behind that Service so the address exists.

## DNS contract

| Current | Target |
| --- | --- |
| `document-hub.apps.svc:4177` | `document-hub.foundations.svc:4177` |
| `semantic-gateway.knowledge.svc:8080` | `semantic-gateway.foundations.svc:8080` |
| `semantic-runtime.knowledge.svc:8080` | `semantic-runtime.foundations.svc:8080` |
| `projector.knowledge.svc:8080` | `projector.foundations.svc:8080` |
| `harness.agents.svc:8080` | `harness.foundations.svc:8080` |
| `registry.agents.svc:8080` | `registry.foundations.svc:8080` |
| `session.agents.svc:8080` | `session.foundations.svc:8080` |
| `eval.agents.svc:8080` | `eval.foundations.svc:8080` |
| `litellm.inference.svc:4000` | `litellm.foundations.svc:4000` |
| `mcp.apps.svc:8080` | `mcp.acme.svc:8080` |
| `clickhouse-data.data.svc.cluster.local` | unchanged |
| `nats.data.svc.cluster.local` | foundation NATS unchanged. Client product streams belong in `acme-data` when a product needs them |

Client product values stop setting `knowledgeGateway` to the semantic gateway. They set the foundations interface URL, for example `http://interface.foundations.svc:8080`.

## New and enhanced

### New

- Namespaces `foundations`, `acme`, `acme-data`
- Service `interface` in `foundations`
- NetworkPolicy set for the new namespaces
- Product attach namespace `acme` and data namespace `acme-data`

### Enhanced

- [`platform/prerequisites/namespaces.yaml`](../../../platform/prerequisites/namespaces.yaml)
- [`platform/instances/knowledge.yaml`](../../../platform/instances/knowledge.yaml): namespace `foundations`. Runtime observe Role moves from `apps` to `acme`
- [`platform/instances/harness.yaml`](../../../platform/instances/harness.yaml): namespace `foundations`, DNS updates
- [`platform/bedrock/litellm.yaml`](../../../platform/bedrock/litellm.yaml): `targetNamespace: foundations`
- ConfigMaps `knowledge-storage` and `harness`
- ExternalSecrets `clickhouse-users` in knowledge and agents, and `litellm` in inference
- Environment NetworkPolicy in `acme-primary` and `_template`
- Velero included namespaces
- Storefront example release and contract
- Hub, when GitOps later deploys it: `foundations`, not `apps`

### Unchanged

- Flux waves and `flux-system`
- ClickHouse and NATS in `data`
- Keycloak in `identity`
- Observability stack
- Operator namespaces
- Chart wrapper layout

## Required changes

### Namespace objects

Edit [`platform/prerequisites/namespaces.yaml`](../../../platform/prerequisites/namespaces.yaml):

- Add `foundations`
- Remove `apps`, `agents`, `knowledge`, `inference`
- Keep `data`, `identity`, observability, and operator namespaces

Add client namespaces in the environment overlay, because they are client-specific:

- `environments/acme-primary/prerequisites/` creates `acme` and `acme-data`
- `environments/_template/prerequisites/` creates `<clientId>` and `<clientId>-data`

Platform prerequisites currently create every namespace. Client namespaces move to the environment wave so a second client does not require a platform-wide namespace list.

### Instance manifests

`knowledge.yaml`: every `namespace: knowledge` becomes `foundations`. Runtime observe Role and RoleBinding move to `acme`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: knowledge-runtime-observe
  namespace: acme
```

```yaml
subjects:
  - kind: ServiceAccount
    name: semantic-runtime
    namespace: foundations
```

`harness.yaml`: every `namespace: agents` becomes `foundations`. Example env:

```yaml
- name: GATEWAY_URL
  value: http://semantic-gateway.foundations.svc:8080
- name: DOCUMENT_HUB_URL
  value: http://document-hub.foundations.svc:4177
- name: LITELLM_URL
  value: http://litellm.foundations.svc:4000
- name: MCP_BASE_URL
  value: http://mcp.acme.svc:8080
```

LiteLLM HelmRelease:

```yaml
targetNamespace: foundations
```

### ConfigMaps and secrets

- `knowledge-storage` namespace `foundations`
- `harness` ConfigMap namespace `foundations`
- ExternalSecret `clickhouse-users` copies into `foundations` in place of `knowledge` and `agents`
- ExternalSecret `litellm` namespace `foundations`
- Storefront ExternalSecret namespace `acme`. Remote key can stay `/red-rover/acme/primary/apps/storefront` until a secrets-path design changes it. The Kubernetes namespace is `acme`

### NetworkPolicy

Replace [`environments/acme-primary/prerequisites/network-policies.yaml`](../../../environments/acme-primary/prerequisites/network-policies.yaml) and the `_template` copy.

Minimum objects:

| Namespace | Policy intent |
| --- | --- |
| `foundations` | default deny. Ingress to `interface` from `acme`. Ingress to hub, gateway, harness from inside `foundations` and from observability scrape. Egress to `data`, `observability`, `identity`, DNS, Pod Identity, S3 |
| `acme` | default deny. Egress to `interface.foundations`, `acme-data`, observability OTLP, DNS |
| `acme-data` | default deny. Ingress from `acme` on data ports |
| `data` | ClickHouse and NATS from `foundations` and `observability` |

Keep the current review CIDR comments. Enforcement still requires VPC CNI network policy, which current CloudFormation does not enable. That gap stays recorded in [`.docs/implementation/network-policy.md`](../../implementation/network-policy.md).

### Velero

[`charts/velero/values.yaml`](../../../charts/velero/values.yaml) included namespaces become:

```yaml
includedNamespaces:
  - foundations
  - data
  - identity
  - acme
  - acme-data
  - observability
```

The environment overlay must supply the client namespace names if Velero values stay platform-scoped. If the chart cannot take client names from the overlay, move `includedNamespaces` into the environment values ConfigMap.

### Product example

[`environments/acme-primary/products/examples/storefront-release.yaml`](../../../environments/acme-primary/products/examples/storefront-release.yaml):

```yaml
namespace: acme
```

```yaml
targetNamespace: acme
knowledgeGateway: http://interface.foundations.svc:8080
```

Storefront contract Service and ScaledObject namespaces follow the product. If the ScaledObject remains a foundations concern, keep it in `foundations`. If it scales a client worker, place it in `acme`.

### Follow-on repositories

These are required for a working cluster after this GitOps change, and they are referenced here so implementation can sequence them:

- `red-rover-hub` deploy namespace `apps` to `foundations`
- `red-rover-graph` namespace `knowledge` to `foundations`
- `red-rover-agent-harness` namespace `agents` to `foundations`
- Platform Pod Identity associations in the platform companion design

## Data model

No Kubernetes CRD schema changes. Namespace names, NetworkPolicy peers, HelmRelease `targetNamespace`, and Secret namespaces change. ClickHouse databases `product`, `loom`, `knowledge`, `agents`, `evals`, `telemetry`, and `audit` stay in foundation ClickHouse. Client product databases, when they exist, live in `acme-data`.

## References needed for implementation

| Artifact | Why |
| --- | --- |
| Kubernetes tab, `red-rover-foundation/.docs/red-rover-foundation.drawio` | Requirements |
| [`platform/prerequisites/namespaces.yaml`](../../../platform/prerequisites/namespaces.yaml) | Current namespace objects |
| [`environments/acme-primary/prerequisites/network-policies.yaml`](../../../environments/acme-primary/prerequisites/network-policies.yaml) | Current traffic rules |
| [`platform/instances/knowledge.yaml`](../../../platform/instances/knowledge.yaml) | Graph placement and observe RBAC |
| [`platform/instances/harness.yaml`](../../../platform/instances/harness.yaml) | Harness placement and DNS |
| [`platform/bedrock/litellm.yaml`](../../../platform/bedrock/litellm.yaml) | LiteLLM target namespace |
| [`.docs/implementation/catalog.md`](../../implementation/catalog.md) | HelmRelease target namespaces |
| [`.docs/implementation/network-policy.md`](../../implementation/network-policy.md) | Current policy inventory |
| [`.docs/implementation/aws.md`](../../implementation/aws.md) | Pod Identity names that must match `foundations` |
| Platform and local companion designs | Identity associations and laptop contract |

## Tests

Current CI parses YAML and rejects leftover prior-product names. It does not run kubeconform.

Recommended checks:

1. `python3 scripts/check-manifests.py` passes.
2. Search the tree for `namespace: apps`, `namespace: agents`, `namespace: knowledge`, `namespace: inference`, and the matching `.svc` DNS names. Remaining hits must be historical implementation docs, which change after implementation.
3. `kubectl kustomize platform/prerequisites` shows `foundations` and does not show the retired workload namespaces.
4. Environment kustomize for `acme-primary` shows `acme` and `acme-data`.
5. After apply on a review cluster, a pod in `acme` can reach `interface.foundations.svc` and cannot reach `semantic-gateway.foundations.svc` or ClickHouse.
6. Knowledge and LiteLLM pods become Ready only when platform Pod Identity associations use namespace `foundations`.

## Lint and related checks

Recommended checks:

- YAML parse through the existing `scripts/check-manifests.py`
- `kustomize build` on `platform/prerequisites`, `platform/instances`, and `environments/acme-primary/prerequisites`
- kubeconform or an equivalent Kubernetes schema check on changed manifests, if the implementation environment already has it
- Review NetworkPolicy so `acme` cannot select `data` or AWS egress

Keep the current manifest style: explicit namespaces, restricted pod security on application namespaces, and review-profile comments where a value is still pinned at release.
