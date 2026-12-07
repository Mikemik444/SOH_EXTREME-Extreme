#!/usr/bin/env python3
"""Package SOH-EXTREME + pinned Universal Tracker into ONE distributable APWorld.

Run from the project root after applying the changed-source patch:

    python tools/build_embedded_tracker_apworld.py

The produced ``dist/soh_extreme.apworld`` is the only APWorld end users need.
This script runs on the *release builder's* machine, not on players' PCs.
It prefers an existing tracker.apworld (no network), otherwise fetches a
fixed, known upstream source revision on the builder's machine only.

Archipelago's MIT license is copied into the embedded engine package.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import sys
import urllib.request
import zipfile

PINNED_REPO = "FarisTheAncient/Archipelago"
PINNED_COMMIT = "986d773371e197c9699070455264e75f9b2dcca5"
TRACKER_FILES = (
    "__init__.py", "TrackerClient.py", "TrackerCore.py", "TrackerKivy.py",
    "Tracker.kv", "jsonc.py", "fuzzer_hook.py", "icon.png", "archipelago.json",
)
OVERRIDE_FILES = ("BundledTracker.py", "TrackerClient.py", "TrackerWorker.py", "TrackerBootstrap.py",
                  "TrackerMirror.py", "TrackerFallback.py")
PREFIX = "soh_extreme/_embedded_tracker/"
MIT_NOTICE = """MIT License

Copyright (c) 2017 LLCoolDave
Copyright (c) 2025 Berserker66
Copyright (c) 2022 CaitSith2
Copyright (c) 2021 LegendaryLinux

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

Subdirectories of this repository may contain their own LICENSE file. Files within
subdirectories containing their own LICENSE file are exempt from the above license
and are subject to the license contained within the LICENSE file in their containing
directory.
"""


def _raw(name: str) -> bytes:
    url = f"https://raw.githubusercontent.com/{PINNED_REPO}/{PINNED_COMMIT}/worlds/tracker/{name}"
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "SOH-EXTREME-release-builder"}), timeout=30) as r:
        result = r.read(5_000_001)
        if len(result) > 5_000_000:
            raise ValueError("Tracker source file exceeds release size limit: " + name)
        return result


def _load_local_tracker(archive: Path) -> dict[str, bytes]:
    with zipfile.ZipFile(archive) as z:
        available = set(z.namelist())
        # Support usual APWorld packages and source-tree ZIPs.
        result = {}
        for name in TRACKER_FILES:
            options = ("tracker/" + name, "worlds/tracker/" + name)
            path = next((p for p in options if p in available), None)
            if path is not None:
                result[name] = z.read(path)
    return result


def _standard_tracker_paths(root: Path):
    yield root / "archipelago" / "tracker.apworld"
    yield root / "tracker.apworld"
    yield Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Archipelago" / "custom_worlds" / "tracker.apworld"
    yield Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "Archipelago" / "worlds" / "tracker.apworld"


def _load_tracker_source(root: Path, explicitly: Path | None, offline: bool):
    archives = (explicitly,) if explicitly else _standard_tracker_paths(root)
    for archive in archives:
        if archive is not None and archive.is_file():
            result = _load_local_tracker(archive)
            required = ("__init__.py", "TrackerClient.py", "TrackerCore.py")
            if not all(k in result for k in required):
                raise ValueError(f"{archive} does not contain a valid Universal Tracker source package")
            print(f"Bundling local Universal Tracker from {archive}")
            return result
    if explicitly:
        raise FileNotFoundError(f"Specified tracker.apworld not found: {explicitly}")
    if offline:
        raise FileNotFoundError("No local tracker.apworld found; offline build requested")
    print(f"Fetching pinned Universal Tracker revision {PINNED_COMMIT} for release packaging")
    return {name: _raw(name) for name in TRACKER_FILES}


def _check_engine(files: dict[str, bytes]):
    for name in ("__init__.py", "TrackerClient.py", "TrackerCore.py"):
        if name not in files:
            raise ValueError("Universal Tracker is missing " + name)
    checks = (("TrackerCore.py", b"class TrackerCore"),
              ("TrackerCore.py", b"def TMain("),
              ("TrackerClient.py", b"class TrackerGameContext"),
              ("__init__.py", b"class TrackerWorld"))
    for name, fragment in checks:
        if fragment not in files[name]:
            raise ValueError(f"Unsupported Universal Tracker API in {name}: {fragment!r}")


def build(root: Path, original: Path, output: Path, local_tracker: Path | None, offline: bool):
    original = original.resolve()
    output = output.resolve()
    if original == output:
        raise ValueError("Output must differ from input; build into dist/ before installing")
    if not original.is_file():
        raise FileNotFoundError(original)
    files = _load_tracker_source(root, local_tracker, offline)
    _check_engine(files)

    overrides = {}
    for name in OVERRIDE_FILES:
        source = root / "archipelago" / "soh_extreme" / name
        if not source.is_file():
            raise FileNotFoundError("Apply the source patch first; missing " + str(source))
        overrides["soh_extreme/" + name] = source.read_bytes()
    embedded = {PREFIX + k: v for k, v in files.items()}
    embedded[PREFIX + "LICENSE-ARCHIPELAGO.txt"] = MIT_NOTICE.encode("utf-8")
    embedded[PREFIX + "SOURCE.txt"] = (
        "Universal Tracker, from https://github.com/FarisTheAncient/Archipelago\n"
        "Pinned reference: " + PINNED_COMMIT + "\n"
        "MIT licensed upstream source, embedded for SOH-EXTREME.\n"
    ).encode("utf-8")

    output.parent.mkdir(parents=True, exist_ok=True)
    # Write a fresh ZIP rather than appending duplicate file members.
    with zipfile.ZipFile(original, "r") as src, zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=7) as dst:
        existing = set(src.namelist())
        if "archipelago.json" not in existing or "soh_extreme/__init__.py" not in existing:
            raise ValueError("Input is not a valid SOH-EXTREME APWorld")
        for info in src.infolist():
            name = info.filename
            if name.startswith(PREFIX) or name in overrides or name.endswith("/"):
                continue
            dst.writestr(name, src.read(name))
        for name, data in {**overrides, **embedded}.items():
            dst.writestr(name, data)
    with zipfile.ZipFile(output) as final:
        assert final.testzip() is None
        for path in list(overrides) + list(embedded):
            assert final.read(path)
        assert len(final.namelist()) == len(set(final.namelist()))
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    print(f"Created: {output} ({output.stat().st_size} bytes)")
    print(f"SHA256: {digest}")
    print("Release users only need this single soh_extreme.apworld; tracker.apworld is not required.")


def main():
    root = Path(__file__).resolve().parent.parent
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--apworld", type=Path, default=root / "archipelago" / "soh_extreme.apworld")
    p.add_argument("--output", type=Path, default=root / "dist" / "soh_extreme.apworld")
    p.add_argument("--tracker-apworld", type=Path, help="Optional local tracker.apworld to embed; no online download")
    p.add_argument("--offline", action="store_true", help="Require a local tracker.apworld; never access the network")
    a = p.parse_args()
    try:
        build(root, a.apworld, a.output, a.tracker_apworld, a.offline)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        p.exit(1, f"Release packaging failed: {exc}\n")


if __name__ == "__main__":
    main()
