"""Keeps a server able to start.

Before a start, mods that cannot work on it are switched off and missing ones are fetched. After a crash, diagnose()
says what is wrong in plain words and Doctor.treat() removes the cause where that is safe. Nothing is ever deleted.
"""
import hashlib
import json
import re
import shutil
import tempfile
import time
import zipfile
from pathlib import Path

import hosting
import mod_catalog
import modrinth_pack
import sides

# Provided by the loaders themselves.
BUILT_IN = {"mixinextras", "fabricloader", "fabric-loader", "quilt_loader", "java", "minecraft", "forge", "neoforge", "fml", "lowcodefml", "javafml", "connector"}
# Libraries whose page has another name than their ID.
PAGES = {"fabric": "fabric-api", "architectury": "architectury-api", "forgeconfigapiport": "forge-config-api-port", "kotlinforforge": "kotlin-for-forge", "playeranimator": "playeranimator"}
CONNECTORS = {"connector", "connectormod", "sinytra_connector"}


class Cause(str):
    """Why Minecraft crashed.

    kind says what helps, mod is the ID of the mod to turn off, needs is the ID (or Java version) that is missing.
    """
    kind = mod = needs = jar = ""


def bare(text):
    """'any version of fabric-api' and "mod 'Fabric API' (fabric-api)" to fabric-api."""
    text = re.sub(r"^(?:any version|versions? .+?|.+? or (?:later|above|newer)) of ", "", text.strip())
    named = re.search(r"\(([\w.-]+)\)$", text)
    return named[1] if named else re.sub(r"^mod ", "", text).strip("'\"").split()[-1].strip("'\"")


def diagnose(text, name=lambda mod: mod):
    """Explain a failed start: what is wrong, why, and what helps. Most specific first. name(mod ID) gives a readable name."""
    text, found = re.sub("§.", "", text), []

    def add(message, kind="", **facts):
        if message not in found:
            found.append(Cause(message))
            found[-1].__dict__.update(facts, kind=kind)

    def lacks(mod, title, needed):
        """One mod asks for another one, for a Minecraft version, for Java or for a loader."""
        plain = needed.lower()
        if plain == "java":
            return
        if plain == "minecraft":
            add(f"{title} is made for another Minecraft version. It cannot run on this server. Turn it off, or install the version for this Minecraft.", "crash", mod=mod)
        elif plain in ("fabricloader", "fabric-loader", "quilt_loader", "forge", "neoforge"):
            add(f"{title} needs a newer mod loader than this server has. Install an older version of the mod, or turn it off.", "crash", mod=mod)
        else:
            add(f"{title} needs the mod {needed}, and that one is missing or too old. Install {needed}, or turn off {title}.", "missing", mod=mod, needs=needed)

    # Fabric and Quilt
    for title, mod, wanted in re.findall(r"[Mm]od '([^'\n]+)' \(([\w.-]+)\)[^\n]*? requires ([^\n]+?), which is missing", text):
        lacks(mod, title, bare(wanted))
    for title, mod, wanted in re.findall(r"[Mm]od '([^'\n]+)' \(([\w.-]+)\)[^\n]*? requires ([^\n]+?), but only the wrong version", text):
        lacks(mod, title, bare(wanted))
    for title, mod, other in re.findall(r"[Mm]od '([^'\n]+)' \(([\w.-]+)\)[^\n]*? is incompatible with [^\n]*?mod '([^'\n]+)'", text):
        add(f"{title} and {other} do not work together. Only one of them can stay on.", "crash", mod=mod)
    if "Quilt Loader: Failed to load" in text:
        # A Quilt display name alone cannot identify a file to change.
        for title, needed in re.findall(r"(?m)^[ \t]*([^\r\n]{1,100}?) requires (?:any version|versions? [^\r\n]+?) of ([\w.-]+), which is missing", text):
            if not title.startswith(("Mod '", "- Mod '")) and needed.lower() not in BUILT_IN:
                add(f"{title} needs the mod {needed}, and that one is missing or too old. Install {needed}, or turn off {title}.")
    # Forge and NeoForge
    for needed, mod in re.findall(r"Mod ID: '([^']+)', Requested by: '([^']+)', Expected range: '[^']*', Actual version: '[^']*'", text):
        lacks(mod, name(mod), needed)
    for mod, needed in re.findall(r"Mod ([\w-]+) requires ([\w-]+) (?=[\d\[(*]|any)", text):
        lacks(mod, name(mod), needed)
    for mod, title, jar in re.findall(r"(?m)^\s*U\w*E\s+([\w-]+)\{[^}\n]*\} \[([^\]\n]+)\] \(([^)\n]+)\)", text):
        add(f"{title} crashed while loading. It does not fit this Minecraft or one of the other mods. Update it or turn it off.", "crash", mod=mod, jar=jar)
    if re.search(r"(?i)found (?:a )?duplicate mods?\b|duplicate mandatory mods|DuplicateModsFound|duplicatedmod", text):
        add("One mod is installed twice. Minecraft does not start with two copies. Turn off the older one under Mods.", "duplicate")

    # Each loader report can contain several unrelated exceptions. Scope client errors
    # to the mod's own section and stop at the next heading, including System Details.
    markers = re.compile(
        r"Failed to create mod instance\. ModID: ([\w.-]+)|Failed to instantiate language adapter: ([\w.-]+)"
        r"|due to errors, provided by '([\w.-]+)'|\(([\w.-]+)\) has failed to load correctly"
        r"|^[ \t]*-- Mod loading issue for: ([\w.-]+) --|^[ \t]*-- [^\r\n]*? --[ \t]*\r?$", re.M)
    client_error = re.compile(r"invalid dist DEDICATED_SERVER|in environment type SERVER|"
                              r"NoClassDefFoundError: net/minecraft/client/|ClassNotFoundException: net\.minecraft\.client\.")
    missing_mods = {cause.mod for cause in found if cause.kind == "missing"}
    crashed, clients, unknown = [], set(), False
    sections = [(0, "")] + [(match.start(), match[match.lastindex] if match.lastindex else "")
                            for match in markers.finditer(text)]
    for i, (start, mod) in enumerate(sections):
        if mod in missing_mods:
            continue
        end = sections[i + 1][0] if i + 1 < len(sections) else len(text)
        section = text[start:end]
        # A loader's optional class probe alone does not mean a client mod failed.
        if not any(client_error.search(line) for line in section.splitlines()
                   if "RuntimeDistCleaner" not in line and "Error loading class:" not in line):
            if mod:
                crashed.append(mod)
            continue
        if not mod:
            candidates = set(re.findall(r"\.\w+\$\w{6}\$([a-z][\w-]*)\$", section))
            if len(candidates) != 1:
                unknown = True
                continue
            mod = candidates.pop()
        if mod not in missing_mods and mod not in clients:
            clients.add(mod)
            add(f"{name(mod)} only works in the player's game, not on a server. Your friends can keep it.", "client", mod=mod)
    crashed = [mod for mod in crashed if mod not in clients]
    if unknown and not clients:
        add("One of the mods only works in the player's game, not on a server. The console does not say which. "
            "Turn off mods for menus, graphics and sound, or use the Server Files of the pack's author.", "unnamed")
    if not found:
        crashed += [mod for pair in re.findall(r"Mixin (?:apply|prepare) (?:for mod ([\w-]+) )?failed [\w.-]+:\S+(?: from mod ([\w-]+))?", text)[-1:] for mod in pair[:1] if mod]
        crashed += [mod for mod in re.findall(r"Suspected Mods?: [^\n(]*\(([\w-]+)\)", text)[:1] if mod not in ("minecraft", "forge", "neoforge")]
    for mod in dict.fromkeys(crashed):
        add(f"{name(mod)} crashed while loading. It does not fit this Minecraft or one of the other mods. Update it or turn it off.", "crash", mod=mod)
    for file in re.findall(r"(?:Exception|[Ff]ailed) loading config file ([^\n]+?\.(?:toml|json5?|cfg))\b", text):
        add(f"The settings file {Path(file.strip()).name} is damaged. That happens when the PC or the server stops while saving. It can be made new.", "config", needs=file.strip())

    # Java and memory
    newer = [int(number) - 44 for number in re.findall(r"class file version (\d+)\.\d+\), this version", text)]
    newer += [int(number) for number in re.findall(r"requires version (\d+) or later of (?:mod )?'(?:Java|OpenJDK|[^'\n]*Runtime[^'\n]*|[^'\n]*VM[^'\n]*)' \(java\)", text)]
    if newer or "UnsupportedClassVersionError" in text:
        add("A mod or the server needs a newer Java version than the one this server uses. Java is what Minecraft runs on.", "java", needs=max(newer, default=0))
    elif re.search(r"Unsupported class file major version|module java\.base does not (?:export|\"?opens)", text):
        add("This server's Java is too new for this Minecraft version. Older versions need an older Java.", "java", needs=0)
    if re.search(r"Could not reserve enough space|insufficient memory for the Java|Invalid maximum heap size|commit_memory\(", text):
        add("The PC does not have enough free memory for this server. Close other programs, or give Minecraft less memory under Launcher.", "less memory")
    elif "OutOfMemoryError" in text:
        add("Minecraft ran out of memory. The mods need more than this server may use. Raise the memory under Launcher.", "more memory")
    option = re.search(r"(?:Unrecognized(?: VM)? option:? '?|Invalid initial heap size: )([^\s']+)", text)
    if option:
        add(f"Java does not know the option {option[1]}. It is a typing mistake or belongs to another Java version. Remove it from the start command under Launcher.", "command")
    if re.search(r"A fatal error has been detected by the Java Runtime", text):
        add("Java itself crashed. Common reasons are faulty memory, an old graphics driver or a damaged Java. Restart the PC and try again.")

    # The world and the PC
    if "FAILED TO BIND TO PORT" in text:
        add("Another program is using the server port. Often that is a second server window. Close it, or change the port under Rules, Access.", "port")
    if re.search(r"DirectoryLock|session\.lock|already locked \(possibly", text):
        add("The world is open in another program. Two servers cannot use one world. Close the other server or your own game, then try again.", "lock")
    if re.search(r"No space left on device|not enough space on the disk|Es steht nicht genug(?:end)? Speicherplatz", text):
        add("The drive is full, so Minecraft cannot save the world. Free up some space, then try again.", "disk")
    if re.search(r"ServerHangWatchdog|A single server tick took|Description: Watching Server", text):
        add("The server was too busy and Minecraft stopped it. The PC is overloaded, or a mod got stuck. It can be given more time.", "hang")
    if re.search(r"(?i)saved (?:by|with|in) a newer version|newer version of minecraft|world was last played in .* newer", text):
        add("This world was last opened with a newer Minecraft. An older version cannot read it. Use the newer version, or restore a backup under Worlds.", "world")
    elif re.search(r"Failed to (?:read|load) level\.dat|Unable to read or access the world gen settings|Overworld settings missing|Couldn't load level", text):
        add("The world is damaged and Minecraft cannot read it. Restore a backup under Worlds.", "world")
    ticking = re.search(r"Description: (?:Ticking|Exception ticking) (?:block )?entity[\s\S]{0,60000}?(?:Entity Type: |Name: )([\w.-]+:[\w./-]+)", text)
    if ticking:
        add(f"{ticking[1]} in the world makes Minecraft crash. Update the mod it comes from, or restore a backup under Worlds.", "world")
    missing = re.search(r"Unable to access jarfile ([^\n]+)|could not open [`'\"]?([^\n'\"]+args\.txt)|Could not find or load main class ([^\n]+)", text)
    if missing:
        add(f"A part of the server is missing: {next(part for part in missing.groups() if part).strip()}. It was moved, deleted or removed by an antivirus. Create the server again and bring your world.")
    if not found and re.search(r"UnknownHostException|Failed to download|ConnectException: Connection", text):
        add("Minecraft could not download its files. The PC is offline, or a firewall blocks Java. Check the internet, then try again.", "net")
    report = re.search(r"(?m)^Description: [^\n]+\n+([\w.$]+(?:Error|Exception)[^\n]*)", text)
    if not found and report:
        add(f"Minecraft crashed with a message the launcher does not know: {report[1][:160].rstrip('. ')}. If you just added a mod, turn it off and try again. Otherwise restore a backup under Worlds.")
    return found[:12]


NOTHING_KNOWN = ("Minecraft stopped, and its messages do not name a reason the launcher knows. The console shows the last lines. "
                 "If you just added a mod, turn it off and try again.")


def number(version):
    return tuple(int(part) for part in re.findall(r"\d+", version)[:5])


class Doctor:
    """Looks after one server. note(text) shows progress. Works in a background thread and touches no window."""

    def __init__(self, folder, store, loader, game, inspect):
        self.folder, self.file, self.loader, self.game, self.inspect = Path(folder), Path(store), loader, game, inspect
        self.mods = self.folder / "mods"
        try:
            data = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        data = data if isinstance(data, dict) else {}
        self.good = data.get("good") or {}  # Files the last successful start had.
        self.kept = set(data.get("kept") or [])  # Switched on again by hand.
        self.off = data.get("off") or {}  # File name: why it was switched off.
        self.tried = set()

    # Memory

    def save(self):
        try:
            self.file.write_text(json.dumps(dict(good=self.good, kept=sorted(self.kept), off=self.off), indent=1), encoding="utf-8")
        except OSError:
            pass  # It is checked again next time.

    def files(self):
        return sorted(self.mods.glob("*.jar")) if self.mods.is_dir() else []

    def now(self):
        return {path.name: path.stat().st_size for path in self.files()}

    def started(self):
        """This set of mods works."""
        self.good = self.now()
        self.tried.clear()
        self.save()

    def switched(self, name, on):
        """The host used a switch. Their choice wins over the check."""
        (self.kept.add if on else self.kept.discard)(name)
        self.off.pop(name, None)
        self.save()

    def earlier(self):
        """Mods of a server that ran before this check existed."""
        log = self.folder / "logs/latest.log"
        try:
            if re.search(r"\bDone \([\d.,]+s\)!", log.read_text(encoding="utf-8", errors="ignore")):
                return {path.name for path in self.files() if path.stat().st_mtime < log.stat().st_mtime}
        except OSError:
            pass
        return set()

    def calm(self):
        """True if nothing changed since the last successful start."""
        return self.loader not in ("Fabric", "Forge", "NeoForge", "Quilt") or self.now() in (self.good, {})

    # Working on files

    def turn_off(self, path, reason):
        target = path.with_name(path.name + ".disabled")
        if target.exists():
            kept = self.folder / "backups/mods" / time.strftime("%Y-%m-%d_%H-%M-%S_repair")
            kept.mkdir(parents=True, exist_ok=True)
            shutil.move(str(target), str(kept / path.name))  # An older copy that was already off.
        hosting.swap(path, target)
        self.off[path.name] = reason
        self.kept.discard(path.name)
        return reason

    def read(self, paths):
        """What every JAR says about itself, and the damaged ones."""
        mods, broken = {}, []
        for path in paths:
            try:
                mods[path] = sides.read(path, self.loader)
            except (zipfile.BadZipFile, RuntimeError, EOFError):
                broken.append(path)
            except OSError:
                mods[path] = sides.Mod()  # In use right now. Nothing is known about it.
        return mods, broken

    def title(self, path):
        try:
            title = self.inspect(path)["name"]
            return title if title and "${" not in title else path.stem
        except ValueError:
            return path.stem

    def version(self, path):
        try:
            return number(self.inspect(path)["version"])
        except ValueError:
            return ()

    # Before a start

    def tidy(self, note):
        """Make the mods folder startable. Returns what was done, in plain words."""
        done = []
        note("Checking your mods")
        trusted = {name for name, size in self.good.items()} if self.good else self.earlier()
        trusted |= self.kept
        mods, broken = self.read(self.files())
        for path in broken:
            done.append(self.turn_off(path, f"{path.name} is damaged, so it was turned off. Download it again."))
        bridge = any(mod.ids & CONNECTORS for mod in mods.values())
        for path in list(mods) if not bridge else ():
            other = self.stranger(path)
            if other:
                done.append(self.turn_off(path, f"{path.stem} is made for {other}, but this server uses {self.loader}. It was turned off."))
                del mods[path]
        done += self.twins(mods)
        try:
            listed = sides.listed_client_only([path for path in mods if path.name not in trusted])
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            listed = set()  # Offline. What the JARs declare still counts.
        for path in sides.choose(mods, listed):
            if path.name not in trusted:
                done.append(self.turn_off(path, f"{self.title(path)} only works in the player's game, so it was turned off here. Your friends can keep it."))
                del mods[path]
        if not bridge:
            done += self.complete(mods, note)
        self.save()
        return done

    def stranger(self, path):
        """The loader a JAR is made for, if it is a different one."""
        try:
            with zipfile.ZipFile(path) as jar:
                names = set(jar.namelist())
        except (OSError, zipfile.BadZipFile):
            return ""
        fabric, quilt = "fabric.mod.json" in names, "quilt.mod.json" in names
        neo, forge = "META-INF/neoforge.mods.toml" in names, bool({"META-INF/mods.toml", "mcmod.info"} & names)
        late = number(self.game) >= (1, 20, 5)  # NeoForge has its own file since then.
        fits = dict(Fabric=fabric, Quilt=fabric or quilt, Forge=forge, NeoForge=neo or forge and not late).get(self.loader, True)
        if fits or not (fabric or quilt or neo or forge):
            return ""  # Libraries say nothing at all.
        return "Fabric" if fabric else "Quilt" if quilt else "NeoForge" if neo else "Forge"

    def twins(self, mods):
        """Keep the newest copy of a mod that is there twice."""
        done, first = [], {}
        for path in sorted(mods, key=lambda path: (self.version(path), path.stat().st_mtime), reverse=True):
            main = frozenset(mods[path].main)
            if main and main in first:
                done.append(self.turn_off(path, f"{self.title(path)} was installed twice. The older copy was turned off."))
                del mods[path]
            elif main:
                first[main] = path
        return done

    def complete(self, mods, note):
        """Fetch required mods nobody provides."""
        done = []
        for _ in range(3):  # What was fetched can need something as well.
            here = set().union(BUILT_IN, *(mod.ids for mod in mods.values()))
            lost = {need: path for path, mod in mods.items() for need in mod.needs - here if ("missing", need) not in self.tried}
            if not lost or len(lost) > 25:  # So many means the JARs are read wrongly.
                break
            added = []
            for need, path in sorted(lost.items(), key=lambda item: item[0]):
                self.tried.add(("missing", need))
                if any(need in mod.ids for mod in mods.values()):
                    continue
                file = self.fetch(need, path, note)
                if file:
                    added.append(file)
                    mods.update(self.read([file])[0])
                    done.append(f"{self.title(file)} was missing. {self.title(path)} needs it, so it was installed.")
            if not added:
                break
        return done

    def fetch(self, need, asker, note):
        """Find the mod with this ID on Modrinth. Only a file that really is that mod is kept."""
        note(f"Getting {need}, which another mod needs")
        choices, plain = [], lambda text: re.sub(r"[^a-z0-9]", "", text.lower())
        page = "fabric-api" if re.match(r"fabric-[\w-]+-v\d$", need) else PAGES.get(need, need)
        for name in dict.fromkeys((page, page.replace("_", "-"))):
            try:
                choices += mod_catalog.modrinth(name, self.game, self.loader)[:1]
                break
            except (OSError, ValueError, KeyError):
                continue
        if asker is not None:
            try:
                choices += mod_catalog.needs(hashlib.sha1(asker.read_bytes()).hexdigest(), self.game, self.loader)
            except (OSError, ValueError, KeyError):
                pass
        if not choices:
            try:
                found = mod_catalog.search(mod_catalog.MR, need.replace("_", " "), self.game, self.loader)
                near = [project for project in found if plain(need) in plain(project.link + project.title)][:3]
                choices = [mod_catalog.modrinth(project.id, self.game, self.loader)[0] for project in near]
            except (OSError, ValueError, KeyError):
                pass
        seen = set(self.now())
        for item in choices[:8]:
            name = Path(item.name).name
            if name in seen or not name.lower().endswith(".jar"):
                continue
            seen.add(name)
            try:
                with tempfile.TemporaryDirectory(dir=self.folder, prefix=".mods-") as work:
                    partial = Path(work) / name
                    modrinth_pack.download([item.url], partial, item.hashes, item.size)
                    mod = sides.read(partial, self.loader)
                    if need not in mod.ids or mod.client:
                        continue
                    self.replace(mod)
                    partial.replace(self.mods / name)
                self.off.pop(name, None)
                return self.mods / name
            except (OSError, ValueError, KeyError, zipfile.BadZipFile):
                continue
        return None

    def replace(self, mod):
        """Take the old version of a mod out before the new one goes in."""
        for path, old in self.read(self.files())[0].items():
            if old.main and old.main == mod.main:
                kept = self.folder / "backups/mods" / time.strftime("%Y-%m-%d_%H-%M-%S_repair")
                kept.mkdir(parents=True, exist_ok=True)
                shutil.move(str(path), str(kept / path.name))

    # After a crash

    def find(self, cause, mods):
        """The file a cause talks about."""
        if cause.jar and (self.mods / cause.jar).is_file():
            return self.mods / cause.jar
        wanted = cause.mod.lower()
        if not wanted:
            return None
        for group in ("main", "own", "ids"):
            for path, mod in mods.items():
                if wanted in {name.lower() for name in getattr(mod, group)}:
                    return path
        return None

    def leaning(self, path, mods):
        """Mods that cannot load without this one."""
        out = {path}
        while True:
            here = set().union(*(mod.ids for other, mod in mods.items() if other not in out))
            gone = set().union(*(mods[other].ids for other in out)) - here
            more = {other for other, mod in mods.items() if other not in out and mod.needs & gone}
            if not more:
                return out - {path}
            out |= more

    def treat(self, causes, note):
        """Remove what stopped the start. Returns (what was done, changes only the window can make)."""
        done, change = [], {}
        mods = self.read(self.files())[0]
        for cause in causes:
            step = (cause.kind, cause.mod or cause.jar, str(cause.needs))
            if step in self.tried or not cause.kind:
                continue
            self.tried.add(step)
            path = self.find(cause, mods)
            if cause.kind == "missing":
                self.tried.add(("missing", cause.needs))
                file = self.fetch(cause.needs, path, note)
                if file:
                    done.append(f"{self.title(file)} was missing. {self.title(path) if path else cause.mod} needs it, so it was installed.")
                    mods = self.read(self.files())[0]
                    continue
            if cause.kind in ("client", "crash", "missing") and path in mods:
                # A mod that worked before may have built things in the world. Turning it off is the host's decision.
                others = self.leaning(path, mods)
                if len(others) > 5 or any(p.name in self.good or p.name in self.kept for p in others | {path}):
                    continue
                title = self.title(path)
                reason = {"client": f"{title} only works in the player's game, so it was turned off here. Your friends can keep it.",
                          "crash": f"{title} crashed while loading, so it was turned off.",
                          "missing": f"{title} was turned off. It needs {cause.needs}, and no fitting version was found."}[cause.kind]
                done.append(self.turn_off(path, reason))
                for other in others:
                    done.append(self.turn_off(other, f"{self.title(other)} was turned off too, because it needs {title}."))
                for gone in others | {path}:
                    mods.pop(gone, None)
            elif cause.kind == "duplicate":
                done += self.twins(mods)
            elif cause.kind == "config":
                done += self.renew(cause.needs)
            elif cause.kind == "java":
                wanted = max(cause.needs or 0, hosting.java_target(self.game) or 0)
                java = hosting.find_java(wanted) or hosting.download_java(wanted, note) if wanted else None
                if java:
                    change["java"] = java
                    done.append(f"This server now uses Java {wanted}, which its Minecraft or a mod needs.")
            elif cause.kind in ("less memory", "more memory"):
                change["memory"] = cause.kind
            elif cause.kind == "hang" and self.patience():
                done.append("Minecraft now has more time before it counts as stuck. Big mods need that on the first start.")
        self.save()
        return done, change

    def renew(self, name):
        """Move a damaged settings file away. The mod writes a new one."""
        base, wanted = self.folder.resolve(), Path(name.replace("\\", "/"))
        for path in [wanted] if wanted.is_absolute() else [base / wanted, base / "config" / wanted, *base.glob(f"*/serverconfig/{wanted.name}")]:
            path = path.resolve()
            if path.is_file() and base in path.parents:
                kept = base / "backups/config" / time.strftime("%Y-%m-%d_%H-%M-%S")
                kept.mkdir(parents=True, exist_ok=True)
                shutil.move(str(path), str(kept / path.name))
                return [f"The damaged settings file {path.name} was replaced with a new one."]
        return []

    def patience(self):
        file = self.folder / "server.properties"
        try:
            text = file.read_text(encoding="utf-8", errors="surrogateescape")
            old = re.search(r"(?m)^max-tick-time=(-?\d+)\s*$", text)
            if old and not 0 <= int(old[1]) < 300000:
                return False
            line = "max-tick-time=300000"
            text = text[:old.start()] + line + text[old.end():] if old else text.rstrip("\n") + "\n" + line + "\n"
            file.write_text(text, encoding="utf-8", errors="surrogateescape")
            return True
        except OSError:
            return False
