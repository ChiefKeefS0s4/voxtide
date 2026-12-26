"""Import CurseForge manifests or server ZIPs without executing bundled installers."""
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import stat
import tempfile
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath

import sides
import system
import trust  # Applies certificate handling to all urllib requests.
import version

INSTANCES = Path.home() / ("Documents" if system.MAC else "") / "curseforge/minecraft/Instances"
LOADERS = {"forge": "Forge", "fabric": "Fabric", "neoforge": "NeoForge", "quilt": "Quilt"}
FOLDERS = {"mods", "config", "defaultconfigs", "kubejs", "scripts", "global_packs",
           "openloader", "globalpacks", "datapacks", "paxi", "resources", "patchouli_books",
           "data", "moonlight-global-datapacks", "addonpacks", "crafttweaker", "structurepacks", "pfm",
           "configureddefaults", "tacz", "fiskheroes", "tlm_custom_pack"}
MAX_MANIFEST = 4 * 1024**2
BAD_COMPONENT = re.compile(r'[<>:"|?*\x00-\x1f]')


@dataclass
class Pack:
    path: Path
    name: str
    game: str
    loader: str
    build: str
    manifest: dict
    required: list
    entries: list
    stamp: tuple
    origin: dict = None  # Its page and version in a store, if known.

    def check(self, preset):
        if self.stamp != stamp(self.path):
            raise ValueError("The ZIP changed. Select it again to refresh the pack.")
        if self.manifest and (self.game != preset["minecraft_version"] or self.loader != preset["loader"]):
            raise ValueError("The Minecraft version or loader no longer matches the pack. Select it again.")
        if preset["loader"] in ("Custom", "Vanilla"):
            raise ValueError("Choose the mod loader for this pack.")


def stamp(path):
    item = path.stat()
    return item.st_size, item.st_mtime_ns


def path_key(text):
    """The same for all spellings that a drive may take for one file: upper and lower case, and letters like ü in one or two parts."""
    return unicodedata.normalize("NFC", text).casefold()


def safe_parts(text):
    parts = text.replace("\\", "/").split("/")
    if any(not part or part in (".", "..") or part.endswith((" ", ".")) or
           BAD_COMPONENT.search(part) or PureWindowsPath(part).is_reserved() for part in parts):
        raise ValueError("Unsafe path in modpack: " + text[:160])
    return tuple(parts)


def allowed(parts):
    if len(parts) < 2 or parts[0].lower() not in FOLDERS:
        return False
    if parts[0].lower() == "mods":
        return parts[-1].lower().endswith(".jar") and (
            len(parts) == 2 or len(parts) == 3 and re.fullmatch(r"\d+(\.\d+)+", parts[1]))
    return (not any(p.lower() in ("client_scripts", "logs", "backups", ".git") for p in parts)
            and not parts[-1].lower().endswith((".exe", ".cmd", ".ps1", ".bat", ".sh", ".dll", ".lnk", ".jar", ".env")))


def read_manifest(data):
    if data.get("manifestType", "minecraftModpack") != "minecraftModpack" or data.get("manifestVersion", 1) != 1:
        raise ValueError("Choose a CurseForge Minecraft modpack ZIP.")
    mc = data["minecraft"]
    game = mc["version"]
    loaders = mc["modLoaders"]
    item = next((v for v in loaders if v.get("primary")), loaders[0])
    kind, _, version = item["id"].lower().partition("-")
    loader = LOADERS.get(kind)
    if not loader or not re.fullmatch(r"\d+(\.\d+){1,3}", game):
        raise ValueError(f"Unsupported game or loader: {game} / {item['id']}.")
    if version.endswith("-"+game) and loader in ("Fabric", "Quilt"):
        version = version[:-len(game)-1]
    if not re.fullmatch(r"\d[\w.+-]{0,62}", version):
        raise ValueError("This pack does not specify a supported loader build.")
    required = []
    for entry in data["files"]:
        if entry.get("required", True) is False:
            continue
        key = entry["projectID"], entry["fileID"]
        if not all(type(i) is int and 0 < i < 2**31 for i in key):
            raise ValueError("Invalid project or file ID in the modpack.")
        required.append(key)
    if len(required) > 5000:
        raise ValueError("Too many files in this manifest.")
    return game, loader, version, list(dict.fromkeys(required))


def inspect(path):
    original = stamp(path)
    with zipfile.ZipFile(path) as z:
        if len(z.infolist()) > 100000:
            raise ValueError("This modpack has too many ZIP entries.")
        files = []
        for info in z.infolist():
            if info.is_dir():
                continue
            parts = safe_parts(info.filename)
            if parts[0] == "__MACOSX":
                continue
            if stat.S_ISLNK(info.external_attr >> 16) or info.flag_bits & 1:
                raise ValueError("Linked or encrypted ZIP entries are unsupported.")
            files.append((parts, info))
        manifests = [(p, i) for p, i in files if len(p) <= 2 and p[-1].lower() == "manifest.json"
                     and (len(p) == 1 or p[0].lower() not in FOLDERS)]
        manifests.sort(key=lambda pair: len(pair[0]))
        data, entries, required = {}, [], []
        game = loader = build = ""
        if manifests:
            parts, meta = manifests[0]
            if meta.file_size > MAX_MANIFEST:
                raise ValueError("Manifest too large.")
            try:
                data = json.loads(z.read(meta).decode("utf-8-sig"))
                game, loader, build, required = read_manifest(data)
                prefix = parts[:-1] + safe_parts((data.get("overrides") or "overrides").rstrip("/"))
            except (TypeError, AttributeError, KeyError, IndexError, json.JSONDecodeError) as exc:
                raise ValueError("Invalid CurseForge manifest. Choose an exported Minecraft profile ZIP.") from exc
        else:
            roots = {p[:idx] for p, _ in files for idx in (0,1,2)
                     if len(p)>idx+1 and p[idx].lower()=="mods" and p[-1].lower().endswith(".jar")}
            if not roots:
                raise ValueError("This ZIP is not a modpack the launcher can read. It has neither a CurseForge list of mods nor a folder with mods. Choose the pack's ZIP from CurseForge or its Server Files.")
            prefix = min(roots,key=len)
            if sum(len(r)==len(prefix) for r in roots)>1:
                raise ValueError("Choose a ZIP containing just one server pack.")
        seen = set()
        size = 0
        for parts, info in files:
            if parts[:len(prefix)] == prefix:
                rest = parts[len(prefix):]
            elif data and parts[:len(manifests[0][0])-1] == manifests[0][0][:-1]:
                # Some server archives put bundled mods alongside the manifest.
                rest = parts[len(manifests[0][0])-1:]
            else:
                continue
            if not allowed(rest):
                continue
            dest = "/".join(rest)
            if path_key(dest) in seen:
                raise ValueError("Duplicate path in modpack: "+dest)
            seen.add(path_key(dest))
            size += info.file_size
            if size > 12*1024**3 or info.file_size > 1024**3:
                raise ValueError("Modpack contents exceed the size limit.")
            entries.append((info.filename, dest))
        if not required and not any(dest.lower().startswith("mods/") for _,dest in entries):
            raise ValueError("There are no mods in this ZIP, so it cannot become a modded server. Choose the pack's ZIP from CurseForge or its Server Files.")
        name = BAD_COMPONENT.sub("-", str(data.get("name") or path.stem)).strip(" .")[:80].strip(" .")
        return Pack(path, name or "My Server", game, loader, build, data, required, entries, original)


def write_export(pack, output):
    # Rebuild a server-only copy of the input archive. Never include the API key or local cache.
    with zipfile.ZipFile(pack.path) as source, zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED, compresslevel=2) as dst:
        if pack.manifest:
            clean = {k: pack.manifest[k] for k in ("name","version","author","minecraft","files","manifestType","manifestVersion") if k in pack.manifest}
            clean["overrides"] = "overrides"
            dst.writestr("manifest.json", json.dumps(clean))
        for name, rel in pack.entries:
            with source.open(name) as src, dst.open(("overrides/" if pack.manifest else "")+rel, "w") as out:
                shutil.copyfileobj(src, out, 1024*1024)


def local_files(required, profile):
    result = {}
    folders = [profile] if profile else []
    if INSTANCES.is_dir():
        folders.extend(INSTANCES.iterdir())
    for directory in folders:
        if len(result) == len(required):
            break
        try:
            items = json.loads((directory / "minecraftinstance.json").read_bytes()).get("installedAddons") or []
        except (ValueError, OSError, AttributeError):
            continue
        for item in items:
            info = item.get("installedFile") or {}
            key = item.get("addonID"), info.get("id")
            if key not in required or key in result:
                continue
            name = item.get("fileNameOnDisk") or info.get("fileName")
            if not name or Path(name).name != name:
                continue
            if item.get("categoryClassID") in (12,6552) or name.lower().endswith(".zip"):
                result[key] = None  # Resource pack, shader, world or other non-mod file.
                continue
            path = directory / "mods" / name
            if name.lower().endswith(".jar.disabled"):
                name = name[:-9]  # Switched off in this profile, but this pack requires it.
            if not name.lower().endswith(".jar"):
                continue
            if path.is_file():
                result[key] = (name, path, info.get("hashes") or [])
    return result


def clean_url(url):
    """CurseForge returns some file names unescaped."""
    return urllib.parse.quote(url, safe="%/:=&?~#+!$,;'@()*")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def api_files(pairs, token):
    # Restrict the credential to the official API. Download requests are separate.
    result = {}
    client = urllib.request.build_opener(NoRedirect())
    for start in range(0,len(pairs),50):
        group = pairs[start:start+50]
        req = urllib.request.Request("https://api.curseforge.com/v1/mods/files",
            data=json.dumps({"fileIds":[f for _,f in group]}).encode(),
            headers={"Accept":"application/json","Content-Type":"application/json",
                     "x-api-key":token, "User-Agent":version.AGENT})
        try:
            with client.open(req, timeout=35) as response:
                items = json.load(response)["data"]
        except (OSError,ValueError,KeyError) as exc:
            raise ValueError("CurseForge did not answer. The internet is down, or your key is not valid. Check both, or install the pack in the CurseForge app first.") from exc
        for item in items:
            key = item.get("modId"),item.get("id")
            if key not in group or item.get("gameId") != 432:
                continue
            name = item.get("fileName") or ""
            if name.lower().endswith(".zip"):
                result[key] = None
                continue
            url = clean_url(item.get("downloadUrl") or "")
            if not url or not item.get("isAvailable",True) or not name.lower().endswith(".jar"):
                continue
            parsed = urllib.parse.urlsplit(url)
            if parsed.scheme == "https" and (parsed.hostname or "").endswith((".forgecdn.net",".curseforge.com")):
                result[key] = (name, url, item.get("hashes") or [])
    return result


def copy_mod(record, dest):
    name, src, hashes = record
    expected = next((h["value"].lower() for h in hashes if re.fullmatch(r"[\da-fA-F]{40}", h.get("value",""))),None)
    if isinstance(src, Path):
        stream = src.open("rb")
    else:
        if not expected:
            raise ValueError("CurseForge supplied no SHA-1 for "+name)
        import modrinth_pack  # Late, because it builds on this module.
        stream = modrinth_pack.open_file(src)
    sha = hashlib.sha1()
    with stream, dest.open("xb") as out:
        for chunk in iter(lambda:stream.read(1024**2), b""):
            sha.update(chunk)
            out.write(chunk)
            if out.tell()>1024**3:
                raise ValueError("File too large: "+name)
    if expected and sha.hexdigest()!=expected:
        raise ValueError("File does not match the CurseForge version: "+name)


def prepare(pack, target, profile, token, status):
    status("Matching the pack to your installed CurseForge mods…")
    found = local_files(set(pack.required), profile)
    missing = [key for key in pack.required if key not in found]
    if missing and token:
        status(f"Looking up {len(missing)} files on CurseForge…")
        found.update(api_files(missing, token))
        missing = [key for key in missing if key not in found]
    if missing:
        detail = ", ".join(f"{p}/{f}" for p,f in missing[:4])
        count = "1 required CurseForge file is" if len(missing)==1 else f"{len(missing)} required CurseForge files are"
        raise ValueError(f"{count} missing (project/file: {detail}).\n\n"
            "This is the player version of the pack. The simplest way is its Server Pack: open the pack under Modpacks, CurseForge, and download that one. "
            "It also works if the pack is installed in the CurseForge app on this PC, or after connecting CurseForge under Launcher.")
    jobs = []
    skipped = []
    mods = target / "mods"
    mods.mkdir()
    used = set()
    for key in pack.required:
        record = found[key]
        if record is None:
            skipped.append(f"Non-JAR entry {key[0]}/{key[1]}")
            continue
        name = record[0]
        if len(safe_parts(name))!=1 or path_key(name) in used:
            raise ValueError(f"Invalid or duplicate mod filename: {name}")
        used.add(path_key(name))
        jobs.append((record,mods/name))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(copy_mod,record,dest):record[0] for record,dest in jobs}
        for n,future in enumerate(concurrent.futures.as_completed(futures),1):
            try:
                future.result()
            except Exception as exc:
                raise ValueError(f"{futures[future]} could not be added. {trust.explain(exc)}") from exc
            if n%10==0 or n==len(jobs):
                status(f"Preparing CurseForge files   ·   {n} of {len(jobs)}")
    status("Applying server configs and bundled mods…")
    with zipfile.ZipFile(pack.path) as z:
        for original, relative in pack.entries:
            path = target / relative
            path.parent.mkdir(parents=True,exist_ok=True)
            if path.exists():
                with z.open(original) as src, path.open("rb") as installed:
                    for block in iter(lambda:src.read(1024**2), b""):
                        if installed.read(len(block)) != block:
                            raise ValueError("Conflicting copies of "+relative)
                    if installed.read(1):
                        raise ValueError("Conflicting copies of "+relative)
            else:
                with z.open(original) as src, path.open("xb") as out:
                    shutil.copyfileobj(src,out,1024**2)
    count, client = sides.set_aside(target, pack.loader, status)
    skipped += client
    if not count:
        raise ValueError("Every mod of this pack only works in the player's game. A server needs none of them. Choose a different pack.")
    report = {"name":pack.name,"loader_version":pack.build,"installed_mods":count,
              "optional_files_omitted":len(pack.manifest.get("files",[]))-len(pack.required),"skipped":skipped}
    (target/"curseforge-import.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    status(f"Prepared {count} server mods.")
