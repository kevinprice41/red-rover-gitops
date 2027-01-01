# Keycloak admin setup

Use this after Flux has installed the tenant overlay and Keycloak is reachable on the auth host.

Tenant Acme example:

| Field | Value |
| --- | --- |
| Auth host | https://auth.primary.acme.platform.example |
| Console | https://auth.primary.acme.platform.example/admin |
| Realm | `red-rover` |
| Admin Secret | `keycloak-admin` in namespace `identity` |

Read the Keycloak admin login from the cluster:

```sh
kubectl -n identity get secret keycloak-admin -o jsonpath='{.data.username}' | base64 -d
echo
kubectl -n identity get secret keycloak-admin -o jsonpath='{.data.password}' | base64 -d
echo
```

Those values come from Secrets Manager path `/red-rover/acme/primary/identity/keycloak-admin`. Realm import contains no users.

## 1. Sign in to the Keycloak admin console

Open the admin console on the auth host and sign in with the `keycloak-admin` username and password. Select realm `red-rover`.

## 2. Set the `foundation-admin` client secret and service-account roles

1. Open Clients → `foundation-admin`.
2. Open the Credentials tab.
3. Copy or regenerate the client secret.
4. Write that value to Secret `foundation-admin` in namespace `foundations`, key `client_secret`. On the tenant this may be a Secrets Manager path projected by External Secrets, or a hand-applied Secret after setup.
5. Open the Service account roles tab.
6. Assign client roles from `realm-management`: `manage-users`, `view-users`, and `query-users`.
7. Restart Deployment `foundation`.

## 3. Create the first Red Rover admin user

1. Open Users → Add user.
2. Set ID to `user-187` if the console allows it. That id matches RBAC `bootstrapAdmins`. If the console assigns a UUID, copy that id.
3. Username: `rr-admin`.
4. Enable the user.
5. Attributes: add `environment` = `acme-primary`.
6. Set a password. Temporary may stay off for this first admin.

## 4. Create the matching RBAC operator row

Password-grant a token for `rr-admin` against client `foundation`, then `PUT` RBAC `/v1/users` with `sub` equal to the Keycloak user id, groups `GRP-foundation-operator`, and roles `ROL-operator`. Use the in-cluster RBAC URL from a foundations debug pod, or the tenant path that can reach `rbac.foundations.svc:8080`.

The first PUT succeeds while RBAC has no admin user and the caller subject is in `RBAC_BOOTSTRAP_ADMINS`. After this row exists, later users are created in the foundation UI.

## 5. Sign in to the foundation application

Open https://foundation.internal.primary.acme.platform.example and sign in as `rr-admin`. Open Users and add Acme users. Each created user receives a temporary password and must change it at first login.

## What this setup does not do

Client applications call document-hub, semantic-gateway, and harness on those services’ own interfaces. They do not use the foundation admin UI. This manual creates the confidential client secret and the first Red Rover admin only.
