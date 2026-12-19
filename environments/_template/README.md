# Environment template

Copy this directory to `environments/<client>-<environment>/` and replace every placeholder.

| Placeholder | Source |
| --- | --- |
| `<client>` | Deployment record `clientId` |
| `<environment>` | Deployment record `environmentId` |
| `<environmentDomain>` | Deployment record `environmentDomain` |
| `REPLACE_*` | CloudFormation outputs for that environment |

Keep product promotions under `products/`. Do not vendor platform charts here.
