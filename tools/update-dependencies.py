#!/bin/env python
"""Update exact-pinned Python dependencies."""

from __future__ import annotations

import json
import re
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]
import tomllib
from pathlib import Path


def replace_requirements(text: str, replacements: dict[str, str]) -> str:
    """Replace TOML requirement strings while preserving their surrounding layout.

    Returns:
        TOML text with the requested replacements.

    Raises:
        ValueError: If a requirement cannot be found in the TOML source.
    """
    for old, new in replacements.items():
        forms = [
            (json.dumps(old, ensure_ascii=False), json.dumps(new, ensure_ascii=False)),
        ]
        if "'" not in old and "'" not in new:
            forms.append((f"'{old}'", f"'{new}'"))
        found = False
        for old_literal, new_literal in forms:
            if old_literal in text:
                text = text.replace(old_literal, new_literal)
                found = True
        if not found:
            msg = f"Cannot safely rewrite requirement: {old}"
            raise ValueError(msg)
    return text


def collect_pins(text: str) -> tuple[dict[str, str], dict[str, str]]:
    """Find exact pins and their normalized package names.

    Returns:
        Requirement replacements and package names indexed by requirement.
    """
    project = tomllib.loads(text)
    collections: list[list[object]] = [project["project"].get("dependencies", [])]
    collections.extend(project["project"].get("optional-dependencies", {}).values())
    collections.extend(project.get("dependency-groups", {}).values())
    pins: dict[str, str] = {}
    names: dict[str, str] = {}
    for requirements in collections:
        for requirement in requirements:
            if not isinstance(requirement, str):
                continue
            match = re.fullmatch(
                r"\s*([A-Za-z0-9][A-Za-z0-9._-]*(?:\[[^\]]+\])?)\s*==\s*"
                r"([^\s;,]+)\s*(;.*)?",
                requirement,
            )
            if match is None or match[2].endswith(".*"):
                continue
            name = re.sub(r"[-_.]+", "-", match[1].split("[", 1)[0]).lower()
            pins[requirement] = requirement.replace("==", ">=", 1)
            names[requirement] = name

    return pins, names


def update_pins(
    text: str,
    replacements: dict[str, str],
) -> str:
    """Rewrite requirements and verify no other TOML values changed.

    Returns:
        Updated TOML text.

    Raises:
        ValueError: If unrelated TOML values changed.
    """
    expected = tomllib.loads(text)
    collections: list[list[object]] = [expected["project"].get("dependencies", [])]
    collections.extend(expected["project"].get("optional-dependencies", {}).values())
    collections.extend(expected.get("dependency-groups", {}).values())
    rewritten = replace_requirements(text, replacements)
    for requirements in collections:
        for index, requirement in enumerate(requirements):
            if isinstance(requirement, str) and requirement in replacements:
                requirements[index] = replacements[requirement]
    if tomllib.loads(rewritten) != expected:
        msg = "Rewriting dependencies would change unrelated TOML values"
        raise ValueError(msg)
    return rewritten


def resolved_pins(
    packages: list[dict[str, str]],
    pins: dict[str, str],
    names: dict[str, str],
) -> dict[str, str]:
    """Find the single locked version of each relaxed requirement.

    Returns:
        Replacements from relaxed requirements to exact requirements.

    Raises:
        ValueError: If a package has zero or multiple locked versions.
    """
    versions: dict[str, set[str]] = {}
    for package in packages:
        if "version" in package:
            versions.setdefault(package["name"], set()).add(package["version"])
    exact: dict[str, str] = {}
    for requirement, name in names.items():
        resolved = versions.get(name, set())
        if len(resolved) != 1:
            msg = f"Expected one locked version for {name}, found {sorted(resolved)}"
            raise ValueError(msg)
        version = next(iter(resolved))
        exact[pins[requirement]] = re.sub(
            r">=\s*[^\s;,]+",
            f"=={version}",
            pins[requirement],
            count=1,
        )
    return exact


def run_sync_hook(uv: str, root: Path) -> None:
    """Run the sync hook again if its first run reports a failure."""
    command = [uv, "run", "--no-sync", "prek", "run", "--all-files", "sync-with-uv"]
    result = subprocess.run(command, cwd=root, check=False)  # ruff: ignore[subprocess-without-shell-equals-true]
    if result.returncode:
        # NOTE: A hook that modifies files reports failure until it is run again.
        subprocess.run(command, cwd=root, check=True)  # ruff: ignore[subprocess-without-shell-equals-true]


def main() -> None:
    """Resolve all exact pins together, then synchronize formatting and hooks.

    Raises:
        SystemExit: If uv is unavailable.
    """
    root = Path(__file__).resolve().parent.parent
    uv = shutil.which("uv")
    if uv is None:
        msg = "uv is required"
        raise SystemExit(msg)
    manifest = root / "pyproject.toml"
    lockfile = root / "uv.lock"
    original_manifest = manifest.read_bytes()
    original_lock = lockfile.read_bytes() if lockfile.exists() else None
    completed = False
    try:
        text = original_manifest.decode("utf-8")
        pins, names = collect_pins(text)
        relaxed = update_pins(text, pins)
        manifest.write_text(relaxed, encoding="utf-8")
        command = [uv, "lock"]
        for name in sorted(set(names.values())):
            command.extend(["--upgrade-package", name])
        subprocess.run(command, cwd=root, check=True)  # ruff: ignore[subprocess-without-shell-equals-true]
        with lockfile.open("rb") as file:
            lock = tomllib.load(file)
        exact = resolved_pins(lock["package"], pins, names)
        manifest.write_text(update_pins(relaxed, exact), encoding="utf-8")
        # NOTE: Refresh lock metadata after restoring exact constraints.
        subprocess.run([uv, "lock"], cwd=root, check=True)  # ruff: ignore[subprocess-without-shell-equals-true]
        completed = True
    finally:
        if not completed:
            manifest.write_bytes(original_manifest)
            if original_lock is None:
                lockfile.unlink(missing_ok=True)
            else:
                lockfile.write_bytes(original_lock)

    subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
        [uv, "run", "--no-sync", "taplo", "fmt", "pyproject.toml"],
        cwd=root,
        check=True,
    )
    run_sync_hook(uv, root)


if __name__ == "__main__":
    main()
