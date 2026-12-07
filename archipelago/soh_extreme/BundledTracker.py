"""Select the integrated SOH-EXTREME tracker engine without a second APWorld.

Releases bundle a pinned copy of Universal Tracker in
``soh_extreme._embedded_tracker``. Existing Archipelago installations that
already provide ``worlds.tracker`` continue to work, too.

This code only imports the engine when the hidden worker/standalone tracker
is launched. The normal world-import and generation path stays unchanged.
"""
from __future__ import annotations

import importlib
import sys


def load_tracker_client():
    """Return UT's TrackerClient module, preferring an installed compatible UT.

    If Universal Tracker is not installed, use the copy shipped in the
    SOH-EXTREME APWorld. Its normal relative imports still operate inside the
    private package; an alias supports any upstream absolute ``worlds.tracker``
    references. Never silently hide dependency failures inside an installed UT.
    """
    try:
        return importlib.import_module("worlds.tracker.TrackerClient")
    except ModuleNotFoundError as exc:
        if exc.name != "worlds.tracker":
            # An installed but broken UT must not mix its package state with
            # our embedded copy. Surface the original import error.
            raise

    name = __package__ + "._embedded_tracker"
    try:
        package = importlib.import_module(name)
    except ModuleNotFoundError as exc:
        if exc.name != name:
            raise
        raise RuntimeError(
            "This SOH-EXTREME APWorld lacks its built-in tracker engine. "
            "Install the self-contained soh_extreme.apworld from the release."
        ) from exc

    # The upstream engine may look itself up under its conventional namespace.
    # The subprocess has only one game-owned tracker, so this alias cannot
    # affect any external sessions. An already-loaded external UT wins.
    sys.modules.setdefault("worlds.tracker", package)
    return importlib.import_module(name + ".TrackerClient")
