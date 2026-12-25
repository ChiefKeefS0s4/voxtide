"""Minecraft's player lists. While the server is off they are edited here; while it runs, Minecraft edits them itself."""
import hashlib
import json
import re
import urllib.error
import uuid
from datetime import datetime

from provision import fetch

FILES = dict(op="ops.json", allowed="whitelist.json", banned="banned-players.json", seen="usercache.json")
NAME = re.compile(r"[A-Za-z0-9_]{2,16}")


def read(server, kind):
    try:
        data = json.loads((server / FILES[kind]).read_text(encoding="utf-8", errors="ignore") or "[]")
    except (OSError, ValueError):
        return []
    return [entry for entry in data if isinstance(entry, dict) and entry.get("name")] if isinstance(data, list) else []


def everyone(server, online=()):
    """One record per known player, online players first."""
    people = {}
    for kind in ("seen", "op", "allowed", "banned"):
        for entry in read(server, kind):
            person = people.setdefault(entry["name"].lower(), dict(name=entry["name"], op=0, allowed=False, banned=False, online=False))
            if kind == "op":
                person["op"] = int(entry.get("level") or 4)
            elif kind != "seen":
                person[kind] = True
    for name in online:
        people.setdefault(name.lower(), dict(name=name, op=0, allowed=False, banned=False, online=False))["online"] = True
    return sorted(people.values(), key=lambda p: (not p["online"], p["name"].lower()))


def identity(server, name, verified=True):
    """The account's exact name and ID. Mojang is asked only for players this server has never seen."""
    for kind in ("seen", "allowed", "op"):
        for entry in read(server, kind):
            if entry["name"].lower() == name.lower() and entry.get("uuid"):
                return entry["name"], entry["uuid"]
    if not NAME.fullmatch(name):
        raise ValueError("Minecraft names use 2 to 16 letters, numbers and underscores.")
    if not verified:
        raw = bytearray(hashlib.md5(("OfflinePlayer:" + name).encode()).digest())
        raw[6], raw[8] = raw[6] & 0x0F | 0x30, raw[8] & 0x3F | 0x80
        return name, str(uuid.UUID(bytes=bytes(raw)))
    try:
        data = json.loads(fetch("https://api.mojang.com/users/profiles/minecraft/" + name) or "null")
    except urllib.error.HTTPError as exc:
        if exc.code in (204, 404):
            data = None
        else:
            raise ValueError("Minecraft's account service does not answer. It is down, or the PC is offline. Try again in a few minutes.") from exc
    if not data:
        raise ValueError(f"There is no Minecraft account called {name}. Check the spelling. Names of consoles and phones do not count here.")
    return data["name"], str(uuid.UUID(data["id"]))


def write(server, kind, name, account, on, level=4, reason=""):
    entries = [entry for entry in read(server, kind) if entry["name"].lower() != name.lower()]
    if on:
        entry = dict(uuid=account, name=name)
        if kind == "op":
            entry.update(level=level, bypassesPlayerLimit=False)
        elif kind == "banned":
            entry.update(created=datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"), source="Server", expires="forever",
                         reason=reason or "Banned by an operator.")
        entries.append(entry)
    path = server / FILES[kind]
    partial = path.with_suffix(".tmp")
    partial.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    partial.replace(path)
