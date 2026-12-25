"""Finds new versions on GitHub, reads their patch notes and swaps the program for a newer one."""
import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections import namedtuple
from datetime import datetime
from pathlib import Path

import lang
import system
import version

API = f"https://api.github.com/repos/{version.REPO}/releases?per_page=60"
FILE = version.NAME + ("-Setup.exe" if system.WINDOWS else "-Mac-Apple-chip.dmg" if system.APPLE_CHIP else "-Mac-Intel.dmg")  # On Windows, setup and program are the same file.
MEMORY = version.HOME / "updates.json"
TRIES = 4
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
        name = str(item.get("tag_name") or "")
        trial = system.MAC and name.startswith("mac-")  # The Mac version is still being tested, so its releases are marked as such.
        name = (name[4:] if trial else name).lstrip("vV")
        if item.get("draft") or item.get("prerelease") and not trial or not re.fullmatch(r"\d+\.\d+\.\d+", name):
            continue
        file = next((asset for asset in item.get("assets") or () if asset.get("name") == FILE), {})
        url, digest = file.get("browser_download_url") or "", file.get("digest") or ""
        if not url.startswith(version.PAGE + "/releases/download/") or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            url = ""  # The notes can still be read.
        result.append(Release(name, str(item.get("published_at") or "")[:10], str(item.get("body") or "").replace("\r", ""), url, int(file.get("size") or 0), digest))
    return result


def remembered():
    """GitHub's last answer: when it came, its mark, and the releases. All windows share it. What another version of Voxtide noted does not count."""
    try:
        saved = json.loads(MEMORY.read_text(encoding="utf-8"))
        if saved["by"] == version.VERSION:
            return float(saved["time"]), str(saved["mark"]), [Release(*item) for item in saved["releases"]]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return 0.0, "", []


def look(age=0):
    """All releases GitHub knows. An answer younger than `age` seconds is used again."""
    when, mark, found = remembered()
    if 0 <= time.time() - when < age:
        return found
    headers = {"User-Agent": version.AGENT, "Accept": "application/vnd.github+json"}
    if mark:
        headers["If-None-Match"] = mark  # If nothing is new, GitHub only says so.
    try:
        with urllib.request.urlopen(urllib.request.Request(API, headers=headers), timeout=20) as response:
            found, mark = understand(json.loads(response.read(8 * 1024 * 1024).decode("utf-8"))), response.headers.get("ETag") or ""
    except urllib.error.HTTPError as error:
        if error.code == 404:
            found, mark = [], ""  # Nothing is published yet.
        elif error.code != 304:
            raise
    try:
        MEMORY.parent.mkdir(parents=True, exist_ok=True)
        MEMORY.write_text(json.dumps(dict(by=version.VERSION, time=time.time(), mark=mark, releases=found)), encoding="utf-8")
    except OSError:
        pass
    return found


def newest(found):
    """The best release that is newer than this copy and can be downloaded, or None."""
    if system.STORE:
        return None  # Windows brings the updates.
    fresh = [item for item in found if item.url and version.number(item.version) > version.number(version.VERSION)]
    return max(fresh, key=lambda item: version.number(item.version), default=None)


def mine(notes):
    """Patch notes are written in English, with the same text in German below "Deutsch"."""
    parts = re.split(r"(?m)^#+\s*Deutsch\s*$", notes, 1)
    return (parts[1] if lang.NOW == "de" and len(parts) > 1 else parts[0]).strip()


def story(found):
    """Every version with its notes, newest first, as one text."""
    known = {item.version: item for item in sorted(found, key=lambda item: bool(item.url))}  # A Mac's own release comes first.
    known.update({item.version: item for item in bundled()})  # Their wording may have been improved since.
    here, result = version.number(version.VERSION), []
    for item in sorted(known.values(), key=lambda item: version.number(item.version), reverse=True):
        at = version.number(item.version)
        when = lang.day(datetime.strptime(item.date, "%Y-%m-%d")).rpartition(", ")[0] if item.date else ""
        mark = lang.t("New") if at > here else lang.t("Installed") if at == here else ""
        result.append("# " + "  ·  ".join(part for part in (item.version, when, mark) if part) + "\n\n" + mine(item.notes))
    return "\n\n".join(result)


def obstacle():
    """Raise what keeps this copy from replacing itself, before anything is downloaded."""
    if system.MAC and system.other_windows():
        raise ValueError("Voxtide is open in another window. Close it there first, then the new version can be installed.")
    if system.MAC and not system.moved_in():
        raise ValueError("Drag Voxtide into your Applications folder first and open it there. From here it cannot update itself.")


def intact(file, release):
    """Whether a download is already there and complete."""
    if not file.is_file() or file.stat().st_size != release.size:
        return False
    return "sha256:" + hashlib.sha256(file.read_bytes()).hexdigest() == release.digest


def download(release, note):
    """Fetch a release and check that it arrived as GitHub has it. note(percent) shows the progress."""
    folder = MEMORY.parent / "updates"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{version.NAME}-{release.version}{Path(FILE).suffix}"
    if intact(target, release):  # The host pressed Later the last time.
        return target
    partial, digest, size = target.with_suffix(f".{os.getpid()}.part"), hashlib.sha256(), 0  # Launcher and console may do this at the same time.
    try:
        with partial.open("wb") as file:
            for turn in range(TRIES):  # A line that breaks off goes on where it was.
                headers = {"User-Agent": version.AGENT, **({"Range": f"bytes={size}-"} if size else {})}
                try:
                    with urllib.request.urlopen(urllib.request.Request(release.url, headers=headers), timeout=20) as response:
                        if size and response.status != 206:  # The server begins at the start again.
                            file.seek(0)
                            file.truncate()
                            digest, size = hashlib.sha256(), 0
                        for block in iter(lambda: response.read(256 * 1024), b""):
                            digest.update(block)
                            file.write(block)
                            size += len(block)
                            note(min(100, size * 100 // max(1, release.size)))
                            if size > release.size:
                                break
                except (OSError, http.client.HTTPException) as error:
                    if turn == TRIES - 1 or isinstance(error, urllib.error.HTTPError):
                        raise
                if size >= release.size:
                    break
                time.sleep(1)
        if size != release.size or "sha256:" + digest.hexdigest() != release.digest:
            raise ValueError("The download arrived damaged. Try again.")
        try:
            patient(lambda: partial.replace(target))
        except PermissionError:
            if not intact(target, release):  # Otherwise the other window was faster and is just installing it.
                raise
    finally:
        try:
            partial.unlink()
        except OSError:
            pass
    return target


def patient(work):
    """A virus scanner may look at a new program for a moment and keep everyone else out."""
    for _ in range(20):
        try:
            return work()
        except PermissionError:
            time.sleep(.1)
    return work()


def swap(fresh, exe=None):
    """Put a new program file in the place of this one. Windows allows renaming a program while it runs."""
    exe = exe or EXE
    partial = exe.with_name(exe.stem + ".new")
    if fresh != partial:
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
    patient(lambda: exe.rename(old))
    try:
        patient(lambda: partial.rename(exe))
    except OSError:
        old.rename(exe)
        raise
    return exe


def start(exe, *arguments):
    environment = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    subprocess.Popen([str(exe), *arguments], cwd=str(Path(exe).parent), env=environment, **system.SILENT)


def replace(fresh, *arguments):
    """Swap the program and open the new one. If Windows refuses to open it, the old one comes back."""
    if system.MAC:
        replace_app(fresh, arguments)
        return
    before = set(EXE.parent.glob(EXE.stem + ".old*"))
    exe = swap(fresh)
    try:
        start(exe, *arguments)
    except OSError:
        kept = max(EXE.parent.glob(EXE.stem + ".old*"), key=lambda file: (file not in before, file.stat().st_ctime))
        kept.replace(exe)
        raise


def unpack(file):
    """Put the new program beside the old one, so that changing them takes no time. On a Mac it comes from a disk image. This may run in the background."""
    if not system.MAC:
        return Path(shutil.copyfile(file, EXE.with_name(EXE.stem + ".new")))
    new = system.bundle().with_name(f".{version.NAME}-new-{int(time.time())}")
    try:
        with tempfile.TemporaryDirectory(prefix="voxtide-") as place:
            run("/usr/bin/hdiutil", "attach", "-nobrowse", "-noautoopen", "-readonly", "-mountpoint", place, str(file))
            try:
                run("/usr/bin/ditto", f"{place}/{version.NAME}.app", str(new))
            finally:
                run("/usr/bin/hdiutil", "detach", "-force", place)
    except OSError:
        by_hand(file, new)
    return new


def by_hand(file, new):
    """The folder belongs to someone else, or macOS guards it. Then the host has to do it."""
    shutil.rmtree(new, ignore_errors=True)
    system.show(file)
    raise ValueError("Voxtide may not replace itself here. The new version is open in the Finder. Close Voxtide, drag the new one into Applications and replace the old one.")


def replace_app(fresh, arguments):
    """The same on a Mac. `fresh` is the disk image, or the app that unpack() took from it."""
    obstacle()
    app, image = system.bundle(), fresh
    if fresh.suffix == ".dmg":
        fresh = unpack(fresh)
    else:
        image = max((MEMORY.parent / "updates").glob("*.dmg"), key=lambda file: file.stat().st_mtime, default=fresh)
    old, new = app.with_name(f".{version.NAME}-old-{int(time.time())}"), fresh
    try:
        app.rename(old)
        try:
            new.rename(app)
        except OSError:
            old.rename(app)
            raise
    except OSError:
        by_hand(image, new)
    folder = system.console_folder()
    try:
        system.start_app(app, *(["--console", str(folder.parent)] if folder else []), *arguments)
    except (OSError, ValueError):  # Better the old version than none.
        app.rename(new)
        old.rename(app)
        shutil.rmtree(new, ignore_errors=True)
        raise


def run(*command):
    try:
        failed = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300).returncode
    except subprocess.TimeoutExpired:
        failed = True
    if failed:
        raise OSError(f"{Path(command[0]).name} failed.")


def tidy():
    """Remove what an update left behind. The old program may need a moment to end."""
    if not getattr(sys, "frozen", False) or system.STORE:
        return
    leftovers = [*(() if system.MAC else EXE.parent.glob(EXE.stem + ".old*")), EXE.with_name(EXE.stem + ".new"),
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
            break
        time.sleep(1)
    for folder in system.bundle().parent.glob(f".{version.NAME}-*") if system.MAC else ():
        ours = re.fullmatch(rf"\.{version.NAME}-(old|new)-(\d{{10}})", folder.name)  # The names unpack() and replace_app() give.
        rest = int(ours[2]) + (60 if ours[1] == "old" else 3600) - time.time() if ours else 0  # Another window may be in the middle of it.
        if ours and rest <= 60:
            time.sleep(max(0, rest))  # Right after an update the old version is only seconds old.
            shutil.rmtree(folder, ignore_errors=True)
