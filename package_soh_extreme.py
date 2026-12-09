#!/usr/bin/env python3
"""Build a clean, correctly named SOH_EXTREME APWorld from this checkout.

Run from anywhere using Python 3.10+. No Archipelago import is needed to package.
"""
from __future__ import annotations

import ast
import json
import shutil
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED


EXCLUDE_DIRS = {
    ".git", ".github", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    "__pycache__", ".idea", ".vscode", "__MACOSX", ".venv", "venv",
}
EXCLUDE_SUFFIXES = {".bak", ".pyc", ".pyo", ".orig", ".tmp", ".swp", ".apworld", ".zip"}
REQUIRED_FILES = ("__init__.py", "Options.py", "archipelago.json")


def discover_source(script_directory: Path) -> tuple[Path, Path, Path]:
    """Return the repo root, archipelago directory and world source."""
    candidates = (script_directory, script_directory.parent)
    for candidate in candidates:
        root = candidate.resolve()
        archipelago = root / "archipelago"
        if (archipelago / "soh_extreme" / "__init__.py").is_file():
            return root, archipelago, archipelago / "soh_extreme"
        if root.name.lower() == "archipelago" and (root / "soh_extreme" / "__init__.py").is_file():
            return root.parent, root, root / "soh_extreme"
    raise RuntimeError(
        "Could not find archipelago/soh_extreme/__init__.py. "
        "Extract this setup ZIP into the GitHub repository root or its archipelago folder."
    )


def eligible_files(source: Path) -> list[Path]:
    result = []
    for path in source.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(source)
        if any(component in EXCLUDE_DIRS for component in relative.parts[:-1]):
            continue
        if relative.name.startswith(".") and relative.name not in {".apignore"}:
            continue
        if path.suffix.lower() in EXCLUDE_SUFFIXES:
            continue
        if relative.name.endswith(("~", ".DS_Store")):
            continue
        result.append(path)
    return sorted(result, key=lambda p: p.relative_to(source).as_posix())


def build_apworld(source: Path, destination: Path) -> tuple[int, int]:
    for name in REQUIRED_FILES:
        if not (source / name).is_file():
            raise RuntimeError(f"Required source file is missing: {source / name}")

    manifest = json.loads((source / "archipelago.json").read_text(encoding="utf-8"))
    if manifest.get("game") != "SOH-EXTREME":
        raise RuntimeError(
            "Unexpected world manifest game. Expected 'SOH-EXTREME', "
            f"found {manifest.get('game')!r}."
        )
    for key in ("version", "compatible_version"):
        if not isinstance(manifest.get(key), int):
            raise RuntimeError(f"Missing integer {key!r} in archipelago.json.")

    files = eligible_files(source)
    py_count = 0
    for file in files:
        if file.suffix.lower() == ".py":
            try:
                ast.parse(file.read_text(encoding="utf-8"), filename=str(file))
            except (SyntaxError, UnicodeError) as exc:
                raise RuntimeError(f"Cannot package invalid Python file {file}: {exc}") from exc
            py_count += 1

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".writing")
    try:
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED, compresslevel=9) as zf:
            for file in files:
                archive_name = "soh_extreme/" + file.relative_to(source).as_posix()
                zf.write(file, archive_name)

        with ZipFile(temporary, "r") as zf:
            assert zf.testzip() is None, "ZIP CRC integrity test failed"
            names = zf.namelist()
            assert "soh_extreme/__init__.py" in names
            assert "soh_extreme/archipelago.json" in names
            # Match Archipelago Launcher's installer check.
            roots = {name.partition("/")[0] for name in names}
            assert roots == {"soh_extreme"}, f"Unexpected ZIP root(s): {roots}"
            assert destination.stem == "soh_extreme", "Filename must match ZIP root"
            assert all(not n.endswith((".bak", ".pyc")) for n in names)
        temporary.replace(destination)
    finally:
        if temporary.exists():
            temporary.unlink()
    return len(files), py_count


def main() -> int:
    script_directory = Path(__file__).resolve().parent
    root, archipelago_dir, source = discover_source(script_directory)
    world_path = archipelago_dir / "soh_extreme.apworld"
    root_copy = root / "soh_extreme.apworld"

    count, pycount = build_apworld(source, world_path)
    if root_copy.resolve() != world_path.resolve():
        shutil.copy2(world_path, root_copy)
    print()
    print("SOH_EXTREME APWorld packaging completed.")
    print(f"Source: {source}")
    print(f"Runtime files packaged: {count} ({pycount} Python files)")
    print(f"Installable APWorld: {world_path}")
    print(f"Linux build-script copy: {root_copy}")
    print("Excluded backup files, Python caches, old ZIPs and nested Git metadata.")
    print()
    print("Install the lowercase soh_extreme.apworld using the Archipelago Launcher.")
    print("Close and restart Archipelago if it already had this world loaded.")
    print("A valid archive does NOT guarantee gameplay-logic correctness.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"APWorld packaging FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
