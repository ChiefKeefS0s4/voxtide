"""Windows host helpers. No local paths or host settings enter a setup export."""
import ctypes
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

import cursepack
import trust
import version
from provision import fetch

HOME = version.HOME
RECENT = HOME / "servers.json"
CACHE = HOME / "runtime"
KEYFILE = HOME / "curseforge.key"
BUILD = version.BUILD


def protect(data, decrypt=False):
    """Encrypt bytes for the current Windows account (DPAPI), or decrypt them again."""
    class Blob(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.c_void_p)]
    buffer = ctypes.create_string_buffer(data, len(data))
    source, result = Blob(len(data), ctypes.addressof(buffer)), Blob()
    crypt = ctypes.windll.crypt32
    call = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    if not call(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
        raise OSError("Windows could not protect the saved key.")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(result.data))


def load_key():
    try:
        return protect(KEYFILE.read_bytes(), True).decode("utf-8")
    except (OSError, ValueError):
        return ""


def save_key(key):
    """Remember the host's own CurseForge key on this PC. An empty key forgets it."""
    if key:
        KEYFILE.parent.mkdir(parents=True, exist_ok=True)
        KEYFILE.write_bytes(protect(key.encode("utf-8")))
    elif KEYFILE.exists():
        KEYFILE.unlink()


def java_target(game):
    try:
        version = tuple(map(int, game.split(".")))
    except ValueError:
        return None
    if version >= (26,):
        return 25
    if version >= (1, 20, 5):
        return 21
    if version >= (1, 18):
        return 17
    if version >= (1, 17):
        return 16
    return 8


def memory_gb():
    class Memory(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                    ("total", ctypes.c_uint64), ("available", ctypes.c_uint64),
                    ("other", ctypes.c_uint64 * 5)]
    stats = Memory()
    stats.length = ctypes.sizeof(stats)
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stats)):
        return round(stats.total / 2**30), int(stats.available / 2**30)
    return 8, 4


def suggested_ram(loader, memory):
    total, free = memory
    cap = 4 if loader == "Vanilla" else 6
    return max(1, min(cap, total // 3, max(1, free - 2)))


def free_port(port):
    try:
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind(("", port))
        return True
    except (OSError, OverflowError):
        return False


def suggest_port(port=25565, avoid=()):
    for candidate in range(port, min(port+100, 65536)):
        if candidate not in avoid and free_port(candidate):
            return candidate
    raise ValueError("No free port was found. Other programs use all of the usual ones. Restart the PC, or choose a port under Options.")


def java_version(path):
    try:
        info = subprocess.run([str(path), "-XshowSettings:properties", "-version"],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW,
                              stdin=subprocess.DEVNULL, timeout=8)
        text = info.stdout.decode("utf-8", "replace")
        match = re.search(r"java\.specification\.version = (?:1\.)?(\d+)", text)
        if info.returncode == 0 and match and "sun.arch.data.model = 64" in text:
            return int(match[1])
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def candidates():
    if os.getenv("JAVA_HOME"):
        yield Path(os.environ["JAVA_HOME"]) / "bin/java.exe"
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        path = Path(folder.strip('"'))
        if path.is_absolute():
            yield path / "java.exe"
    apps = Path(os.environ["ProgramFiles"])
    roaming = Path(os.environ["APPDATA"])
    for base in (apps / "Java", apps / "Eclipse Adoptium", apps / "Microsoft", apps / "Zulu",
                 Path.home() / ".jdks", roaming / "ModrinthApp/meta/java_versions",
                 roaming / "com.modrinth.theseus/meta/java_versions"):
        yield from sorted(base.glob("*/bin/java.exe"), reverse=True)
    for base in (cursepack.INSTANCES.parent / "Install/runtime", roaming / ".minecraft/runtime", apps / "Minecraft Launcher/runtime",
                 Path(os.environ["LOCALAPPDATA"]) / "Packages/Microsoft.4297127D64EC6_8wekyb3d8bbwe/LocalCache/Local/runtime"):
        yield from base.glob("*/*/*/bin/java.exe")


def find_java(major):
    seen = set()
    cache = CACHE / str(major)
    for path in [*cache.glob("*/bin/java.exe"), *candidates()]:
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        # Read release information first so unrelated runtimes don't need to start.
        release = path.parent.parent / "release"
        if release.is_file():
            data = release.read_text(errors="ignore")
            match = re.search(r'JAVA_VERSION="(?:1\.)?(\d+)', data)
            if match and int(match[1]) != major:
                continue
        if java_version(path) == major:
            return str(path)
    return None


def download_java(major, status):
    repo = f"https://github.com/adoptium/temurin{major}-binaries"
    api = repo.replace("github.com", "api.github.com/repos") + "/releases/latest"
    status(f"Finding a 64-bit Temurin Java {major} runtime…")
    try:
        files = json.loads(fetch(api))["assets"]
        kind = "jdk" if major == 16 else "jre"
        asset = next(f for f in files if re.fullmatch(
            rf"OpenJDK{major}U-{kind}_x64_windows_hotspot_.+\.zip", f["name"]))
        url, digest = asset["browser_download_url"], asset.get("digest") or ""
        if not url.startswith(repo + "/releases/download/"):
            raise ValueError("Unexpected download location.")
        if not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
            digest = "sha256:" + fetch(url+".sha256.txt").decode().split()[0]
        CACHE.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=CACHE) as temp:
            archive = Path(temp) / "java.zip"
            request = urllib.request.Request(url, headers={"User-Agent": version.AGENT})
            fingerprint = hashlib.sha256()
            with urllib.request.urlopen(request, timeout=90) as response, archive.open("wb") as file:
                total = int(asset["size"])
                for block in iter(lambda: response.read(1024*1024), b""):
                    fingerprint.update(block)
                    file.write(block)
                    status(f"Downloading Java {major}  ·  {file.tell()*100//total}%")
            if "sha256:" + fingerprint.hexdigest() != digest:
                raise ValueError("The download arrived damaged. Try again.")
            status(f"Unpacking Java {major} for this user…")
            stage = Path(temp) / "runtime"
            with zipfile.ZipFile(archive) as z:
                z.extractall(stage)
            java = next(stage.glob("*/bin/java.exe"))
            if java_version(java) != major:
                raise ValueError("The new Java does not start on this PC. An antivirus may have stopped it.")
            target = CACHE / str(major)
            target.mkdir(exist_ok=True)
            package = java.parent.parent
            dest = target / package.name
            if not dest.exists():
                package.rename(dest)
            if java_version(dest / "bin/java.exe") == major:
                return str(dest / "bin/java.exe")
            raise ValueError("The new Java does not start on this PC. An antivirus may have stopped it.")
    except Exception as exc:
        raise RuntimeError(f"Java {major} could not be installed. Minecraft runs on it. {trust.explain(exc)}") from exc


def resolve_java(game, manual, status):
    major = java_target(game)
    if manual:
        java = shutil.which(manual)
        detected = java_version(java) if java and Path(java).name.lower() == "java.exe" else None
        if not detected or (major and detected < major):
            raise ValueError(f"The chosen Java does not fit. This Minecraft needs a 64-bit Java {major or 8} or newer. Choose Automatic under Options.")
        return java
    if not major:
        raise ValueError("The launcher does not know which Java this Minecraft version needs. Choose a java.exe under Options.")
    status(f"Looking for Java {major} on this computer…")
    return find_java(major) or download_java(major, status)


def playit_path():
    for key in ("ProgramFiles", "LOCALAPPDATA", "ProgramFiles(x86)"):
        if key not in os.environ:
            continue
        for folder in ("Playitgg", "playit.gg", "playit_gg", "Programs/Playitgg"):
            for name in ("bin/playit.exe", "playit.exe"):
                path = Path(os.environ[key]) / folder / name
                if path.is_file():
                    return str(path)
    return shutil.which("playit.exe") or ""


def recent_servers():
    try:
        paths = json.loads(RECENT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [Path(p) for p in paths if isinstance(p, str)] if isinstance(paths, list) else []


def remember(folder):
    paths = [folder] + [path for path in recent_servers() if path != folder]
    RECENT.parent.mkdir(parents=True, exist_ok=True)
    temp = RECENT.with_suffix(".tmp")
    temp.write_text(json.dumps(list(map(str, paths[:20]))), encoding="utf-8")
    temp.replace(RECENT)


def console_path(folder):
    path = folder / "Console/Server Console.exe"
    if not path.is_file() or not (folder / "Console/host.json").is_file() or not (folder / "server-preset.json").is_file():
        raise ValueError("This folder is not a Voxtide server, or parts of it are missing. Choose the folder with Open Console.bat in it.")
    return path


def update_console(exe):
    """Setup and console are the same program, so setup can hand an older server its own version."""
    note = exe.with_name("build.txt")
    try:
        built = int(note.read_text()) if note.is_file() else 0
        if getattr(sys, "frozen", False) and built < BUILD:
            partial = exe.with_suffix(".new")
            shutil.copyfile(sys.executable, partial)
            partial.replace(exe)
            note.write_text(str(BUILD))
    except (OSError, ValueError):
        pass  # A console that is already open keeps its version until next time.


def mark_console(folder):
    """A console that updated itself notes its number, so an older launcher does not put its own version back."""
    try:
        if getattr(sys, "frozen", False):
            (folder / "build.txt").write_text(str(BUILD))
    except OSError:
        pass


def open_console(folder, start=False):
    exe = console_path(folder)
    update_console(exe)
    args = [str(exe)] + (["--start"] if start else [])
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    subprocess.Popen(args, cwd=folder, env=env, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        remember(folder)
    except OSError:
        pass


def lan_addresses():
    try:
        import ipaddress
        addresses = socket.gethostbyname_ex(socket.gethostname())[2]
        networks = [ipaddress.ip_network(prefix) for prefix in
                    ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12")]
        options = sorted(set(ip for ip in addresses if any(ipaddress.ip_address(ip) in net for net in networks)))
        # A UDP route lookup uses Windows' preferred interface without sending a packet.
        if len(options) > 1:
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
                    route.connect(("192.0.2.1", 9))
                    primary = route.getsockname()[0]
                if primary in options:
                    return [primary]
            except OSError:
                pass
        return options
    except OSError:
        return []


def backup_world(server, name, status):
    world = (server / name).resolve()
    if world.parent != server.resolve() or not (world / "level.dat").is_file():
        raise ValueError("No saved world found. Start Minecraft and let it finish preparing the world first.")
    backups = server / "backups" / "worlds"
    backups.mkdir(parents=True, exist_ok=True)
    dest = backups / (datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + ".zip")
    with tempfile.TemporaryDirectory(dir=backups) as tmp:
        partial = Path(tmp) / "backup.zip"
        with zipfile.ZipFile(partial, "w", zipfile.ZIP_DEFLATED, compresslevel=2, allowZip64=True) as z:
            for base, dirs, files in os.walk(world, onerror=raise_walk_error):
                directory = Path(base)
                for child in dirs + files:
                    path = directory / child
                    if path.lstat().st_file_attributes & 0x400:
                        raise ValueError(f"Cannot back up a linked file or folder: {child}")
                for child in files:
                    if child != "session.lock":
                        path = directory / child
                        z.write(path, path.relative_to(server.resolve()))
        status("Checking the backup…")
        with zipfile.ZipFile(partial) as z:
            if z.testzip() is not None or world.name + "/level.dat" not in z.namelist():
                raise ValueError("The backup arrived damaged on the drive, so it was not kept. Your world is unchanged. Check the drive, then try again.")
        partial.rename(dest)
    return dest


def restore_world(server, name, archive, status):
    """Swap a backup in. The current world is moved into the backups folder and kept."""
    server = server.resolve()
    world = server / name
    if world.resolve().parent != server:
        raise ValueError("This server keeps its world in an unusual place. Restore it by hand.")
    status("Checking the backup…")
    with zipfile.ZipFile(archive) as z:
        roots = {Path(entry).parts[0] for entry in z.namelist() if entry}
        if len(roots) != 1 or next(iter(roots)) + "/level.dat" not in z.namelist() or z.testzip() is not None:
            raise ValueError("This backup is damaged or is not a world.")
        root = next(iter(roots))
        with tempfile.TemporaryDirectory(dir=server, prefix=".restore-") as work:
            status("Unpacking the backup…")
            z.extractall(work)
            kept = server / "backups/worlds" / ("before-restore_" + datetime.now().strftime("%Y-%m-%d_%H-%M-%S"))
            if world.exists():
                kept.parent.mkdir(parents=True, exist_ok=True)
                swap(world, kept)
            try:
                swap(Path(work) / root, world)
            except OSError:
                if kept.exists():
                    swap(kept, world)
                raise
    return kept


def swap(source, target):
    """Rename a folder. A virus scanner can hold on to new files for a moment."""
    for wait in (.2, .5, 1, 2, None):
        try:
            source.rename(target)
            return
        except PermissionError:
            if wait is None:
                raise
            time.sleep(wait)


def raise_walk_error(error):
    raise error


def console_lock(folder):
    """Prevent two consoles from editing or starting the same server."""
    import msvcrt
    lock = (folder / ".console.lock").open("a+b")
    try:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        lock.close()
        return None
    return lock
