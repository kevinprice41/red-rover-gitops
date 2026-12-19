# Knowledge operations

Namespace `knowledge` runs one projector, one semantic runtime, and the gateway. All three processes come from image `red-rover/graph`. The process argument selects the role. Asserted edges come from documents in the document store. Derived findings live in ClickHouse `knowledge`. The gateway is cluster DNS only.

```mermaid
flowchart LR
  Docs["Document buckets"]
  Q["Change queue"]
  Proj["Projector"]
  Loom["ClickHouse loom"]
  Rt["Semantic runtime"]
  Know["ClickHouse knowledge"]
  GW["Semantic gateway"]
  Apps["apps and agents"]

  Docs --> Q --> Proj
  Proj --> Loom
  Proj -->|"current.json"| Docs
  Loom --> Rt
  Rt --> Know
  Apps --> GW
  GW --> Rt
  GW --> Docs
```

The document buckets and the change queue are the write path. Operators do not edit rows in `loom`. The product document service and the platform publisher write documents. The projector consumes the queue and moves `current.json`.

The projector Deployment stays at one replica. A generation publish is one pointer move. To rebuild an empty `loom` from the lake, scale that Deployment to zero, run the graph image once with argument `rebuild`, and scale it back to one after the job finishes. Derived rows are recomputed by the runtime after the pointer moves. They are not restored by copying Markdown.

ClickHouse databases, knowledge tables, and grants are applied by Job `clickhouse-migrate` in namespace `data` before these Deployments become Ready. The processes do not create tables on startup.

| Signal | Where an operator reads it |
| --- | --- |
| Projector, runtime, and gateway up | Deployments in `knowledge`. Each serves `/healthz`, `/readyz`, and `/metrics` on port 8080 |
| Generation published | `documentation/projections/product/{productId}/current.json` |
| Derived set ready | `get_validation` on `semantic-gateway.knowledge.svc:8080`. `derived: pending` means the validation row is not yet at or after `publishedAt` |
| Hydration over the bound | Metric `knowledge_hydration_bound_total`, alert `KnowledgeHydrationBound` |
| Projection message failed | Dead-letter queue named in the follow-ons. The pointer stays on the previous generation |
| Policy violation | Audit line from the runtime with action `reconcile`, and a `reconciliation.policy` finding |

The runtime recomputes the current generation on a pointer move, on a new observation, and on `RECONCILE_INTERVAL` (one minute in this profile). `HYDRATION_MAX_TRIPLES` is 200000. A job that would exceed it keeps the previous derived set.

Workloads in `apps` that the cluster observer should attach to a specification carry `red-rover.io/knowledge-id` set to the hub id. A workload without that label produces no observation.

The semantic runtime’s Kubernetes access is a Role in `apps`: `get`, `list`, and `watch` on Deployments, Services, and Ingresses. That is not an AWS identity.

Bucket names, the queue URL, and the issuer come from ConfigMap `knowledge-storage` in the environment overlay.
