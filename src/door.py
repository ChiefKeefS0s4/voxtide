"""The way between the list of servers and the window of one server.

Both are programs of their own. The old window stays until the new one is there, and the new one opens in the same place, so
it feels like one window. A console that is already open is asked to come forward instead of being opened twice.
"""
import ctypes
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import frame
import hosting
import installer
import neon
import system
import trust
import version
from motion import MAC, WINDOWS

PATIENCE = 9  # Seconds until the old window goes anyway. A virus scanner may look at the program first.
SIGNS = version.HOME / "doors"
LAST = version.HOME / "launcher.txt"  # The launcher that was used last. A portable one can lie anywhere.
FIRST = (1, 10, 0)  # Older launchers do not tell the window before them that they are there.
CALL, STATE = ".call", ".state"


def back():
    """Whether this window was opened from a console, to show the list of servers."""
    return "--servers" in sys.argv[1:]


# Between two programs

def note_launcher():
    """So that a console finds the way back to this very copy."""
    if system.FROZEN and not system.ONE_APP and not hosting.console_copy(system.PROGRAM):
        try:
            LAST.parent.mkdir(parents=True, exist_ok=True)
            LAST.write_text(str(system.PROGRAM), encoding="utf-8")
        except OSError:
            pass  # Then it is the installed one.


def launcher():
    """The program that shows the list: the one used last, the installed one, or this one itself."""
    try:
        last = Path(LAST.read_text(encoding="utf-8"))
        if last.is_absolute() and last.is_file():
            return last
    except (OSError, ValueError):
        pass
    try:
        installed = installer.home() / installer.FILE
        if version.number(installer.registered()) >= FIRST and installed.is_file():
            return installed
    except (OSError, ValueError):
        pass  # Nothing is installed.
    return system.PROGRAM


def open_launcher(words=()):
    words = ["--servers", *words]
    if system.ONE_APP or not system.FROZEN:
        system.start_window(words)
        return
    program = launcher()
    # A folder that a program works in cannot be moved or deleted, so the folder of a server is no good place.
    subprocess.Popen([str(program), *words], cwd=str(Path.home() if program == system.PROGRAM else program.parent), env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"), **system.SILENT)


def arrive(root):
    """Tell the window before this one that it can go, as soon as there is something to see."""
    words = sys.argv[1:]
    sign = Path(words[words.index("--after") + 1]) if "--after" in words[:-1] else None
    if sign is None or sign.parent != SIGNS:
        return

    def look():
        if root.winfo_viewable():
            root.after(140, remove, sign)
        else:
            root.after(30, look)
    root.after(30, look)


def remove(file):
    try:
        file.unlink()
    except OSError:
        pass


# A console that is already open

def is_open(folder):
    """Whether the console of this server is open in some window."""
    if not (folder / "Console/.console.lock").is_file():
        return False
    try:
        lock = hosting.console_lock(folder / "Console")
    except OSError:
        return False
    if lock is None:
        return True
    lock.close()
    return False


def state(folder):
    """What the server is doing, in the words of the console: "READY", "STARTING" and so on. Empty if its console is closed."""
    if not is_open(folder):
        return ""
    try:
        return (folder / "Console" / STATE).read_text(encoding="utf-8").strip() or "IDLE"
    except (OSError, ValueError):
        return "IDLE"


def tell(console, text):
    """The other side of state()."""
    try:
        (console / STATE).write_text(text, encoding="utf-8")
    except OSError:
        pass  # Only the list of servers would like to know.


def call(folder, start=False):
    """Ask an open console to come forward. False if there is none, or if it does not answer."""
    if not is_open(folder):
        return False
    if WINDOWS:
        ctypes.windll.user32.AllowSetForegroundWindow(-1)  # Otherwise its button in the taskbar would only blink.
    note, end = folder / "Console" / CALL, time.monotonic() + 1.5
    try:
        note.write_text("start" if start else "show", encoding="utf-8")
        while time.monotonic() < end:
            if not note.exists():
                return True
            time.sleep(.02)
    except OSError:
        pass
    remove(note)
    return False


def called(console):
    """What another window wants from this console: "show", "start", or nothing."""
    try:
        return (console / CALL).read_text(encoding="utf-8")
    except (OSError, ValueError):
        return ""


def come_forward(root):
    root.deiconify()
    root.lift()
    root.focus_force()
    if MAC:
        import mac
        mac.front(root)


class Door:
    """Mixed into both windows. They bring root and say()."""

    leaving = False

    def leave(self, text, open_next, close):
        """Open the next window with open_next(words), and close this one when that one is there."""
        if self.leaving:
            return
        sign = SIGNS / uuid.uuid4().hex
        try:
            SIGNS.mkdir(parents=True, exist_ok=True)
            for old in SIGNS.iterdir():  # Left behind when a computer was switched off in between.
                if time.time() - old.stat().st_mtime > 600:
                    remove(old)
            sign.write_text("")
        except OSError:
            pass  # Then this window goes at once.
        try:
            open_next(["--after", str(sign), *frame.place_of(self.root)])
        except (ValueError, OSError) as exc:
            remove(sign)
            self.say(trust.explain(exc), neon.RED)
            return
        self.leaving, end = True, time.monotonic() + PATIENCE
        self.say(text, seconds=PATIENCE)

        def look():
            if sign.exists() and time.monotonic() < end:
                self.root.after(40, look)
                return
            remove(sign)
            self.leaving = False
            close()
        look()
