"""Launch PopTracker from SoH's saved connection without copying credentials."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import time
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent


def connection(config):
    cfg = json.loads(config.read_text(encoding="utf-8-sig"))
    ap = cfg.get("CVars", {}).get("gRemote", {}).get("Archipelago", {})
    address = str(ap.get("ServerAddress", "")).strip()
    slot = str(ap.get("SlotName", "")).strip()
    if not address or not slot:
        raise ValueError("Set the Archipelago server and slot in SoH and save the config first.")
    url = urlsplit(address if "://" in address else "ws://" + address)
    if (not url.hostname or url.scheme not in ("ws", "wss") or url.username or url.password
            or url.query or url.fragment or address.startswith("-") or slot.startswith("-")):
        raise ValueError("Use a plain host and port, ws or wss address, and a valid slot.")
    if "://" not in address and url.hostname in ("localhost", "127.0.0.1", "::1"):
        address = "ws://" + address
    fingerprint = hashlib.sha256(f"{url.hostname}:{url.port or 38281}".encode()).hexdigest()
    # A password must never be placed on the command line or in this launcher.
    return address, slot, fingerprint, bool(ap.get("Password"))


def command(exe, config):
    address, slot, fingerprint, protected = connection(config)
    args = [str(exe), "--load-pack", "soh_extreme", "--pack-variant", "standard"]
    if not protected:
        args.extend(["--ap-host", address, "--ap-slot", slot])
    else:
        print("Connect using the AP button in PopTracker for this password-protected session.")
    return args, dict(slot=slot, endpoint=fingerprint, log=str(config.parent / "logs" / "Ship of Harkinian.log"))


@contextmanager
def subscription(data, home=None):
    path = (home or Path.home()) / ".soh-extreme-poptracker.json"
    tag = secrets.token_hex(12)
    tmp = path.with_suffix("."+tag)
    if path.is_symlink() or (path.exists() and json.loads(path.read_text(encoding="utf8")).get("pack") != "soh_extreme"):
        raise ValueError("PopTracker subscription path is already in use.")
    try:
        content = json.dumps(dict(data, pack="soh_extreme", token=tag, expires=time.time()+86400))
        with tmp.open("x", encoding="utf8") as f:
            f.write(content)
        os.replace(tmp, path)
        yield
    finally:
        if path.is_file() and not path.is_symlink() and path.read_text(encoding="utf8")==content:
            path.unlink()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", type=Path)
    p.add_argument("--exe", type=Path)
    p.add_argument("--test", action="store_true")
    opts = p.parse_args()
    exe = opts.exe or HERE / ("poptracker.exe" if os.name=="nt" else "poptracker")
    if not exe.is_file():
        installed = shutil.which("poptracker")
        if not installed:
            raise ValueError("Place this launcher in your PopTracker folder or pass --exe.")
        exe = Path(installed)
    exe = exe.resolve()
    link = HERE / "soh-config.path"
    config = opts.config or (Path(link.read_text(encoding="utf-8-sig").strip()) if link.exists() else HERE/"shipofharkinian.json")
    if not config.is_file():
        raise ValueError("Save the full path to shipofharkinian.json in soh-config.path or pass --config.")
    args, session = command(exe, config.resolve())
    if opts.test:
        print("Server and slot found. Auto-connect", "--ap-slot" in args, "Game log found", Path(session["log"]).is_file())
        return 0
    with subscription(session):
        return subprocess.call(args, cwd=str(exe.parent))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as exc:
        print("SOH-EXTREME launcher error.",exc)
        sys.exit(1)
