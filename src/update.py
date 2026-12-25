"""Finds new versions on GitHub, reads their patch notes and swaps the program for a newer one."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import namedtuple
from datetime import datetime
from pathlib import Path

import lang
import version

API = f"https://api.github.com/repos/{version.REPO}/releases?per_page=60"
FILE = version.NAME + "-Setup.exe"  # Setup and program are the same file.
MEMORY = version.HOME / "updates.json"
EXE = Path(sys.executable).resolve()
Release = namedtuple("Release", "version date notes url size digest")


def read_changelog(text):
    """The releases of CHANGELOG.md: a line like "## 1.0.0 - 2026-12-25" and what changed."""
    parts = re.split(r"(?m)^##\s+v?(\d+\.\d+\.\d+)(?:\s*-\s*(\d{4}-\d\d-\d\d))?[^\n]*$", text.replace("\r", ""))
    return [Release(parts[i], parts[i + 1] or "", parts[i + 2].strip(), "", 0, "") for i in range(1, len(parts), 3)]


def bundled():
    """The patch notes this copy came with. They need no internet."""
    for folder in (Path(getattr(sys, "_MEIPASS", "")), Path(__file__).resolve().parent.parent):
        try:
            return read_changelog((folder / "CHANGELOG.md").read_text(encoding="utf-8"))
        except OSError:
            continue
    return []


def understand(data):
    """GitHub's answer as releases. Only files from this project's own release pages count."""
    result = []
    for item in data if isinstance(data, list) else ():
        name = str(item.get("tag_name") or "").lstrip("vV")
        if item.get("draft") or item.get("prerelease") or not re.fullmatch(r"\d+\.\d+\.\d+", name):
            continue
        file = next((asset for asset in item.get("assets") or () if asset.get("name") == FILE), {})
        url, digest = file.get("browser_download_url") or "", file.get("digest") or ""
        if not url.startswith(version.PAGE + "/releases/download/") or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            url = ""  # The notes can still be read.
        result.append(Release(name, str(item.get("published_at") or "")[:10], str(item.get("body") or "").replace("\r", ""), url, int(file.get("size") or 0), digest))
    return result


def look(age=3 * 3600):
    """All releases GitHub knows. An answer younger than `age` seconds is used again."""
    try:
        saved = json.loads(MEMORY.read_text(encoding="utf-8"))
        if 0 <= time.time() - saved["time"] < age:
            return [Release(*item) for item in saved["releases"]]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    request = urllib.request.Request(API, headers={"User-Agent": version.AGENT, "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            found = understand(json.loads(response.read(8 * 1024 * 1024).decode("utf-8")))
    except urllib.error.HTTPError as error:
        if error.code != 404:
            raise
        found = []  # Nothing is published yet.
    try:
        MEMORY.parent.mkdir(parents=True, exist_ok=True)
        MEMORY.write_text(json.dumps(dict(time=time.time(), releases=found)), encoding="utf-8")
    except OSError:
        pass
    return found


def newest(found):
    """The best release that is newer than this copy and can be downloaded, or None."""
    fresh = [item for item in found if item.url and version.number(item.version) > version.number(version.VERSION)]
    return max(fresh, key=lambda item: version.number(item.version), default=None)


def mine(notes):
    """Patch notes are written in English, with the same text in German below "Deutsch"."""
    parts = re.split(r"(?m)^#+\s*Deutsch\s*$", notes, 1)
    return (parts[1] if lang.NOW == "de" and len(parts) > 1 else parts[0]).strip()


def story(found):
    """Every version with its notes, newest first, as one text."""
    known = {item.version: item for item in bundled()}
    known.update({item.version: item for item in found if item.notes.strip() or item.version not in known})
    here, result = version.number(version.VERSION), []
    for item in sorted(known.values(), key=lambda item: version.number(item.version), reverse=True):
        at = version.number(item.version)
        when = lang.day(datetime.strptime(item.date, "%Y-%m-%d")).rpartition(", ")[0] if item.date else ""
        mark = lang.t("New") if at > here else lang.t("Installed") if at == here else ""
        result.append("# " + "  ·  ".join(part for part in (item.version, when, mark) if part) + "\n\n" + mine(item.notes))
    return "\n\n".join(result)


def download(release, note):
    """Fetch a release and check that it arrived as GitHub has it. note(percent) shows the progress."""
    folder = MEMORY.parent / "updates"
    folder.mkdir(parents=True, exist_ok=True)
    target, digest = folder / f"{version.NAME}-{release.version}.exe", hashlib.sha256()
    partial = target.with_suffix(".part")
    request = urllib.request.Request(release.url, headers={"User-Agent": version.AGENT})
    try:
        with urllib.request.urlopen(request, timeout=60) as response, partial.open("wb") as file:
            for block in iter(lambda: response.read(256 * 1024), b""):
                digest.update(block)
                file.write(block)
                note(min(100, file.tell() * 100 // max(1, release.size)))
                if file.tell() > release.size:
                    break
            size = file.tell()
        if size != release.size or "sha256:" + digest.hexdigest() != release.digest:
            raise ValueError("The download arrived damaged. Try again.")
        partial.replace(target)
    finally:
        try:
            partial.unlink()
        except OSError:
            pass
    return target


def swap(fresh, exe=None):
    """Put a new program file in the place of this one. Windows allows renaming a program while it runs."""
    exe = exe or EXE
    partial = exe.with_name(exe.stem + ".new")
    shutil.copyfile(fresh, partial)
    if not exe.exists():
        partial.replace(exe)
        return exe
    old = exe.with_name(exe.stem + ".old")
    try:
        old.unlink()
    except FileNotFoundError:
        pass
    except OSError:  # An even older copy still runs.
        old = exe.with_name(f"{exe.stem}.old-{int(time.time())}")
    exe.rename(old)
    try:
        partial.rename(exe)
    except OSError:
        old.rename(exe)
        raise
    return exe


def start(exe, *arguments):
    environment = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    subprocess.Popen([str(exe), *arguments], cwd=str(Path(exe).parent), env=environment, creationflags=subprocess.CREATE_NO_WINDOW)


def replace(fresh, *arguments):
    """Swap the program and open the new one. If Windows refuses to open it, the old one comes back."""
    before = set(EXE.parent.glob(EXE.stem + ".old*"))
    exe = swap(fresh)
    try:
        start(exe, *arguments)
    except OSError:
        kept = max(EXE.parent.glob(EXE.stem + ".old*"), key=lambda file: (file not in before, file.stat().st_ctime))
        kept.replace(exe)
        raise


def tidy():
    """Remove what an update left behind. The old program may need a moment to end."""
    if not getattr(sys, "frozen", False):
        return
    leftovers = [*EXE.parent.glob(EXE.stem + ".old*"), EXE.with_name(EXE.stem + ".new"), 
                 *(file for file in (MEMORY.parent / "updates").glob("*") if time.time() - file.stat().st_mtime > 3600)]  # Another window may be updating.
    for _ in range(20):
        for file in list(leftovers):
            try:
                file.unlink()
                leftovers.remove(file)
            except FileNotFoundError:
                leftovers.remove(file)
            except OSError:
                pass
        if not leftovers:
            return
        time.sleep(1)
