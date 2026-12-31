# Red Rover GitOps

This repository is the official desired state for a tenant EKS cluster. Flux reconciles it. CloudFormation in [red-rover-platform](https://github.com/kevinprice41/red-rover-platform) stops at the Flux handoff.

Start at [`.docs/README.md`](.docs/README.md). Current-state documentation is [`.docs/implementation/`](.docs/implementation/README.md).

```text
clusters/                 Flux entry for each cluster
environments/             Hostnames, ARNs, secrets references, products
platform/                 Shared waves: namespaces, controllers, instances
charts/                   Chart wrappers. Release CI is the intended vendor step
versions.yaml             Chart and image catalog
.docs/implementation/     Current state
```

The example cluster is `acme-primary`. Copy `clusters/_template/` and `environments/_template/` to add another environment.
