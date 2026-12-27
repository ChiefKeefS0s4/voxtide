import json
import os
import sys

import listing

if __name__ == "__main__" and "--relay" in sys.argv:  # The server list's helper needs no window.
    listing.main(sys.argv[sys.argv.index("--relay") + 1:])
    sys.exit()

if __name__ == "__main__" and "--phone" in sys.argv:  # Neither does the connection to paired phones.
    import remote
    remote.main()
    sys.exit()

import hosting
import lang
import catalog
import mod_catalog
import modrinth_pack
import system
import tempfile
import trust
import version
import ctypes
import hashlib
import queue
import re
import shlex
import shutil
import socket
import subprocess
import threading
import time
import tkinter as tk
import traceback
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import webbrowser
from datetime import datetime
from pathlib import Path

SOURCE_DIR = Path(__file__).resolve().parent
VENDORED_UI = SOURCE_DIR / "design" / "vendor"
if VENDORED_UI.exists():
    sys.path.insert(0, str(VENDORED_UI))

import customtkinter as ctk
import console_ui
import doctor
import follow
import frame
import installer
import neon
import commander
import door
import players
from doctor import Cause, diagnose


if sys.platform == "win32":
    class JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", ctypes.c_uint32),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", ctypes.c_uint32),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", ctypes.c_uint32),
            ("SchedulingClass", ctypes.c_uint32),
        ]


    class IO_COUNTERS(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint64) for name in (
            "ReadOperationCount", "WriteOperationCount", "OtherOperationCount",
            "ReadTransferCount", "WriteTransferCount", "OtherTransferCount",
        )]


    class JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", JOBOBJECT_BASIC_LIMIT_INFORMATION),
            ("IoInfo", IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]


def create_kill_on_close_job():
    """Return a Windows job that kills assigned children if this UI disappears."""
    if sys.platform != "win32":
        return None
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.restype = ctypes.c_void_p
    kernel32.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        return None
    info = JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
    info.BasicLimitInformation.LimitFlags = 0x00002000
    ok = kernel32.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info))
    if not ok:
        kernel32.CloseHandle(job)
        return None
    return job


def assign_process_to_job(job, process):
    if sys.platform != "win32" or not job:
        return False
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    return bool(kernel32.AssignProcessToJobObject(job, process._handle))


# A frozen PyInstaller EXE runs its Python files from a temporary folder.  Keep
# its config beside the real launcher folder instead, so each server console
# always uses its own configuration.
if system.console_folder():  # On a Mac, the app is told which server it is for.
    APP_DIR = system.console_folder()
elif getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent


def resolve_config_path():
    # Python script: Experiment\config.yaml. Frozen EXE: its parent
    # Experiment\config.yaml, rather than any config from another server.
    candidates = [APP_DIR / "config.yaml"]
    if getattr(sys, "frozen", False) and APP_DIR.name.lower() == "dist":
        candidates.insert(0, APP_DIR.parent / "config.yaml")

    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


CONFIG_PATH = resolve_config_path()
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
DESIGN_DIR = next(
    (path for path in (APP_DIR / "design", RESOURCE_DIR / "design") if path.exists()),
    APP_DIR / "design",
)

LOADER_NAMES = {"vanilla": "Minecraft", "fabric": "Fabric", "forge": "Forge", "neoforge": "NeoForge", "quilt": "Quilt"}
messagebox = None  # Set to the in-window version when the console opens.
# Only addresses that friends can use. Playit's log also names its own computers, and those lead nowhere.
PLAYIT_ADDR_PATTERN = re.compile(r"(?<![\w.-])((?!(?:api|www)\.)(?:[a-z0-9][a-z0-9-]*\.)+(?:playit\.gg|playit\.cloud|ply\.gg|joinmc\.link)(?::\d+)?)(?![\w.-]*\w)", re.IGNORECASE)
PLAYIT_CLOCK = re.compile(r"local timestamp if over \d+ seconds off, offset=(-?\d+)")
DEFAULT_PLAYIT_ADDRESS = ""
PROFILE = APP_DIR.parent / "server-preset.json"
SERVER_GAME_VERSION = ""
SERVER_MOD_LOADER = ""


def preset_value(name):
    """Something setup has noted about this server."""
    try:
        return json.loads(PROFILE.read_text(encoding="utf-8-sig")).get(name) or ""
    except (OSError, ValueError, AttributeError):
        return ""


def lights(state):
    """Two liquid colours and a speed for each server state."""
    return {
        "READY": (neon.LIME, neon.CYAN, 1.0),
        "STARTING": (neon.AMBER, neon.MAGENTA, 2.6),
        "CHECKING": (neon.CYAN, neon.VIOLET, 2.2),
        "REPAIRING": (neon.AMBER, neon.CYAN, 2.2),
        "UPDATING": (neon.LIME, neon.CYAN, 2.2),
        "STOPPING": (neon.AMBER, neon.VIOLET, 2.2),
        "PORT BUSY": (neon.AMBER, neon.RED, 1.0),
        "FAILED": (neon.RED, neon.MAGENTA, 1.5),
        "KILLING": (neon.RED, neon.AMBER, 2.6),
        "KILLED": (neon.RED, neon.VIOLET, 1.0),
    }.get(state, (neon.CYAN, neon.MAGENTA, 1.0))


DEFAULT_SERVER_DIR = APP_DIR.parent


def detect_playit_path(server_dir):
    base = Path(server_dir)
    candidates = [
        # Current Playit Windows installer: playit.exe controls the installed
        # playitd service.  The launcher attaches to that service below.
        base / "Playitgg" / "bin" / "playit.exe",
        base / "Playitgg" / "bin" / "playitd.exe",
        base / "Playit.gg" / "bin" / "playit.exe",
        base / "playit.gg" / "bin" / "playit.exe",
        base / "Playit.gg" / "playit.exe",
        base / "playit.gg" / "playit.exe",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def parse_scalar(raw_value):
    value = raw_value.strip()
    if not value:
        return ""
    if value.startswith('"') and value.endswith('"'):
        # yaml_escape emits JSON-compatible quoted strings. json.loads handles
        # adjacent backslashes and escaped quotes in one exact pass; chained
        # replacements caused Windows paths to gain escapes on every save.
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value[1:-1]
    lowered = value.lower()
    if lowered == "true":
        return True
    if lowered == "false":
        return False
    try:
        return int(value)
    except ValueError:
        return value


def yaml_escape(value):
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"'


def load_config():
    defaults = {
        "server_dir": str(DEFAULT_SERVER_DIR),
        "start_command": "",
        "min_ram_gb": 6,
        "max_ram_gb": 8,
        "auto_scroll": True,
        "auto_start_playit": False,
        "playit_path": "",
        "playit_address": DEFAULT_PLAYIT_ADDRESS,
        "auto_backup": False,
        "auto_repair": True,
        "launcher_title": "Voxtide",
        "launcher_motto": "Professional Minecraft server control, live console and administration.",
    }

    if PROFILE.exists():
        profile = json.loads(PROFILE.read_text(encoding="utf-8-sig"))
        host = json.loads((APP_DIR / "host.json").read_text(encoding="utf-8"))
        limit = int(profile["max_ram_gb"])
        defaults.update(
            min_ram_gb=1, max_ram_gb=limit,
            start_command=subprocess.list2cmdline([host["java"], "-Xms1G", f"-Xmx{limit}G"] + profile["args"]),
            launcher_title=profile["server_name"],
            launcher_motto=f"{profile['loader']}  /  Minecraft {profile['minecraft_version']}",
            playit_path=host["playit_path"], playit_address=host["playit_address"],
            auto_start_playit=host["auto_start_playit"],
        )
    if not CONFIG_PATH.exists():
        return defaults

    config = defaults.copy()
    for line in CONFIG_PATH.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        config[key.strip()] = parse_scalar(value)
    # Repair commands written by older console builds that repeatedly escaped
    # the quotes around java.exe. This also makes an upgrade safe if an old
    # console window writes its in-memory config while the new EXE is staged.
    if isinstance(config.get("start_command"), str):
        config["start_command"] = re.sub(r'\\+"', '"', config["start_command"])
    config["server_dir"] = str(DEFAULT_SERVER_DIR)
    return config


def save_config(config):
    content = [
        "# Voxtide server console",
        f"server_dir: {yaml_escape(config['server_dir'])}",
        f"start_command: {yaml_escape(config['start_command'])}",
        f"min_ram_gb: {config['min_ram_gb']}",
        f"max_ram_gb: {config['max_ram_gb']}",
        f"auto_scroll: {'true' if config['auto_scroll'] else 'false'}",
        f"auto_start_playit: {'true' if config['auto_start_playit'] else 'false'}",
        f"auto_backup: {'true' if config.get('auto_backup') else 'false'}",
        f"auto_repair: {'true' if config.get('auto_repair', True) else 'false'}",
        f"playit_path: {yaml_escape(config['playit_path'])}",
        f"playit_address: {yaml_escape(config.get('playit_address', ''))}",
        f"launcher_title: {yaml_escape(config['launcher_title'])}",
        f"launcher_motto: {yaml_escape(config['launcher_motto'])}",
        "",
    ]
    CONFIG_PATH.write_text("\n".join(content), encoding="utf-8")


def detect_start_command(server_dir):
    directory = Path(server_dir)
    start_bat = directory / "Start.bat"
    if start_bat.exists():
        try:
            for line in start_bat.read_text(encoding="utf-8", errors="ignore").splitlines():
                stripped = line.strip()
                if stripped and not stripped.lower().startswith("@echo"):
                    return stripped
        except OSError:
            pass

    fabric_jars = sorted(directory.glob("fabric-server-*.jar"))
    if fabric_jars:
        return f'java -Xms6G -Xmx8G -jar "{fabric_jars[0].name}" nogui'

    jars = sorted(directory.glob("*.jar"))
    if jars:
        return f'java -Xms6G -Xmx8G -jar "{jars[0].name}" nogui'

    return ""


def split_windows_command(start_command):
    """Split a saved Windows command without retaining syntactic quotes."""
    repaired = re.sub(r'\\+"', '"', start_command.strip())
    tokens = shlex.split(repaired, posix=False)
    cleaned = []
    for token in tokens:
        token = token.strip()
        if len(token) >= 2 and token[0] == token[-1] == '"':
            token = token[1:-1]
        cleaned.append(token)
    return cleaned


def build_command(start_command, min_ram_gb, max_ram_gb):
    tokens = split_windows_command(start_command)
    if not tokens:
        return []

    # A server that came from a computer of the other kind. Forge brings its list of files for both.
    old, new = ("win_args.txt", "unix_args.txt") if system.MAC else ("unix_args.txt", "win_args.txt")
    tokens = [token.replace(old, new) if token.startswith("@") else token for token in tokens]
    max_flag = f"-Xmx{max_ram_gb}G"
    normalized = []
    replaced_max = False

    for token in tokens:
        lower = token.lower()
        if lower.startswith("-xms"):
            normalized.append(f"-Xms{min_ram_gb}G")
            continue
        if lower.startswith("-xmx"):
            normalized.append(max_flag)
            replaced_max = True
            continue
        normalized.append(token)

    if normalized and normalized[0].lower() == "java":
        if not replaced_max:
            normalized.insert(1, max_flag)

    return normalized


def normalize_start_command_for_display(start_command, min_ram_gb, max_ram_gb):
    tokens = split_windows_command(start_command)
    if not tokens:
        return start_command

    min_flag = f"-Xms{min_ram_gb}G"
    max_flag = f"-Xmx{max_ram_gb}G"
    normalized = []
    saw_min = False
    saw_max = False

    for token in tokens:
        lower = token.lower()
        if lower.startswith("-xms"):
            normalized.append(min_flag)
            saw_min = True
            continue
        if lower.startswith("-xmx"):
            normalized.append(max_flag)
            saw_max = True
            continue
        normalized.append(token)

    if normalized and normalized[0].lower() == "java" and not saw_max:
        normalized.insert(1, max_flag)

    if normalized and normalized[0].lower() == "java" and saw_min and min_flag not in normalized:
        insert_index = 1
        normalized.insert(insert_index, min_flag)

    return subprocess.list2cmdline(normalized)


def get_mods_dir(server_dir):
    return Path(server_dir) / "mods"


def list_mod_files(server_dir):
    mods_dir = get_mods_dir(server_dir)
    if not mods_dir.exists():
        return []

    mods = []
    for path in sorted(mods_dir.iterdir(), key=lambda item: item.name.lower()):
        if not path.is_file():
            continue
        lowered = path.name.lower()
        if not (lowered.endswith(".jar") or lowered.endswith(".jar.disabled")):
            continue
        mods.append(
            {
                "name": path.name,
                "path": path,
                "enabled": lowered.endswith(".jar"),
                "size_mb": path.stat().st_size / (1024 * 1024),
            }
        )
    return mods


def inspect_mod_jar(path):
    """Read mod identifiers without executing code from the archive."""
    try:
        with zipfile.ZipFile(path) as archive:
            if SERVER_MOD_LOADER == "quilt" and "quilt.mod.json" in archive.namelist():
                data = json.loads(archive.read("quilt.mod.json"))["quilt_loader"]
            elif SERVER_MOD_LOADER in ("fabric", "quilt"):
                data = json.loads(archive.read("fabric.mod.json").decode("utf-8-sig"), strict=False)
            elif SERVER_MOD_LOADER in ("forge", "neoforge"):
                filename = "META-INF/mods.toml"
                if SERVER_MOD_LOADER == "neoforge" and "META-INF/neoforge.mods.toml" in archive.namelist():
                    filename = "META-INF/neoforge.mods.toml"
                if filename not in archive.namelist() and "mcmod.info" in archive.namelist():
                    old = archive.read("mcmod.info").decode("utf-8", "replace")
                    text = lambda key: (re.search(r'"%s"\s*:\s*"([^"]*)"' % key, old) or [None, ""])[1]
                    if text("modid"):
                        return {"id": text("modid"), "name": text("name") or path.name, "version": text("version"), "environment": "*", "depends": {}}
                meta = archive.read(filename).decode("utf-8-sig")
                match = re.search(r"""(?m)^\s*modId\s*=\s*['"]([\w.-]+)['"]""", meta)
                if not match:
                    raise ValueError("No mod ID in " + filename)
                text = lambda key: (re.search(r"""(?m)^\s*%s\s*=\s*(["'])(.+?)\1""" % key, meta[match.start():]) or [None, None, ""])[2]
                data = {"id": match[1], "name": text("displayName") or path.name, "version": text("version")}
            else:
                raise ValueError("Use the mods folder for custom loaders.")
    except (OSError, KeyError, zipfile.BadZipFile, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ValueError(f"Not a readable {SERVER_MOD_LOADER} mod JAR: {exc}") from exc
    if not isinstance(data, dict) or not data.get("id"):
        raise ValueError("Missing mod ID")
    return {
        "id": str(data.get("id", "unknown")),
        "name": str(data.get("name") or data.get("id") or path.name),
        "version": str(data.get("version", "unknown")),
        "environment": str(data.get("environment", "*")),
        "depends": data.get("depends", {}),
    }


def load_json_array(path):
    try:
        if not path.exists():
            return []
        content = path.read_text(encoding="utf-8", errors="ignore").strip()
        if not content:
            return []
        data = json.loads(content)
        return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def load_server_properties(path):
    records = []
    if not path.exists():
        return records

    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line or line.startswith("#") or "=" not in line:
            records.append({"type": "raw", "line": line})
            continue
        key, value = line.split("=", 1)
        records.append({"type": "prop", "key": key, "value": value})
    return records


def save_server_properties(path, records):
    lines = []
    for record in records:
        if record["type"] == "raw":
            lines.append(record["line"])
        else:
            lines.append(f"{record['key']}={record['value']}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


CAME = re.compile(r"\]: (\w{2,16})\[/\[?([0-9a-fA-F.:%]+?)\]?:\d+\] logged in")
PLAIN = re.compile(r"\]: (\w{2,16}) (joined|left) the game\s*$")


def decode_motd_value(value):
    """server.properties text to readable text."""
    special = {"n": "\n", "t": "\t", "r": ""}
    text = re.sub(r"\\(u[0-9a-fA-F]{4}|.)", lambda m: chr(int(m[1][1:], 16)) if len(m[1]) == 5 else special.get(m[1], m[1]), value)
    return text.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


def encode_motd_value(value):
    """Escape everything outside ASCII, which every Minecraft version reads correctly."""
    result = ""
    for char in value.replace("\\", "\\\\").replace("\n", "\\n"):
        raw = char.encode("utf-16-be")
        result += char if ord(char) < 128 else "".join("\\u%04X" % int.from_bytes(raw[i:i + 2], "big") for i in range(0, len(raw), 2))
    return result


class MinecraftLauncherApp(console_ui.Pages):
    def __init__(self, root):
        global messagebox
        messagebox = neon.Messages(root)
        neon.guard(root)
        self.root = root
        frame.open_at(root, 1180, 780, 980)
        root.minsize(980, 600)
        try:
            mended = follow.mend(APP_DIR.parent)  # Before anything is read, because it changes what is there.
        except (OSError, ValueError, KeyError) as exc:
            neon.log(exc)
            mended = False

        self.config = load_config()
        if not self.config.get("start_command"):
            self.config["start_command"] = detect_start_command(self.config["server_dir"])
            save_config(self.config)

        self.process = None
        self.server_job = create_kill_on_close_job()
        self.output_queue = queue.Queue()
        self._stdin_lock = threading.Lock()
        self.server_started_at = None
        self._closing = False
        self._shutdown_process = None
        self._shutdown_mode = None
        self.playit_process = None
        self.ended = -60.0  # When the last session was over
        self.ai_process = None
        self.ai_service_port = None
        self.backing_up = False
        self.close_after_stop = False
        self.ready = False
        self.active_port = None
        self.active_playit = None
        self.external_server_detected = False
        self.last_runtime_probe = 0.0
        self.after_stop = []  # Work that waits for the server to stop.
        self.resume = False  # Start again once that work is done.
        self.was_on = False  # Whether the server ran before that work.
        self.kept_rules = {}
        self.read_rules, self.rules_now, self.rules_later = None, {}, self.load_note("rules.json")
        self.relay = None  # Shows the living entry in the server list.
        self.hosts = {}  # Where players come from.

        self.server_dir_var = tk.StringVar(value=self.config["server_dir"])
        self.start_command_var = tk.StringVar(value=self.config["start_command"])
        self.min_ram_var = tk.StringVar(value=str(self.config["min_ram_gb"]))
        self.max_ram_var = tk.StringVar(value=str(self.config["max_ram_gb"]))
        self.status_var = tk.StringVar(value="IDLE")
        self.summary_var = tk.StringVar(value="Ready when you are")
        self.overview_note = tk.StringVar()
        self.auto_backup_var = tk.BooleanVar(value=bool(self.config.get("auto_backup")))
        self.auto_repair_var = tk.BooleanVar(value=bool(self.config.get("auto_repair", True)))
        self.auto_start_playit_var = tk.BooleanVar(value=bool(self.config.get("auto_start_playit", True)))
        self.playit_path_var = tk.StringVar(value=self.config.get("playit_path", str(detect_playit_path(self.config["server_dir"]))))
        self.playit_address_var = tk.StringVar(value=str(self.config.get("playit_address", "")).strip())

        self.console_lines = ["Press Start on Home. Everything the server says appears here.\n"]
        self.history, self.history_at = [], 0
        self.causes = []
        self.care = doctor.Doctor(self.config["server_dir"], APP_DIR / "care.json", LOADER_NAMES.get(SERVER_MOD_LOADER, ""), SERVER_GAME_VERSION, inspect_mod_jar)
        self.fixes, self.rounds, self.checking = [], 0, False  # What was repaired, how often it was tried, and whether that runs now.
        self.last_message = ""
        self.online = {}
        self.people, self.picked = {}, ""
        self.bans = self.load_note("bans.json")
        self.lan = hosting.lan_addresses()
        self.memory = hosting.memory_gb()
        self.mods_cache, self.mod_info = [], {}
        self.mod_record = self.load_note("mods.json")
        self.mod_tab, self.mod_memory = "Installed", {}
        self.pack_record, self.pack_memory, self.pack_info, self.data_packs = self.load_note("packs.json"), {}, {}, []
        self.wish = self.wishes()  # What goes into the modpack for friends.
        self.commander, self.known, self.backup_too = self.make_commander(), set(), False
        self.mod_loader = None
        self.install_queue, self.install_states, self.phone_installs = [], {}, set()
        self.installing_mods = False
        self.watch = None
        self._build_ui()
        frame.accept_files(self.root)
        self._schedule_queue_poll()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.watch_updates()
        self.watch_pack(mended)
        self.watch_phone(dict(folder=str(self.folder)))
        door.arrive(root)
        self.watch_calls()
        self.root.after(2500, self.tell_commands)
        if self.is_server_reachable():
            self.root.after(0, lambda: self.start_ai_service(Path(self.server_dir_var.get().strip())))

    def watch_calls(self):
        """The list of servers can ask an open console to come forward."""
        self.root.after(150, self.watch_calls)
        wish = door.called(APP_DIR)
        if wish:
            door.come_forward(self.root)
            door.remove(APP_DIR / door.CALL)
            if wish == "start" and self.process is None and not self.occupied():
                self.start_server()

    def load_note(self, name):
        try:
            data = json.loads((APP_DIR / name).read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def save_note(self, name, data):
        try:
            (APP_DIR / name).write_text(json.dumps(data, indent=1), encoding="utf-8")
        except OSError:
            pass  # Only labels and reminders live here.

    def save_bans(self):
        self.save_note("bans.json", self.bans)

    def remember_mod(self, project, files):
        self.mod_record[f"{project.provider}:{project.id}"] = [item.name for item in files]
        self.save_note("mods.json", self.mod_record)
        numbers = {item.name: list(item.ids) for item in files if item.ids}
        if numbers:  # A modpack for friends names these mods by their numbers.
            self.save_note("curseforge-files.json", dict(self.load_note("curseforge-files.json"), **numbers))

    def set_status(self, text, summary=None, color=None):
        self.status_var.set(text)
        door.tell(APP_DIR, text)
        if summary is not None:
            self.summary_var.set(summary)
        word, symbol, caption, level, busy = console_ui.STATES.get(text, console_ui.STATES["IDLE"])
        first, second, speed = lights(text)
        self.rail.set_state(word, (first, second), speed)
        active = self.process is not None
        self.orb.show(symbol, "WAIT" if self.backing_up else caption, (first, second), level, busy or self.backing_up,
                      not self.backing_up and not self.checking and self._shutdown_process is None)
        self.root.title(f"{Path(self.server_dir_var.get()).name}  ·  {lang.t(word)}")
        for button, wanted in ((self.restart_button, self.ready and active and not self._shutdown_process), (self.force_button, active and text in ("STARTING", "STOPPING"))):
            if wanted:
                button.pack(side="left", padx=4)
            else:
                button.pack_forget()
        self.under.configure(height=1)
        self.backup_button.configure(state="disabled" if self.backing_up or self.external_server_detected else "normal")
        if not active:
            self.overview_note.set(self.idle_note())
            self.refresh_join()
        if text != "FAILED":
            self.show_trouble()
        self.tell_phone()

    def idle_note(self):
        return f"Up to {self.max_ram_var.get()} GB memory  ·  Port {self.get_server_port()}"

    def persist_config(self):
        try:
            low, high = int(self.min_ram_var.get().strip()), int(self.max_ram_var.get().strip())
        except ValueError:
            self.say("The memory for Minecraft is not a whole number of GB. Set it with the slider under Launcher.", neon.RED)
            return False
        command = self.start_command_var.get().strip()
        if command:
            command = normalize_start_command_for_display(command, low, high)
            self.start_command_var.set(command)
        self.config.update(start_command=command, min_ram_gb=low, max_ram_gb=high, auto_backup=bool(self.auto_backup_var.get()), auto_repair=bool(self.auto_repair_var.get()),
                           auto_start_playit=bool(self.auto_start_playit_var.get()), playit_path=self.playit_path_var.get().strip(),
                           playit_address=self.playit_address_var.get().strip())
        try:
            save_config(self.config)
        except OSError as exc:
            self.say(trust.explain(exc, CONFIG_PATH.name), neon.RED)
            return False
        return True

    def set_port_if_busy(self):
        port = self.get_server_port()
        while not hosting.free_port(port):  # After a restart the system may need a moment to give the server's own port back.
            if time.monotonic() - self.ended > 4:
                break
            time.sleep(.1)
        else:
            return True
        try:
            choice = hosting.suggest_port(port if port < 65400 else 25565)
        except ValueError as exc:
            self.say(trust.explain(exc), neon.RED)
            return False
        if neon.ask(self.root, f"Port {port} is in use", "Maybe this server is already running in another window. If not, another port works just as well. "
                    "With Playit, change your tunnel to the new port.", (f"Use port {choice}", "Cancel")) != 0:
            return False
        self.update_property_value("server-port", str(choice))
        self.external_server_detected = False
        self.show_port()
        return True

    def when_stopped(self, title, text, yes, job, cancel=None, sure=False):
        """Run a job that needs the server off. If it is on: ask once, stop, do the job, start again. sure means someone already said yes."""
        if self.checking:
            self.say("One moment. The launcher is still checking your mods.", neon.AMBER)
            if cancel:
                cancel()
        elif self.process is None:
            if self.is_server_reachable():
                self.say("Another program is using this server's port. Close it first.", neon.AMBER)
                if cancel:
                    cancel()
            else:
                job()
        elif self._shutdown_process is not None:
            self.after_stop.append(job)
        elif sure or neon.ask(self.root, title, text, (yes, "Not now")) == 0:
            self.after_stop.append(job)
            if self.process is None:  # It stopped while the question was open.
                self.run_after_stop()
            else:
                self.resume = True
                self.stop_server()
        elif cancel:
            cancel()

    def run_after_stop(self):
        jobs, self.after_stop = self.after_stop, []
        wanted, self.resume = self.resume, False  # Nothing may start the server between two jobs.
        self.was_on = wanted
        for job in jobs:
            job()
            if self._closing:
                return
        self.was_on = False
        self.resume = wanted
        self.maybe_resume()

    def maybe_resume(self):
        if self.resume and self.process is None and not (self.installing_mods or self.install_queue or self.backing_up):
            self.resume = False
            self.start_server()

    def restart_server(self):
        if self.process is None:
            self.start_server()
        elif self._shutdown_process is None:
            self.resume = True
            self.stop_server()

    def dispatch_server_command(self, command, success_text=None):
        """Type into the server. True when it was sent."""
        if not self.process or self.process.poll() is not None or not self.process.stdin:
            self.say("Start the server first.", neon.AMBER, None if self.is_server_reachable() else "Start", self.start_server)
            return False
        try:
            with self._stdin_lock:
                self.process.stdin.write(command + "\n")
                self.process.stdin.flush()
        except (OSError, ValueError) as exc:
            self.say("The server did not take the command. It is just stopping or no longer answers. Wait a moment, or restart it.", neon.RED)
            return False
        self.log(f"> {command}\n")
        if success_text:
            self.say(success_text)
        return True

    def log(self, text):
        self.console_lines.append(text)
        self.write_console([text])

    def _schedule_queue_poll(self):
        # A large modded server can print thousands of lines at once. A bounded batch keeps the window responsive.
        lines = []
        while len(lines) < 500:
            try:
                lines.append(self.output_queue.get_nowait())
            except queue.Empty:
                break
        try:
            lines = self.commander.hear(lines) if lines else lines
            self.commander.tick()
        except Exception as exc:  # The console goes on, whatever a player typed.
            neon.log(exc)
        if lines:
            self.console_lines += lines
            if len(self.console_lines) > 6000:
                del self.console_lines[:-6000]
            self.write_console(lines)
            self.track_players(lines)
            self.hear_rules(lines)
        self.sync_runtime_state()
        self.watch_drops()
        self.root.after(100, self._schedule_queue_poll)

    def track_players(self, lines):
        before = set(self.online)
        for line in lines:
            came = CAME.search(line) if "logged in" in line else None
            if came:
                self.hosts[came[1]] = came[2]
            match = PLAIN.search(line)
            if match and match[2] == "joined":
                self.online[match[1]] = True
            elif match:
                self.online.pop(match[1], None)
            elif "players online:" in line and "]: There are" in line:
                names = line.split("players online:", 1)[1].split(",")
                self.online = {name.strip(): True for name in names if re.fullmatch(r"\w{2,16}", name.strip())}
        if set(self.online) != before:
            self.meet(before)
            if self.quick_picker is not None:
                self.show_quick(self.quick_group)
            if self.page == "Players":
                self.refresh_players()

    def sync_runtime_state(self):
        if time.time() - self.last_runtime_probe < 1:
            return
        self.last_runtime_probe = time.time()
        self.tell_phone()
        if self.process is not None:
            if self.process.poll() is None and self._shutdown_process is None:
                seconds = int(time.time() - self.server_started_at)
                names = list(self.online)
                people = "Nobody is playing yet" if not names else f"{len(names)} playing: " + ", ".join(names[:4]) + (" and more" if len(names) > 4 else "")
                self.overview_note.set((people if self.ready else "The first start can take a few minutes") + f"  ·  {seconds // 3600}:{seconds // 60 % 60:02}:{seconds % 60:02}")
                for key, (name, until) in list(self.bans.items()) if self.ready else ():
                    if time.time() > until:
                        del self.bans[key]
                        self.save_bans()
                        self.dispatch_server_command(f"pardon {name}", f"{name}'s ban is over.")
            return
        if self.backing_up:
            return
        external = not hosting.free_port(self.get_server_port())
        if external != self.external_server_detected:
            self.external_server_detected = external
            if external:
                self.set_status("PORT BUSY", "Another program uses this server's port")
            else:
                self.set_status("IDLE", "Ready when you are")

    def _finish_process_exit(self, process, exit_code):
        """Finalize exactly the process that exited; cleanup itself stays asynchronous."""
        if process is not self.process:
            return
        requested = self._shutdown_process is process
        forced = requested and self._shutdown_mode == "force"
        # Forge can report success even though loading failed.
        failed = not forced and bool(exit_code or not (self.ready or requested))
        played = self.ready and not forced and not failed
        early, since = not self.ready and not requested, self.server_started_at or time.time()
        self.process, self.ended = None, time.monotonic()
        self.server_started_at = None
        self._shutdown_process = None
        self._shutdown_mode = None
        self.ready = False
        while not self.output_queue.empty():
            self.console_lines += self.commander.hear([self.output_queue.get_nowait()])
        self.commander.stopped()
        self.online = {}
        self.stop_playit()
        self.stop_relay()
        self.stop_ai_service()
        self.active_port = None
        self.read_rules, self.rules_now = None, {}
        for key, value in self.kept_rules.items():
            self.update_property_value(key, value)
        self.kept_rules, self.waits = {}, False
        self.render_console()
        self.causes = diagnose(self.session_output() + self.crash_report(since), self.name_of_mod) if failed else []
        if failed and early and self.commander.on and re.search(r"voxtide[.-]", self.session_output()):  # Never seen, but a server matters more than commands.
            self.commander.change(on=False)
            self.log("The commands for players did not get along with this server, so they are off now.\n")
            self.launch()
            return
        if failed and early and self.causes and self.auto_repair_var.get() and self.rounds < 12 and not self.after_stop and not self.close_after_stop:
            self.mend()
            return
        if forced:
            self.set_status("KILLED", "The server was forced to stop")
        elif failed:
            self.show_failure("Minecraft crashed" if exit_code else "Minecraft stopped before it was ready")
        else:
            self.set_status("OFFLINE", "Everything is saved")
        if self.page == "Players":
            self.refresh_players()
        if self.close_after_stop:
            self.on_close()
            return
        if forced or failed:
            self.resume = False
        if self.after_stop:
            self.run_after_stop()
        elif played and self.auto_backup_var.get():
            self.world_job("Backing up your world…", hosting.backup_world, lambda path: "Backup made and checked.")
        else:
            self.maybe_resume()

    def show_failure(self, summary="Minecraft crashed"):
        if self.pack_broke():
            return
        self.set_status("FAILED", summary)
        self.show_trouble()
        self.go("Home")  # The repair is offered there.

    def crash_report(self, since):
        """The report Minecraft wrote for this crash. It often names more than the console does."""
        try:
            files = [path for path in (Path(self.server_dir_var.get().strip()) / "crash-reports").glob("*.txt") if path.stat().st_mtime >= since - 2]
            return "\n" + max(files, key=lambda path: path.stat().st_mtime).read_text(encoding="utf-8", errors="ignore")[:400000] if files else ""
        except OSError:
            return ""

    def in_background(self, state, summary, work, done):
        """Let the doctor work while the window stays alive."""
        self.checking = self.installing_mods = True
        self.set_status(state, summary)
        if self.page != "Home":
            self.say(summary)

        def run():
            result = None
            try:
                result = work(lambda text: self._post_ui(lambda: self.overview_note.set(text)))
            except Exception as exc:  # A check must never be the reason a server does not start.
                neon.log(exc)

            def finish():
                self.checking = self.installing_mods = False
                self.refresh_mods()
                done(result)
                self.next_install()
            self._post_ui(finish)
        threading.Thread(target=run, daemon=True).start()

    def mend(self):
        """Remove what stopped the start and try again. Gives up when nothing more can be done."""
        causes = self.causes

        def done(result):
            notes, change = result or ([], {})
            notes = notes + self.apply(change)
            self.fixes += notes
            if notes:
                self.rounds += 1
                self.start_server(again=True)
            else:
                self.show_failure()
        self.in_background("REPAIRING", "Fixing a problem", lambda note: self.care.treat(causes, note), done)

    def apply(self, change):
        """Changes to the start command. Returns what was done."""
        notes = []
        if change.get("java"):
            tokens = split_windows_command(self.start_command_var.get())
            self.start_command_var.set(subprocess.list2cmdline([change["java"]] + tokens[1:]))
        if change.get("memory"):
            old, (total, free) = int(self.max_ram_var.get()), hosting.memory_gb()
            new = max(1, min(old - 1, free - 1)) if change["memory"] == "less memory" else min(total - 3, old + 2)
            if new != old and (new < old) == (change["memory"] == "less memory"):
                self.max_ram_var.set(str(new))
                self.min_ram_var.set(str(min(new, int(self.min_ram_var.get()))))
                notes.append(f"Minecraft now uses up to {new} GB memory instead of {old}.")
        if change:
            self.persist_config()
        return notes

    def find_mod_file(self, mod_id):
        """The installed file with this mod ID. Files that carry the ID in their name are read first."""
        plain = lambda text: re.sub(r"[^a-z0-9]", "", text.lower())
        files = [mod for mod in list_mod_files(self.server_dir_var.get()) if mod["enabled"]]
        for mod in sorted(files, key=lambda mod: plain(mod_id) not in plain(mod["name"])):
            try:
                if inspect_mod_jar(mod["path"])["id"].lower() == mod_id.lower():
                    return mod
            except ValueError:
                continue
        return None

    def name_of_mod(self, mod_id):
        mod = self.find_mod_file(mod_id)
        return inspect_mod_jar(mod["path"])["name"] if mod else mod_id

    def load_latest_log(self):
        path = Path(self.server_dir_var.get().strip()) / "logs" / "latest.log"
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            self.say("There is no log yet. Start the server once.", neon.AMBER)
            return
        self.console_lines += [f"\n[{time.strftime('%H:%M:%S')}] Minecraft's last log\n"] + text.splitlines(True)
        self.render_console()

    def stage_mod(self, path, title, mods_dir):
        """Check one JAR. Returns where it goes and its mod ID."""
        if not zipfile.is_zipfile(path):
            raise ValueError(f"{title} is not a complete mod file. The download probably stopped too early. Download it again.")
        try:
            data = inspect_mod_jar(path)
        except ValueError:
            data = None  # Language and library JARs have no mod ID.
        return path, mods_dir / path.name, data and data["id"]

    def for_server(self, staged):
        """Split checked files into those a server can use and the names of those only players need."""
        mods = self.care.read([item[0] for item in staged])[0]
        try:
            listed = doctor.sides.listed_client_only(list(mods))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            listed = set()  # Offline. What the JARs declare still counts.
        out = doctor.sides.choose(mods, listed)
        return [item for item in staged if item[0] not in out], [self.care.title(path) for path in out]

    def place_mods(self, staged, server_dir):
        """Swap checked files in. Everything replaced goes to the backups folder."""
        mods_dir = get_mods_dir(server_dir)
        backup_dir, installed = self.new_mod_backup_dir("mod-install", server_dir), []
        for partial, target, mod_id in staged:
            self.backup_mod_file(target, backup_dir)
            # Updates often change the file name. Two copies of one mod stop the server.
            for existing in list(mods_dir.glob("*.jar")) if mod_id else []:
                if existing == target:
                    continue
                try:
                    duplicate = inspect_mod_jar(existing)["id"] == mod_id
                except ValueError:
                    continue
                if duplicate:
                    shutil.move(str(existing), str(backup_dir / existing.name))
            partial.replace(target)
            installed.append(target.name)
        return installed

    def install_mod_files(self, files, server_dir, status):
        """Download and check everything first, then swap the files in."""
        mods_dir = get_mods_dir(server_dir)
        mods_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=server_dir, prefix=".mods-") as work:
            staged = []
            for number, item in enumerate(files, 1):
                name = "/".join(modrinth_pack.cursepack.safe_parts(item.name))
                if "/" in name or not name.lower().endswith(".jar"):
                    raise ValueError(f"Unexpected file name: {item.name}")
                target = mods_dir / name
                algorithm = "sha512" if item.hashes.get("sha512") else "sha1"
                expected = (item.hashes.get(algorithm) or "").lower()
                if expected and target.is_file() and hashlib.new(algorithm, target.read_bytes()).hexdigest() == expected:
                    continue
                status(f"Downloading {item.title}   ({number} of {len(files)})")
                partial = Path(work) / name
                modrinth_pack.download([item.url], partial, item.hashes, item.size)
                staged.append(self.stage_mod(partial, item.title, mods_dir))
            wanted, players = self.for_server(staged) if staged else ([], [])
            if players and not any(item[0].name == files[0].name for item in wanted) and any(item[0].name == files[0].name for item in staged):
                raise ValueError(mod_catalog.CLIENT_ONLY.format(files[0].title))
            return self.place_mods(wanted, server_dir) if wanted else []

    def add_local_files(self, paths, server_dir, status):
        """Copy the host's own JARs in, then fetch what they need when Modrinth knows them. Returns the added files and the mods only players need."""
        mods_dir = get_mods_dir(server_dir)
        mods_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=server_dir, prefix=".mods-") as work:
            staged = []
            for path in paths:
                partial = Path(work) / path.name
                shutil.copyfile(path, partial)
                staged.append(self.stage_mod(partial, path.name, mods_dir))
                if staged[-1][2] is None:
                    loader, other = LOADER_NAMES.get(SERVER_MOD_LOADER, SERVER_MOD_LOADER), self.care.stranger(partial)
                    raise ValueError(f"{path.name} is made for {other}, but this server uses {loader}. Download the {loader} version of the mod." if other else
                                     f"{path.name} is not a {loader} mod. It may be a resource pack, a shader or a plugin. Those do not belong here.")
            staged, players = self.for_server(staged)
            digests = [hashlib.sha1(item[0].read_bytes()).hexdigest() for item in staged]
            names = self.place_mods(staged, server_dir) if staged else []
        for digest in digests:
            try:
                extra = mod_catalog.needs(digest, SERVER_GAME_VERSION, self.mod_loader)
                names += self.install_mod_files(extra, server_dir, status) if extra else []
            except (ValueError, OSError):
                pass  # The mod itself is in. The next start fetches or names anything missing.
        return names, players

    def _post_ui(self, callback):
        """Safely schedule UI work from a worker while the window still exists."""
        if self._closing:
            return
        try:
            self.root.after(0, callback)
        except (RuntimeError, tk.TclError):
            pass

    def choose_server_dir(self):
        system.show(DEFAULT_SERVER_DIR)

    def server_properties_path(self):
        return Path(self.server_dir_var.get().strip()) / "server.properties"

    def server_icon_path(self):
        return Path(self.server_dir_var.get().strip()) / "server-icon.png"

    def read_property_value(self, key, default=""):
        for record in load_server_properties(self.server_properties_path()):
            if record["type"] == "prop" and record["key"] == key:
                return record["value"]
        return default

    def get_server_port(self):
        raw_port = self.read_property_value("server-port", "25565").strip()
        try:
            port=int(raw_port)
            return port if 1 <= port <= 65535 else 25565
        except ValueError:
            return 25565

    def is_server_reachable(self):
        try:
            with socket.create_connection(("127.0.0.1", self.get_server_port()), timeout=0.35):
                return True
        except OSError:
            return False

    def mark_ready(self, process):
        if self.process is not process or process.poll() is not None or self.ready or self._shutdown_process:
            return
        self.ready=True
        self.set_status("READY", "Your server is online")
        self.send_rules()
        self.commander.started()
        self.care.started()
        self.rounds = 0
        self.show_trouble()
        self.say("Your server is online. Copy an address and join.", neon.LIME)
        self.start_playit(self.active_playit)
        self.look_at_tunnels(told=False)
        self.pack_started()

    def update_property_value(self, key, value):
        records = load_server_properties(self.server_properties_path())
        updated = False
        for record in records:
            if record["type"] == "prop" and record["key"] == key:
                record["value"] = value
                updated = True
                break
        if not updated:
            records.append({"type": "prop", "key": key, "value": value})
        save_server_properties(self.server_properties_path(), records)

    def new_mod_backup_dir(self, action, server_dir=None):
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S_%f")
        path = Path(server_dir or self.server_dir_var.get().strip()) / "backups" / "mod-manager" / f"{stamp}_{action}"
        path.mkdir(parents=True, exist_ok=False)
        return path

    def backup_mod_file(self, source, backup_dir):
        source = Path(source)
        if source.exists():
            shutil.copy2(source, backup_dir / source.name)

    def session_output(self):
        """Console text since the latest start, so an older session is not diagnosed again."""
        for index in range(len(self.console_lines) - 1, -1, -1):
            if "] Boot sequence start" in self.console_lines[index]:
                return "".join(self.console_lines[index:])
        return ""

    def validate_inputs(self):
        server_dir = Path(self.server_dir_var.get().strip())
        if not server_dir.exists():
            messagebox.showerror("Server missing", f"The folder of this server is gone. It was moved, renamed or deleted, or its drive is not connected.\n{server_dir}")
            return None

        try:
            min_ram = int(self.min_ram_var.get().strip())
            max_ram = int(self.max_ram_var.get().strip())
        except ValueError:
            min_ram = max_ram = 0

        if min_ram <= 0 or max_ram <= 0 or min_ram > max_ram:
            messagebox.showerror("Could not start", "The memory for Minecraft is not a whole number of GB. Set it with the slider under Launcher.")
            return None

        start_command = self.start_command_var.get().strip()
        if not start_command:
            start_command = detect_start_command(server_dir)
            if not start_command:
                messagebox.showerror("Could not start", "The start command is empty, and there is no server file in the folder. Enter the command under Launcher, or create the server again.")
                return None
            self.start_command_var.set(start_command)

        playit_path = Path(self.playit_path_var.get().strip())
        if not playit_path.is_file():  # Never chosen, or moved by an update of Playit.
            playit_path = Path(hosting.playit_path() or detect_playit_path(server_dir))
        return server_dir, start_command, min_ram, max_ram, playit_path

    def _ai_service_port(self, server_dir):
        config_path = server_dir / "config" / "homestead-gpt.json"
        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
            port = int(data.get("service", {}).get("port", 8765))
            return port if 1 <= port <= 65535 else 8765
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            return 8765

    def _ai_service_is_healthy(self, port):
        try:
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/health",
                headers={"Accept": "application/json", "X-Homestead-Bridge": "1"},
            )
            with urllib.request.urlopen(request, timeout=1.25) as response:
                data = json.loads(response.read().decode("utf-8"))
            return response.status == 200 and data.get("service") == "homestead-gpt"
        except (OSError, ValueError, urllib.error.URLError, json.JSONDecodeError):
            return False

    def start_ai_service(self, server_dir):
        setup_dir = server_dir / "AI Assistant Setup"
        api_dir = setup_dir / "components" / "api-service"
        service_exe = api_dir / "Homestead AI Service.exe"
        service_script = api_dir / "homestead_ai_service.py"
        if not setup_dir.exists() or (not service_exe.exists() and not service_script.exists()):
            return
        if self.ai_process and self.ai_process.poll() is None:
            return

        port = self._ai_service_port(server_dir)
        if self._ai_service_is_healthy(port):
            self.console_lines.append(f"[{time.strftime('%H:%M:%S')}] Homestead GPT service already online on 127.0.0.1:{port}\n")
            self.render_console()
            return

        if service_exe.exists():
            command = [str(service_exe), "--server-dir", str(server_dir), "--port", str(port)]
        else:
            python_executable = shutil.which("python") or shutil.which("py")
            if not python_executable:
                self.console_lines.append(f"[{time.strftime('%H:%M:%S')}] Homestead GPT service could not start: Python missing\n")
                self.render_console()
                return
            command = [python_executable]
            if Path(python_executable).stem.lower() == "py":
                command.append("-3")
            command.extend([str(service_script), "--server-dir", str(server_dir), "--port", str(port)])

        try:
            self.ai_process = subprocess.Popen(
                command,
                cwd=str(api_dir),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                **system.SILENT,
            )
            self.ai_service_port = port
            assign_process_to_job(self.server_job, self.ai_process)
            self.console_lines.append(f"[{time.strftime('%H:%M:%S')}] Homestead GPT service started on 127.0.0.1:{port}\n")
            self.render_console()
        except OSError as exc:
            self.ai_process = None
            self.console_lines.append(f"[{time.strftime('%H:%M:%S')}] Homestead GPT service start failed: {exc}\n")
            self.render_console()

    def stop_ai_service(self):
        process = self.ai_process
        port = self.ai_service_port
        self.ai_process = None
        self.ai_service_port = None
        if process and process.poll() is None:
            threading.Thread(
                target=self._stop_ai_service_worker,
                args=(process, port),
                daemon=True,
            ).start()

    @staticmethod
    def _stop_ai_service_worker(process, port):
        """Stop the assistant without ever blocking Tkinter's event loop."""
        try:
            if port:
                request = urllib.request.Request(
                    f"http://127.0.0.1:{port}/shutdown",
                    data=b"{}",
                    method="POST",
                    headers={"Content-Type": "application/json", "X-Homestead-Launcher": "1"},
                )
                with urllib.request.urlopen(request, timeout=1.5):
                    pass
        except (OSError, urllib.error.URLError):
            pass

        try:
            process.wait(timeout=3)
            return
        except subprocess.TimeoutExpired:
            pass
        try:
            process.terminate()
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            try:
                process.kill()
            except OSError:
                pass
        except OSError:
            pass

    def start_playit(self, playit_path):
        if not self.auto_start_playit_var.get():
            return
        if self.playit_process and self.playit_process.poll() is None:
            return
        if not playit_path.is_file():
            self.say("Playit was not found. Turn it on again under Friends.")
            return
        server=self.process
        def worker():
            try:
                cmd=[str(playit_path)]
                if playit_path.name.lower() in ("playit.exe", "playit"):
                    start=subprocess.run(cmd+["start"],cwd=playit_path.parent,stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,timeout=40,**system.SILENT)  # Playit itself waits up to 30 seconds.
                    if start.returncode:
                        raise OSError("Open Playit once from your Applications folder, then restart the server." if system.MAC else "Check that the Playit Windows service is installed and linked.")
                    trouble=hosting.playit_trouble(playit_path)
                    if trouble:
                        self._post_ui(lambda: self.explain_playit(trouble,playit_path))
                        return
                    cmd+=["attach","--stdout"]  # Without a window of its own, Playit can only write lines.
                if server.poll() is not None or self._closing:
                    return
                agent=subprocess.Popen(cmd,cwd=playit_path.parent,stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",
                    errors="replace",**system.SILENT)
                if self._closing or server is not self.process:
                    self._stop_playit_worker(agent)
                    return
                self.playit_process=agent
                self._read_playit_output()
            except (OSError,subprocess.TimeoutExpired) as exc:
                self._post_ui(lambda msg=str(exc): self.say("Playit could not start. "+msg))
        threading.Thread(target=worker,daemon=True).start()

    def explain_playit(self, trouble, path):
        """Linking is done in Playit's own window, and computers are removed on its page, both by the person the account belongs to."""
        if trouble == "full":
            self.say("There are too many computers on your Playit account. Remove an old one, then Playit connects by itself.", neon.AMBER,
                     "Show computers", lambda: webbrowser.open("https://playit.gg/account/agents"), seconds=20)
            return
        window = hosting.playit_window(path)
        words = ("Open Playit", lambda: subprocess.Popen(window)) if window else ("Get Playit", self.get_playit)
        self.say("Playit is not linked to your account yet, so friends elsewhere can't join.", neon.AMBER, *words, seconds=15)

    def explain_clock(self, seconds):
        """Setting the clock is up to the person, but the right page is one press away."""
        def show():
            if system.MAC:
                subprocess.Popen(["open", "x-apple.systempreferences:com.apple.Date-Time-Settings.extension"])
            else:
                os.startfile("ms-settings:dateandtime")
        text = "The clock of this Mac is off by {} min, and Playit needs the right time. Let macOS set it by itself." if system.MAC else "The clock of this PC is off by {} min, and Playit needs the right time. Press Sync now in the settings of Windows."
        self.say(lang.t(text).format(f"{seconds // 60}:{seconds % 60:02}"), neon.AMBER, "Set the clock", show, seconds=20)

    def inner_port(self, command):
        """Port for Minecraft behind the living entry. None if the entry is off or a script starts Minecraft."""
        if not listing.load(APP_DIR)["on"]:
            return None
        if Path(command[0]).suffix.lower() in (".bat", ".cmd", ".ps1"):  # Scripts do not pass the port on.
            self.log("The living entry cannot be used with a start script, so it stays off.\n")
            return None
        try:
            # Its own place for every public port, so two servers that start together never pick the same one.
            return hosting.suggest_port(40000 + self.active_port * 7 % 9000, (self.active_port,))
        except ValueError:
            return None

    def start_relay(self, process, inner, tries=3):
        """A small helper on the public port. It comes back by itself if it ever ends early."""
        program = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, str(Path(__file__).resolve())]
        try:
            relay = subprocess.Popen(program + ["--relay", str(self.active_port), str(inner), str(APP_DIR)], stdin=subprocess.PIPE if system.MAC else subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, **system.SILENT)
        except OSError as exc:
            self.log(f"The living entry could not start. {exc}\n")
            return
        assign_process_to_job(self.server_job, relay)
        self.relay = relay

        def watch():
            relay.wait()

            def again():
                if self.relay is relay and self.process is process and process.poll() is None:
                    self.relay = None
                    if tries:
                        self.start_relay(process, inner, tries - 1)
                    else:
                        self.say("Friends cannot join right now. Turn the living entry off and restart the server.", neon.RED, seconds=12)
            self._post_ui(again)
        threading.Thread(target=watch, daemon=True).start()

    def stop_relay(self):
        relay, self.relay = self.relay, None
        if relay and relay.poll() is None:
            try:
                relay.kill()  # Everyone has left already, and it writes nothing.
                relay.wait(2)  # It holds the server's port until then.
            except (OSError, subprocess.TimeoutExpired):
                pass

    def stop_playit(self):
        # Detach our process. The host may use other tunnels on the service.
        process = self.playit_process
        self.playit_process = None
        if process and process.poll() is None:
            threading.Thread(target=self._stop_playit_worker, args=(process,), daemon=True).start()

    @staticmethod
    def _stop_playit_worker(process):
        if process and process.poll() is None:
            try:
                process.terminate()
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                try:
                    process.kill()
                except OSError:
                    pass
            except OSError:
                pass

    def _extract_playit_address(self, line):
        match = PLAYIT_ADDR_PATTERN.search(line)
        return match.group(1) if match else None

    def offer_address(self, address):
        def take():
            self.playit_address_var.set(address)
            self.persist_config()
            self.refresh_join()
        if not self.playit_address_var.get().strip() and address != getattr(self, "offered", None):
            self.offered = address
            self.say(f"Playit is using {address}", neon.LIME, "Use it", take)

    def _read_playit_output(self):
        if not self.playit_process or not self.playit_process.stdout:
            return
        told = False
        for line in self.playit_process.stdout:
            clean = line.strip()
            late = PLAYIT_CLOCK.search(clean)
            if late and told:
                continue  # Playit repeats this every second, and nobody could read the console any more.
            if late:
                told = True
                self._post_ui(lambda off=abs(int(late.group(1))) // 1000: self.explain_clock(off))
            if clean:
                self.output_queue.put(f"[playit] {clean}\n")
                address = self._extract_playit_address(clean) if not self.config.get("playit_address") else None
                if address:
                    self._post_ui(lambda addr=address: self.offer_address(addr))

    def start_server(self, again=False):
        """Check first, then launch. again means the launcher itself retries after a repair."""
        if self.checking:
            return
        if self.installing_mods:
            self.say("Wait for the mod installation to finish before starting.")
            return
        if self.process is not None or self.backing_up or not self.set_port_if_busy():
            return
        validated = self.validate_inputs()
        if not validated:
            return

        server_dir, start_command, min_ram, max_ram, playit_path = validated
        command = build_command(start_command, min_ram, max_ram)
        if not command:
            messagebox.showerror("Could not start", "The start command cannot be read. A quotation mark is probably missing. Correct it under Launcher.")
            return

        eula = server_dir / "eula.txt"
        if not eula.exists() or not re.search(r"(?mi)^eula\s*=\s*true\s*$", eula.read_text(errors="replace")):
            answer = 1
            while answer == 1:
                answer = neon.ask(self.root, "Minecraft's license", "Minecraft asks every host to accept its End User License Agreement once. "
                                  "Your answer is saved for this server.", ("I accept", "Read it", "Not now"))
                if answer == 1:
                    webbrowser.open("https://www.minecraft.net/eula")
            if answer != 0:
                return
            eula.write_text("eula=true\n", encoding="ascii")
        if not again:
            self.fixes, self.rounds = [], 0
            self.care.tried.clear()
        if self.care.calm() or not self.auto_repair_var.get():
            self.launch()
        else:
            self.in_background("CHECKING", "Checking your mods", self.care.tidy, self.checked)

    def checked(self, notes):
        self.fixes += notes or []
        if self.backing_up:
            self.resume = True  # It starts when the backup is done.
            self.set_status("IDLE", "Ready when you are")
        else:
            self.launch()

    def launch(self):
        validated = self.validate_inputs()
        if not validated:
            self.set_status("IDLE", "Ready when you are")
            return
        server_dir, start_command, min_ram, max_ram, playit_path = validated
        command = build_command(start_command, min_ram, max_ram)
        self.active_port=self.get_server_port()
        inner = self.inner_port(command)
        if inner:
            command += ["--port", str(inner)]
        self.active_playit=playit_path
        self.toast.hide()
        self.ready=False
        self.persist_config()
        self.console_lines.append(f"\n[{time.strftime('%H:%M:%S')}] Boot sequence start\n")
        self.console_lines.append(f"$ {' '.join(command)}\n")
        command, option = self.with_commands(command, server_dir)
        self.known = {entry["name"].lower() for entry in players.read(server_dir, "seen")}
        self.render_console()
        try:
            self.start_ai_service(server_dir)
            self.process = subprocess.Popen(
                command,
                cwd=str(server_dir),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                encoding="utf-8",
                errors="surrogateescape",  # See readable().
                env=dict(os.environ, JAVA_TOOL_OPTIONS=option) if option else None,
                **system.SILENT,
            )
            system.stay_awake(self.process)
            if system.MAC:
                system.tie(self.process)
            elif not assign_process_to_job(self.server_job, self.process):
                self.console_lines.append(
                    f"[{time.strftime('%H:%M:%S')}] Warning: Minecraft may keep running if this console closes unexpectedly.\n"
                )
        except OSError as exc:
            self.stop_ai_service()
            self.active_port = None
            gone = isinstance(exc, FileNotFoundError)
            self.causes = [Cause("Java is missing. Minecraft runs on it, and it is no longer where this server expects it." if gone else trust.explain(exc, command[0]))]
            self.causes[0].kind = "java" if gone else ""
            if gone and self.auto_repair_var.get() and self.rounds < 12:
                self.mend()
            else:
                self.show_failure("Minecraft could not start")
            return

        self.server_started_at = time.time()
        self._shutdown_process = None
        self._shutdown_mode = None
        self.set_status("STARTING", "Waking up Minecraft")


        process = self.process
        if inner:
            self.start_relay(process, inner)
        reader = threading.Thread(target=self._read_output, args=(process,), daemon=True)
        reader.start()
        threading.Thread(
            target=self._watch_process,
            args=(process, server_dir, self.server_started_at, reader),
            daemon=True,
        ).start()
        threading.Thread(target=self._sample_performance, args=(process, server_dir), daemon=True).start()

    @staticmethod
    def readable(line):
        """Up to Java 17, Minecraft on Windows writes umlauts and Cyrillic letters in the character set of the system instead of UTF-8."""
        try:
            line.encode("utf-8")
            return line
        except UnicodeEncodeError:  # Bytes that are no UTF-8. They came through the pipe unchanged.
            return line.encode("utf-8", "surrogateescape").decode("mbcs" if system.WINDOWS else "cp1252", "replace")

    def _read_output(self, process):
        if not process or not process.stdout:
            return
        for line in process.stdout:
            line = self.readable(line)
            self.output_queue.put(line)
            if not self.ready and re.search(r"\bDone \([\d.,]+s\)!?",line) and "help" in line.lower():
                self._post_ui(lambda:self.mark_ready(process))

    def _archive_session_logs(self, server_dir, started_at, exit_code):
        """Preserve the completed Minecraft session before the next boot rotates latest.log."""
        logs_dir = server_dir / "logs"
        latest_log = logs_dir / "latest.log"
        if not latest_log.exists():
            return None

        ended_at = datetime.now()
        started_datetime = datetime.fromtimestamp(started_at) if started_at else ended_at
        session_name = f"{started_datetime:%Y-%m-%d_%H-%M-%S}_to_{ended_at:%H-%M-%S}"
        archive_dir = logs_dir / "session-archives" / session_name
        archive_dir.mkdir(parents=True, exist_ok=True)

        copied_logs = []
        for filename in ("latest.log", "debug.log"):
            source = logs_dir / filename
            if source.exists():
                shutil.copy2(source, archive_dir / filename)
                copied_logs.append(filename)

        copied_profiles = []
        spark_dir = server_dir / "config" / "spark"
        if spark_dir.exists():
            for profile in spark_dir.glob("*.sparkprofile"):
                try:
                    if not started_at or profile.stat().st_mtime >= started_at - 5:
                        destination = archive_dir / profile.name
                        shutil.copy2(profile, destination)
                        copied_profiles.append(profile.name)
                except OSError:
                    continue

        crash_reports = server_dir / "crash-reports"
        if crash_reports.exists():
            session_crashes = archive_dir / "crash-reports"
            for report in crash_reports.glob("crash-*.txt"):
                try:
                    if not started_at or report.stat().st_mtime >= started_at - 5:
                        session_crashes.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(report, session_crashes / report.name)
                except OSError:
                    continue

        performance_markers = (
            "Can't keep up",
            "TPS from last",
            "Tick durations",
            "CPU usage from last",
            "spark-worker-pool",
            "Starting background profiler",
            "Profiler stopped",
            "Data has been written to:",
            "joined the game",
            "left the game",
            "Done (",
        )
        try:
            log_lines = latest_log.read_text(encoding="utf-8", errors="replace").splitlines()
            performance_lines = [
                line for line in log_lines if any(marker in line for marker in performance_markers)
            ]
            (archive_dir / "performance-summary.log").write_text(
                "\n".join(performance_lines) + ("\n" if performance_lines else ""),
                encoding="utf-8",
            )
        except OSError:
            performance_lines = []

        metadata = {
            "server": server_dir.name,
            "started_at": started_datetime.astimezone().isoformat(timespec="seconds"),
            "ended_at": ended_at.astimezone().isoformat(timespec="seconds"),
            "exit_code": exit_code,
            "shutdown_mode": self._shutdown_mode or "process_exit",
            "automatic_spark_tps_interval_seconds": 120,
            "background_spark_profiler_export_requested": self._shutdown_mode == "graceful",
            "background_spark_profiler_copied": bool(copied_profiles),
            "copied_logs": copied_logs,
            "copied_spark_profiles": copied_profiles,
            "performance_line_count": len(performance_lines),
        }
        (archive_dir / "session.json").write_text(
            json.dumps(metadata, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return archive_dir

    def _sample_performance(self, process, server_dir):
        """Record low-cost Spark TPS snapshots during real player sessions."""
        if not next((server_dir / "mods").glob("spark*.jar"), None):
            return
        latest_log = server_dir / "logs" / "latest.log"
        ready = False
        next_sample_at = None
        try:
            # Ignore a completed session's latest.log if Minecraft has not
            # rotated it yet when this monitoring thread starts.
            log_position = latest_log.stat().st_size if latest_log.exists() else 0
        except OSError:
            log_position = 0

        while process and process.poll() is None:
            if not ready:
                try:
                    if latest_log.exists():
                        if latest_log.stat().st_size < log_position:
                            log_position = 0
                        with latest_log.open("r", encoding="utf-8", errors="replace") as handle:
                            handle.seek(log_position)
                            chunk = handle.read()
                            log_position = handle.tell()
                        if "Done (" in chunk:
                            ready = True
                            next_sample_at = time.time() + 30
                except OSError:
                    pass
            elif next_sample_at is not None and time.time() >= next_sample_at:
                try:
                    if process.stdin and process.poll() is None:
                        with self._stdin_lock:
                            process.stdin.write("spark tps\n")
                            process.stdin.flush()
                        self.output_queue.put(
                            f"[{time.strftime('%H:%M:%S')}] Automatic multiplayer performance sample\n"
                        )
                except OSError:
                    return
                next_sample_at = time.time() + 120
            time.sleep(2)

    def _watch_process(self, process, server_dir, started_at, reader):
        if not process:
            return
        exit_code = process.wait()
        reader.join(5)  # Collect the last lines, which usually name the cause.
        try:
            archive_dir = self._archive_session_logs(server_dir, started_at, exit_code)
            if archive_dir:
                self.output_queue.put(
                    f"[{time.strftime('%H:%M:%S')}] Session logs archived: {archive_dir}\n"
                )
        except OSError as exc:
            self.output_queue.put(
                f"[{time.strftime('%H:%M:%S')}] Session log archive failed: {exc}\n"
            )
        self.output_queue.put(f"\n[{time.strftime('%H:%M:%S')}] Server process ended with exit code {exit_code}\n")
        self._post_ui(lambda: self._finish_process_exit(process, exit_code))

    def stop_server(self):
        if not self.process or self.process.poll() is not None or not self.process.stdin:
            if self.is_server_reachable():
                self.sync_runtime_state()
                messagebox.showinfo("Started elsewhere", "A server is using this port, but this console did not start it. Stop it from the window that started it.")
                return
            messagebox.showinfo("Not running", "The server is not running.")
            return
        process = self.process
        if self._shutdown_process is process and self._shutdown_mode == "graceful":
            self.set_status("STOPPING", "Already saving and stopping.")
            return
        self._shutdown_process = process
        self._shutdown_mode = "graceful"
        self.set_status("STOPPING", "Saving the world before shutdown…")
        server_dir = Path(self.server_dir_var.get().strip())
        threading.Thread(
            target=self._graceful_stop_worker,
            args=(process, server_dir),
            daemon=True,
        ).start()

    def _graceful_stop_worker(self, process, server_dir):
        if next((server_dir / "mods").glob("spark*.jar"),None):
            self._save_spark(process,server_dir)
        if process.poll() is not None or self._shutdown_process is not process or self._shutdown_mode != "graceful":
            return
        try:
            with self._stdin_lock:
                process.stdin.write("stop\n")
                process.stdin.flush()
        except (ValueError,OSError) as exc:
            if process.poll() is None:
                self._post_ui(lambda msg=str(exc):self._force_kill_failed(process,msg))

    def _save_spark(self, process, server_dir):
        """Save Spark's background profile before asking Minecraft to stop."""
        latest_log = server_dir / "logs" / "latest.log"
        try:
            log_position = latest_log.stat().st_size if latest_log.exists() else 0
        except OSError:
            log_position = 0

        try:
            with self._stdin_lock:
                process.stdin.write("spark profiler stop --save-to-file\n")
                process.stdin.flush()
        except OSError as exc:
            self.output_queue.put(
                f"[{time.strftime('%H:%M:%S')}] Spark profile export could not start: {exc}\n"
            )
        else:
            completion_markers = (
                "Profiler stopped & save complete!",
                "Data has been written to:",
                "There isn't an active profiler running.",
                "Unknown or incomplete command",
                "Unknown command",
            )
            deadline = time.time() + 30
            while process.poll() is None and time.time() < deadline:
                if self._shutdown_process is not process or self._shutdown_mode != "graceful":
                    return
                try:
                    if latest_log.exists():
                        current_size = latest_log.stat().st_size
                        if current_size < log_position:
                            log_position = 0
                        with latest_log.open("r", encoding="utf-8", errors="replace") as handle:
                            handle.seek(log_position)
                            chunk = handle.read()
                            log_position = handle.tell()
                        if any(marker in chunk for marker in completion_markers):
                            break
                except OSError:
                    pass
                time.sleep(0.5)

    def kill_server(self):
        if not self.process or self.process.poll() is not None:
            if self.is_server_reachable():
                self.sync_runtime_state()
                messagebox.showinfo("Started elsewhere", "A server is using this port, but this console did not start it. Close it from the window that started it.")
                return
            messagebox.showinfo("Not running", "The server is not running.")
            return
        process = self.process
        if self._shutdown_process is process and self._shutdown_mode == "force":
            self.set_status("KILLING", "Already force stopping.")
            return
        if messagebox.askyesno("Force stop","Anything since the last save is lost. Only do this if saving hangs.", "Force stop", "Cancel", danger=True):
            self.force_stop()

    def force_stop(self):
        process = self.process
        if process is None or process.poll() is not None or self._shutdown_mode == "force":
            return
        self._shutdown_process = process
        self._shutdown_mode = "force"
        self.console_lines.append(f"\n[{time.strftime('%H:%M:%S')}] hard kill requested\n")
        self.render_console()
        self.set_status("KILLING", "Force stopping Minecraft.")
        threading.Thread(target=self._kill_server_worker, args=(process,), daemon=True).start()

    def _kill_server_worker(self, process):
        try:
            if process.poll() is None:
                process.kill()
            process.wait(timeout=8)
        except (OSError, subprocess.TimeoutExpired) as exc:
            self._post_ui(lambda msg=str(exc): self._force_kill_failed(process, msg))

    def _force_kill_failed(self, process, error):
        if process is not self.process or process.poll() is not None:
            return
        self._shutdown_process = None
        self._shutdown_mode = None
        self.console_lines.append(f"[{time.strftime('%H:%M:%S')}] hard kill failed: {error}\n")
        self.render_console()
        self.close_after_stop=False
        self.set_status("READY" if self.ready else "STARTING", "Could not stop the server. Check Console.")

    def on_close(self):
        if self.backing_up or self.installing_mods:
            self.say("Wait for the backup or mod installation to finish before closing.")
            return
        if self.process is not None:
            if self.close_after_stop:
                return
            if neon.ask(self.root, "Close and stop the server?", "The world is saved first. Friends who are playing get disconnected.", ("Save and close", "Keep playing")) != 0:
                return
            if self.process is None:
                self.on_close()
                return
            self.close_after_stop=True
            if self._shutdown_process is None and self.process.poll() is None:
                self.stop_server()
            return
        self.persist_config()
        self.phone_line.close()
        self._closing = True
        self.leave_pack()
        self.stop_playit()
        self.stop_relay()
        self.stop_ai_service()
        self.root.destroy()


def main():
    try:
        run()
    except Exception as exc:
        neon.log(exc)
        neon.notice("Voxtide could not open", trust.explain(exc), "danger")


def self_test(root):
    """The build starts the finished program once before it is published. This opens the pages and clicks every menu."""
    from setup_ui import Setup
    try:
        setup = Setup(root)
        for page in ("New server", "Modpacks", "Launcher"):
            setup.go(page)
            root.update()
        until = time.time() + 20
        while neon.try_menus(root) < 3:  # Minecraft version, loader and language.
            if time.time() > until:
                return "Not every menu opened."
            root.update()
        setup.shut()
        if not (DESIGN_DIR / "server" / commander.JAR).is_file():
            return "The helper for the commands in the game is missing."
    except Exception:
        return traceback.format_exc()
    return "ok " + version.VERSION


def open_files(paths):
    """Files opened in the Finder. Each one lies in the folder of its server."""
    for path in paths:
        try:
            hosting.open_console(Path(path).parent)
        except (ValueError, OSError) as exc:
            neon.ask(tk._default_root, "This server cannot be opened", trust.explain(exc), kind="danger")


def from_finder(root):
    """Whether this start on a Mac only passes a double-clicked server on. macOS names the file a moment after the start."""
    meant = []
    frame.follow(root, meant.extend)
    root.withdraw()  # Until the page is built. Nobody wants to see an empty window grow.
    if not sys.argv[1:]:
        until = time.time() + .4
        while not meant and time.time() < until:
            root.update()
            time.sleep(.01)
        try:
            for path in meant:
                hosting.open_console(Path(path).parent)
        except (ValueError, OSError) as exc:
            neon.notice("This server cannot be opened", trust.explain(exc), "danger")
        if meant:
            return True
    root.after(1, root.deiconify)
    frame.follow(root, lambda paths: root.after(1, open_files, paths))
    return False


def run():
    global SERVER_GAME_VERSION, SERVER_MOD_LOADER
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    root = ctk.CTk(fg_color=neon.BG)
    if system.MAC and from_finder(root):
        return
    if "--uninstall" in sys.argv[1:]:
        installer.farewell()
        return
    if installer.wanted():
        window = installer.Installer(root)
        root.mainloop()
        return
    if "--self-test" in sys.argv[1:-1]:
        Path(sys.argv[-1]).write_text(self_test(root), encoding="utf-8")
        return
    if door.back() or APP_DIR.name.lower() != "console" or not (APP_DIR / "host.json").exists():
        from setup_ui import Setup
        setup = Setup(root)
        root.mainloop()
        return
    lock = hosting.console_lock(APP_DIR)
    for _ in range(40 if "--updated" in sys.argv[1:] else 2):  # The old version may still be closing, or the list of servers takes a look at this very moment.
        if lock is not None:
            break
        time.sleep(.25)
        lock = hosting.console_lock(APP_DIR)
    if lock is None:
        if door.call(APP_DIR.parent, "--start" in sys.argv[1:]):
            return
        neon.notice("Already open", "This server already has a console open. Switch to its window to manage it.")
        return
    hosting.mark_console(APP_DIR)
    profile = json.loads(PROFILE.read_text(encoding="utf-8-sig"))
    SERVER_GAME_VERSION = profile["minecraft_version"]
    SERVER_MOD_LOADER = profile["loader"].lower()
    app = MinecraftLauncherApp(root)
    if "--start" in sys.argv[1:]:
        root.after(350,app.start_server)
    try:
        root.mainloop()
    finally:
        lock.close()


if __name__ == "__main__":
    main()
