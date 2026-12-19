# Ingress and DNS

Two ingress classes, one controller. Subnet selection uses the tags the network stack already sets.

```mermaid
flowchart LR
  User["Browser"]
  Op["Operator"]
  PubALB["ALB internet-facing<br/>class alb"]
  IntALB["ALB internal<br/>class alb-internal"]
  App["app.environmentDomain<br/>shell and BFF"]
  Auth["auth.environmentDomain<br/>Keycloak"]
  Graf["grafana.internal.environmentDomain"]

  User --> PubALB
  PubALB --> App
  PubALB --> Auth
  Op --> IntALB
  IntALB --> Graf
```

| Class | Scheme | Subnet tag | Hosts |
| --- | --- | --- | --- |
| `alb` | internet-facing | `kubernetes.io/role/elb` | `app.<environmentDomain>`, `auth.<environmentDomain>` |
| `alb-internal` | internal | `kubernetes.io/role/internal-elb` | `grafana.internal.<environmentDomain>` |

Public Ingress annotations, supplied by the environment values:

```yaml
alb.ingress.kubernetes.io/scheme: internet-facing
alb.ingress.kubernetes.io/target-type: ip
alb.ingress.kubernetes.io/certificate-arn: <from certificateArns>
alb.ingress.kubernetes.io/wafv2-acl-arn: <webAclArn>
alb.ingress.kubernetes.io/ssl-policy: ELBSecurityPolicy-TLS13-1-2-2021-06
alb.ingress.kubernetes.io/listen-ports: '[{"HTTPS":443}]'
alb.ingress.kubernetes.io/ssl-redirect: "443"
```

The internal Grafana ingress uses the same certificate pattern and omits the Web ACL. Add `grafana.internal.<environmentDomain>` to `certificates.hostnames` and publish the ACM validation record in the private zone.

external-dns uses `policy: upsert-only` and zone filters for the public zone and `internal.<environmentDomain>`. Removing an Ingress leaves the record in place until an operator deletes it.

Keycloak is the public broker. Grafana is the operator UI. Product APIs stay on cluster DNS. The shell and the BFF are the only product pods behind `app.<environmentDomain>`, on `/` and `/api`, declared in the environment `products/` path.

IngressClass objects live in `platform/instances/ingress-classes.yaml` and are applied after the load balancer controller chart has installed its CRDs.
