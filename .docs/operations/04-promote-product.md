# Promote a product

The product repository builds the image. This repository records the digest. Flux applies the merge.

## Before the first product

Confirm a metric, a log, a trace, and a ClickHouse row are queryable on the cluster.

## Steps

1. In the product repository, test, build `linux/arm64`, scan, and push to `red-rover/<client>/<environment>/app`.
2. Vendor the product chart into `environments/<id>/products/<service>/chart`.
3. Write the HelmRelease, ServiceAccount, ExternalSecret, and ServiceMonitor. Pin the image digest. Do not write a Kubernetes Secret.
4. Add any network-policy peer the review allow-list does not already name.
5. List the new path in `environments/<id>/products/kustomization.yaml`.
6. Open a pull request. Product owners review `products/`.
7. After merge, wait for the `products` wave. Flux status returns to the promotion check.

The example shape is `environments/acme-primary/products/examples/`. That example is not applied until it is copied to `products/{productId}/` and listed in the kustomization.

## A service that calls AWS

Ask CloudFormation for a Pod Identity association on that service account in namespace `apps` before the pod starts. The promotion pull request does not create the association.
