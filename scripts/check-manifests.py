#!/usr/bin/env python3
"""Parse every YAML document in the GitOps tree and reject Darkfield leftovers."""

from __future__ import annotations

import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    yaml = None

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {".git", ".venv", "__pycache__"}
TEXT_SUFFIXES = {".yaml", ".yml", ".md"}

REALM_CLIENTS = (
    "document-hub",
    "semantic-gateway",
    "agent-harness",
    "rbac",
    "grafana",
    "foundation",
    "foundation-admin",
)
JWKS_URL = "http://keycloak.identity.svc:8080/realms/red-rover/protocol/openid-connect/certs"
RBAC_URL = "http://rbac.foundations.svc:8080"
NETWORK_POLICIES = (
    "environments/acme-primary/prerequisites/network-policies.yaml",
    "environments/_template/prerequisites/network-policies.yaml",
)


def iter_files() -> list[Path]:
    files: list[Path] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix in TEXT_SUFFIXES or path.name in {"CODEOWNERS", ".gitignore"}:
            files.append(path)
    return files


def load_yaml_docs(path: Path) -> list[object]:
    if yaml is None:
        return []
    return [doc for doc in yaml.safe_load_all(path.read_text()) if doc is not None]


def require(errors: list[str], condition: bool, message: str) -> None:
    if not condition:
        errors.append(message)


def policy_block(text: str, name: str) -> str:
    marker = f"name: {name}"
    if marker not in text:
        return ""
    return text.split(marker, 1)[1].split("---")[0]


def check_client_traffic(errors: list[str], rel: str, text: str) -> None:
    require(errors, "allow-rbac-ingress" in text, f"{rel}: rbac ingress policy missing")
    require(errors, "allow-rbac-egress" in text, f"{rel}: rbac egress policy missing")
    require(errors, "app.kubernetes.io/name: rbac" in text, f"{rel}: rbac pod selector missing")
    require(errors, "allow-foundation-ingress" in text, f"{rel}: foundation ingress policy missing")
    require(errors, "allow-harness-control-ingress" in text, f"{rel}: harness control ingress policy missing")

    hub = policy_block(text, "allow-interface-ingress")
    require(errors, "port: 4177" in hub, f"{rel}: acme must reach document-hub on 4177")
    require(errors, "kubernetes.io/metadata.name: acme" in hub or "kubernetes.io/metadata.name: <clientId>" in hub, f"{rel}: document-hub must admit the client namespace")

    gateway = policy_block(text, "allow-gateway-ingress")
    require(errors, "kubernetes.io/metadata.name: acme" in gateway or "kubernetes.io/metadata.name: <clientId>" in gateway, f"{rel}: semantic-gateway must admit the client namespace")

    harness = policy_block(text, "allow-harness-control-ingress")
    require(errors, "app.kubernetes.io/name: harness" in text, f"{rel}: harness control selector missing")
    require(errors, "kubernetes.io/metadata.name: acme" in harness or "kubernetes.io/metadata.name: <clientId>" in harness, f"{rel}: harness control must admit the client namespace")

    foundation = policy_block(text, "allow-foundation-ingress")
    require(errors, "kubernetes.io/metadata.name: acme" not in foundation, f"{rel}: acme must stay blocked from foundation admin pods")
    require(errors, "kubernetes.io/metadata.name: <clientId>" not in foundation, f"{rel}: client namespace must stay blocked from foundation admin pods")

    client_section = policy_block(text, "allow-app-peers")
    require(errors, "semantic-gateway" in client_section, f"{rel}: client egress must reach semantic-gateway")
    require(errors, "app.kubernetes.io/name: harness" in client_section, f"{rel}: client egress must reach harness control")
    require(errors, "app.kubernetes.io/name: document-hub" in client_section, f"{rel}: client egress must reach document-hub")
    require(errors, "port: 4177" in client_section, f"{rel}: client egress to document-hub must use 4177")
    require(errors, "app.kubernetes.io/name: foundation" not in client_section, f"{rel}: client egress must stay blocked from foundation admin")
    require(errors, "app.kubernetes.io/name: projector" not in client_section, f"{rel}: client egress must stay blocked from projector")
    require(errors, "app.kubernetes.io/name: semantic-runtime" not in client_section, f"{rel}: client egress must stay blocked from runtime")
    require(errors, "app.kubernetes.io/name: litellm" not in client_section, f"{rel}: client egress must stay blocked from LiteLLM")

    identity = policy_block(text, "allow-identity-clients")
    require(errors, "cidr:" not in identity, f"{rel}: identity clients must not admit a VPC CIDR")
    require(errors, "kubernetes.io/metadata.name: foundations" in identity, f"{rel}: identity clients must admit foundations")
    require(errors, "kubernetes.io/metadata.name: observability" in identity, f"{rel}: identity clients must admit observability")
    require(errors, "kubernetes.io/metadata.name: acme" not in identity, f"{rel}: acme must stay blocked from Keycloak")
    require(errors, "kubernetes.io/metadata.name: <clientId>" not in identity, f"{rel}: client namespace must stay blocked from Keycloak")


def check_auth_contract(errors: list[str]) -> None:
    versions = (ROOT / "versions.yaml").read_text()
    require(errors, "keycloak:" in versions, "versions.yaml: Keycloak chart missing")
    keycloak_values = (ROOT / "charts/keycloak/values.yaml").read_text()
    require(errors, "26.8.4" in keycloak_values, "charts/keycloak/values.yaml: Keycloak is not pinned to 26.8.4")
    require(errors, "httpPort: 8080" in keycloak_values, "charts/keycloak/values.yaml: Keycloak Service port must stay 8080")

    keycloak_path = ROOT / "platform/identity/keycloak.yaml"
    require(errors, keycloak_path.is_file(), "platform/identity/keycloak.yaml: missing")
    if keycloak_path.is_file() and yaml is not None:
        docs = load_yaml_docs(keycloak_path)
        helm = next((doc for doc in docs if isinstance(doc, dict) and doc.get("kind") == "HelmRelease"), None)
        require(errors, helm is not None, "platform/identity/keycloak.yaml: HelmRelease missing")
        if helm is not None:
            target = helm.get("spec", {}).get("targetNamespace")
            require(errors, target == "identity", "platform/identity/keycloak.yaml: targetNamespace must stay identity")

    realm_path = ROOT / "platform/identity/realm-red-rover.yaml"
    require(errors, realm_path.is_file(), "platform/identity/realm-red-rover.yaml: missing realm document")
    if realm_path.is_file():
        realm_text = realm_path.read_text()
        require(errors, "red-rover" in realm_text, "platform/identity/realm-red-rover.yaml: realm red-rover missing")
        for client in REALM_CLIENTS:
            require(errors, client in realm_text, f"platform/identity/realm-red-rover.yaml: missing client {client}")
        require(errors, '"users": []' in realm_text, "platform/identity/realm-red-rover.yaml: realm must not import users")
        require(errors, "environment" in realm_text, "platform/identity/realm-red-rover.yaml: environment mapper missing")

    identity_kustomization = (ROOT / "platform/identity/kustomization.yaml").read_text()
    require(
        errors,
        "realm-red-rover.yaml" in identity_kustomization,
        "platform/identity/kustomization.yaml: realm document is not included",
    )
    require(
        errors,
        "keycloak-service.yaml" in identity_kustomization,
        "platform/identity/kustomization.yaml: contract Service keycloak is not included",
    )

    rbac_path = ROOT / "platform/instances/rbac.yaml"
    require(errors, rbac_path.is_file(), "platform/instances/rbac.yaml: missing rbac manifests")
    if rbac_path.is_file():
        rbac_text = rbac_path.read_text()
        require(errors, "namespace: foundations" in rbac_text, "platform/instances/rbac.yaml: rbac must deploy to foundations")
        require(errors, "JWKS_URL" in rbac_text, "platform/instances/rbac.yaml: JWKS_URL missing")
        require(errors, "CLICKHOUSE_HOST" in rbac_text, "platform/instances/rbac.yaml: ClickHouse host missing")
        require(errors, JWKS_URL in rbac_text, "platform/instances/rbac.yaml: jwksUrl missing")
        require(errors, "kind: ServiceAccount" in rbac_text, "platform/instances/rbac.yaml: ServiceAccount missing")
        require(errors, "kind: Deployment" in rbac_text, "platform/instances/rbac.yaml: Deployment missing")
        require(errors, "kind: Service" in rbac_text, "platform/instances/rbac.yaml: Service missing")
        require(errors, "kind: ConfigMap" in rbac_text, "platform/instances/rbac.yaml: ConfigMap missing")

    instances_kustomization = (ROOT / "platform/instances/kustomization.yaml").read_text()
    require(errors, "rbac.yaml" in instances_kustomization, "platform/instances/kustomization.yaml: rbac.yaml is not included")
    require(errors, "hub.yaml" in instances_kustomization, "platform/instances/kustomization.yaml: hub.yaml is not included")
    require(errors, "interface.yaml" not in instances_kustomization, "platform/instances/kustomization.yaml: interface.yaml must stay retired")
    require(errors, not (ROOT / "platform/instances/interface.yaml").exists(), "platform/instances/interface.yaml: Service interface must stay retired")

    hub = (ROOT / "platform/instances/hub.yaml").read_text()
    require(errors, "name: document-hub" in hub, "platform/instances/hub.yaml: document-hub missing")
    require(errors, "kind: Deployment" in hub, "platform/instances/hub.yaml: Deployment missing")
    require(errors, "port: 4177" in hub, "platform/instances/hub.yaml: Service port 4177 missing")
    require(errors, "namespace: foundations" in hub, "platform/instances/hub.yaml: document-hub must deploy to foundations")

    require(errors, not (ROOT / "platform/instances/foundation.yaml").exists(), "platform/instances/foundation.yaml: foundation belongs in platform/foundation")
    foundation = (ROOT / "platform/foundation/foundation.yaml").read_text()
    require(errors, "name: foundation" in foundation, "platform/foundation/foundation.yaml: foundation missing")
    require(errors, "kind: Deployment" in foundation, "platform/foundation/foundation.yaml: Deployment missing")
    require(errors, "foundation.internal.primary.acme.platform.example" in foundation, "platform/foundation/foundation.yaml: tenant Ingress host missing")
    require(errors, "REPLACE_WITH_FOUNDATION_CERTIFICATE_ARN" in foundation, "platform/foundation/foundation.yaml: certificate placeholder missing")

    foundation_wave = (ROOT / "platform/foundation/kustomization.yaml").read_text()
    require(errors, "foundation.yaml" in foundation_wave, "platform/foundation/kustomization.yaml: foundation instance missing")

    knowledge = (ROOT / "platform/instances/knowledge.yaml").read_text()
    require(errors, "JWKS_URL" in knowledge, "platform/instances/knowledge.yaml: JWKS_URL missing")
    require(errors, "RBAC_URL" in knowledge, "platform/instances/knowledge.yaml: RBAC_URL missing")

    harness = (ROOT / "platform/instances/harness.yaml").read_text()
    require(errors, harness.count("JWKS_URL") >= 6, "platform/instances/harness.yaml: JWKS_URL missing on a harness process")
    require(errors, harness.count("RBAC_URL") >= 6, "platform/instances/harness.yaml: RBAC_URL missing on a harness process")
    require(errors, harness.count("REQUIRE_AUTH") >= 6, "platform/instances/harness.yaml: REQUIRE_AUTH missing on a harness process")

    for rel in (
        "environments/acme-primary/prerequisites/knowledge-storage-config.yaml",
        "environments/_template/prerequisites/knowledge-storage-config.yaml",
        "environments/acme-primary/prerequisites/harness-config.yaml",
        "environments/_template/prerequisites/harness-config.yaml",
    ):
        text = (ROOT / rel).read_text()
        require(errors, "jwksUrl:" in text, f"{rel}: jwksUrl missing")
        require(errors, "rbacUrl:" in text, f"{rel}: rbacUrl missing")
        require(errors, JWKS_URL in text, f"{rel}: JWKS URL value missing")
        require(errors, RBAC_URL in text, f"{rel}: RBAC URL value missing")
        require(errors, "REPLACE_WITH_ENVIRONMENT_DOMAIN" not in text, f"{rel}: issuer still uses REPLACE_WITH_ENVIRONMENT_DOMAIN")

    acme_knowledge = (ROOT / "environments/acme-primary/prerequisites/knowledge-storage-config.yaml").read_text()
    require(
        errors,
        "https://auth.primary.acme.platform.example/realms/red-rover" in acme_knowledge,
        "environments/acme-primary/prerequisites/knowledge-storage-config.yaml: issuerUrl missing",
    )

    migrate_files = list((ROOT / "platform/instances/clickhouse/migrations").glob("*.sql"))
    migrate_text = "\n".join(path.read_text() for path in migrate_files)
    require(errors, "CREATE DATABASE IF NOT EXISTS rbac" in migrate_text, "clickhouse migrations: database rbac missing")
    require(errors, "rbac_writer" in migrate_text, "clickhouse migrations: rbac_writer grants missing")
    require(errors, "GRP-product-a-discovery" in migrate_text, "clickhouse migrations: discovery group seed missing")
    require(errors, "INSERT INTO rbac.users" not in migrate_text, "clickhouse migrations: user seed rows must stay empty")

    clickhouse = (ROOT / "platform/instances/clickhouse.yaml").read_text()
    require(errors, "rbac_writer/k8s_secret_password" in clickhouse, "platform/instances/clickhouse.yaml: rbac_writer missing")
    require(errors, "rbac_reader/k8s_secret_password" in clickhouse, "platform/instances/clickhouse.yaml: rbac_reader missing")

    for rel in NETWORK_POLICIES:
        check_client_traffic(errors, rel, (ROOT / rel).read_text())

    backup = (ROOT / "platform/instances/clickhouse-backup.yaml").read_text()
    require(errors, "'rbac'" in backup, "platform/instances/clickhouse-backup.yaml: rbac database missing from backup list")

    for rel in (
        "clusters/acme-primary/flux-system/kustomizations.yaml",
        "clusters/_template/flux-system/kustomizations.yaml",
    ):
        text = (ROOT / rel).read_text()
        require(errors, "name: foundation" in text, f"{rel}: foundation wave missing")
        require(errors, "name: identity" in text, f"{rel}: identity wave missing")

    require(errors, not (ROOT / "clusters/acme-local").exists(), "clusters/acme-local: GitOps must not keep a laptop cluster overlay")
    require(errors, not (ROOT / "environments/acme-local").exists(), "environments/acme-local: GitOps must not keep a laptop environment overlay")
    require(errors, not (ROOT / "platform/instances-local").exists(), "platform/instances-local: GitOps must not keep laptop instance copies")
    require(errors, not (ROOT / "platform/foundation-local").exists(), "platform/foundation-local: GitOps must not keep laptop foundation copies")
    require(errors, not (ROOT / "platform/services-local").exists(), "platform/services-local: GitOps must not keep laptop service copies")

    for rel in (
        "environments/acme-primary/products/examples/storefront-release.yaml",
        "environments/_template/products/examples/storefront-release.yaml",
    ):
        text = (ROOT / rel).read_text()
        require(errors, "http://semantic-gateway.foundations.svc:8080" in text, f"{rel}: knowledgeGateway must name semantic-gateway")
        require(errors, "interface.foundations.svc" not in text, f"{rel}: retired interface URL remains")


def main() -> int:
    errors: list[str] = []
    for path in iter_files():
        text = path.read_text()
        rel = path.relative_to(ROOT)
        if path.name != "check-manifests.py" and "darkfield" in text.lower():
            errors.append(f"{rel}: leftover Darkfield name")
        if path.suffix not in {".yaml", ".yml"}:
            continue
        if yaml is None:
            continue
        if "charts" in path.parts:
            continue
        if "{{" in text:
            continue
        try:
            list(yaml.safe_load_all(text))
        except yaml.YAMLError as exc:
            errors.append(f"{rel}: {exc}")
    check_auth_contract(errors)
    if errors:
        print("\n".join(errors))
        return 1
    print(f"checked {len(iter_files())} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
