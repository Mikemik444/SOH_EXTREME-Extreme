"""Read-only, explicitly *unverified* rows when UT cannot evaluate a slot.

A seed's active manifest determines which IDs can be displayed. Never turn
unknown checks into reachable checks, grant AP items, or infer access from a
location name, map area, age, Soul, or entrance destination.
"""
from __future__ import annotations

from collections.abc import Mapping


def unverified_rows(world_type, active, checked):
    """Show every unchecked seed location, including IDs absent from this build.

    The world type's static name table is only for labels. It does not prove
    progression, so every returned row has state 3 (unverified), never 1/2.
    """
    available = {int(i) for i in active if type(i) is int and i > 0}
    completed = {int(i) for i in checked if type(i) is int}
    labels = {}
    names = getattr(world_type, 'location_name_to_id', {}) if world_type is not None else {}
    if isinstance(names, Mapping):
        for name, check_id in names.items():
            if type(check_id) is not int or check_id not in available:
                continue
            if not isinstance(name, str) or not name:
                continue
            clean = ''.join(' ' if ord(c) < 32 or ord(c) == 127 else c for c in name).strip()
            if clean and len(clean.encode('utf-8')) <= 2048:
                labels.setdefault(check_id, clean)
    return [
        {'id': i, 'state': 3, 'name': labels.get(i, f'AP location {i}'),
         'region': 'Unverified location'}
        for i in sorted(available - completed)
    ]
