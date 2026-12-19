# Identity and inference

```mermaid
flowchart LR
  User["User"]
  ALB["Public ALB"]
  KC["Keycloak<br/>auth.environmentDomain"]
  PG["keycloak-db<br/>CloudNativePG"]
  Graf["Grafana"]
  Apps["Product pods"]
  LLM["LiteLLM<br/>model-gateway"]
  BR["Bedrock endpoints"]

  User --> ALB --> KC
  KC --> PG
  Graf -->|"OAuth"| KC
  Apps -->|"OIDC"| KC
  Apps -->|"no bedrock:InvokeModel"| LLM
  LLM --> BR
```

## Keycloak

Keycloak runs `start` with `KC_PROXY_HEADERS=xforwarded` and `KC_HTTP_ENABLED=true`. TLS terminates at the ALB. The JDBC URL points at `keycloak-db-rw.identity.svc`. Realm `red-rover` and the upstream provider (`entra`, `okta`, `auth0`, or `google` from the deployment record) are imported from a reviewed realm file. Client secrets stay in Secrets Manager under `/red-rover/<clientId>/<environmentId>/identity/`.

The Keycloak database is one CloudNativePG instance in the review profile. Two instances across two Availability Zones do not survive loss of either zone. A later profile either adds a third zone or moves this database to a managed engine. Velero snapshots the volume. A consistent copy for a busy realm is a `pg_dump` from the operator's backup command, rehearsed before the first tenant.

Grafana signs in through the same realm. Anonymous access is off. The Grafana OAuth client secret is projected by External Secrets.

## LiteLLM

LiteLLM is the Bedrock gateway process. It uses service account `model-gateway` in namespace `inference` and the role the Bedrock stack creates. Product pods call the gateway. They have no `bedrock:InvokeModel`. The gateway invokes the application inference profile ARNs and sends the guardrail ARN and published version. It emits a usage log with `red-rover.record=audit`: model id, token counts, latency, throttle, client, and product. Prompts and completions stay out of that log and out of Loki.

The `bedrock` wave depends on `environment-secrets` so the master key exists before the process starts. Model ids come from the environment ConfigMap `litellm-values`.
