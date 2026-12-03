#!/usr/bin/env python3
"""Build a reproducible schema-1 catalog from the actual plugin bytes."""

import argparse
import ast
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIELDS = (
    "id", "name", "version", "description", "author", "icon",
    "app_version", "sdk_version", "requirements", "category",
)
SEMVER = re.compile(
    r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
    r"(?:-(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
    r"(?:\.(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*))*)?"
    r"(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
)


def plugin_entry(path, root):
    data = path.read_bytes()
    source = data.decode("utf-8")
    compile(source, str(path), "exec")
    metadata = {}
    for node in ast.parse(source).body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if not isinstance(target, ast.Name):
                continue
            key = target.id[2:-2]
            if key not in FIELDS or target.id != f"__{key}__":
                continue
            if key in metadata:
                raise ValueError(f"{path}: duplicate __{key}__")
            metadata[key] = ast.literal_eval(node.value)

    for key in ("id", "name", "version"):
        value = metadata.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{path}: missing or invalid __{key}__")
    if not SEMVER.fullmatch(metadata["version"]):
        raise ValueError(f"{path}: __version__ must use Semantic Versioning")

    return {
        **metadata,
        "file": path.relative_to(root).as_posix(),
        "sha256": hashlib.sha256(data).hexdigest(),
        "size": len(data),
    }


def render_index(root):
    entries = []
    seen = set()
    for path in sorted((root / "plugins").rglob("*.plugin")):
        entry = plugin_entry(path, root)
        if entry["id"] in seen:
            raise ValueError(f"{path}: duplicate plugin ID {entry['id']}")
        seen.add(entry["id"])
        entries.append(entry)
    if not entries:
        raise ValueError("No .plugin files found in plugins/")
    index = {
        "schema": 1,
        "name": "AyuGram AI Plugins",
        "description": "ChatGPT bridge for AyuGram / exteraGram.",
        "homepage": "https://github.com/MrMcSnow/ayugram-ai-plugins",
        "plugins": entries,
    }
    return (json.dumps(index, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check without writing.")
    args = parser.parse_args()
    path = ROOT / "extera-plugins.json"
    try:
        expected = render_index(ROOT)
        if args.check:
            if path.read_bytes() != expected:
                parser.exit(1, "Catalog is out of date. Run python build_index.py.\n")
        else:
            path.write_bytes(expected)
    except (OSError, ValueError, SyntaxError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
