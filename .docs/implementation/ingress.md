# Ingress and DNS

Two Ingress classes, one controller. Subnet selection uses tags the network stack already sets.

```mermaid
flowchart LR
  User["Browser"]
  Op["Operator"]
  PubALB["ALB internet-facing class alb"]
  IntALB["ALB internal class alb-internal"]
  Auth["auth.primary.acme.platform.example"]
  Graf["grafana.internal.primary.acme.platform.example"]

  User --> PubALB
  PubALB --> Auth
  Op --> IntALB
  IntALB --> Graf
```

## Classes

Source: `platform/instances/ingress-classes.yaml`. Applied in the `instances` wave, after the load balancer controller chart has installed its CRDs.

| Object | Name | Scheme | IP type | Group | Subnet tag |
| --- | --- | --- | --- | --- | --- |
| IngressClassParams | `alb` | `internet-facing` | `ipv4` | `red-rover-public` | `kubernetes.io/role/elb: "1"` |
| IngressClass | `alb` | controller `ingress.k8s.aws/alb` | | | default class annotation `true` |
| IngressClassParams | `alb-internal` | `internal` | `ipv4` | `red-rover-internal` | `kubernetes.io/role/internal-elb: "1"` |
| IngressClass | `alb-internal` | controller `ingress.k8s.aws/alb` | | | |

The load balancer controller chart sets `createIngressClassResource: false` and `ingressClassParams.create: false`, so these objects are the only classes.

## Load balancer controller overlay

`environments/acme-primary/prerequisites/values/aws-load-balancer-controller.yaml`:

| Key | Current value |
| --- | --- |
| `clusterName` | `red-rover-acme-primary` |
| `region` | `us-east-1` |
| `vpcId` | `REPLACE_WITH_VPC_ID` |

Chart values set replica count 2, ServiceAccount `aws-load-balancer-controller`, target type `ip`, Shield off, WAF and WAFv2 on, node selector `workload: system`.

## Current hosts

| Host | Class | Source |
| --- | --- | --- |
| `auth.primary.acme.platform.example` | `alb` | `environments/acme-primary/prerequisites/values/keycloak.yaml` |
| `grafana.internal.primary.acme.platform.example` | `alb-internal` | `environments/acme-primary/prerequisites/values/monitoring.yaml` |
| `foundation.internal.primary.acme.platform.example` | `alb-internal` | `platform/foundation/foundation.yaml` |

Keycloak Ingress annotations:

```yaml
alb.ingress.kubernetes.io/scheme: internet-facing
alb.ingress.kubernetes.io/target-type: ip
alb.ingress.kubernetes.io/group.name: red-rover-public
alb.ingress.kubernetes.io/certificate-arn: REPLACE_WITH_AUTH_CERTIFICATE_ARN
alb.ingress.kubernetes.io/wafv2-acl-arn: REPLACE_WITH_WEB_ACL_ARN
alb.ingress.kubernetes.io/ssl-policy: ELBSecurityPolicy-TLS13-1-2-2021-06
alb.ingress.kubernetes.io/listen-ports: '[{"HTTPS":443}]'
alb.ingress.kubernetes.io/ssl-redirect: "443"
```

Grafana Ingress uses class `alb-internal`, scheme `internal`, group `red-rover-internal`, certificate `REPLACE_WITH_GRAFANA_CERTIFICATE_ARN`, the same TLS 1.3 policy, HTTPS 443, and SSL redirect. Grafana has no Web ACL annotation.

Foundation Ingress uses class `alb-internal`, scheme `internal`, group `red-rover-internal`, certificate `REPLACE_WITH_FOUNDATION_CERTIFICATE_ARN`, the same TLS 1.3 policy, HTTPS 443, and SSL redirect. Foundation has no Web ACL annotation.

Chart `keycloak` values set `ingress.enabled: false`. The environment overlay turns Ingress on. Chart `monitoring` values also set Grafana Ingress disabled. The overlay turns it on.

## DNS

`external-dns` chart values: provider AWS, `policy: upsert-only`, `registry: txt`, sources `ingress`, ServiceAccount `external-dns`, node selector `workload: system`.

`acme-primary` overlay:

| Key | Current value |
| --- | --- |
| `txtOwnerId` | `red-rover-acme-primary` |
| `domainFilters` | `primary.acme.platform.example`, `internal.primary.acme.platform.example` |
| `zoneIdFilters` | `REPLACE_WITH_PUBLIC_ZONE_ID`, `REPLACE_WITH_PRIVATE_ZONE_ID` |

`upsert-only` leaves a record in place when an Ingress is removed.

No product Ingress is applied. `products/kustomization.yaml` is empty. The storefront example does not include an Ingress object.

## Private CA

`platform/private-ca/` can install cert-manager and aws-privateca-issuer. The issuer overlay currently holds `REPLACE_WITH_SUBORDINATE_CA_ARN`. `acme-primary` does not attach that wave. Public and Grafana TLS currently terminate on the ALB with ACM certificate ARNs that are still placeholders.
