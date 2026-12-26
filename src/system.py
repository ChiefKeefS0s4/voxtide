"""Where Windows and the Mac differ, apart from drawing: folders, programs, memory, the safe place for a key, and
making sure that no server keeps running after its window is gone.
"""
import os
import platform
import re
import subprocess
import sys
import threading
from pathlib import Path

WINDOWS, MAC = sys.platform == "win32", sys.platform == "darwin"
FROZEN = bool(getattr(sys, "frozen", False))
PROGRAM = Path(sys.executable).resolve()
APPLE_CHIP = MAC and platform.machine() == "arm64"
JAVA = "java.exe" if WINDOWS else "java"
SILENT = dict(creationflags=subprocess.CREATE_NO_WINDOW) if WINDOWS else {}  # Helper programs open no black window.
OPENER = "Open Console.bat" if WINDOWS else "Open Console.voxtide"
HOME = Path.home()


def settings():
    """Where programs keep what belongs to this user and this computer."""
    return HOME / "Library/Application Support" if MAC else Path(os.environ.get("LOCALAPPDATA", "."))


def programs_data():
    """Where Minecraft and its launchers keep their files."""
    return HOME / "Library/Application Support" if MAC else Path(os.environ.get("APPDATA", ""))


def show(path):
    """Open a folder in the Explorer or the Finder."""
    if WINDOWS:
        os.startfile(str(path))
    else:
        subprocess.Popen(["/usr/bin/open", str(path)])


def ask(*command):
    """What one of the Mac's own tools answers. Empty if it fails."""
    try:
        done = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15)
        return done.stdout.decode("utf-8", "replace").strip() if done.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


# The program itself. On a Mac it is a folder named Voxtide.app, and every console is the same app started once more.
# The Windows package that Microsoft signs works the same way, because nobody may copy a program out of it.

def packaged():
    """Whether Windows runs this copy from a package. Then it cannot be copied, and Windows brings the updates."""
    if not WINDOWS or not FROZEN:
        return False
    import ctypes
    try:
        return ctypes.windll.kernel32.GetCurrentPackageFullName(ctypes.byref(ctypes.c_uint32(0)), None) == 122  # The name does not fit into nothing, so there is one.
    except AttributeError:
        return False


STORE = packaged()
ONE_APP = MAC or STORE


def write_opener(folder):
    """The file in a server's folder that opens its console with a double click."""
    if MAC:  # Voxtide opens the folder this file lies in.
        text = "Double-click this file to open the console of this server.\n"
    else:
        text = '@echo off\nstart "" ' + ('voxtide.exe --console "%~dp0."\n' if STORE else '"%~dp0Console\\Server Console.exe"\n')
    (folder / OPENER).write_text(text)


def bundle():
    """The app this program runs from, or None."""
    return next((folder for folder in PROGRAM.parents if folder.suffix == ".app"), None) if MAC and FROZEN else None


def console_folder():
    """The console folder of the server this start is for, if it is for one."""
    words = sys.argv[1:]
    return Path(words[words.index("--console") + 1]).resolve() / "Console" if "--console" in words[:-1] else None


def start_app(app, *words):
    """Open one more window of an app on the Mac."""
    try:
        failed = subprocess.run(["/usr/bin/open", "-n", "-a", str(app), "--args", *words], stdin=subprocess.DEVNULL, timeout=30).returncode
    except subprocess.TimeoutExpired:
        failed = True
    if failed:
        raise ValueError("macOS did not open Voxtide. Open it yourself from your Applications folder.")


def start_console(folder, start=False, words=()):
    start_window(["--console", str(folder)] + ["--start"] * start + list(words), folder)


def start_window(words, folder=HOME):
    """This program once more. Its first words decide what it shows."""
    if bundle():
        start_app(bundle(), *words)
    elif STORE:
        subprocess.Popen([str(PROGRAM), *words], cwd=str(folder), env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"), **SILENT)
    else:  # From source.
        subprocess.Popen([sys.executable, str(Path(__file__).with_name("mc_server_launcher.py")), *words], start_new_session=True)


def moved_in():
    """False while the app still lies on its disk image, or where macOS runs apps that were never moved."""
    app = str(bundle() or "")
    return not (app.startswith("/Volumes/") or "/AppTranslocation/" in app)


def other_windows():
    """Whether this app is open more than once."""
    inside, found = f"{bundle()}/Contents/MacOS/", 0
    for line in ask("/bin/ps", "-axww", "-o", "pid=,command=").splitlines():
        number, _, command = line.strip().partition(" ")
        found += command.startswith(inside) and "--relay" not in command and "--phone" not in command and number != str(os.getpid())
    return found > 0


# This computer

def memory():
    """All memory and what is free of it, in bytes. None if the computer does not tell."""
    if MAC:
        total, pages = ask("/usr/sbin/sysctl", "-n", "hw.memsize"), ask("/usr/bin/vm_stat")
        size = re.search(r"page size of (\d+)", pages)
        if total.isdigit() and size:
            return int(total), sum(map(int, re.findall(r"Pages (?:free|inactive|speculative|purgeable):\s+(\d+)", pages))) * int(size[1])
        return None
    import ctypes

    class Memory(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                    ("total", ctypes.c_uint64), ("available", ctypes.c_uint64),
                    ("other", ctypes.c_uint64 * 5)]
    stats = Memory()
    stats.length = ctypes.sizeof(stats)
    return (stats.total, stats.available) if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stats)) else None


def used_by(process):
    """How much memory a program takes, in MB. 0 if that is not known, or if it only starts another one."""
    import ctypes
    try:
        if MAC:
            found = (ctypes.c_uint64 * 32)()
            size = found[9] if ctypes.CDLL("/usr/lib/libproc.dylib").proc_pid_rusage(process.pid, 2, ctypes.byref(found)) == 0 else 0
        else:
            found = (ctypes.c_size_t * 12)()  # Two short numbers, then sizes. The second size is what it takes now.
            found[0] = 10 * ctypes.sizeof(ctypes.c_size_t)
            call = ctypes.windll.kernel32.K32GetProcessMemoryInfo
            call.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32]
            size = found[2] if call(int(process._handle), ctypes.byref(found), int(found[0])) else 0
    except (AttributeError, OSError, TypeError, ValueError):
        return 0
    return size // 2 ** 20 if size > 60 * 2 ** 20 else 0


def linked(path):
    """Whether this is only a sign to a file or folder somewhere else."""
    return bool(path.lstat().st_file_attributes & 0x400) if WINDOWS else path.is_symlink()


def lock(file):
    """Keep an open file for this window alone. False if another window has it."""
    try:
        if WINDOWS:
            import msvcrt
            file.seek(0)
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except OSError:
        return False


# The Mac's keychain. The key goes in through a pipe, so no other program sees it in the list of running programs.

SAFE = "Voxtide CurseForge key"
opened = {}


def keep_key(text):
    """Put the key into the keychain. An empty text takes it out."""
    opened.pop(SAFE, None)
    if not text:
        ask("/usr/bin/security", "delete-generic-password", "-s", SAFE)
        return
    if not re.fullmatch(r"[!#-\[\]-~]+", text):  # No spaces, quotation marks or backslashes. No real key has them.
        raise ValueError("CurseForge did not accept that key. Copy it again.")
    try:
        subprocess.run(["/usr/bin/security", "-i"], input=f'add-generic-password -U -a "Voxtide" -s "{SAFE}" -w "{text}"\n'.encode(),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)
    except subprocess.TimeoutExpired:
        pass
    if read_key() != text:
        raise OSError("Windows could not protect the saved key.")


def read_key():
    if SAFE not in opened:
        opened[SAFE] = ask("/usr/bin/security", "find-generic-password", "-s", SAFE, "-w")
    return opened[SAFE]


# A server and its window

def tie(process):
    """If this window crashes, macOS would let the server run on unseen. A tiny helper notices and asks it to save and stop."""
    if not MAC:
        return
    guard = subprocess.Popen(["/bin/sh", "-c", 'read gone; kill -TERM "$0"', str(process.pid)], stdin=subprocess.PIPE,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    def over():
        process.wait()
        guard.kill()
        guard.wait()
        guard.stdin.close()
    threading.Thread(target=over, daemon=True).start()


def stay_awake(process):
    """A computer that falls asleep would throw all players out. This holds as long as the server runs. The screen may still turn off."""
    if MAC:
        helper = subprocess.Popen(["/usr/bin/caffeinate", "-i", "-w", str(process.pid)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        threading.Thread(target=helper.wait, daemon=True).start()
        return

    def hold():  # Windows remembers this for the thread that asks, so the thread waits until the server ends.
        import ctypes
        need = ctypes.windll.kernel32.SetThreadExecutionState
        need(ctypes.c_uint32(0x80000001))
        process.wait()
        need(ctypes.c_uint32(0x80000000))
    threading.Thread(target=hold, daemon=True).start()
