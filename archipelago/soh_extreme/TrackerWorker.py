"""Private, windowless check evaluator owned by a running SoH game.

The game starts this through the installed AP runtime. Credentials arrive only
through an inherited anonymous pipe; no user launcher action or console is used.
Both modes obtain the authoritative slot data and receipt stream from AP.
The built-in mode uses NativeFinder directly. Only UT mode loads a UT engine.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sys
import time
from urllib.parse import urlsplit

MAX_CONFIG = 16001
NATIVE_COMPONENT = "SOH-EXTREME Game Finder"
WORKER_COMPONENT = "SOH-EXTREME Universal Tracker"


def parse_config(raw: bytes) -> dict:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_CONFIG:
        raise ValueError("Invalid startup payload size")
    config = json.loads(raw.decode("utf-8"))
    fields = {"server", "slot_name", "password", "slot", "nonce"}
    if (not isinstance(config, dict) or set(config) not in (fields, fields | {"native"})
            or type(config.get("native", False)) is not bool):
        raise ValueError("Invalid startup payload fields")
    for key, maximum in (("server", 4096), ("slot_name", 128), ("password", 4096), ("nonce", 32)):
        value = config[key]
        if not isinstance(value, str) or len(value) > maximum or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Invalid startup string")
    if not config["slot_name"] or not re.fullmatch(r"[0-9a-f]{32}", config["nonce"]):
        raise ValueError("Invalid startup identity")
    if type(config["slot"]) is not int or not 1 <= config["slot"] <= 65535:
        raise ValueError("Invalid startup slot")
    server = config["server"]
    address = urlsplit(server if "://" in server else "ws://" + server)
    if (address.scheme not in {"ws", "wss"} or not address.hostname or address.username is not None
            or address.password is not None or address.fragment):
        raise ValueError("Invalid startup server")
    # Validate port syntax/range as well as the hostname. Never echo credentials.
    _ = address.port
    return config


def read_config(stream=None) -> dict:
    if stream is not None:
        return parse_config(stream.readline(MAX_CONFIG + 1))
    if os.name == "nt":
        # Frozen GUI launchers may set sys.stdin to None even though the OS
        # inherited a valid pipe. Read that OS handle directly in both builds.
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetStdHandle.argtypes = [wintypes.DWORD]
        kernel.GetStdHandle.restype = wintypes.HANDLE
        kernel.ReadFile.argtypes = [wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD,
                                    ctypes.POINTER(wintypes.DWORD), wintypes.LPVOID]
        kernel.ReadFile.restype = wintypes.BOOL
        handle = kernel.GetStdHandle(-10 & 0xffffffff)
        chunks = bytearray()
        while len(chunks) <= MAX_CONFIG:
            buffer = ctypes.create_string_buffer(4096)
            count = wintypes.DWORD()
            ok = kernel.ReadFile(handle, buffer, len(buffer), ctypes.byref(count), None)
            if not ok:
                if ctypes.get_last_error() == 109:  # EOF on anonymous pipe
                    break
                raise ValueError("Startup pipe unavailable")
            if not count.value:
                break
            chunks.extend(buffer.raw[:count.value])
            if b"\n" in chunks:
                break
        return parse_config(bytes(chunks))
    return parse_config(sys.stdin.buffer.readline(MAX_CONFIG + 1))


def make_managed_context(base, config):
    """The subclass owns lifecycle/auth only; base supplies all UT evaluation."""
    class ManagedTracker(base):
        def __init__(self, *args, **kwargs):
            self.worker_exit_code = 0
            self._refresh_handle = None
            super().__init__(*args, **kwargs)
            self._managed_nonce = config["nonce"]

        @property
        def _persistence_enabled(self):
            # A private game tracker must not inherit an old UT /manually_collect
            # or /ignore override and silently alter the game's availability.
            return False

        def load_seed_data(self):
            self.tracker_core.manual_items = []
            self.tracker_core.ignored_locations = set()

        async def console_input(self):
            self.worker_exit_code = 22
            self.exit_event.set()
            raise RuntimeError("The managed tracker cannot prompt for credentials")

        async def server_auth(self, password_requested=False):
            if password_requested and not self.password:
                self.worker_exit_code = 22
                self.exit_event.set()
                return
            # CommonClient clears auth on a socket loss. This worker has no
            # interactive username prompt, so bind every retry to its own slot.
            self.auth = config["slot_name"]
            await self.send_connect(game="SOH-EXTREME")

        def on_package(self, cmd, args):
            if cmd == "Connected":
                slot = args.get("slot")
                info = args.get("slot_info", {}).get(str(slot))
                if slot != config["slot"] or not info or info[1] != "SOH-EXTREME":
                    self.worker_exit_code = 22
                    self.exit_event.set()
                    return
            super().on_package(cmd, args)
            # A failed logic generation still has a valid server location manifest.
            # Keep the worker alive: the client can publish explicitly unverified
            # checks instead of making the in-game Finder go blank.
            # We never claim such checks are in logic or supply refill proof.

        def _reset_tracker_generation(self):
            if self._refresh_handle is not None:
                self._refresh_handle.cancel()
                self._refresh_handle = None
            super()._reset_tracker_generation()

        def updateTracker(self):
            # A single pickup can trigger RoomUpdate, the receipt watcher and
            # several live equipment updates. The private worker has no GUI or
            # synchronous consumers. Let its socket drain, then run ONE evaluation
            # on the latest state. Do not postpone the deadline on new packets.
            if self._mirror_subscription and self._refresh_handle is None:
                self._refresh_handle = asyncio.get_running_loop().call_later(0.075, self._refresh_tracker)

        def _refresh_tracker(self):
            self._refresh_handle = None
            if self._mirror_subscription and not self.exit_event.is_set():
                super().updateTracker()

        def make_gui(self):
            raise RuntimeError("No GUI belongs to the managed tracker")

        def run_cli(self):
            raise RuntimeError("No interactive console belongs to the managed tracker")

    return ManagedTracker


async def run_managed(config, ut):
    from .TrackerClient import make_context_class
    if config.get("native"):
        from CommonClient import server_loop
        from .NativeFinder import native_context_class
        base = native_context_class()
        if config.get("finder_transport"):
            base.finder_transport = "SOHExtremeFinder"
    else:
        base = ut.TrackerGameContext
        server_loop = ut.server_loop
    context_type = make_managed_context(make_context_class(base), config)
    ctx = context_type(config["server"], config["password"] or None, print_count=False, print_list=False)
    ctx.auth = config["slot_name"]
    tasks = []
    try:
        if not config.get("native"):
            ctx.run_generator()
        ctx.server_task = asyncio.create_task(server_loop(ctx), name="game check connection")
        tasks.append(ctx.server_task)

        async def lifetime():
            # The Windows Job is the primary lifetime boundary. This watchdog is
            # a backup if a host is started outside the game's process manager.
            started = time.monotonic()
            while not ctx.exit_event.is_set():
                await asyncio.sleep(5)
                last_request = max(started, ctx._mirror_last_request_time)
                if time.monotonic() - last_request > 180:
                    ctx.exit_event.set()
                if getattr(ctx, "disconnected_intentionally", False):
                    ctx.worker_exit_code = ctx.worker_exit_code or 22
                    ctx.exit_event.set()
        tasks.append(asyncio.create_task(lifetime(), name="game check evaluator lifetime"))
        await ctx.exit_event.wait()
        return ctx.worker_exit_code
    except Exception:
        logging.getLogger("Client").exception("Managed check evaluator failed")
        return 23
    finally:
        watcher = getattr(ctx, "watcher_task", None)
        if watcher is not None:
            tasks.append(watcher)
        for task in tasks:
            if not task.done():
                task.cancel()
        sender = getattr(ctx, "_mirror_sender", None)
        if sender is not None and not sender.done():
            sender.cancel()
            tasks.append(sender)
        await asyncio.gather(*tasks, return_exceptions=True)
        # CommonContext.shutdown awaits server_task; do not await a cancelled
        # task a second time and replace our intended exit code with CancelledError.
        ctx.server_task = None
        await ctx.shutdown()


def launch_native(*args):
    # A mismatched or older bootstrap must never silently select UT.
    return run_worker(*args, native_only=True)


def run_worker(*args, native_only=False):
    # No commands, credentials, arbitrary scripts, or eval come from argv.
    if list(args) != ["--game-owned", "--nogui"]:
        raise SystemExit(20)
    try:
        config = read_config()
        if native_only and not config.get("native"):
            raise ValueError("Missing built-in finder mode")
        if native_only:
            config["finder_transport"] = True
    except (ValueError, OSError, UnicodeError):
        raise SystemExit(20) from None
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    import Utils
    # Utils was imported by the Launcher before dispatch. A GUI-frozen launcher
    # with no sys.stdout would otherwise consider its own GUI enabled.
    Utils.gui_enabled = False
    if config.get("native"):
        Utils.init_logging("SOH-EXTREME-InGameTracker", exception_logger="Client")
        raise SystemExit(asyncio.run(run_managed(config, None)))
    try:
        from .BundledTracker import load_tracker_client
        ut = load_tracker_client()
    except (ImportError, RuntimeError):
        logging.getLogger("Client").exception("SOH-EXTREME bundled tracker unavailable")
        raise SystemExit(21) from None
    ut.gui_enabled = False
    Utils.init_logging("SOH-EXTREME-InGameTracker", exception_logger="Client")
    raise SystemExit(asyncio.run(run_managed(config, ut)))


def launch_tracker(*args):
    # Keep the native launch command and inherited-pipe ownership unchanged.
    # Any use of the reserved worker flag must pass run_worker's exact argument
    # validation; malformed worker calls must never open an interactive client.
    if "--game-owned" in args:
        return run_worker(*args)
    from .TrackerClient import launch
    return launch(*args)


def register_worker():
    from worlds.LauncherComponents import Component, Type, components
    if not any(component.display_name == NATIVE_COMPONENT for component in components):
        components.append(Component(NATIVE_COMPONENT, func=launch_native, component_type=Type.HIDDEN,
                                    description="Game-owned built-in check finder"))
    if not any(component.display_name == WORKER_COMPONENT for component in components):
        components.append(Component(WORKER_COMPONENT, func=launch_tracker, component_type=Type.CLIENT,
                                    description="Track your connected SOH-EXTREME slot; no player YAML is required"))
