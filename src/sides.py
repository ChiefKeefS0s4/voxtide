"""Set aside mods that a dedicated server cannot use.

Four sources, strongest first: what the JAR declares, a required dependency on such a mod, Modrinth's
listing for the exact file, and a short list of well-known mods that forget to declare it. Nothing is deleted.
"""
import hashlib
import io
import json
import re
import urllib.parse
import urllib.request
import zipfile

import trust  # Applies certificate handling to all urllib requests.
import version

FOLDER = "skipped-client-mods"
API = "https://api.modrinth.com/v2"
PLATFORM = {"minecraft", "java", "forge", "Forge", "FML", "mcp", "neoforge", "fabricloader", "fabric-loader", "quilt_loader"}
# Rendering, sound and menu mods. Many Forge versions of them crash a server or do nothing there.
KNOWN = {"citresewn", "optifine", "oculus", "iris", "sodium", "rubidium", "embeddium", "magnesium", "rubidium_extra", "embeddium_extra", "embeddiumplus",
         "reeses_sodium_options", "sodiumdynamiclights", "sodiumoptionsapi", "dynamiclights", "dynamiclightsreforged", "ryoamiclights", "lambdynlights",
         "skinlayers3d", "notenoughanimations", "firstperson", "entity_texture_features", "entity_model_features", "entityculling", "betterf3",
         "ambientsounds", "presencefootsteps", "sound_physics_remastered", "chat_heads", "mousetweaks", "controlling", "fancymenu", "drippyloadingscreen",
         "zoomify", "okzoomer", "visuality", "continuity", "modmenu", "neirecipehandlers"}


class Mod:
    def __init__(self):
        self.ids, self.needs, self.client = set(), set(), False
        self.own = set()  # Without the IDs of bundled JARs.
        self.main = set()  # Without the names it only stands in for.


def read_json_mod(data, mod):
    data = data.get("quilt_loader", data) if isinstance(data, dict) else {}
    provides, depends = data.get("provides") or [], data.get("depends") or {}
    mod.ids.update(p.get("id") if isinstance(p, dict) else p for p in [data.get("id"), *provides] if p)
    mod.main.update([data["id"]] if data.get("id") else [])
    if isinstance(depends, dict):
        mod.needs.update(depends)
    else:  # Quilt lists objects or plain IDs. Optional entries are not needed.
        mod.needs.update(d["id"].split(":")[-1] if isinstance(d, dict) else str(d).split(":")[-1]
                         for d in depends if not isinstance(d, dict) or (isinstance(d.get("id"), str) and not d.get("optional")))


def read_toml_mod(text, mod):
    sections = [("", {})]
    for line in text.splitlines():
        header = re.match(r"\s*\[\[?\s*([^\]]+?)\s*\]", line)
        value = re.match(r"""\s*(\w+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^#]*))""", line)
        if header:
            sections.append((header[1], {}))
        elif value:
            sections[-1][1].setdefault(value[1], (value[2] or value[3] or value[4] or "").strip())
    for name, item in sections:
        if name == "" and item.get("clientSideOnly", "").lower() == "true":
            mod.client = True
        elif name == "mods" and item.get("modId"):
            mod.ids.add(item["modId"])
        elif name.startswith("dependencies") and item.get("modId"):
            required = item.get("mandatory", "").lower() == "true" or item.get("type", "").lower() == "required"
            if required and item.get("side", "BOTH").upper() != "CLIENT":
                mod.needs.add(item["modId"])


def read_old_forge_mod(text, mod):
    """mcmod.info, used by Forge before Minecraft 1.13."""
    try:
        data = json.loads(text, strict=False)
        for item in data.get("modList", []) if isinstance(data, dict) else data:
            mod.ids.add(str(item["modid"]))
            for need in [*(item.get("requiredMods") or []), *(item.get("dependencies") or [])]:
                mod.needs.add(str(need).split("@")[0].split(":")[-1])
    except (ValueError, TypeError, KeyError, AttributeError):
        pass


def read(source, loader, depth=0):
    """IDs a JAR provides (bundled JARs included), IDs it requires, and whether it is declared client-only."""
    mod = Mod()
    with zipfile.ZipFile(source) as jar:
        names = set(jar.namelist())
        def text(name):
            return jar.read(name).decode("utf-8-sig", "replace") if jar.getinfo(name).file_size < 2 * 1024**2 else ""
        toml = [n for n in ("META-INF/neoforge.mods.toml", "META-INF/mods.toml") if n in names]
        if loader != "NeoForge":
            toml.reverse()
        if toml and loader not in ("Fabric", "Quilt"):
            read_toml_mod(text(toml[0]), mod)
        elif loader == "Forge" and "mcmod.info" in names:
            read_old_forge_mod(text("mcmod.info"), mod)
        else:
            for name in ("quilt.mod.json", "fabric.mod.json") if loader == "Quilt" else ("fabric.mod.json", "quilt.mod.json"):
                if name not in names:
                    continue
                try:
                    data = json.loads(text(name), strict=False)
                    read_json_mod(data, mod)
                    mod.client = "client" in (data.get("environment"), (data.get("minecraft") or {}).get("environment"))
                    break
                except (ValueError, AttributeError, TypeError, KeyError):
                    continue
        mod.own = set(mod.ids)
        mod.main = mod.main or mod.own
        if depth < 3:
            for name in names:
                if name.startswith(("META-INF/jars/", "META-INF/jarjar/")) and name.endswith(".jar"):
                    try:
                        inner = read(io.BytesIO(jar.read(name)), loader, depth + 1)
                    except (zipfile.BadZipFile, RuntimeError):
                        continue
                    if not inner.client:
                        mod.ids |= inner.ids
    mod.needs -= PLATFORM | mod.ids
    return mod


def ask(path, body=None):
    request = urllib.request.Request(API + path, json.dumps(body).encode() if body else None,
                                     {"User-Agent": version.AGENT,
                                      "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.load(response)


def listed_client_only(paths):
    """Files Modrinth lists as unsupported on servers. Only file fingerprints are sent."""
    hashes = {hashlib.sha1(path.read_bytes()).hexdigest(): path for path in paths}
    if not hashes:
        return set()
    found = {digest: v["project_id"] for digest, v in ask("/version_files", dict(hashes=list(hashes), algorithm="sha1")).items()}
    ids, blocked = sorted(set(found.values())), set()
    for start in range(0, len(ids), 100):
        query = urllib.parse.quote(json.dumps(ids[start:start + 100]))
        blocked.update(p["id"] for p in ask("/projects?ids=" + query) if p.get("server_side") == "unsupported")
    return {hashes[digest] for digest, project in found.items() if project in blocked and digest in hashes}


def choose(mods, listed):
    """Return {path: reason} for the mods to set aside."""
    known = {path for path, mod in mods.items() if {i.lower() for i in mod.own or mod.ids} & KNOWN}
    out = {path: "declared client-only" for path, mod in mods.items() if mod.client}

    def missing(path, removed):
        """IDs this mod needs that only the removed mods provide."""
        kept = set().union(*(m.ids for p, m in mods.items() if p not in removed))
        gone = set().union(*(mods[p].ids for p in removed)) if removed else set()
        return (mods[path].needs & gone) - kept

    changed = True
    while changed:  # A mod that requires a client-only mod cannot load on a server either.
        changed = False
        for path in mods:
            if path not in out:
                lost = missing(path, out)
                if lost:
                    out[path] = "needs client-only " + ", ".join(sorted(lost))
                    changed = True
    # Without an ID there is no way to tell whether another mod needs the file, so leave it.
    extra = {path for path in set(listed) | known if path not in out and mods[path].ids}
    changed = True
    while changed:  # Listings can be wrong about libraries. Keep whatever a server mod still requires.
        changed = False
        removed = set(out) | extra
        lost = set().union(*(missing(p, removed) for p in mods if p not in removed))
        for path in list(extra):
            if mods[path].ids & lost:
                extra.discard(path)
                changed = True
    out.update((path, "listed as client-only on Modrinth" if path in listed else "known to work only in the player's game") for path in extra)
    return out


def set_aside(target, loader, status, trusted=()):
    """Move client-only mods out of target/mods. Returns the kept count and report lines."""
    status("Checking which mods belong on a server…")
    mods, note = {}, []
    for path in sorted((target / "mods").rglob("*.jar")):
        try:
            mods[path] = read(path, loader)
        except (zipfile.BadZipFile, RuntimeError, EOFError):  # One bad file does not have to spoil a whole pack.
            (target / FOLDER).mkdir(exist_ok=True)
            path.replace(target / FOLDER / path.name)
            note.append(f"Damaged: {path.name}")
    try:
        listed = listed_client_only([p for p in mods if p.name not in trusted])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        listed, note = set(), note + ["Modrinth was unavailable, so only declared client mods were checked."]
    out = choose(mods, listed)
    if out:
        (target / FOLDER).mkdir(exist_ok=True)
    for path in out:
        path.replace(target / FOLDER / path.name)
    return len(mods) - len(out), note + [f"Client-only: {p.name} ({reason})" for p, reason in out.items()]
