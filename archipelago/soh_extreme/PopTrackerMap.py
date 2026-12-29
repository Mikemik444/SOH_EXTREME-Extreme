"""Read-only PopTracker feed. Only a locally launched pack opts a managed worker in."""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import time
from pathlib import Path
from urllib.parse import urlsplit

SCENE = re.compile(rb"Scene Init - sceneNum: 0x([0-9a-fA-F]+)")
ROOM = re.compile(rb"Room Init - curRoom.num: 0x([0-9a-fA-F]+)")


def endpoint(address):
    url = urlsplit(address if "://" in address else "ws://" + address)
    return hashlib.sha256(f"{url.hostname}:{url.port or 38281}".encode()).hexdigest()


def location(path, last=None):
    """Scene init is often logged just AFTER the first room. Never forward raw log lines."""
    if not path:
        return None
    path = Path(path)
    if (not path.is_absolute() or str(path).startswith(("\\\\", "//"))
            or path.name != "Ship of Harkinian.log" or path.parent.name != "logs"):
        return None
    try:
        stat = path.stat()
        stamp = (stat.st_mtime_ns, stat.st_size)
        if last and last[0] == stamp:
            return last
        if not path.is_file() or path.is_symlink():
            return None
        same = last and stat.st_size >= last[0][1]
        with path.open("rb") as stream:
            stream.seek(max(0, stat.st_size - 262144, last[0][1] - 160 if same else 0))
            tail = stream.read(262144)
        def latest(pattern, pos):
            hits = pattern.findall(tail)
            return int(hits[-1], 16) if hits else last[pos] if same else -1
        scene, room = latest(SCENE, 1), latest(ROOM, 2)
        return stamp, scene if 0 <= scene < 110 else -1, room if 0 <= room < 100 else -1
    except OSError:
        return None


def status(active, checked, rows, received, trusted):
    """Reject stale/incomplete snapshots rather than marking unproven locations blocked."""
    payload = dict(total=len(active), done=len(checked), received=received, valid=0, ids=[])
    if trusted and len(rows) == len(active) - len(checked):
        if ({r["id"] for r in rows} == active - checked
                and all(r["state"] in (1, 2, 3, 4) for r in rows)):
            payload.update(valid=1, ids=sorted(r["id"] for r in rows if r["state"] == 1),
                           unknown=sorted(r["id"] for r in rows if r["state"] == 3),
                           glitched=sorted(r["id"] for r in rows if r["state"] == 2))
    return payload


class MapFeed:
    def __init__(self, ctx, marker=None):
        self.ctx = ctx
        self.marker = marker or Path.home() / ".soh-extreme-poptracker.json"
        self.snapshot = None
        self.task = None

    def close(self):
        if self.task:
            self.task.cancel()
        self.snapshot = None

    def publish(self, active, checked, rows, received, trusted):
        if self.task is None or self.task.done():
            self.task = asyncio.create_task(self.run(), name="SOH local map")
        # Rows have already been evaluated by SoH. Defer any processing to the
        # optional sender. Unsubscribed games do not build a second snapshot.
        self.snapshot = (active, checked, rows, received, trusted)

    def config(self):
        try:
            if self.marker.stat().st_size > 8192 or self.marker.is_symlink():
                return None
            cfg = json.loads(self.marker.read_text(encoding="utf-8-sig"))
            if (cfg.get("slot") == self.ctx.auth and cfg.get("expires", 0) > time.time()
                    and cfg.get("endpoint") == endpoint(self.ctx.server_address)):
                return cfg
        except (AttributeError, OSError, ValueError, TypeError):
            pass
        return None

    async def run(self):
        last, old, payload, sent, source = None, None, None, 0, None
        while True:
            await asyncio.sleep(1)
            cfg = self.config()
            seed = getattr(self.ctx, "server_seed_name", None) or getattr(self.ctx, "seed_name", None)
            if not cfg or not seed or self.ctx.slot is None or not self.snapshot:
                last, old, payload, source = None, None, None, None
                await asyncio.sleep(2)
                continue
            try:
                if source != cfg.get("log"):
                    source, last, old = cfg.get("log"), None, None
                if old is not self.snapshot:
                    payload = status(*self.snapshot)
                    old = self.snapshot
                current = location(source, last)
                scene, room = current[1:] if current else (-1, -1)
                data = dict(payload, soh_extreme_map=1, slot=self.ctx.slot, seed=str(seed),
                            scene=scene, room=room)
                if getattr(self, "previous", None) != data or time.monotonic() - sent >= 10:
                    await self.ctx.send_msgs([{"cmd":"Bounce", "slots":[self.ctx.slot], "data":data}])
                    self.previous, sent = data, time.monotonic()
                last = current
            except Exception:
                logging.getLogger("Client").debug("Optional map feed unavailable", exc_info=True)
                await asyncio.sleep(4)
