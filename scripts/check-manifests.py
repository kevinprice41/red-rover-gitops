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
)
JWKS_URL = "http://keycloak.identity.svc:8080/realms/red-rover/protocol/openid-connect/certs"
RBAC_URL = "http://rbac.foundations.svc:8080"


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


def check_auth_contract(errors: list[str]) -> None:
    versions = (ROOT / "versions.yaml").read_text()
    require(errors, "version: 26.8.4" in versions and "keycloak:" in versions, "versions.yaml: Keycloak is not pinned to 26.8.4")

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

    for rel in (
        "environments/acme-primary/prerequisites/network-policies.yaml",
        "environments/_template/prerequisites/network-policies.yaml",
    ):
        text = (ROOT / rel).read_text()
        require(errors, "allow-rbac-ingress" in text, f"{rel}: rbac ingress policy missing")
        require(errors, "allow-rbac-egress" in text, f"{rel}: rbac egress policy missing")
        require(errors, "app.kubernetes.io/name: rbac" in text, f"{rel}: rbac pod selector missing")
        require(errors, "semantic-gateway" not in text.split("namespace: acme")[-1] if "namespace: acme" in text else True, f"{rel}: acme must stay blocked from semantic-gateway")
        identity = text.split("name: allow-identity-clients")[-1].split("---")[0] if "name: allow-identity-clients" in text else ""
        require(errors, "cidr:" not in identity, f"{rel}: identity clients must not admit a VPC CIDR")
        require(errors, "kubernetes.io/metadata.name: foundations" in identity, f"{rel}: identity clients must admit foundations")
        require(errors, "kubernetes.io/metadata.name: observability" in identity, f"{rel}: identity clients must admit observability")

    backup = (ROOT / "platform/instances/clickhouse-backup.yaml").read_text()
    require(errors, "'rbac'" in backup, "platform/instances/clickhouse-backup.yaml: rbac database missing from backup list")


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
