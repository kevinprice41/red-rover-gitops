# Namespace traffic

## Requirements overview

Enhancement `001` created `foundations`, `acme`, and `acme-data`, and moved foundation workloads into `foundations`. The grill of that implementation accepted four GitOps rules:

1. Client egress to `foundations` reaches only the interface backend.
2. The harness worker may call client MCP at `mcp.acme.svc:8080`.
3. The storefront example stays on foundation NATS for this enhancement.
4. Platform waves keep `prune: false`. A fresh cluster creates only the current namespace set.

The grill of this enhancement then dropped leftover-namespace retirement. There is no running environment to tear down. A fresh start never creates `apps`, `agents`, `knowledge`, or `inference`.

Client applications still reach foundations only through `interface.foundations.svc`. Foundations calling a client MCP endpoint is a foundations-to-client path, not a client-to-foundations path.

## Current state

[`allow-app-peers`](../../../environments/acme-primary/prerequisites/network-policies.yaml) lets every `acme` pod egress to the whole `foundations` namespace on TCP 8080 and 4177:

```yaml
- to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: foundations
  ports:
    - protocol: TCP
      port: 8080
    - protocol: TCP
      port: 4177
```

Ingress on gateway, harness, and LiteLLM currently omits `acme`, so those processes are not reachable from `acme` today. The egress rule is still wider than the `001` contract, and 4177 lets a client pod address the hub container port directly.

Service [`interface`](../../../platform/instances/interface.yaml) selects `app.kubernetes.io/name: document-hub` and publishes port 8080 to targetPort `http`. The hub container listens on 4177. NetworkPolicy on the hub pod therefore has to allow the port that arrives on the pod.

Harness worker env is already `MCP_BASE_URL=http://mcp.acme.svc:8080`. Worker pods are labeled `app.kubernetes.io/name: worker`. `foundations` egress currently allows DNS, Pod Identity, VPC 443, `data`, `observability`, `identity`, and intra-namespace ports. It does not allow `acme`. `acme` ingress currently allows shell, bff, mcp, and observability. It does not allow `foundations`. The MCP URL cannot succeed.

The storefront ScaledObject still uses `nats.data.svc.cluster.local:8222`. `acme` has no egress to `data`. `acme-data` is empty. This enhancement leaves that example unchanged.

Flux platform and environment prerequisite waves set `prune: false`. A fresh apply creates `foundations`, `data`, `acme`, `acme-data`, and the operator namespaces named by `001`.

## Target traffic contract

```mermaid
flowchart LR
  Acme[acme pods]
  Iface[interface backend document-hub]
  Worker[harness worker]
  MCP[mcp in acme]
  Data[data]
  AcmeData[acme-data]

  Acme -->|"8080/4177 to interface backend only"| Iface
  Acme --> AcmeData
  Worker -->|"8080"| MCP
  Iface --> Data
```

```mermaid
sequenceDiagram
  participant Client as acme pod
  participant Hub as document-hub
  participant GW as semantic-gateway
  participant Worker as harness worker
  participant MCP as mcp.acme.svc

  Client->>Hub: interface.foundations.svc:8080
  Client--xGW: blocked
  Worker->>MCP: mcp.acme.svc:8080
```

Required NetworkPolicy behavior:

- `acme` egress to `foundations` selects only pods labeled `app.kubernetes.io/name: document-hub`
- that egress allows TCP 8080 and 4177, because the Service port is 8080 and the pod port is 4177
- `acme` still has no egress to `data`, LiteLLM, graph, harness internals, S3, or Bedrock
- `foundations` worker pods labeled `app.kubernetes.io/name: worker` may egress to namespace `acme` on TCP 8080
- `acme` pods labeled `red-rover.io/component: mcp` accept ingress from `foundations` on TCP 8080
- other `acme` pods do not become a foundations ingress target
- gateway, harness control, and LiteLLM stay unreachable from `acme`

Until a client MCP Deployment exists, the MCP policies are still required so the harness URL matches the cluster contract.

## Fresh-start namespace contract

Platform waves stay `prune: false`. Desired state creates the current namespaces only:

- `foundations`
- `data`
- `acme`
- `acme-data`
- `identity`, observability, and the operator namespaces from `001`

A fresh cluster never receives `apps`, `agents`, `knowledge`, or `inference`. This enhancement adds no leftover-namespace deletion step.

## New and enhanced

### New

- NetworkPolicy that limits `acme` egress to the interface backend
- NetworkPolicy that lets the harness worker call MCP in `acme`

### Enhanced

- [`environments/acme-primary/prerequisites/network-policies.yaml`](../../../environments/acme-primary/prerequisites/network-policies.yaml)
- [`environments/_template/prerequisites/network-policies.yaml`](../../../environments/_template/prerequisites/network-policies.yaml), using `<clientId>` in place of `acme`

### Unchanged

- Namespace objects from `001`
- Harness `MCP_BASE_URL=http://mcp.acme.svc:8080`
- Storefront `knowledgeGateway: http://interface.foundations.svc:8080`
- Storefront ScaledObject NATS URL `nats.data.svc.cluster.local:8222`
- Flux `prune: false` on platform waves
- Velero included namespaces from `001`
- VPC CNI enforcement gap recorded in implementation docs after close-out

## Required changes

### Client egress to the interface

Replace the namespace-wide foundations egress in `allow-app-peers` with a backend selector:

```yaml
- to:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: foundations
      podSelector:
        matchLabels:
          app.kubernetes.io/name: document-hub
  ports:
    - protocol: TCP
      port: 8080
    - protocol: TCP
      port: 4177
```

Keep `allow-interface-ingress` on the hub pods. Do not add `acme` as an ingress source on gateway, harness, or LiteLLM.

When the later Foundation Interface design replaces the document-hub backend, this selector changes to that interface workload. Until then, document-hub is the interface backend named by `001`.

### Harness worker to MCP

Add foundations egress for the worker:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-worker-to-mcp
  namespace: foundations
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: worker
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: acme
      ports:
        - protocol: TCP
          port: 8080
```

Add acme ingress for MCP:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-mcp-from-foundations
  namespace: acme
spec:
  podSelector:
    matchLabels:
      red-rover.io/component: mcp
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: foundations
          podSelector:
            matchLabels:
              app.kubernetes.io/name: worker
      ports:
        - protocol: TCP
          port: 8080
```

The template copies use `<clientId>` as the client namespace name. Keep `mcp.acme.svc` in the review-profile harness manifest.

### Fresh-start namespaces

Do not set `prune: true` on `platform-prerequisites` or `environment-prerequisites`. Do not add an operator procedure that deletes leftover namespaces. Desired-state namespace manifests remain the `001` set.

## Data model

No CRD or Secret schema changes. NetworkPolicy peers change. ClickHouse database names stay as they are. Storefront NATS stays on foundation `data` for this enhancement. Secrets Manager paths stay as they are.

## References needed for implementation

| Artifact | Why |
| --- | --- |
| [`001` GitOps design](../001/design.md) | Namespace and DNS contract this enhancement enforces |
| [`network-policies.yaml`](../../../environments/acme-primary/prerequisites/network-policies.yaml) | Current client egress and missing MCP path |
| [`interface.yaml`](../../../platform/instances/interface.yaml) | Interface backend selector and Service port |
| [`harness.yaml`](../../../platform/instances/harness.yaml) | Worker label and `MCP_BASE_URL` |
| Hub Deployment labels in `red-rover-hub` | `app.kubernetes.io/name: document-hub` and container port 4177 |
| [`kustomizations.yaml`](../../../clusters/acme-primary/flux-system/kustomizations.yaml) | `prune: false` on prerequisite waves |
| Storefront example | NATS URL left unchanged |
| Platform companion `002` | Client namespace has no Pod Identity |

## Tests

Recommended checks:

1. `python3 scripts/check-manifests.py` passes.
2. `kubectl kustomize environments/acme-primary/prerequisites` shows `acme` egress to `foundations` only with pod selector `document-hub`.
3. The same build shows `allow-worker-to-mcp` and `allow-mcp-from-foundations`.
4. Search the policy files for a foundations egress rule from `acme` that has a namespace selector and no pod selector. That rule must be gone.
5. After apply on a review cluster with policy enforcement, a pod in `acme` can reach `interface.foundations.svc` and cannot reach `semantic-gateway.foundations.svc`.
6. Namespace manifests and kustomize builds list the current namespace set and do not create `apps`, `agents`, `knowledge`, or `inference`.
7. Storefront example still contains `nats.data.svc.cluster.local:8222`.

Live review-cluster checks stay operator steps when no review cluster is running.

## Lint and related checks

- YAML parse through `scripts/check-manifests.py`
- `kustomize build` on `environments/acme-primary/prerequisites` and the template copy
- Review NetworkPolicy so `acme` cannot select the whole `foundations` namespace
- Review NetworkPolicy so only worker pods in `foundations` gain the MCP egress path

Keep explicit namespaces and the current review CIDR comments. Enforcement still requires VPC CNI network policy.
