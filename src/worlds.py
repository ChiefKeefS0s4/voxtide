"""Minecraft worlds: reading them, finding them on this PC, and moving them into a server."""
import gzip
import os
import re
import shutil
import struct
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

import cursepack
import hosting
import system


class Byte(int):
    """A small number. Minecraft also stores yes and no this way."""


def nbt(data):
    """Read Minecraft's data format. Every number, text, list and compound becomes the Python counterpart."""
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    at = 0

    def take(form):
        nonlocal at
        size = struct.calcsize(form)
        value = struct.unpack_from(form, data, at)[0]
        at += size
        return value

    def text():
        nonlocal at
        size = take(">H")
        at += size
        return data[at - size:at].decode("utf-8", "replace")

    def many(form, size):
        nonlocal at
        count = take(">i")
        values = struct.unpack_from(f">{count}{form}", data, at)
        at += count * size
        return list(values)

    def value(kind, depth=0):
        if depth > 200:
            raise ValueError("This world is damaged. Its file level.dat cannot be read, so Minecraft could not open it either. Use an older copy.")
        if kind in (1, 2, 3, 4, 5, 6):
            number = take((">b", ">h", ">i", ">q", ">f", ">d")[kind - 1])
            return Byte(number) if kind == 1 else number
        if kind == 8:
            return text()
        if kind in (7, 11, 12):
            return many(*{7: ("b", 1), 11: ("i", 4), 12: ("q", 8)}[kind])
        if kind == 9:
            inner, count = take(">b"), take(">i")
            return [value(inner, depth + 1) for _ in range(count)] if inner else []
        if kind == 10:
            result = {}
            while True:
                inner = take(">b")
                if not inner:
                    return result
                name = text()
                result[name] = value(inner, depth + 1)
        raise ValueError("This world is damaged. Its file level.dat cannot be read, so Minecraft could not open it either. Use an older copy.")
    try:
        kind = take(">b")
        text()
        return value(kind)
    except (struct.error, IndexError, MemoryError):
        raise ValueError("This world is damaged. Its file level.dat cannot be read, so Minecraft could not open it either. Use an older copy.")


def read(path):
    try:
        return nbt(Path(path).read_bytes())
    except (OSError, EOFError, ValueError, gzip.zlib.error):
        return {}


def rules(world):
    """Every game rule of a world as text, those of mods included. Newer versions keep them in a file of their own."""
    found = read(world / "data/minecraft/game_rules.dat").get("data")
    if not isinstance(found, dict):
        data = read(world / "level.dat").get("Data", {})
        found = data.get("GameRules") or data.get("game_rules") or {}
    result = {}
    for name, value in found.items():
        if isinstance(value, (str, int, float)):
            result[name] = str(bool(value)).lower() if isinstance(value, Byte) else str(value)
    return result

def about(world):
    """What a player wants to know about a world."""
    data = read(world / "level.dat").get("Data", {})
    if not isinstance(data, dict) or not data:
        return None
    version = data.get("Version") if isinstance(data.get("Version"), dict) else {}
    played = data.get("LastPlayed", 0)
    try:
        when = datetime.fromtimestamp(played / 1000) if played > 0 else None
    except (OverflowError, OSError, ValueError):
        when = None
    return dict(path=world, name=str(data.get("LevelName") or world.name), version=str(version.get("Name") or ""), when=when)


def number(version):
    """1.21.1 as something that can be compared. Empty for snapshots and very old worlds."""
    match = re.match(r"(\d+(?:\.\d+)+)", version or "")
    return tuple(int(part) for part in match[1].split(".")) if match else ()


def newer(version, server):
    """Minecraft cannot open a world that a newer version has saved."""
    return bool(number(version) and number(server)) and number(version) > number(server)


def places():
    """Folders in which launchers keep singleplayer worlds: folder, name of the launcher or pack."""
    roaming = system.programs_data()
    yield roaming / ("minecraft/saves" if system.MAC else ".minecraft/saves"), "Minecraft"
    for base, inner in ((cursepack.INSTANCES, ("saves",)), (roaming / "ModrinthApp/profiles", ("saves",)), (roaming / "com.modrinth.theseus/profiles", ("saves",)),
                        (roaming / "PrismLauncher/instances", (".minecraft/saves", "minecraft/saves")), (roaming / "MultiMC/instances", (".minecraft/saves", "minecraft/saves")),
                        (roaming / ("technic/modpacks" if system.MAC else ".technic/modpacks"), ("saves",)), (roaming / "ATLauncher/instances", ("saves",))):
        try:
            profiles = [path for path in base.iterdir() if path.is_dir()]
        except OSError:
            continue
        for profile in profiles:
            for name in inner:
                yield profile / name, profile.name


def on_this_pc(servers=()):
    """Every world that can be found, the last played first. Nothing is changed."""
    found = []
    for folder, source in places():
        try:
            worlds = [path for path in folder.iterdir() if (path / "level.dat").is_file()]
        except OSError:
            continue
        found += [dict(info, source=source) for info in map(about, worlds) if info]
    for server in servers:
        for path in server.glob("*/level.dat"):
            info = about(path.parent)
            if info:
                found.append(dict(info, name=server.name, source="Server"))
    return sorted(found, key=lambda world: world["when"] or datetime.min, reverse=True)


def inside(folder):
    """The world in a folder. People also pick the folder around it."""
    folder = Path(folder)
    if (folder / "level.dat").is_file():
        return folder
    for depth in ("*", "*/*", "*/*/*"):
        found = sorted(folder.glob(depth + "/level.dat"), key=lambda path: (path.parent.name != "world", str(path)))
        if found:
            return found[0].parent
    raise ValueError("There is no Minecraft world in there. A world folder contains a file named level.dat.")


def zipped(archive):
    """All files in an opened ZIP with their names, and the folder of the world in it. Preview and import both ask here, so they always mean the same world."""
    entries = [(entry, entry.filename.replace("\\", "/")) for entry in archive.infolist() if not entry.is_dir()]
    roots = {name[:-len("level.dat")] for _, name in entries if name.rsplit("/", 1)[-1] == "level.dat"}
    roots = [root for root in roots if not any(root != other and root.startswith(other) for other in roots)]  # A copy inside a world belongs to that world.
    if not roots:
        raise ValueError("There is no Minecraft world in there. A world folder contains a file named level.dat.")
    return entries, min(roots, key=lambda name: (name.rstrip("/").split("/")[-1] != "world", name.count("/"), name))


def unpack(archive, folder, status=lambda text: None):
    """Take the world out of a ZIP and return its folder."""
    try:
        with zipfile.ZipFile(archive) as z:
            entries, root = zipped(z)
            # Servers of the Bukkit family keep the Nether and the End next to the world.
            family = [root] + [root.rstrip("/") + end for end in ("_nether/", "_the_end/")] if root else [root]
            size = sum(entry.file_size for entry, name in entries if any(name.startswith(part) for part in family))
            if size > shutil.disk_usage(folder).free - 2 ** 30:
                raise ValueError("There is not enough free space on this drive for the world. Delete old backups or other files, then try again.")
            base = root.rstrip("/").rpartition("/")[0]
            status("Unpacking the world…")
            for entry, name in entries:
                if not any(name.startswith(part) for part in family):
                    continue
                parts = [part for part in (name[len(base):] if root else "world/" + name).split("/") if part]
                if any(part in (".", "..") or ":" in part for part in parts):
                    raise ValueError("This ZIP wants to write files outside its folder. That is not normal for a world, so it was not used.")
                target = Path(folder).joinpath(*parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(entry) as source, target.open("wb") as out:
                    shutil.copyfileobj(source, out, 1 << 20)
            return Path(folder) / (root.rstrip("/").rpartition("/")[2] or "world")
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, EOFError):
        raise ValueError("This ZIP is damaged or locked with a password. Unpack it yourself and choose the folder instead.")


def peek(source):
    """Name and version of a chosen world, before anything is changed."""
    source = Path(source)
    if source.is_dir():
        info = about(inside(source))
        if not info:
            raise ValueError("This world is damaged. Its file level.dat cannot be read, so Minecraft could not open it either. Use an older copy.")
        return info
    try:
        with zipfile.ZipFile(source) as z:
            entries, root = zipped(z)
            with tempfile.TemporaryDirectory() as work:
                (Path(work) / "level.dat").write_bytes(z.read(next(entry for entry, name in entries if name == root + "level.dat")))
                info = about(Path(work))
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError):
        raise ValueError("This ZIP is damaged or locked with a password. Unpack it yourself and choose the folder instead.")
    if not info:
        raise ValueError("This world is damaged. Its file level.dat cannot be read, so Minecraft could not open it either. Use an older copy.")
    return dict(info, path=source)


KEPT = "datapacks", "datapacks-off", "serverconfig"  # They belong to the server and its modpack more than to the old world.


def renew(server, name, status=lambda text: None):
    """Make room for a new world, which Minecraft creates at its next start. The old one moves into the backups. Returns where it is now, or None if there was none."""
    server = Path(server).resolve()
    world = server / name
    if world.resolve().parent != server:
        raise ValueError("This server keeps its world in an unusual place. Move the world by hand.")
    if not world.exists():
        return None
    # A folder without a level.dat is only a rest of a world and cannot be restored, so it gets a name that the list of backups leaves out.
    kept = server / "backups/worlds" / (("before_" if (world / "level.dat").is_file() else "rest_") + datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
    kept.parent.mkdir(parents=True, exist_ok=True)
    status("Moving the old world to the backups…")
    hosting.swap(world, kept)
    try:
        for part in KEPT:
            if (kept / part).is_dir():
                shutil.copytree(kept / part, world / part)
    except OSError:
        shutil.rmtree(world, ignore_errors=True)
        hosting.swap(kept, world)
        raise
    for end, inner in (("_nether", "DIM-1"), ("_the_end", "DIM1")):  # Servers of the Bukkit family keep the Nether and the End next to the world.
        extra = server / (name + end)
        if (extra / inner).is_dir() and not (kept / inner).exists():
            hosting.swap(extra / inner, kept / inner)
            hosting.swap(extra, kept / extra.name)
    return kept


def bring(server, name, source, status):
    """Copy a world into the server. The source stays as it is, and the current world moves into the backups."""
    server, source = Path(server).resolve(), Path(source)
    world = server / name
    if world.resolve().parent != server:
        raise ValueError("This server keeps its world in an unusual place. Copy the world by hand.")
    with tempfile.TemporaryDirectory(dir=server, prefix=".world-") as work:
        fresh = Path(work) / "new"
        if source.is_dir():
            root = inside(source).resolve()
            if root == world.resolve():
                raise ValueError("This server already uses that world.")
            if server in root.parents and server / "backups" not in root.parents:
                raise ValueError("Choose a folder outside this server.")
        else:
            (Path(work) / "zip").mkdir()
            root = unpack(source, Path(work) / "zip", status)
        size = sum(path.stat().st_size for path in root.rglob("*") if path.is_file())
        if size > shutil.disk_usage(server).free - 2 ** 30:
            raise ValueError("There is not enough free space on this drive for the world. Delete old backups or other files, then try again.")
        status("Copying the world…")
        if source.is_dir():
            shutil.copytree(root, fresh, ignore=shutil.ignore_patterns("session.lock"))
        else:
            hosting.swap(root, fresh)
        for end, inner in (("_nether", "DIM-1"), ("_the_end", "DIM1")):
            extra = root.with_name(root.name + end) / inner
            if extra.is_dir() and not (fresh / inner).exists():
                shutil.copytree(extra, fresh / inner)
        if not about(fresh):
            raise ValueError("This world is damaged. Its file level.dat cannot be read, so Minecraft could not open it either. Use an older copy.")
        kept = server / "backups/worlds" / ("before_" + datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
        if world.exists():
            kept.parent.mkdir(parents=True, exist_ok=True)
            hosting.swap(world, kept)
        try:
            hosting.swap(fresh, world)
        except OSError:
            if kept.exists():
                hosting.swap(kept, world)
            raise
    return kept
