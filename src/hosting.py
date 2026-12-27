"""Helpers around the computer that hosts: Java, ports, memory, consoles, backups. No local paths or settings enter a setup export."""
import ctypes
import errno
import hashlib
import json
import os
import plistlib
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

import cursepack
import system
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
    if system.MAC:
        return system.read_key()
    try:
        return protect(KEYFILE.read_bytes(), True).decode("utf-8")
    except (OSError, ValueError):
        return ""


def save_key(key):
    """Remember the host's own CurseForge key on this PC. An empty key forgets it."""
    if system.MAC:
        system.keep_key(key)
    elif key:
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
        return 17 if system.APPLE_CHIP else 16  # Java 16 was never made for Apple's chips.
    return 8


def memory_gb():
    """All memory and the free part of it, in GB."""
    found = system.memory()
    return (round(found[0] / 2**30), int(found[1] / 2**30)) if found else (8, 4)


def suggested_ram(loader, memory):
    total, free = memory
    cap = 4 if loader == "Vanilla" else 6
    return max(1, min(cap, total // 3, max(1, free - 2)))


def free_port(port):
    if system.MAC:  # There, a port may look free although a server listens on another kind of address. So knock as well.
        try:
            for family, address in ((socket.AF_INET, ""), (socket.AF_INET6, "::")):
                with socket.socket(family) as sock:
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    sock.bind((address, port))
            with socket.socket() as sock:
                sock.settimeout(.3)
                return sock.connect_ex(("127.0.0.1", port)) == errno.ECONNREFUSED  # Someone too busy to answer is there as well.
        except (OSError, OverflowError):
            return False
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
                              stdin=subprocess.DEVNULL, timeout=8, **system.SILENT)
        text = info.stdout.decode("utf-8", "replace")
        match = re.search(r"java\.specification\.version = (?:1\.)?(\d+)", text)
        native = not system.APPLE_CHIP or "os.arch = aarch64" in text  # Made for Intel it would run, but slowly.
        if info.returncode == 0 and match and native and "sun.arch.data.model = 64" in text:
            return int(match[1])
    except (OSError, subprocess.TimeoutExpired):
        pass
    return None


def candidates():
    if os.getenv("JAVA_HOME"):
        yield Path(os.environ["JAVA_HOME"]) / "bin" / system.JAVA
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        path = Path(folder.strip('"'))
        if path.is_absolute() and path != Path("/usr/bin"):  # Apple's own only says that Java is missing.
            yield path / system.JAVA
    if system.MAC:
        support = system.programs_data()
        for base, place in ((Path("/Library/Java/JavaVirtualMachines"), "*/Contents/Home/bin/java"), (Path.home() / "Library/Java/JavaVirtualMachines", "*/Contents/Home/bin/java"),
                            (Path("/opt/homebrew/opt"), "openjdk*/bin/java"), (Path("/usr/local/opt"), "openjdk*/bin/java"),
                            (support / "ModrinthApp/meta/java_versions", "**/bin/java"), (support / "PrismLauncher/java", "**/bin/java"),
                            (support / "minecraft/runtime", "**/bin/java")):
            yield from sorted(base.glob(place), reverse=True)
        return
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
    for path in [*(cache.glob("**/Contents/Home/bin/java") if system.MAC else cache.glob("*/bin/java.exe")), *candidates()]:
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


def java_offer(major):
    """Where this Java comes from: address, size and fingerprint."""
    if major == 8 and system.APPLE_CHIP:  # Temurin starts later there. Azul makes the same Java for these Macs.
        api, wanted = "https://api.azul.com/metadata/v1/zulu/packages/", ("?java_version=8&os=macos&arch=arm&archive_type=tar.gz&java_package_type=jre"
                                                                         "&latest=true&release_status=ga&javafx_bundled=false&availability_types=CA")
        found = max(json.loads(fetch(api + wanted)), key=lambda item: item["java_version"])
        info = json.loads(fetch(api + found["package_uuid"]))
        url, size, digest = info["download_url"], int(info["size"]), "sha256:" + info["sha256_hash"]
        if not url.startswith("https://cdn.azul.com/zulu/bin/"):
            raise ValueError("Unexpected download location.")
        return url, size, digest
    repo = f"https://github.com/adoptium/temurin{major}-binaries"
    kind = "jdk" if major == 16 else "jre"
    chip = "aarch64" if system.APPLE_CHIP else "x64"
    try:
        files = json.loads(fetch(repo.replace("github.com", "api.github.com/repos") + "/releases/latest"))["assets"]
        computer = r"x64_windows_hotspot_.+\.zip" if system.WINDOWS else chip + r"_mac_hotspot_.+\.tar\.gz"
        asset = next(f for f in files if re.fullmatch(rf"OpenJDK{major}U-{kind}_{computer}", f["name"]))
        url, size, digest = asset["browser_download_url"], asset["size"], asset.get("digest") or ""
        if not digest:
            digest = "sha256:" + fetch(url+".sha256.txt").decode().split()[0]
    except (OSError, ValueError, LookupError, StopIteration):  # GitHub only answers so many questions an hour. Adoptium knows the same files.
        answer = fetch(f"https://api.adoptium.net/v3/assets/latest/{major}/hotspot?vendor=eclipse&image_type={kind}"
                       + ("&os=windows&architecture=x64" if system.WINDOWS else f"&os=mac&architecture={chip}"))
        package = json.loads(answer)[0]["binary"]["package"]
        url, size, digest = package["link"], package["size"], "sha256:" + package["checksum"]
    if not url.startswith(repo + "/releases/download/") or not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
        raise ValueError("Unexpected download location.")
    return url, int(size), digest


def download_java(major, status):
    status(f"Finding a 64-bit Temurin Java {major} runtime…")
    try:
        url, total, digest = java_offer(major)
        CACHE.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=CACHE) as temp:
            archive = Path(temp) / "java.archive"
            request = urllib.request.Request(url, headers={"User-Agent": version.AGENT})
            fingerprint = hashlib.sha256()
            with urllib.request.urlopen(request, timeout=90) as response, archive.open("wb") as file:
                for block in iter(lambda: response.read(1024*1024), b""):
                    fingerprint.update(block)
                    file.write(block)
                    status(f"Downloading Java {major}  ·  {file.tell()*100//total}%")
            if "sha256:" + fingerprint.hexdigest() != digest:
                raise ValueError("The download arrived damaged. Try again.")
            status(f"Unpacking Java {major} for this user…")
            stage = Path(temp) / "runtime"
            if system.MAC:
                with tarfile.open(archive) as t:
                    t.extractall(stage, filter="data")
                java = next(stage.glob("**/Contents/Home/bin/java"))
            else:
                with zipfile.ZipFile(archive) as z:
                    z.extractall(stage)
                java = next(stage.glob("*/bin/java.exe"))
            if java_version(java) != major:
                raise ValueError("The new Java does not start on this PC. An antivirus may have stopped it.")
            target = CACHE / str(major)
            target.mkdir(exist_ok=True)
            inside = java.relative_to(stage)  # The first folder in it is the whole package.
            dest = target / inside.parts[0]
            if not dest.exists():
                (stage / inside.parts[0]).rename(dest)
            if java_version(target / inside) == major:
                return str(target / inside)
            raise ValueError("The new Java does not start on this PC. An antivirus may have stopped it.")
    except Exception as exc:
        raise RuntimeError(f"Java {major} could not be installed. Minecraft runs on it. {trust.explain(exc)}") from exc


def resolve_java(game, manual, status):
    major = java_target(game)
    if manual:
        java = shutil.which(manual)
        detected = java_version(java) if java and Path(java).name.lower() == system.JAVA else None
        if not detected or (major and detected < major):
            raise ValueError(f"The chosen Java does not fit. This Minecraft needs a 64-bit Java {major or 8} or newer. Choose Automatic under Options.")
        return java
    if not major:
        raise ValueError("The launcher does not know which Java this Minecraft version needs. Choose a java.exe under Options.")
    status(f"Looking for Java {major} on this computer…")
    return find_java(major) or download_java(major, status)


PLAYIT_APPS = Path("/Applications/playit.app"), system.HOME / "Applications/playit.app"
PLAYIT_COMMANDS = Path("/usr/local/bin/playit"), Path("/opt/homebrew/bin/playit"), Path("/opt/playit/playit")


def playit_app():
    """The Playit app on a Mac, or None. Its window links Playit to an account."""
    return next((app for app in PLAYIT_APPS if (app / "Contents/MacOS/playit").is_file()), None) if system.MAC else None


def playit_window(path):
    """The command that opens Playit's own window, where it is linked to an account. None if this Playit is older and has none."""
    if system.MAC:
        app = playit_app()
        return ["open", str(app)] if app else None
    window = Path(path).with_name("playit-gui.exe")
    return [str(window)] if window.is_file() else None


def playit_service():
    """The playit next to the service that already starts with this Mac, wherever somebody unpacked it."""
    try:
        with open(system.HOME / "Library/LaunchAgents/gg.playit.playitd.plist", "rb") as file:
            return Path(plistlib.load(file)["ProgramArguments"][0]).with_name("playit")
    except (OSError, ValueError, LookupError, TypeError, plistlib.InvalidFileException):
        return None


def playit_download():
    """The address of Playit's newest installer for Macs. Playit's own page has none, its makers publish it on GitHub."""
    page = "https://github.com/playit-cloud/playit-agent/releases/latest"
    try:
        newest = json.loads(fetch("https://api.github.com/repos/playit-cloud/playit-agent/releases/latest"))
        name = f"playit-{newest['tag_name'].lstrip('v')}.pkg"
        return next(item["browser_download_url"] for item in newest["assets"] if item["name"] == name and item["browser_download_url"].startswith("https://github.com/playit-cloud/"))
    except (OSError, ValueError, LookupError, TypeError, AttributeError, StopIteration):
        return page  # The installer is on this page as well.


def playit_trouble(path):
    """What keeps a running Playit from its account: "link" for none yet, "full" for too many computers on it, otherwise an empty text."""
    said = b""
    for _ in range(8):
        try:
            said = subprocess.run([str(path), "status"], cwd=Path(path).parent, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=10, **system.SILENT).stdout.lower()
        except (OSError, subprocess.TimeoutExpired):
            return ""
        if b"phase: starting" not in said:  # It has just been started and is still asking Playit.
            break
        time.sleep(1)
    return "link" if b"waiting for secret" in said or b"invalid secret" in said else "full" if b"over limit" in said else ""


PLAYIT_PIPE = r"\\.\pipe\playitd-system"


def playit_tunnels():
    """What the Playit on this computer passes on to it: a list of (public address, port here). None if it does not run, is still starting or does not tell.

    Its own window asks the same way. Nothing is changed. Call it from a thread, a pipe on Windows has no time limit.
    """
    try:
        if system.MAC:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as line:
                line.settimeout(4)
                line.connect(str(system.programs_data() / "playit_gg/playitd.sock"))
                with line.makefile("rwb") as talk:
                    return tunnels_from(talk)
        with open(PLAYIT_PIPE, "r+b", buffering=0) as talk:
            return tunnels_from(talk)
    except (OSError, ValueError, LookupError, TypeError, AttributeError):
        return None


def tunnels_from(talk):
    """The talk with Playit: it greets, one question, one answer, each a line of JSON."""
    def hear():
        data = b""
        while not data.endswith(b"\n") and len(data) < 1 << 20:
            piece = talk.readline()
            if not piece:
                raise ValueError("Playit hung up.")
            data += piece
        return json.loads(data)
    hello = hear()
    talk.write(json.dumps(dict(ipc_version=hello["data"]["protocol"]["ipc_version"], request_id=1, request=dict(type="get_state"))).encode() + b"\n")
    talk.flush()
    for _ in range(50):
        said = hear()
        if said["message_kind"] == "response":
            break
    state = said["data"]["response"]["data"]
    if state["state"] != "running":
        return None
    here, found = lan_addresses(), []
    for tunnel in state["data"]["tunnels"]:
        host, _, port = tunnel["destination"].rpartition(":")
        if not tunnel.get("is_disabled") and port.isdigit() and (host.startswith("127.") or host in ("localhost", "[::1]", "0.0.0.0", *here)):
            found.append((tunnel["display_address"], int(port)))
    return found


def tunnel_for(port, address, tunnels):
    """The tunnel friends use for Minecraft although it leads to another port than this server's. None if all is well or nobody can know."""
    if not tunnels or any(at == port for _, at in tunnels):
        return None
    # Minecraft finds the port of a Java tunnel by itself, so its address shows none. Tunnels for other things show one.
    mine = [tunnel for tunnel in tunnels if tunnel[0] == address] or [tunnel for tunnel in tunnels if ":" not in tunnel[0]] or [tunnel for tunnel in tunnels if tunnel[1] == 25565]
    return mine[0] if len(mine) == 1 else None


def playit_path():
    if system.MAC:
        app = playit_app()
        places = (app and app / "Contents/MacOS/playit", playit_service(), *PLAYIT_COMMANDS)
        return next((str(path) for path in places if path and path.is_file()), "") or shutil.which("playit") or ""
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


def keep_servers(paths):
    RECENT.parent.mkdir(parents=True, exist_ok=True)
    temp = RECENT.with_suffix(".tmp")
    temp.write_text(json.dumps(list(map(str, paths[:20]))), encoding="utf-8")
    temp.replace(RECENT)


def remember(folder):
    keep_servers([folder] + [path for path in recent_servers() if path != folder])


def console_copy(program):
    """Whether this program file is the console of a server."""
    return program.parent.name.lower() == "console" and (program.parent / "host.json").is_file()


def console_path(folder):
    """The console of a server. Where the app itself is every server's console, there is no file to look for."""
    path = folder / "Console/Server Console.exe"
    if not (path.is_file() or system.ONE_APP or system.FROZEN) or not (folder / "Console/host.json").is_file() or not (folder / "server-preset.json").is_file():
        raise ValueError("This folder is not a Voxtide server, or parts of it are missing. Choose the folder with Open Console.bat in it.")
    return path


def update_console(exe):
    """Setup and console are the same program, so setup can hand an older server its own version."""
    note = exe.with_name("build.txt")
    try:
        missing = not exe.is_file()  # The server comes from a copy that works without this file.
        built = int(note.read_text()) if note.is_file() and not missing else 0
        if getattr(sys, "frozen", False) and built < BUILD:
            import update
            update.swap(sys.executable, exe)  # The service for phones may run from this file.
            note.write_text(str(BUILD))
            if missing:
                system.write_opener(exe.parent.parent)
    except (OSError, ValueError):
        pass  # A console that is already open keeps its version until next time.


def mark_console(folder):
    """A console that updated itself notes its number, so an older launcher does not put its own version back."""
    try:
        if getattr(sys, "frozen", False) and not system.ONE_APP:
            (folder / "build.txt").write_text(str(BUILD))
    except OSError:
        pass


def open_console(folder, start=False, words=()):
    exe = console_path(folder)
    if system.ONE_APP:
        system.start_console(folder, start, words)
    else:
        update_console(exe)
        args = [str(exe)] + (["--start"] if start else []) + list(words)
        env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
        subprocess.Popen(args, cwd=folder, env=env, **system.SILENT)
    try:
        remember(folder)
    except OSError:
        pass


def lan_addresses():
    try:
        import ipaddress
        if system.MAC:  # Its own name often leads nowhere, and asking for it can take seconds.
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as route:
                route.connect(("192.0.2.1", 9))
                addresses = [route.getsockname()[0]]
        else:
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
                    if system.linked(path):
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
    lock = (folder / ".console.lock").open("a+b")
    if system.lock(lock):
        return lock
    lock.close()
    return None
