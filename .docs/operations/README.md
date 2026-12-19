# Operations

Run these in order for a new cluster. Later promotions skip bootstrap.

| Step | Runbook | Result |
| --- | --- | --- |
| 1 | [Bootstrap Flux](01-bootstrap-flux.md) | Flux is installed and the waves are reconciling |
| 2 | [Add an environment](02-add-environment.md) | A new cluster and overlay exist in this repository |
| 3 | [Promote the platform](03-promote-platform.md) | Charts are vendored, images are mirrored, the tag is published |
| 4 | [Promote a product](04-promote-product.md) | A digest is pinned under `environments/<id>/products/` |
| 5 | [Roll back](05-rollback.md) | Git is reverted and Flux applies the previous desired state |
| 6 | [Retire a component](06-retire-component.md) | A platform object is removed after a backup |

Platform install through EKS stays in [red-rover-platform](https://github.com/kevinprice41/red-rover-platform). This repository starts at the Flux handoff.
