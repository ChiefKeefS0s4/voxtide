"""A server made from a modpack follows its pack: it knows where it comes from, finds newer versions and moves over to one.

Nothing in here touches a window. Everything an update replaces moves into backups/modpack, together with a list of what
was done. So there is always a way back, even if the power goes out in the middle of it.
"""
import dataclasses
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
import urllib.parse
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import catalog
import cursepack
import hosting
import modrinth_pack
import provision
import sides
from catalog import CF, MR

NOTE = "follow.json"      # In the folder Console of the server
KEPT = "backups/modpack"  # What updates replaced, one folder for each
STEPS = "steps.json"
WORK = ".renew-"          # A new version waits in here until the server is off
OFF = ".disabled"
BIG = 32 * 1024 ** 2      # Nobody's settings are that large. Some mods keep data in there.
STAGES = ("release", "beta", "alpha")
key_of = cursepack.path_key


# What is remembered

def read_note(server):
    try:
        note = json.loads((Path(server) / "Console" / NOTE).read_text(encoding="utf-8"))
        return note if isinstance(note, dict) and isinstance(note.get("files"), dict) else {}
    except (OSError, ValueError):
        return {}


def write(path, data):
    """Complete or not at all. A half-written note would be worse than an old one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".tmp")
    partial.write_text(json.dumps(data, indent=1), encoding="utf-8")
    os.replace(partial, path)


def save_note(server, note):
    write(Path(server) / "Console" / NOTE, note)


def digest(path):
    found = hashlib.sha1()
    with open(path, "rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            found.update(block)
    return found.hexdigest()


def listing(base):
    """{place: fingerprint} of everything a pack brings along."""
    tops = [top for top in Path(base).iterdir() if top.is_dir() and top.name.lower() in cursepack.FOLDERS]
    return {path.relative_to(base).as_posix(): digest(path) for top in tops for path in sorted(top.rglob("*")) if path.is_file()}


def is_mod(place):
    return key_of(place).startswith("mods/")


def ids_of(path, loader):
    """What a mod calls itself. Libraries often say nothing."""
    try:
        return sorted(sides.read(path, loader).main)
    except (OSError, RuntimeError, EOFError, zipfile.BadZipFile):
        return []


def number_in(pack, title=""):
    """The version a pack from a file calls itself, or the number in the name of the file."""
    said = str(pack.manifest.get("versionId") or pack.manifest.get("version") or "").strip()
    found = re.search(r"(?i)v?\d[\w.+]*$", pack.path.stem if not title else re.sub(re.escape(title), "", pack.path.stem, flags=re.I).strip())
    return said[:40] or (found[0] if found else "")


def begin(server, staging, pack, preset):
    """Note what a fresh server got from its pack."""
    files, number = listing(staging), number_in(pack)
    facts = pack.origin or dict(title=re.sub(r"[\s_-]*v?" + re.escape(number) + "$", "", pack.name) or pack.name, number=number)
    save_note(server, dict(facts, name=pack.name, game=preset["minecraft_version"], loader=preset["loader"], build=pack.build, auto=False, files=files,
                           mods={place: ids_of(Path(staging) / place, preset["loader"]) for place in files if is_mod(place)}))


# Where a pack comes from

def identify(path):
    """The page of an MRPACK that came from a file. Modrinth is only sent its fingerprint."""
    found = sides.ask(f"/version_file/{digest(path)}?algorithm=sha1")
    project = sides.ask("/project/" + urllib.parse.quote(found["project_id"], safe=""))
    return origin(MR, project["id"], project["title"], "https://modrinth.com/modpack/" + project["slug"], catalog.about(MR, found))


def origin(provider, project, title, link, facts):
    return dict(facts, provider=provider, project=str(project), title=title, link=link)


def recognise(server, game, loader):
    """A server from before Voxtide noted this. Its pack counts only if the version and the mods agree."""
    try:
        report = json.loads((Path(server) / "modrinth-import.json").read_text(encoding="utf-8"))
        name, number = str(report["name"]), str(report["version"])
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    jars = [path for path in (Path(server) / "mods").glob("*.jar*") if path.name.endswith((".jar", ".jar" + OFF))]
    known = {item["id"] for item in sides.ask("/version_files", dict(hashes=[digest(path) for path in jars], algorithm="sha1")).values()} if jars else set()
    for project in catalog.search(MR, name, game, loader, "Relevance")[0][:5] if len(known) > 2 else ():
        for item in catalog.api(MR, f"/project/{project.id}/version", dict(include_changelog="false")):
            if item["version_number"] != number or game not in item["game_versions"] or loader.lower() not in item["loaders"]:
                continue
            named = {part.get("version_id") for part in item.get("dependencies") or []}
            if len(known & named) >= max(3, .7 * len(known)):
                return dict(origin(MR, project.id, project.title, project.link, catalog.about(MR, item)), name=name, game=game, loader=loader,
                            build=str(report.get("loader_version") or ""), files={}, mods={})
    return {}


def baseline(server, note, status):
    """Fill in what the version that runs now once brought, for a server that was recognised later."""
    if note["files"] or note.get("provider") != MR:
        return note
    server, files = Path(server), {}
    try:
        with tempfile.TemporaryDirectory(dir=server, prefix=WORK) as work:
            entry = catalog.mrpack(sides.ask("/version/" + urllib.parse.quote(note["version"], safe="")))
            path = Path(work) / "old.mrpack"
            modrinth_pack.download([entry["url"]], path, entry["hashes"], entry["size"], status)
            pack = modrinth_pack.inspect(path)
            files.update((item["path"], item["hashes"]["sha1"].lower()) for item in pack.required)
            with zipfile.ZipFile(path) as archive:
                for inner, place in pack.entries:
                    files[place] = hashlib.sha1(archive.read(inner)).hexdigest()
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile):
        return note  # Its author has removed it. Then every mod counts as the host's own and stays.
    here = {place: next((server / name for name in (place, place + OFF) if (server / name).is_file()), None) for place in files if is_mod(place)}
    # A mod that is not here was sorted out back then, because only players need it.
    return dict(note, files={place: mark for place, mark in files.items() if here.get(place, True)}, mods={place: ids_of(path, note["loader"]) for place, path in here.items() if path})


# Newer versions

@dataclass
class Fresh:
    """A version the pack could move to."""
    id: str
    number: str
    date: str
    link: str
    facts: dict = field(repr=False)
    entry: object = field(repr=False)


def rank(number, game):
    """The numbers in a version. Many authors put Minecraft's own version in there as well."""
    return [int(part) for part in re.findall(r"\d+", re.sub(rf"(?<![\d.]){re.escape(game)}(?![\d.]*\d)", " ", number))][:4]


def look(note, key=""):
    """The newest version for the same Minecraft and loader, or None. Second, the newest one for another Minecraft."""
    game, loader = note["game"], note["loader"]
    if note.get("provider") == MR:
        found = catalog.api(MR, f"/project/{urllib.parse.quote(note['project'], safe='')}/version", dict(include_changelog="false"))
        found = [(item, item["game_versions"], {kind.lower() for kind in item["loaders"]}) for item in found if catalog.mrpack(item)]
    elif note.get("provider") == CF and key:
        found = catalog.api(CF, f"/mods/{int(note['project'])}/files", dict(pageSize=50), key)["data"]
        found += catalog.api(CF, f"/mods/{int(note['project'])}/files", dict(pageSize=50, gameVersion=game, modLoaderType=catalog.LOADERS[loader]), key)["data"]
        found = [(item, item["gameVersions"], {kind.lower() for kind in item["gameVersions"]}) for item in found
                 if not item.get("isServerPack") and item["fileName"].lower().endswith(".zip")]
    else:
        return None, None
    best = other = None
    for item, games, loaders in found:
        facts = catalog.about(note["provider"], item, note.get("title", ""))
        if facts["version"] == note["version"] or facts["date"] <= note["date"] or STAGES.index(facts["stage"]) > STAGES.index(note.get("stage", "release")):
            continue
        fresh = Fresh(facts["version"], facts["number"], facts["date"], page(note, facts["version"]), facts, item)
        if game in games and loader.lower() in loaders:
            if rank(facts["number"], game) >= rank(note["number"], game) and (best is None or fresh.date > best.date):  # Authors still mend older lines.
                best = fresh
        elif any(number(each) > number(game) for each in games) and (other is None or fresh.date > other.date):
            other = fresh
            other.game = max((each for each in games if re.fullmatch(r"\d+(\.\d+)+", each)), key=number, default="")
    return best, other


def number(version):
    return tuple(int(part) for part in version.split(".")) if re.fullmatch(r"\d+(\.\d+)+", version) else ()


def page(note, version=None):
    """The address where friends get this version."""
    link, version = str(note.get("link") or ""), version or note.get("version")
    if not re.fullmatch(r"https://(modrinth\.com|www\.curseforge\.com)/[\w/.%-]+", link):
        return ""  # The note can come from a friend's ZIP, and this address is opened in the browser.
    if not re.fullmatch(r"[\w.-]+", str(version or "")):
        return link
    return link + ("/version/" if note.get("provider") == MR else "/files/") + str(version)


@dataclass
class Change:
    """What an update means for the server. Names of mods, ready to read."""
    newer: list = field(default_factory=list)
    added: list = field(default_factory=list)
    gone: list = field(default_factory=list)
    edited: list = field(default_factory=list)  # Settings the host had changed, and the pack has now changed as well.


def preview(note, fresh, key=""):
    """What the store says about a version before anything is downloaded: the change, the author's notes, and whether those are HTML."""
    if note["provider"] == CF:
        try:
            return None, catalog.api(CF, f"/mods/{int(note['project'])}/files/{int(fresh.id)}/changelog", {}, key)["data"] or "", True
        except (OSError, ValueError, KeyError, TypeError):
            return None, "", True
    old, new = (sides.ask("/version/" + urllib.parse.quote(version, safe="")) for version in (note["version"], fresh.id))
    before, after = ({part["project_id"]: part.get("version_id") for part in item.get("dependencies") or [] if part.get("project_id")} for item in (old, new))
    wanted, names = sorted(project for project in {**before, **after} if before.get(project) != after.get(project) or (project in before) != (project in after)), {}
    for start in range(0, len(wanted), 100):
        for item in sides.ask("/projects?ids=" + urllib.parse.quote(json.dumps(wanted[start:start + 100]))):
            if item.get("server_side") != "unsupported":
                names[item["id"]] = item["title"]
    pick = lambda test: sorted((name for project, name in names.items() if test(project)), key=str.lower)
    change = Change(pick(lambda project: project in before and project in after), pick(lambda project: project not in before), pick(lambda project: project not in after))
    return change, new.get("changelog") or "", False


# Getting ready while the server still runs

@dataclass
class Renewal:
    """A new version, downloaded and checked, that waits for the server to stop."""
    work: Path
    pack: object
    files: dict
    mods: dict
    args: list = None  # The new way to start, if the loader changed

    @property
    def staging(self):
        return self.work / "pack"

    @property
    def loader(self):
        return self.work / "loader"

    def drop(self):
        shutil.rmtree(self.work, ignore_errors=True)


def size_of_file(path):
    return path.stat().st_size if path.is_file() else 0


def size_of(folder):
    return sum(path.stat().st_size for path in Path(folder).rglob("*") if path.is_file()) if Path(folder).is_dir() else 0


def obtain(note, fresh, folder, key, status):
    """Download the pack file of a version."""
    project = catalog.Project(note["provider"], note["project"], note.get("title") or "", "", "", 0, "", note.get("link") or "")
    entry = catalog.mrpack(fresh.entry) if note["provider"] == MR else fresh.entry
    return catalog.obtain(project, catalog.Version(fresh.number, entry, note["game"], note["loader"], fresh.facts), Path(folder), key, status)


def prepare(server, note, pack, preset, java, world, key, status):
    """Everything that needs the internet or takes long. Changes nothing on the server."""
    server, game, loader = Path(server), note["game"], note["loader"]
    if pack.game and pack.game != game:
        raise ValueError(f"This version of the modpack is for Minecraft {pack.game}, but your server runs {game}. A world does not always survive that. Make a new server from the pack instead.")
    if pack.loader and pack.loader != loader:
        raise ValueError(f"This version of the modpack needs {pack.loader}, but your server uses {loader}. Make a new server from the pack instead.")
    weight = sum(item["fileSize"] for item in pack.required if isinstance(item, dict)) + pack.path.stat().st_size * 2
    if shutil.disk_usage(server).free < weight + size_of(server / world) + 2 ** 30:
        raise ValueError("There is not enough free space on this drive for the new version and a backup of your world. Delete old backups or other files, then try again.")
    renewal = Renewal(Path(tempfile.mkdtemp(dir=server, prefix=WORK)), dataclasses.replace(pack, game=game, loader=loader), {}, {})
    try:
        renewal.staging.mkdir()
        provision.pack_handler(pack).prepare(renewal.pack, renewal.staging, None, key, status)
        if pack.build and pack.build != note.get("build"):
            renewal.loader.mkdir()
            renewal.args = provision.install(renewal.loader, dict(preset, loader_version=pack.build), None, java, status)
        renewal.files = listing(renewal.staging)
        renewal.mods = {place: ids_of(renewal.staging / place, loader) for place in renewal.files if is_mod(place)}
        return renewal
    except BaseException:
        renewal.drop()
        raise


def related(note, renewal, server):
    """Whether a pack from a file is the one this server was made from: at least a third of its mods are the same."""
    before = {name for ids in note["mods"].values() for name in ids}
    if not before:  # Made by an older Voxtide, which kept no list.
        before = {name for path in (Path(server) / "mods").glob("*.jar") for name in ids_of(path, note["loader"])}
    after = {name for ids in renewal.mods.values() for name in ids}
    return not before or not after or len(before & after) * 3 >= min(len(before), len(after))


# What has to move

@dataclass
class Plan:
    out: list  # Places that move into the backup
    put: dict  # {place: where the new file waits}
    change: Change


def letters(place):
    """A file name without its version, for mods that do not say who they are."""
    return re.sub(r"[^a-z]+", "", re.split(r"[-_ +]v?\d", Path(place).name.lower())[0])


def plan(server, note, renewal, name=lambda path: path.stem):
    """Compare three things: what the pack once brought, what is here now, and what the new version brings.

    The host's own mods stay, and what was switched off or taken out stays that way. A setting only changes where the pack changed it.
    """
    server, change, out, put = Path(server), Change(), [], {}
    old = {key_of(place): (place, mark) for place, mark in note["files"].items()}
    new = {key_of(place): (place, mark) for place, mark in renewal.files.items()}
    folder, here = server / "mods", {}
    for path in sorted(folder.rglob("*")) if folder.is_dir() else ():
        place = path.relative_to(server).as_posix()
        if path.is_file() and place.lower().endswith((".jar", ".jar" + OFF)):
            on = not place.lower().endswith(OFF)
            here.setdefault(key_of(place if on else place[:-len(OFF)]), []).append((place, on))
    ids = {key_of(place): set(each) for place, each in note["mods"].items()}
    own = {spot: set(ids_of(server / here[spot][0][0], note["loader"])) for spot in here if spot not in old}
    fresh = {key_of(place): set(each) for place, each in renewal.mods.items()}
    present = set().union(*own.values(), *(ids.get(spot, set()) for spot in here if spot in old))
    refused = set().union(*(each for spot, each in ids.items() if spot not in here)) - present  # The host took these out.
    stays, brought = set(), set()
    for spot, mods in fresh.items():
        if mods & refused:
            continue
        brought |= mods
        place, mark = new[spot]
        before = [each for each in ids if each in here and (each == spot or ids[each] & mods or not mods and not ids[each] and letters(each) == letters(spot))]
        off = before and not any(on for each in before for _, on in here[each])
        if spot in here and any(digest(server / each) == mark for each, _ in here[spot]):
            stays.add(spot)
            continue
        put[place + (OFF if off else "")] = renewal.staging / place
        (change.newer if before else change.added).append(name(renewal.staging / place))
    same = {letters(place) for place in renewal.mods if not renewal.mods[place]}
    for spot, copies in here.items():
        if spot in stays:
            continue
        if spot in old:
            mods = ids.get(spot, set())
            if not (mods & brought or not mods and letters(spot) in same) and any(on for _, on in copies):
                change.gone.append(name(server / copies[0][0]))
        elif not (own[spot] & brought or spot in fresh):
            continue  # The host's own.
        out += [place for place, _ in copies]
    for spot, (place, mark) in new.items():
        if is_mod(place):
            continue
        path, before = server / place, old.get(spot, ("", ""))[1]
        if before == mark or path.is_dir():
            continue  # The pack did not touch it.
        if path.is_file():
            now = digest(path)
            if now == mark:
                continue
            if before and now != before:
                change.edited.append(place)
            out.append(place)
        put[place] = renewal.staging / place
    for spot, (place, mark) in old.items():
        if spot not in new and not is_mod(place) and (server / place).is_file() and digest(server / place) == mark:
            out.append(place)
    for names in (change.newer, change.added, change.gone):
        names.sort(key=str.lower)
    return Plan(out, put, change)


# The change itself, with the server off

LOOSE = {"user_jvm_args.txt", "installer.log", "eula.txt", "logs", "mods", "config", "server.properties"}  # Not the loader's, or changed by the host.


def move(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    hosting.swap(source, target)


def renew(server, note, renewal, found, world=""):
    """Swap the new version in. world names the backup that was just made. Returns the new note, or puts everything back and raises."""
    server = Path(server)
    kept = server / KEPT / time.strftime("%Y-%m-%d_%H-%M-%S")
    while kept.exists():
        kept = kept.with_name(kept.name + "+")
    console, preset = server / "Console", server / "server-preset.json"
    text = lambda path: path.read_text(encoding="utf-8-sig") if path.is_file() else ""
    parts = [path.name for path in renewal.loader.iterdir() if path.name.lower() not in LOOSE] if renewal.args is not None else []
    data = json.loads(text(preset))
    swapped = [pair for pair in zip(data.get("args") or [], renewal.args or []) if pair[0] != pair[1]]
    steps = dict(state="moving", time=time.time(), world=str(world), out=found.out, put={place: digest(path) for place, path in found.put.items()},
                 loader=parts, had=[name for name in parts if (server / name).exists()], args=swapped, note=note, preset=text(preset), care=text(console / "care.json"))
    if (server / "config").is_dir():  # Mods rewrite their settings when they start, and an older mod may not understand what a newer one wrote.
        shutil.copytree(server / "config", kept / "settings", ignore=lambda folder, names: [name for name in names if size_of_file(Path(folder) / name) > BIG])
    write(kept / STEPS, steps)
    try:
        for place in found.out:
            move(server / place, kept / "files" / place)
        for place, path in found.put.items():
            move(path, server / place)
        for name in parts:
            if name in steps["had"]:
                move(server / name, kept / "loader" / name)
            move(renewal.loader / name, server / name)
        if renewal.args is not None:
            preset.write_text(json.dumps(dict(data, args=renewal.args, loader_version=renewal.pack.build), indent=2), encoding="utf-8")
        change_command(server, swapped)
        look_after(console / "care.json", steps["care"], server, found, renewal)
        facts = renewal.pack.origin or {key: note[key] for key in ("provider", "project", "title", "link") if key in note}
        fresh = dict(facts, name=renewal.pack.name, game=note["game"], loader=note["loader"], build=renewal.pack.build or note.get("build", ""),
                     files=renewal.files, mods=renewal.mods, auto=bool(note.get("auto")), trial=kept.name, last=kept.name)
        steps.update(state="done", mods=sorted(path.name for path in (server / "mods").iterdir()))
        write(kept / STEPS, steps)
        save_note(server, fresh)
        return fresh
    except BaseException:
        undo(server, kept.name)
        raise


def look_after(file, text, server, found, renewal):
    """The check before a start trusts what the pack brings. A mod with blocks in the world must never be switched off just because its file has a new name."""
    try:
        care = json.loads(text)
    except ValueError:
        care = {}
    care = care if isinstance(care, dict) else {}
    names = {Path(place).name for place in found.put if is_mod(place) and not place.endswith(OFF)}
    names |= {Path(place).name for place in renewal.files if is_mod(place) and (server / place).is_file()}
    left = {Path(place).name for place in found.out}
    kept = {name for name in care.get("kept") or [] if name not in left} | names
    good = {name: size for name, size in (care.get("good") or {}).items() if name not in left}
    off = {name: why for name, why in (care.get("off") or {}).items() if name not in left}
    write(file, dict(good=good, kept=sorted(kept), off=off))


def change_command(server, pairs):
    """A loader's new version has its files elsewhere, and the saved start command names them."""
    path = Path(server) / "Console" / "config.yaml"
    if pairs and path.is_file():
        text = path.read_text(encoding="utf-8")
        for old, new in pairs:
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8")


# The way back

def read_steps(server, name):
    try:
        steps = json.loads((Path(server) / KEPT / name / STEPS).read_text(encoding="utf-8")) if name else {}
        return steps if isinstance(steps, dict) else {}
    except (OSError, ValueError):
        return {}


def remove(path):
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def undo(server, name, trial=False):
    """Bring back everything one update replaced, except the world. Can be repeated if it was interrupted.

    trial means the new version never ran. Then what the repair did for it goes as well.
    """
    server, steps = Path(server), read_steps(server, name)
    if not steps or steps["state"] in ("back", "old"):
        return steps
    kept = server / KEPT / name
    after = lambda place: move(server / place, kept / "after" / place) if not (kept / "after" / place).exists() else remove(server / place)
    if trial and steps.get("mods"):
        put = {Path(place).name for place in steps["put"]}
        for path in list((server / "mods").iterdir()):
            other = path.name[:-len(OFF)] if path.name.endswith(OFF) else path.name + OFF
            if path.name in steps["mods"] or not path.is_file():
                continue
            if other not in steps["mods"]:
                after("mods/" + path.name)
            elif other not in put and not (server / "mods" / other).exists():
                move(path, server / "mods" / other)
    for place, mark in steps["put"].items():
        if place in steps["out"] and not (kept / "files" / place).exists():
            continue  # The old one is still here.
        plain = place[:-len(OFF)] if place.endswith(OFF) else place
        for spot in (plain, plain + OFF) if is_mod(place) else (place,):
            path = server / spot
            if spot != place and spot in steps["out"] and not (kept / "files" / spot).exists():
                continue
            if path.is_file():
                path.unlink() if digest(path) == mark else after(spot)
    for place in steps["out"]:
        if (kept / "files" / place).exists():
            if (server / place).exists():
                after(place)
            move(kept / "files" / place, server / place)
    for path in sorted((kept / "settings").rglob("*")) if (kept / "settings").is_dir() else ():
        place = "config/" + path.relative_to(kept / "settings").as_posix()
        if path.is_file() and not ((server / place).is_file() and digest(server / place) == digest(path)):
            if (server / place).exists():
                after(place)
            (server / place).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, server / place)
    for part in steps["loader"]:
        if part in steps["had"] and not (kept / "loader" / part).exists():
            continue
        remove(server / part)
        if part in steps["had"]:
            move(kept / "loader" / part, server / part)
    (server / "server-preset.json").write_text(steps["preset"], encoding="utf-8")
    change_command(server, [(new, old) for old, new in steps["args"]])
    care = server / "Console" / "care.json"
    care.write_text(steps["care"], encoding="utf-8") if steps["care"] else remove(care)
    note = dict(steps["note"], auto=bool((read_note(server) or steps["note"]).get("auto")), trial="")
    save_note(server, note)
    steps["state"] = "back"
    write(kept / STEPS, steps)
    return steps


def touched(world, since):
    """Whether anything in the world was written after that moment."""
    return any(path.stat().st_mtime > since for path in Path(world).rglob("*") if path.is_file())


def back(server, name, world, status, trial=False):
    """The whole way back, with the world. Returns the note that counts again."""
    server, steps = Path(server), read_steps(server, name)
    saved = Path(steps["world"]) if steps.get("world") else None
    if saved is not None and not saved.is_file():
        saved = server / "backups/worlds" / saved.name  # The server was moved to another folder.
    if saved is not None and saved.is_file() and touched(server / world, steps["time"]):
        hosting.restore_world(server, world, saved, status)
    status("Bringing the earlier version back…")
    undo(server, name, trial)
    return read_note(server)


def way_back(server, note):
    """The update that can be undone now: (its name, the version before), or None."""
    steps = read_steps(server, note.get("last"))
    return (note["last"], steps["note"]) if steps.get("state") == "done" else None


def slim(server, keep=2):
    """Of older updates only the settings stay. Their mods and loaders are in the store, and nobody goes back that far."""
    server = Path(server)
    for steps_file in sorted((server / KEPT).glob("*/" + STEPS))[:-keep] if (server / KEPT).is_dir() else ():
        kept = steps_file.parent
        steps = read_steps(server, kept.name)
        if steps.get("state") not in ("done", "back"):
            continue
        steps["state"] = "old"
        write(steps_file, steps)
        packs = {Path(place).name for place in [*steps["note"].get("files", {}), *steps["put"]] if is_mod(place)}
        for path in [*kept.glob("files/mods/**/*"), *kept.glob("after/mods/**/*")]:
            if path.is_file() and (path.name[:-len(OFF)] if path.name.endswith(OFF) else path.name) in packs:
                path.unlink()
        shutil.rmtree(kept / "loader", ignore_errors=True)


def sweep(server):
    """Clear away downloads nobody waits for any more."""
    for path in list(Path(server).glob(WORK + "*")):
        shutil.rmtree(path, ignore_errors=True)


def mend(server):
    """Called before a console opens. If the power went out during an update, the earlier version comes back. True if that was needed."""
    server, mended = Path(server), False
    for steps in sorted((server / KEPT).glob("*/" + STEPS)) if (server / KEPT).is_dir() else ():
        if read_steps(server, steps.parent.name).get("state") == "moving":
            undo(server, steps.parent.name)
            mended = True
    return mended
