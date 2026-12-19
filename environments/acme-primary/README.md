# Environment `acme-primary`

Tenant overlay for client `acme`, environment `primary`. This directory holds hostnames, account identifiers, bucket names, network policy CIDRs, secret references, and product releases. Platform charts stay under `charts/` and `platform/`.

```text
acme-primary/
├── prerequisites/     storage class, values ConfigMaps, network policy
├── secrets/           ClusterSecretStore and ExternalSecrets
└── products/          product HelmReleases. Empty until the first promotion
```

Replace every `REPLACE_*` value with the CloudFormation outputs for this environment before the first reconcile. The cluster entry is [`clusters/acme-primary/`](../../clusters/acme-primary/).
