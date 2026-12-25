"""Makes the program a normal Windows app for this user: its own folder, Start menu, desktop, and an entry to remove it.

The setup file and the program are the same file. Its name decides: Voxtide-Setup.exe opens the installer.
Nothing here needs administrator rights.
"""
import ctypes
import os
import re
import subprocess
import sys
import threading
import tkinter as tk
import uuid
from ctypes import wintypes
from datetime import date
from pathlib import Path

import frame
import neon
import system
import trust
import update
import version

if system.WINDOWS:
    import winreg

FOLDER = Path(os.environ.get("LOCALAPPDATA", ".")) / "Programs" / version.NAME
PROGRAM = FOLDER / (version.NAME + ".exe")
ENTRY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall" + "\\" + version.NAME
SERVERS = Path.home() / f"{version.NAME} Servers"
FROZEN = bool(getattr(sys, "frozen", False))


def wanted():
    """True if this start should show the installer. A Mac has none, there people drag the app into a folder, and a package needs none."""
    return not system.ONE_APP and ("--install" in sys.argv[1:] or FROZEN and re.match(re.escape(version.NAME) + r"[ ._-]*setup", update.EXE.stem, re.I) is not None)


def installed():
    """True if this very copy is the installed one."""
    return FROZEN and (system.ONE_APP or update.EXE == PROGRAM.resolve())


def special(number):
    """A folder of this user as Windows knows it. Desktops often live in OneDrive."""
    path = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, number, None, 0, path):
        raise OSError("Windows did not name the folder for shortcuts.")
    return Path(path.value)


def links():
    return special(0x02) / (version.NAME + ".lnk"), special(0x10) / (version.NAME + ".lnk")  # Start menu, desktop


def shortcut(path, target, note):
    """Write a .lnk file through Windows' own shell object."""
    ole, pointer = ctypes.OleDLL("ole32"), ctypes.c_void_p
    guid = lambda text: (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)

    def call(thing, index, kinds, *values):
        table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(pointer)))[0]
        return ctypes.WINFUNCTYPE(ctypes.HRESULT, pointer, *kinds)(table[index])(thing, *values)
    ole.CoInitialize(None)
    link, file = pointer(), pointer()
    try:
        ole.CoCreateInstance(guid("00021401-0000-0000-C000-000000000046"), None, 1, guid("000214F9-0000-0000-C000-000000000046"), ctypes.byref(link))
        call(link, 20, [ctypes.c_wchar_p], str(target))
        call(link, 9, [ctypes.c_wchar_p], str(Path(target).parent))
        call(link, 7, [ctypes.c_wchar_p], note)
        call(link, 17, [ctypes.c_wchar_p, ctypes.c_int], str(target), 0)
        call(link, 0, [pointer, pointer], ctypes.cast(guid("0000010b-0000-0000-C000-000000000046"), pointer), ctypes.cast(ctypes.byref(file), pointer))
        path.parent.mkdir(parents=True, exist_ok=True)
        call(file, 6, [ctypes.c_wchar_p, wintypes.BOOL], str(path), True)
    finally:
        for thing in (file, link):
            if thing:
                table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(pointer)))[0]
                ctypes.WINFUNCTYPE(ctypes.c_ulong, pointer)(table[2])(thing)
        ole.CoUninitialize()


def register():
    """The entry under Installed apps."""
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, ENTRY) as key:
        for name, value in dict(DisplayName=version.NAME, DisplayVersion=version.VERSION, Publisher=version.REPO.split("/")[0], DisplayIcon=str(PROGRAM), InstallLocation=str(FOLDER),
                                UninstallString=f'"{PROGRAM}" --uninstall', URLInfoAbout=version.PAGE, InstallDate=date.today().strftime("%Y%m%d")).items():
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        for name, value in dict(NoModify=1, NoRepair=1, EstimatedSize=PROGRAM.stat().st_size // 1024).items():
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, value)


def registered():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ENTRY) as key:
            return winreg.QueryValueEx(key, "DisplayVersion")[0]
    except OSError:
        return ""


def refresh():
    """After an update, Windows should show the new version."""
    if not system.ONE_APP and installed() and registered() != version.VERSION:
        try:
            register()
        except OSError:
            pass


def install(desktop=True):
    FOLDER.mkdir(parents=True, exist_ok=True)
    update.swap(update.EXE, PROGRAM)
    menu, table = links()
    shortcut(menu, PROGRAM, "Host Minecraft servers with friends")
    if desktop:
        shortcut(table, PROGRAM, "Host Minecraft servers with friends")
    register()


def remove():
    """Take the app away. Servers, worlds and settings stay."""
    for link in links():
        try:
            link.unlink()
        except OSError:
            pass
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, ENTRY)
    except OSError:
        pass
    if installed():  # A running program cannot delete itself, so Windows does it a moment later. Only an empty folder goes.
        subprocess.Popen(f'cmd.exe /d /c ping -n 4 127.0.0.1 >nul & del /f /q "{PROGRAM}" "{FOLDER}\\{version.NAME}.old*" & rmdir "{FOLDER}"',
                         cwd=os.environ.get("TEMP") or None, creationflags=subprocess.CREATE_NO_WINDOW)


class Installer:
    """One window, one press."""

    def __init__(self, root):
        self.root, self.busy, self.before = root, False, registered()
        root.title(version.NAME)
        root.geometry(f"800x500+{(root.winfo_screenwidth() - 800) // 2}+{(root.winfo_screenheight() - 500) // 3}")
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", lambda: None if self.busy else root.destroy())
        neon.guard(root)
        neon.setup(root)
        root.configure(fg_color=neon.BG)
        frame.Bar(root).pack(fill="x")
        page = tk.Frame(root, bg=neon.BG)
        page.pack(fill="both", expand=True, padx=30, pady=(0, 26))
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(0, weight=1)
        left = tk.Frame(page, bg=neon.BG)
        left.grid(row=0, column=0, sticky="ew", padx=(0, 26))
        s = neon.scale_of(root)
        self.sign = neon.photo(neon.logo(round(84 * s * neon.K)))
        tk.Label(left, image=self.sign, bg=neon.BG, bd=0).pack(anchor="w", padx=6)
        neon.words(left, version.NAME, 38, bold=True).pack(anchor="w", padx=6, pady=(10, 0))
        self.note = tk.StringVar(root, value="Your own Minecraft server, ready in one press. Installs only for you and needs no administrator.")
        neon.words(left, var=self.note, size=15, color=neon.TEXT_SOFT, fit=True).pack(fill="x", padx=8, pady=(8, 18))
        self.desktop = tk.BooleanVar(root, value=True)
        neon.LitTile(left, "Icon on the desktop", "The Start menu always gets one.", self.desktop).pack(fill="x")
        neon.words(left, f"Version {version.VERSION}", 13, neon.MUTED).pack(anchor="w", padx=8, pady=(14, 0))
        self.orb = neon.LiquidOrb(page, 270, command=self.press)
        self.orb.grid(row=0, column=1)
        self.rest()

    def rest(self):
        self.orb.show("play", "Update" if self.before else "Install", (neon.CYAN, neon.MAGENTA), .42)

    def press(self):
        if self.busy:
            return
        self.busy = True
        self.orb.show("", "Installing", (neon.CYAN, neon.VIOLET), .7, True, False)
        desktop, result = self.desktop.get(), []

        def work():
            try:
                install(desktop)
                result.append(None)
            except Exception as error:
                result.append(error)

        def wait():
            if not result:
                self.root.after(80, wait)
            elif result[0] is None:
                self.orb.show("", "Done", (neon.LIME, neon.CYAN), .93, True, False)
                self.note.set("Installed. Voxtide opens now.")
                self.root.after(900, self.leave)
            else:
                neon.log(result[0])
                self.busy = False
                self.rest()
                neon.ask(self.root, "That did not work", trust.explain(result[0]), kind="danger")
        threading.Thread(target=work, daemon=True).start()
        self.root.after(80, wait)

    def leave(self):
        update.start(PROGRAM)
        self.root.destroy()


def farewell():
    """The window behind Uninstall."""
    if neon.notice("Remove Voxtide?", "The app and its icons go away. Your servers, worlds and settings stay where they are.", "danger", ("Remove", "Keep it")) != 0:
        return
    remove()
    neon.notice("Voxtide is removed", f"Your servers are still in their folders, usually in {SERVERS}. Each one can be opened with Open Console.bat.")
