# Knowledge

Namespace `foundations` runs `projector`, `semantic-runtime`, and `semantic-gateway`. All three use image `red-rover/graph:pin-at-release`. The process argument selects the role. Each Deployment has one replica. None of these pods take a persistent volume.

Comment in `platform/instances/knowledge.yaml`: the projector is the only writer that moves `current.json`, so it stays at one replica. The runtime hydrates from ClickHouse and clears its scratch directory after each job. The gateway is the read path.

```mermaid
flowchart LR
  Docs["Document buckets"]
  Q["SQS change queue"]
  Proj["projector"]
  Loom["ClickHouse loom"]
  Rt["semantic-runtime"]
  Know["ClickHouse knowledge"]
  GW["semantic-gateway"]
  Callers["foundations callers"]
  KC["Keycloak JWKS"]
  RBAC["rbac.foundations.svc:8080"]

  Docs --> Q --> Proj
  Proj --> Loom
  Loom --> Rt
  Rt --> Know
  Callers --> GW
  GW --> Rt
  GW -->|"JWKS"| KC
  GW --> RBAC
```

## ServiceAccounts and RBAC

| ServiceAccount | automount token | AWS Pod Identity from CloudFormation |
| --- | --- | --- |
| `projector` | false | `RedRoverKnowledgeProjector-<client>-<environment>` |
| `semantic-runtime` | default true | `RedRoverKnowledgeRuntime-<client>-<environment>` |
| `semantic-gateway` | false | `RedRoverKnowledgeGateway-<client>-<environment>` |

Role `knowledge-runtime-observe` in namespace `acme` can get, list, and watch Deployments, Services, and Ingresses. RoleBinding `knowledge-runtime-observe` binds that Role to ServiceAccount `semantic-runtime` in namespace `foundations`. That Role is Kubernetes RBAC. Runtime env sets `OBSERVE_CLUSTER=true`. `OBSERVE_NAMESPACE` is unset, so the process default remains `apps`.

## Shared pod shape

All three Deployments:

- node selector `workload: app`
- run as user and group 65534, non-root, RuntimeDefault seccomp
- drop all capabilities, no privilege escalation, read-only root filesystem
- mount emptyDir `/tmp`
- listen on container port 8080 named `http`
- readiness `/readyz` every 10s, failure threshold 30
- liveness `/healthz`
- labels `app.kubernetes.io/part-of: knowledge` and `red-rover.io/aws-api: s3`
- ClusterIP Service on port 8080

| Process | Component label | Requests | Extra volume |
| --- | --- | --- | --- |
| projector | `knowledge-projector` | 200m CPU, 512Mi | none |
| semantic-runtime | `knowledge-runtime` | 500m CPU, 1Gi | emptyDir `/var/lib/oxigraph` sizeLimit 2Gi |
| semantic-gateway | `knowledge-gateway` | 200m CPU, 512Mi | none |

## Environment

Every process sets `STORE_BACKEND=clickhouse`. Projector and semantic runtime set `REQUIRE_AUTH=false`. Semantic gateway sets `REQUIRE_AUTH=true`. Remaining values come from ConfigMap `knowledge-storage` in namespace `foundations`:

| Env | ConfigMap key | `acme-primary` value |
| --- | --- | --- |
| `FOUNDATION_BUCKET` | `foundationBucket` | `REPLACE_WITH_FOUNDATION_DOCS_BUCKET` |
| `PRODUCT_BUCKET` | `productBucket` | `REPLACE_WITH_PRODUCT_DOCS_BUCKET` |
| `PROJECTIONS_PREFIX` | `projectionsPrefix` | `documentation/projections/` |
| `QUEUE_URL` | `queueUrl` | `https://sqs.us-east-1.amazonaws.com/REPLACE_ACCOUNT/red-rover-knowledge-acme-primary` |
| `CLICKHOUSE_HOST` | `clickhouseHost` | `clickhouse-data.data.svc.cluster.local` |
| `ISSUER_URL` | `issuerUrl` | `https://auth.primary.acme.platform.example/realms/red-rover` |
| `JWKS_URL` | `jwksUrl` | `http://keycloak.identity.svc:8080/realms/red-rover/protocol/openid-connect/certs` |
| `RBAC_URL` | `rbacUrl` | `http://rbac.foundations.svc:8080` |
| `EMBEDDING_MODEL` | `embeddingModel` | `pin-at-release` |
| `ENVIRONMENT_ID` | `environmentId` | `acme-primary` |
| `CLIENT_ID` | `clientId` | `acme` |

ConfigMap comment: when the environment still uses one design-assets bucket, set both bucket fields to that name.

Projector and semantic runtime read `ISSUER_URL`. They do not set `JWKS_URL` or `RBAC_URL`. Semantic gateway reads `ISSUER_URL`, `JWKS_URL`, and `RBAC_URL`.

| Process | ClickHouse user | `REQUIRE_AUTH` | Extra env |
| --- | --- | --- | --- |
| projector | `loom_writer` | `false` | none |
| semantic-runtime | `knowledge_writer` | `false` | `SCRATCH_DIR=/var/lib/oxigraph`, `HYDRATION_MAX_TRIPLES=200000`, `RECONCILE_INTERVAL=1m`, `OBSERVE_CLUSTER=true` |
| semantic-gateway | `knowledge_reader` | `true` | `RUNTIME_URL=http://semantic-runtime.foundations.svc:8080`, `JWKS_URL`, `RBAC_URL` |

Passwords come from Secret `clickhouse-users` projected into namespace `foundations`.

## Schema and health

The `instances` wave applies the migrate Job and these Deployments together. The wave health-checks Job `clickhouse-migrate` and all three Deployments. The manifests do not set a Deployment `dependsOn` the Job.

Alert `KnowledgeHydrationBound` fires when `knowledge_hydration_bound_total` increases.

PodMonitor `knowledge` scrapes `/metrics` on port `http` for pods labeled `app.kubernetes.io/part-of: knowledge`.

## Network

Namespace `foundations` default-denies Ingress and Egress.

`allow-dns-identity-and-vpc` allows DNS, Pod Identity, TCP 443 to `10.64.0.0/16`, ClickHouse 8123 and 9000, identity 8080, and intra-namespace ports.

`allow-s3` allows TCP 443 to `0.0.0.0/0` on pods labeled `red-rover.io/aws-api: s3`.

`allow-gateway-ingress` admits TCP 8080 from `acme`, from other foundations pods, and from `observability`, and allows the gateway to call the runtime and Keycloak on 8080.

`allow-runtime-from-gateway` admits TCP 8080 from the gateway and from `observability`.

`allow-scrape` admits TCP 8080 from `observability` to pods labeled `app.kubernetes.io/part-of: knowledge`.

Projector has no dedicated Ingress policy. Client namespace `acme` reaches document-hub, semantic-gateway, harness control, and rbac. The storefront example sets `knowledgeGateway: http://semantic-gateway.foundations.svc:8080`. Harness control, worker, and eval set `GATEWAY_URL` to `http://semantic-gateway.foundations.svc:8080`. Gateway `RBAC_URL` is `http://rbac.foundations.svc:8080`.

## Versions

`versions.yaml` lists image `red-rover/graph` with contents: projector, semantic runtime, and semantic gateway. The process argument selects the role. Argument rebuild walks the document buckets while the projector Deployment is scaled to zero. Version is `pin-at-release`.
