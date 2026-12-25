"""Data packs, texture packs and shaders: what is inside them, whether a file is one, and which a server uses."""
import io
import json
import re
import zipfile
from pathlib import Path

from PIL import Image, ImageOps

import modinfo
import worlds

OFF = "datapacks-off"  # Beside the folder Minecraft reads. It would load a renamed folder all the same.
INSIDE = {"data": ("data/", "The file of {} contains no data pack. Its author packed something else. Open its page to read how it is meant to be installed."),
          "textures": ("assets/", "The file of {} contains no texture pack. Its author packed something else. Open its page to read how it is meant to be installed."),
          "shaders": ("shaders/", "The file of {} contains no shader. Its author packed something else. Open its page to read how it is meant to be installed.")}


def plain(text):
    """A pack's description. It can be a text, a list or Minecraft's own form with colors."""
    if isinstance(text, dict):
        return plain(text.get("text") or text.get("fallback") or "") + "".join(plain(part) for part in text.get("extra") or [])
    if isinstance(text, list):
        return "".join(plain(part) for part in text)
    return str(text or "")


class Files:
    """The files of a pack, no matter whether it is a folder or a ZIP."""

    def __init__(self, path):
        self.path, self.zip = Path(path), None if Path(path).is_dir() else zipfile.ZipFile(path)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.zip:
            self.zip.close()

    def names(self):
        if self.zip:
            return [name.replace("\\", "/") for name in self.zip.namelist()]
        return [part.relative_to(self.path).as_posix() for part in self.path.rglob("*")]

    def read(self, name, most=4 * 1024**2):
        if self.zip:
            return self.zip.read(name) if self.zip.getinfo(name).file_size <= most else b""
        file = self.path / name
        return file.read_bytes() if file.stat().st_size <= most else b""


def about(path):
    """Description and picture of a pack, and whether it changes how the world is made. Unknown parts stay empty."""
    info = dict(about="", art=None, terrain=False)
    try:
        with Files(path) as pack:
            names = set(pack.names())
            info["terrain"] = any(re.match(r"data/[^/]+/(worldgen|dimension|dimension_type|structures?)/", name) for name in names)
            if "pack.mcmeta" in names:
                data = json.loads(pack.read("pack.mcmeta").decode("utf-8-sig", "replace"), strict=False)
                info["about"] = modinfo.one_line(plain((data.get("pack") or {}).get("description")))
            if "pack.png" in names:
                with Image.open(io.BytesIO(pack.read("pack.png"))) as image:
                    if image.width * image.height <= 16000000:
                        info["art"] = ImageOps.contain(image.convert("RGBA"), (160, 160))
    except (OSError, ValueError, AttributeError, TypeError, KeyError, RuntimeError, NotImplementedError, zipfile.BadZipFile, Image.DecompressionBombError):
        pass  # A pack without readable details still works in Minecraft.
    return info


def check(path, kind, title):
    """Whether a downloaded ZIP is what it should be. Packs that sit in a folder of their own inside the ZIP are taken out of it."""
    (folder, word), better = INSIDE[kind], path.with_name(path.name + ".new")
    try:
        with zipfile.ZipFile(path) as archive:
            names = [name.replace("\\", "/") for name in archive.namelist()]
            if any(name.startswith(folder) for name in names):
                return path
            roots = {name[:name.index("/" + folder) + 1] for name in names if "/" + folder in name}
            roots = {root for root in roots if root.count("/") == 1 and (kind == "shaders" or root + "pack.mcmeta" in names)}
            if len(roots) == 1:
                root = roots.pop()
                with zipfile.ZipFile(better, "w", zipfile.ZIP_DEFLATED, compresslevel=2) as result:
                    for info in archive.infolist():
                        name = info.filename.replace("\\", "/")
                        if name.startswith(root) and not info.is_dir():
                            result.writestr(name[len(root):], archive.read(info))
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError) as error:
        raise ValueError(f"{title} is not a complete ZIP. The download probably stopped too early. Try again.") from error
    if better.exists():  # Only now is the original closed.
        better.replace(path)
        return path
    raise ValueError(word.replace("{}", title))


def installed(world):
    """Data packs in a world, and those that are switched off."""
    found = []
    for folder in ("datapacks", OFF):
        try:
            for path in (Path(world) / folder).iterdir():
                if path.is_dir() and (path / "pack.mcmeta").is_file() or path.is_file() and path.suffix.lower() == ".zip":
                    found.append(dict(kind="data", name=path.name, path=path, enabled=folder != OFF))
        except OSError:
            pass
    return sorted(found, key=lambda item: item["name"].lower())


def largest(game):
    """The most megabytes players of this Minecraft version download for a server's texture pack."""
    number = worlds.number(game)
    return 50 if (1,) < number < (1, 15) else 100 if (1,) < number < (1, 18) else 250