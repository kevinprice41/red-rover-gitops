# Retire a platform component

Platform waves do not prune. Removal is a reviewed sequence.

## Steps

1. Confirm Velero has a current backup.
2. Open a pull request that deletes the HelmRelease or instance manifest.
3. After merge, explicitly prune that object.
4. Leave PersistentVolumeClaims, buckets, and CRDs until a separate reviewed delete.

Reverting the Git revision restores the desired manifests. It does not roll back retained volume data.
