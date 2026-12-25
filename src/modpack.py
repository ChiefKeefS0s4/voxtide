"""Turns a server into a modpack for its players: the same mods and settings, and whatever the host adds for their game.

There are two formats. The CurseForge app reads a ZIP, the Modrinth app, Prism and others read an MRPACK. In both, a mod
that its store knows is only named, and the friend's launcher downloads it there. Everything else travels inside the file.
"""
import hashlib
import json
import re
import shutil
import struct
import tempfile
import time
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import catalog
import cursepack
import modrinth_pack
import provision
import sides
import version
import worlds

CURSE, MODRINTH = "CurseForge app", "Modrinth and Prism"
ENDINGS = {CURSE: ".zip", MODRINTH: ".mrpack"}
FOLDERS = {"players": "mods", "textures": "resourcepacks", "shaders": "shaderpacks"}
SHADERS = {"iris", "oculus", "optifine"}  # Mods that can show shaders.
# Settings players need as well. Worlds, logs and data packs stay on the server.
SETTINGS = cursepack.FOLDERS - {"mods", "datapacks", "structurepacks"}
TEXTS = {".toml", ".json", ".json5", ".jsonc", ".cfg", ".properties", ".yml", ".yaml", ".txt", ".conf", ".snbt", ".js", ".zs", ".ini", ".xml", ".lang", ".md", ".mcmeta"}
PICTURES = {".png", ".ogg", ".nbt"}
PRIVATE_FOLDERS = {"luckperms", "spark", "bluemap", "dynmap", "fastback", "simplebackups", "ftbbackups2", "ftbbackups", "discord", "backups", "cache", "logs"}
# Settings with a password, a key or a link that only the host may have. Such a file stays out.
SECRET = re.compile(r"""(?ix) (?:token|secret|passw(?:or)?d|api[_-]?key|webhook(?:[_-]?url)?|private[_-]?key|credentials?|license[_-]?key) ["']? [ \t]* [:=] [ \t]* ["']? (?P<value>[^\s"',;\#}{\[\]]{8,})
                        | discord(?:app)?\.com/api/webhooks/\d+ | -----BEGIN[ ][A-Z ]*PRIVATE[ ]KEY | \b[MNO][\w-]{22,}\.[\w-]{6}\.[\w-]{27,}""")
HARMLESS = re.compile(r"(?i)^(true|false|null|none|disabled?|enabled?|default|\d+(\.\d+)?|.*(your|example|change|insert|here|placeholder|xxx).*|\W+|[a-z0-9_.-]+:[a-z0-9_/.-]+|\$\{.*)$")


@dataclass
class Part:
    """One file of the pack."""
    folder: str
    name: str
    path: Path = None      # Where it lies on this PC.
    url: str = ""          # Where Modrinth offers it.
    hashes: dict = field(default_factory=dict)
    size: int = 0
    curse: tuple = ()      # Its project and file number on CurseForge.
    server: bool = False   # Whether the server uses it too.


def loader_version(server, game, loader, wanted=""):
    """The build of the mod loader players need. With Forge, NeoForge and Quilt it is the one this server runs."""
    if loader == "Fabric":  # Any build can join, and mods for players often want a new one.
        try:
            builds = json.loads(provision.fetch(f"{provision.FABRIC}/loader/{game}"))
            return next((item["loader"]["version"] for item in builds if item["loader"]["stable"]), builds[0]["loader"]["version"])
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            pass  # Offline. The server's own works for sure.
    if wanted:
        return wanted
    libraries = Path(server) / "libraries"
    place = {"Forge": "net/minecraftforge/forge", "NeoForge": "net/neoforged/neoforge", "Fabric": "net/fabricmc/fabric-loader", "Quilt": "org/quiltmc/quilt-loader"}[loader]
    folders = [libraries / place] + ([libraries / "net/neoforged/forge"] if loader == "NeoForge" else [])
    found = [path for folder in folders if folder.is_dir() for path in folder.iterdir() if path.is_dir() and re.match(r"\d", path.name)]
    found = [path for path in found if loader not in ("Forge", "NeoForge") or "-" not in path.name or path.name.startswith(game + "-") or path.name.endswith("-beta")] or found
    if found:
        name = max(found, key=lambda path: path.stat().st_mtime).name
        return name[len(game) + 1:] if name.startswith(game + "-") else name
    for jar in Path(server).glob("forge-*.jar"):  # Minecraft 1.12 and older
        match = re.match(rf"forge-{re.escape(game)}-([\d.]+)", jar.name)
        if match:
            return match[1].rstrip(".")

    raise ValueError(f"The exact version of {loader} could not be found on this server. Start the server once, then try again.")


def digest(path, *kinds):
    """Fingerprints of a file, read in pieces."""
    tools = [hashlib.new(kind) for kind in kinds]
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024**2), b""):
            for tool in tools:
                tool.update(block)
    return {kind: tool.hexdigest() for kind, tool in zip(kinds, tools)}


def fingerprint(data):
    """CurseForge's own number for a file: MurmurHash2 without spaces and line breaks."""
    data = data.translate(None, b"\t\n\r ")
    mix, full, result = 0x5BD1E995, 0xFFFFFFFF, 1 ^ len(data)
    whole = len(data) & ~3
    for number, (word,) in enumerate(struct.iter_unpack("<I", data[:whole])):
        word = word * mix & full
        result = (result * mix & full) ^ ((word ^ word >> 24) * mix & full)
        if not number & 0x3FFFF:
            time.sleep(.002)  # The window keeps moving meanwhile.
    rest = data[whole:]
    if rest:
        result = (result ^ int.from_bytes(rest, "little")) * mix & full
    result = (result ^ result >> 13) * mix & full
    return result ^ result >> 15


def ask_modrinth(parts):
    """Which files Modrinth has, and which of them do nothing in a player's game."""
    parts, useless = {part.hashes["sha1"]: part for part in parts if part.hashes.get("sha1")}, []
    found = sides.ask("/version_files", dict(hashes=list(parts), algorithm="sha1")) if parts else {}
    projects = {}
    for sha1, item in found.items():
        file = next((file for file in item["files"] if file["hashes"].get("sha1") == sha1), None)
        if file and sha1 in parts:
            parts[sha1].url, parts[sha1].hashes, parts[sha1].size = file["url"], file["hashes"], file["size"]
            projects.setdefault(item["project_id"], []).append(parts[sha1])
    ids = sorted(projects)
    for start in range(0, len(ids), 100):
        for item in api_projects(ids[start:start + 100]):
            if item.get("client_side") == "unsupported":
                useless += projects.get(item["id"], [])
    return useless


def api_projects(ids):
    return catalog.api(catalog.MR, "/projects", dict(ids=json.dumps(ids)))


def ask_this_pc(parts):
    """Numbers of files that are also installed in the CurseForge app on this PC."""
    parts = {part.hashes["sha1"].lower(): part for part in parts if part.hashes.get("sha1") and not part.curse}
    try:
        folders = list(cursepack.INSTANCES.iterdir()) if parts else []
    except OSError:
        return
    for folder in folders:
        try:
            items = json.loads((folder / "minecraftinstance.json").read_bytes()).get("installedAddons") or []
        except (ValueError, OSError, AttributeError):
            continue
        for item in items:
            info = item.get("installedFile") or {}
            for value in info.get("hashes") or []:
                part = parts.get(str(value.get("value")).lower())
                if part and type(item.get("addonID")) is int and type(info.get("id")) is int:
                    part.curse = item["addonID"], info["id"]


def ask_curseforge(parts, key, status):
    """The same from CurseForge itself, for hosts with a key."""
    parts, numbers = [part for part in parts if not part.curse and part.path and part.path.stat().st_size < 64 * 1024**2], {}
    for count, part in enumerate(parts, 1):
        status(f"Looking for your mods on CurseForge   ·   {count} of {len(parts)}")
        numbers[fingerprint(part.path.read_bytes())] = part
    if not numbers:
        return
    request = urllib.request.Request("https://api.curseforge.com/v1/fingerprints/432", json.dumps(dict(fingerprints=list(numbers))).encode(),
                                     {"Accept": "application/json", "Content-Type": "application/json", "x-api-key": key, "User-Agent": version.AGENT})
    with urllib.request.build_opener(cursepack.NoRedirect()).open(request, timeout=40) as answer:
        for match in json.load(answer)["data"].get("exactMatches") or []:
            file = match.get("file") or {}
            part = numbers.get(file.get("fileFingerprint"))
            if part and type(file.get("modId")) is int and type(file.get("id")) is int:
                part.curse = file["modId"], file["id"]


def without_doubles(parts, loader):
    """Two copies of one mod stop the game. The first one stays, so the server's own come first."""
    seen, kept, read = set(), [], {}
    for part in parts:
        own = set()
        if part.folder == "mods":
            try:
                read[id(part)] = mod = sides.read(part.path, loader)
                own = {name.lower() for name in mod.main}
            except (zipfile.BadZipFile, RuntimeError, OSError, EOFError):
                pass
        name = (part.folder, cursepack.path_key(part.name))
        if name in seen or own & seen:
            continue
        seen |= own | {name}
        kept.append(part)
    return kept, read


def settings(server):
    """Settings of the mods as (file, place in the pack), and the names of files that stay out because of something private inside."""
    found, private, server = [], [], Path(server)
    for folder in sorted(server.iterdir()):
        if not folder.is_dir() or folder.name.lower() not in SETTINGS:
            continue
        for path in sorted(folder.rglob("*")):
            place = path.relative_to(server).as_posix()
            parts, ending = tuple(place.split("/")), path.suffix.lower()
            if (path.is_symlink() or not path.is_file() or not cursepack.allowed(parts) or any(part.startswith(".") or part.lower() in PRIVATE_FOLDERS for part in parts)
                    or re.search(r"(?i)user(name)?-?_?cache|player-?_?(data|volumes)|\.bak|\.old$|-\d+\.toml\.", path.name) or path.stat().st_size > 32 * 1024**2):
                continue
            if folder.name.lower() == "config" and ending not in TEXTS | PICTURES:
                continue
            if ending in TEXTS and path.stat().st_size < 4 * 1024**2:
                text = path.read_text(encoding="utf-8", errors="replace")
                if any(match["value"] is None or not HARMLESS.match(match["value"]) for match in SECRET.finditer("\n".join(line for line in text.splitlines() if not line.lstrip().startswith(("#", "//"))))):
                    private.append(place)
                    continue
            found.append((path, place))
    return found, private


def server_list(name, address):
    """Minecraft's servers.dat with this one server in it."""
    def text(value):
        raw = value.encode("utf-8")
        return struct.pack(">H", len(raw)) + raw
    entry = b"\x08" + text("name") + text(name) + b"\x08" + text("ip") + text(address) + b"\x00"
    return b"\x0a" + text("") + b"\x09" + text("servers") + b"\x0a" + struct.pack(">i", 1) + entry + b"\x00"


def first_start(game, textures, shader, loader):
    """Files that switch the chosen texture packs and the shader on. Both can be changed in the game."""
    files = {}
    if textures:
        mark = "file/" if not (1,) < worlds.number(game) < (1, 13) else ""
        chosen = [mark + name for name in textures]
        files["options.txt"] = f"resourcePacks:{json.dumps(['vanilla'] * bool(mark) + chosen)}\nincompatibleResourcePacks:{json.dumps(chosen)}\n"
    if shader:
        files["config/oculus.properties" if loader == "Forge" else "config/iris.properties"] = f"shaderPack={shader}\nenableShaders=true\n"
    return files


def make(dest, kind, name, server, game, loader, build, extras=(), with_settings=True, with_players=True, address="", key="", known=None, status=lambda text: None):
    """Write the modpack. Returns what became of everything, so the host can be told."""
    dest, server, known = Path(dest), Path(server), known or {}
    report = dict(mods=0, linked=0, inside=[], server_only=[], private=[])
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".modpack-") as work:
        work = Path(work)
        status("Looking at your mods")
        parts = [Part("mods", path.name, path, server=True) for path in sorted((server / "mods").glob("*.jar"))]
        for extra in extras:
            folder = FOLDERS[extra["kind"]]
            for file in extra["files"]:
                target = work / folder / "/".join(cursepack.safe_parts(file["name"]))
                if not target.exists():
                    status(f"Downloading {file['title']}")
                    modrinth_pack.download([file["url"]], target, file["hashes"], file["size"])
                parts.append(Part(folder, target.name, target, curse=tuple(file.get("ids") or ())))
        if with_players:
            parts += [Part("mods", path.name, path) for path in sorted((server / sides.FOLDER).glob("*.jar"))]
        parts, read = without_doubles(parts, loader)
        for part in parts:
            part.hashes, part.size = digest(part.path, "sha1", "sha512"), part.path.stat().st_size
            part.curse = part.curse or tuple(known.get(part.name) or ())
        status("Looking for your mods in the stores")
        try:
            useless = ask_modrinth(parts)
        except (OSError, ValueError, KeyError, TypeError) as error:
            if kind == MODRINTH:
                raise ValueError("Modrinth did not answer, so the pack could not name its mods. Check the internet and try again.") from error
            useless = []
        needed = set().union(*(mod.needs for number, mod in read.items() if number not in {id(part) for part in useless})) if read else set()
        useless = {id(part) for part in useless if part.server and not (id(part) in read and read[id(part)].ids & needed)}
        report["server_only"] = [part.name for part in parts if id(part) in useless]
        parts = [part for part in parts if id(part) not in useless]
        if kind == CURSE:
            ask_this_pc(parts)
            if key:
                try:
                    ask_curseforge(parts, key, status)
                except (OSError, ValueError, KeyError, TypeError):
                    pass  # These mods travel inside the file then.
        status("Writing the modpack")
        first = lambda folder: [extra["files"][0]["name"] for extra in extras if FOLDERS[extra["kind"]] == folder and extra.get("on")]
        files = first_start(game, first("resourcepacks"), (first("shaderpacks") or [""])[0], loader)
        files = {place: text.encode("utf-8") for place, text in files.items()}
        if address:
            files["servers.dat"] = server_list(name, address)
        found, report["private"] = settings(server) if with_settings else ([], [])
        report["mods"] = sum(part.folder == "mods" for part in parts)
        temporary = work / "pack"
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=4) as archive:
            linked = [part for part in parts if (part.curse if kind == CURSE else part.url.startswith("https://cdn.modrinth.com/"))]
            stamp = time.strftime("%Y.%m.%d")
            if kind == CURSE:
                archive.writestr("manifest.json", json.dumps(dict(
                    minecraft=dict(version=game, modLoaders=[dict(id=f"{loader.lower()}-{build}", primary=True)]), manifestType="minecraftModpack", manifestVersion=1,
                    name=name, version=stamp, author="", overrides="overrides", files=[dict(projectID=part.curse[0], fileID=part.curse[1], required=True) for part in linked]), indent=2))
            else:
                tag = {"Fabric": "fabric-loader", "Quilt": "quilt-loader"}.get(loader, loader.lower())
                archive.writestr("modrinth.index.json", json.dumps(dict(
                    formatVersion=1, game="minecraft", versionId=stamp, name=name, dependencies={"minecraft": game, tag: build},
                    files=[dict(path=f"{part.folder}/{part.name}", hashes={kind: part.hashes[kind] for kind in ("sha1", "sha512")}, downloads=[part.url], fileSize=part.size,
                                env=dict(client="required", server="required" if part.server else "unsupported")) for part in linked]), indent=2))
            known = {id(part) for part in linked}
            for part in parts:
                if id(part) not in known:
                    archive.write(part.path, ("overrides/" if kind == CURSE or part.server else "client-overrides/") + f"{part.folder}/{part.name}", zipfile.ZIP_STORED)
                    report["inside"].append(part.name)
            for path, place in found:
                if place not in files:
                    archive.write(path, "overrides/" + place)
            for place, data in files.items():
                archive.writestr(("overrides/" if kind == CURSE else "client-overrides/") + place, data)
        report["linked"] = len(linked)
        shutil.move(str(temporary), str(dest))
    return report