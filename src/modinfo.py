"""Name, picture and one-line description of installed mods.

The JAR itself comes first. Modrinth fills the gaps and is only sent the file's fingerprint.
"""
import hashlib
import io
import json
import re
import urllib.parse
import zipfile

from PIL import Image, ImageOps

import catalog
import sides


def name_of(mod):
    """Same for an enabled and a disabled copy."""
    name = mod["name"]
    return name[:-9] if name.lower().endswith(".disabled") else name, round(mod["size_mb"], 4)


def one_line(text):
    return re.sub(r"\s+", " ", re.sub(r"§.|<[^>]+>", "", str(text or ""))).strip()[:240]


def picture(jar, name):
    name = str(name or "").replace("\\", "/").lstrip("./")
    if name not in jar.namelist() or jar.getinfo(name).file_size > 4 * 1024**2:
        return None
    with Image.open(io.BytesIO(jar.read(name))) as image:
        if image.width * image.height > 16000000 or image.width > image.height * 1.6:
            return None  # Wide banners look broken in a square.
        return ImageOps.contain(image.convert("RGBA"), (160, 160))


def read(path, inspect):
    """What the JAR says about itself. Unknown parts stay empty."""
    info = dict(name="", version="", about="", art=None, digest="", online=None)
    try:
        info["digest"] = hashlib.sha1(path.read_bytes()).hexdigest()
        with zipfile.ZipFile(path) as jar:
            names = jar.namelist()
            for file in ("fabric.mod.json", "quilt.mod.json"):
                if file in names:
                    data = json.loads(jar.read(file).decode("utf-8-sig"), strict=False)
                    data = (data.get("quilt_loader") or {}).get("metadata") or data
                    icon = data.get("icon")
                    info["about"] = one_line(data.get("description"))
                    info["art"] = picture(jar, list(icon.values())[-1] if isinstance(icon, dict) and icon else icon)
                    break
            else:
                file = next((n for n in ("META-INF/neoforge.mods.toml", "META-INF/mods.toml") if n in names), None)
                text = jar.read(file).decode("utf-8", "replace") if file else ""
                about = re.search(r"(?ms)^\s*description\s*=\s*(?:'''(.*?)'''|\"\"\"(.*?)\"\"\"|\"([^\"\n]*)\"|'([^'\n]*)')", text)
                logo = re.search(r"(?m)^\s*logoFile\s*=\s*[\"']([^\"']+)", text)
                info["about"] = one_line(next((part for part in about.groups() if part), "")) if about else ""
                info["art"] = picture(jar, logo[1]) if logo else None
    except (OSError, ValueError, AttributeError, TypeError, KeyError, RuntimeError, zipfile.BadZipFile, Image.DecompressionBombError):
        pass  # A mod without readable details still gets its file name.
    try:
        data = inspect(path)
        info.update(name=data["name"], version=data["version"] if re.match(r"v?\d", data["version"]) else "")
    except (ValueError, OSError):
        pass
    if re.search(r"example mod|lorem ipsum|\$\{", info["about"], re.I):
        info["about"] = ""
    return info


def complete(infos):
    """Ask Modrinth about these files. Returns whether anything was found."""
    wanted = {info["digest"]: info for info in infos if info.get("digest")}
    try:
        found = {digest: data["project_id"] for digest, data in sides.ask("/version_files", dict(hashes=list(wanted), algorithm="sha1")).items()} if wanted else {}
        ids, projects = sorted(set(found.values())), {}
        for start in range(0, len(ids), 100):
            query = urllib.parse.quote(json.dumps(ids[start:start + 100]))
            projects.update((item["id"], item) for item in sides.ask("/projects?ids=" + query))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return False  # Offline. The JAR's own details stay.
    pictures = {}
    for digest, number in found.items():
        info, item = wanted.get(digest), projects.get(number)
        if not info or not item:
            continue
        info["online"] = item
        info["name"] = info["name"] if info["name"] and not info["name"].lower().endswith(".jar") else item["title"]
        info["about"] = one_line(item.get("description")) or info["about"]
        address = item.get("icon_url")
        if address and address not in pictures:
            try:
                pictures[address] = catalog.image(address)
            except Exception:  # Any unreadable picture. The box symbol stays.
                pictures[address] = None
        info["art"] = pictures.get(address) or info["art"]
    return bool(found)


def project(item):
    return catalog.Project(catalog.MR, item["id"], item["title"], "", item.get("description") or "", item.get("downloads") or 0, item.get("icon_url") or "",
                           "https://modrinth.com/mod/" + item["slug"])
