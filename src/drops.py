"""Files dropped onto a window: what they are, a preview while they are held over it, and where they go."""
import os
import threading
import zipfile
from pathlib import Path

import frame
import neon
from lang import t

PICTURES = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
SYMBOLS = dict(mods="package", pictures="image", world="globe", server="server", setup="server", data="file-text", pack="package")
# Kind, title, explanation. Everything a window does not list for itself gets these.
REFUSED = {
    "resource": ("This belongs in the game", "Shaders go into each player's own Minecraft. A texture pack for everyone is under Mods, Texture packs."),
    "zipped": ("These mods are still packed", "Unpack the ZIP first, then drop the mod files."),
    "mixed": ("One kind at a time", "Drop mods, pictures and worlds one after the other."),
}


def tree(folder, deep=3, most=4000):
    """Files in a folder, the nearest first. Stops early, so even a whole drive is no problem."""
    level, seen = [Path(folder)], 0
    for _ in range(deep + 1):
        below = []
        for place in level:
            try:
                entries = sorted(os.scandir(place), key=lambda entry: entry.name)
            except OSError:
                continue
            for entry in entries:
                seen += 1
                if seen > most:
                    return
                if entry.is_dir(follow_symlinks=False):
                    below.append(Path(entry.path))
                else:
                    yield Path(entry.path)
        level = below


def inside_zip(path):
    try:
        with zipfile.ZipFile(path) as z:
            names = [name.replace("\\", "/") for name in z.namelist()]
            low = {name.lower() for name in names}
            jars = [name for name in low if name.endswith(".jar")]
            if "preset.json" in low and b"minecraft_version" in z.read("preset.json")[:100000]:  # Made with "Make a setup ZIP for a friend".
                return "setup"
            if "modrinth.index.json" in low or "manifest.json" in low and b"minecraftModpack" in z.read(next(name for name in names if name.lower() == "manifest.json"))[:4000000]:
                return "pack"
    except (OSError, zipfile.BadZipFile, RuntimeError, NotImplementedError, KeyError):
        return "none"
    if any("mods/" in name for name in jars):
        return "pack"
    if any(name == "level.dat" or name.endswith("/level.dat") for name in low):
        return "world"
    if "pack.mcmeta" in low:
        return "data" if any(name.startswith("data/") for name in low) else "resource"
    if any(name.startswith("shaders/") for name in low):
        return "resource"
    return "zipped" if jars else "none"


def one(path):
    """Kind of a single file or folder, and the files that count."""
    end = path.suffix.lower()
    if path.is_dir():
        if (path / "server-preset.json").is_file():
            return "server", [path]
        if (path / "pack.mcmeta").is_file():
            return ("data" if (path / "data").is_dir() else "resource"), [path]
        files = list(tree(path))
        if any(file.name == "level.dat" for file in files):
            return "world", [path]
        jars = [file for file in files if file.suffix.lower() == ".jar" and file.parent in (path, path / "mods")]
        return ("mods", jars) if jars else ("none", [path])
    if end == ".mrpack":
        return "pack", [path]
    if end == ".zip":
        return inside_zip(path), [path]
    return "mods" if end == ".jar" else "pictures" if end in PICTURES else "none", [path]


def look(paths):
    """Kind of everything that is held together. Only mods, pictures and data packs come in numbers."""
    found = [one(Path(path)) for path in paths]
    kinds = {kind for kind, _ in found}
    if len(kinds) != 1:
        return "mixed", [Path(path) for path in paths]
    kind = kinds.pop()
    if len(found) > 1 and kind not in ("mods", "pictures", "data", "none", "resource", "zipped"):
        return "mixed", [Path(path) for path in paths]
    return kind, [path for _, files in found for path in files]


class Drops:
    """Mixed into both windows. They bring root, stage, post(), say(), drop_words(kind) and take_drop(kind, paths)."""

    held, sheet, known = None, None, {}

    def watch_drops(self):
        """Called with every tick of the window."""
        held = frame.hovering(self.root)
        if held != self.held:
            self.held = held
            self.close_sheet()
            if held and not self.root.grab_current():
                self.sort_out(held, lambda kind, paths: self.held == held and self.show_sheet(kind))
        files = frame.dropped(self.root)
        if files:
            self.close_sheet()
            if not self.root.grab_current():
                self.sort_out(tuple(files), self.dropped)

    def sort_out(self, paths, then):
        """Look into the files without holding up the window."""
        if paths in self.known:
            then(*self.known[paths])
            return

        def work():
            found = look(paths)
            self.known = {paths: found}
            self.post(lambda: then(*found))
        threading.Thread(target=work, daemon=True).start()

    def words_for(self, kind):
        """Whether it can be dropped here, a title and an explanation."""
        title, note = self.drop_words(kind) or REFUSED.get(kind) or self.drop_words("none")
        return kind not in REFUSED and kind != "none" and kind in self.takes(), title, note

    def show_sheet(self, kind):
        self.close_sheet()
        good, title, note = self.words_for(kind)
        self.sheet = neon.DropSheet(self.root, title, note, SYMBOLS.get(kind, "circle-alert") if good else "circle-alert", good)

    def close_sheet(self):
        if self.sheet is not None:
            if self.sheet.winfo_exists():
                self.sheet.leave()
            self.sheet = None

    def dropped(self, kind, paths):
        self.known = {}
        self.close_sheet()
        good, title, note = self.words_for(kind)
        if good:
            self.root.after(1, lambda: self.take_drop(kind, paths))
        else:
            self.say(t(title) + "\n" + t(note), neon.AMBER, seconds=6)
