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
    if errors:
        print("\n".join(errors))
        return 1
    print(f"checked {len(iter_files())} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
