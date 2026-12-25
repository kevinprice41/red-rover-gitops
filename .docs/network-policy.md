# Network policy

VPC CNI network policy has to be enabled on the addon before these objects enforce anything. The environment file `prerequisites/network-policies.yaml` is the review set.

```mermaid
flowchart TB
  Edge["Public-edge subnets"]
  Work["Workload subnets"]
  Apps["apps"]
  Agents["agents"]
  Inf["inference"]
  Data["data"]
  Id["identity"]
  Obs["observability"]
  Know["knowledge"]

  Edge -->|"Keycloak and ingress pods"| Id
  Edge --> Apps
  Work -->|"Grafana"| Obs
  Apps --> Data
  Apps --> Id
  Apps --> Obs
  Apps --> Know
  Agents --> Apps
  Agents --> Inf
  Agents --> Data
  Agents --> Know
  Obs -->|"scrape and query"| Data
  Know --> Data
  Know --> Id
```

| Direction | Rule |
| --- | --- |
| Ingress | Default deny in `apps`, `agents`, `inference`, `data`, `identity`, `observability`, and `knowledge`. |
| Ingress to public pods | Allow the public-edge subnet CIDRs to Keycloak and to pods labeled `red-rover.io/exposure: ingress`. |
| Ingress to Grafana | Allow the workload subnet CIDRs. The internal ALB is placed there. |
| Scrape and OTLP | Allow the `observability` namespace to metrics ports, and allow application namespaces to the gateway on 4317 and 4318. |
| App peers | Shell to BFF. BFF and MCP to the domain Services. Domain and BFF to NATS, Keycloak, the collector, the semantic gateway, and the harness control plane. Agents to MCP, the document hub, LiteLLM, NATS, ClickHouse, the semantic gateway, and other pods in `agents`. |
| Egress | Allow DNS, Pod Identity link-local `169.254.170.23/32`, and TCP 443 to the VPC CIDR for interface endpoints. |
| S3 | Pods labeled `red-rover.io/aws-api: s3` may egress 443 to `0.0.0.0/0`. The route table has no NAT. Loki and Tempo use it for the telemetry bucket. Velero and the ClickHouse server use it for the backup bucket. The export job uses it for the environment bucket. The projector, the runtime, and the gateway use it for the document buckets. |
| Knowledge | The gateway accepts `apps` and `agents` on 8080. The runtime accepts the gateway on 8080. All three accept scrapes from `observability`. They call ClickHouse on 8123 and 9000. The gateway calls Keycloak on 8080. The runtime calls the API server on 443 inside the VPC. |
| Harness | The control plane accepts `apps` on 8080. Session, registry, orchestrator, worker, and eval accept peers in `agents`. All six accept scrapes from `observability`. Session, registry, and eval call ClickHouse on 8123 and 9000. |

The VPC CIDR in the example is a stand-in. Promote the policy with the public-edge and workload subnet CIDRs from the network stack.
