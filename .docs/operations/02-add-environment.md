# Add an environment

Use this when CloudFormation has finished the EKS handoff for a new `clientId` and `environmentId`.

## Steps

1. Copy the templates.

```sh
cp -R clusters/_template clusters/<client>-<environment>
cp -R environments/_template environments/<client>-<environment>
```

2. Replace every `<client>`, `<environment>`, `<environmentDomain>`, and `REPLACE_*` value with the deployment record and the CloudFormation outputs.

3. Point `clusters/<client>-<environment>/flux-system/kustomizations.yaml` at `./environments/<client>-<environment>/...` if the copy still contains the template path.

4. Set the GitHub status Provider address if this cluster reports to a different repository URL.

5. Add a `CODEOWNERS` line for `environments/<client>-<environment>/products/`.

6. Open a pull request. After merge, bootstrap that cluster with [01-bootstrap-flux.md](01-bootstrap-flux.md), using the new cluster path.

## Optional waves

- Leave `identity` in the cluster Kustomizations when the record lists identity.
- Leave `bedrock` when the record lists bedrock.
- Add `private-ca` only when `certificates.privateCa` is true.

## Do not

- Copy platform charts into the environment directory.
- Put secret values in Git.
- Point two clusters at the same environment overlay.
