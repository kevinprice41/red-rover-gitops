# Cluster `acme-primary`

Flux entry for client `acme`, environment `primary`. The private runner applies the files in `flux-system/` at bootstrap. The wave Kustomizations then reconcile `platform/` and `environments/acme-primary/` from `main`. No current wave path is `./clusters/acme-primary`.

| File | When it is applied |
| --- | --- |
| `flux-system/system-node-patch.yaml` | During bootstrap, after `flux install` |
| `flux-system/platform-helm-service-account.yaml` | During bootstrap, with the sync |
| `flux-system/git-repository.yaml` | During bootstrap |
| `flux-system/kustomizations.yaml` | During bootstrap |
| `flux-system/github-status.yaml` | After External Secrets is Ready and the status token exists |

The environment overlay this cluster reads is [`environments/acme-primary/`](../../environments/acme-primary/).

Bootstrap steps are in [`.docs/implementation/flows.md`](../../.docs/implementation/flows.md).
