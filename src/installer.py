"""Makes the program a normal Windows app for this user: its own folder, Start menu, desktop, and an entry to remove it.

The setup file and the program are the same file. Its name decides: Voxtide-Setup.exe opens the installer.
Nothing here needs administrator rights.
"""
import ctypes
import json
import math
import os
import re
import subprocess
import sys
import threading
import tkinter as tk
import tkinter.filedialog as filedialog
import uuid
from ctypes import wintypes
from datetime import date
from pathlib import Path

from PIL import Image, ImageChops

import frame
import lang
import neon
import remote
import system
import trust
import update
import version

if system.WINDOWS:
    import winreg

USUAL = Path(os.environ.get("LOCALAPPDATA", ".")) / "Programs" / version.NAME  # Unless someone chooses another folder.
FILE = version.NAME + ".exe"
ENTRY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall" + "\\" + version.NAME
SERVERS = Path.home() / f"{version.NAME} Servers"
CHOICES = version.HOME / "setup.json"
FROZEN = bool(getattr(sys, "frozen", False))


def wanted():
    """True if this start should show the installer. A Mac has none, there people drag the app into a folder, and a package needs none."""
    return not system.ONE_APP and ("--install" in sys.argv[1:] or FROZEN and re.match(re.escape(version.NAME) + r"[ ._-]*setup", update.EXE.stem, re.I) is not None)


def installed():
    """True if this very copy is the installed one."""
    return FROZEN and (system.ONE_APP or update.EXE == (home() / FILE).resolve())


def home():
    """The folder the program is installed in, or would go to."""
    return Path(entry("InstallLocation") or USUAL)


def proper(chosen):
    """The program gets a folder of its own inside the one someone picked, so that removing it later touches nothing else."""
    chosen = Path(chosen)
    return chosen if chosen.name.lower() == version.NAME.lower() else chosen / version.NAME


def servers():
    """Where new servers go. A drive that is not plugged in does not count."""
    try:
        chosen = Path(json.loads(CHOICES.read_text(encoding="utf-8"))["servers"])
        if chosen.is_absolute() and Path(chosen.anchor).exists():
            return chosen
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return SERVERS


def keep_servers(folder):
    CHOICES.parent.mkdir(parents=True, exist_ok=True)
    CHOICES.write_text(json.dumps(dict(servers=str(folder))), encoding="utf-8")


def ask_servers(root, now):
    """Let someone pick the folder for new servers. Directly on a drive they get a folder of their own."""
    path = filedialog.askdirectory(parent=root, title=lang.t("Where should your servers go?"), initialdir=str(now if Path(now).is_dir() else Path.home()))
    if not path:
        return None
    path = Path(path)
    return path / SERVERS.name if path == Path(path.anchor) else path


def special(number):
    """A folder of this user as Windows knows it. Desktops often live in OneDrive."""
    path = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, number, None, 0, path):
        raise OSError("Windows did not name the folder for shortcuts.")
    return Path(path.value)


def links():
    return special(0x02) / (version.NAME + ".lnk"), special(0x10) / (version.NAME + ".lnk")  # Start menu, desktop


def shortcut(path, target, note, words=""):
    """Write a .lnk file through Windows' own shell object. words go to the program when it starts."""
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
        if words:
            call(link, 11, [ctypes.c_wchar_p], words)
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


# Ready for a phone after the computer was restarted

def waker():
    """What makes Windows or macOS start the service when this user signs in."""
    return Path.home() / f"Library/LaunchAgents/io.github.{version.REPO.split('/')[0].lower()}.voxtide.phone.plist" if system.MAC else special(0x07) / (version.NAME + " Phone.lnk")


def can_wake():
    """Only for a program that stays where it is."""
    if system.MAC:
        return system.bundle() is not None and system.moved_in()
    return FROZEN and not system.STORE and bool(registered()) and (home() / FILE).is_file()


def wakes():
    return waker().is_file()


def wake(on):
    file = waker()
    if not on:
        if file.exists():
            file.unlink()
    elif system.MAC:
        import plistlib
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(plistlib.dumps(dict(Label=file.stem, ProgramArguments=[str(system.PROGRAM), "--phone"], RunAtLoad=True, ProcessType="Interactive")))
    else:
        shortcut(file, home() / FILE, lang.t("Listens for your phone"), "--phone")


def register(folder):
    """The entry under Installed apps."""
    program = folder / FILE
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, ENTRY) as key:
        for name, value in dict(DisplayName=version.NAME, DisplayVersion=version.VERSION, Publisher=version.REPO.split("/")[0], DisplayIcon=str(program), InstallLocation=str(folder),
                                UninstallString=f'"{program}" --uninstall', URLInfoAbout=version.PAGE, InstallDate=date.today().strftime("%Y%m%d")).items():
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)
        for name, value in dict(NoModify=1, NoRepair=1, EstimatedSize=program.stat().st_size // 1024).items():
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, value)


def entry(name):
    """What the entry says, or nothing if there is none."""
    if not system.WINDOWS:
        return ""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ENTRY) as key:
            return winreg.QueryValueEx(key, name)[0]
    except OSError:
        return ""


def registered():
    return entry("DisplayVersion")


def refresh():
    """After an update, Windows should show the new version."""
    if not system.ONE_APP and installed() and registered() != version.VERSION:
        try:
            register(home())
        except OSError:
            pass


def install(folder=None, desktop=True):
    before, folder = home() if registered() else None, folder or home()
    program = folder / FILE
    try:
        folder.mkdir(parents=True, exist_ok=True)
        update.swap(update.EXE, program)
    except PermissionError as error:
        raise ValueError(f"Windows does not let Voxtide write to {folder}. Choose another folder, for example one on another drive or in your user folder.") from error
    menu, table = links()
    shortcut(menu, program, "Host Minecraft servers with friends")
    if desktop:
        shortcut(table, program, "Host Minecraft servers with friends")
    elif table.exists():
        table.unlink()
    register(folder)
    if before and before.is_dir() and not os.path.samefile(before, folder):
        remote.rest()  # The service for phones comes back from the new folder.
        clear(before)
    if wakes():
        wake(True)


def clear(folder):
    """The program moved to another folder, so its old files go. A copy that still runs stays until someone deletes it."""
    try:
        for file in (folder / FILE, *folder.glob(f"{version.NAME}.old*")):
            if file.exists():
                file.unlink()
        folder.rmdir()  # Only works when nothing else is inside.
    except OSError:
        pass


def remove():
    """Take the app away. Servers, worlds and settings stay."""
    own, folder = installed(), home()
    if remote.settings()["on"]:  # Nothing listens for a phone when the program is gone.
        remote.change(on=False)
    remote.rest()
    for link in (*links(), waker()):
        try:
            link.unlink()
        except OSError:
            pass
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, ENTRY)
    except OSError:
        pass
    if own:  # A running program cannot delete itself, so Windows does it a moment later. Only an empty folder goes.
        subprocess.Popen(f'cmd.exe /d /v:off /c ping -n 4 127.0.0.1 >nul & del /f /q "%VOXTIDE_FOLDER%\\{FILE}" "%VOXTIDE_FOLDER%\\{version.NAME}.old*" & rmdir "%VOXTIDE_FOLDER%"',
                         cwd=os.environ.get("TEMP") or None, creationflags=subprocess.CREATE_NO_WINDOW, env=dict(os.environ, VOXTIDE_FOLDER=str(folder)))


class Looks(neon.Glass, neon.Ticker):
    """The colorways as a row of small glasses. Liquid rises in the one under the pointer and stays in the chosen one."""

    def __init__(self, master, command):
        self.s = s = neon.scale_of(master)
        super().__init__(master, bg=neon.ground(master), width=10, height=round(50 * s), cursor="hand2", takefocus=1)
        self.looks = list(neon.COLORWAYS.items()) + ([neon.LOOK[:2]] if neon.LOOK[0] not in neon.COLORWAYS else [])
        self.chosen = next(index for index, (name, _) in enumerate(self.looks) if name == neon.LOOK[0])
        self.levels, self.over, self.clock = [float(index == self.chosen) for index in range(len(self.looks))], None, 0.0
        self.picture = self.create_image(0, 0, anchor="nw")
        choose = lambda index: index is not None and index != self.chosen and command(self.looks[index][0])
        self.bind("<Configure>", lambda event: self.later())
        self.bind("<Motion>", lambda event: self.point(self.at(event.x)))
        self.bind("<Leave>", lambda event: self.point(None))
        self.bind("<Button-1>", lambda event: choose(self.at(event.x)))
        self.bind("<Left>", lambda event: choose((self.chosen - 1) % len(self.looks)))
        self.bind("<Right>", lambda event: choose((self.chosen + 1) % len(self.looks)))

    def at(self, x):
        return min(len(self.looks) - 1, max(0, int(x * len(self.looks) / max(1, self.winfo_width()))))

    def point(self, index):
        if index != self.over:
            self.over = index
            self.wake()

    def frame(self, dt):
        self.clock += dt
        moving = False
        for index, level in enumerate(self.levels):
            goal = 1.0 if index == self.chosen else .72 if index == self.over else 0.0
            level += (goal - level) * (1 - math.exp(-dt * (9 if neon.MOTION else 1000)))
            self.levels[index] = level if abs(goal - level) > .01 else goal
            moving = moving or self.levels[index] != goal
        self.later()
        return moving

    def paint(self):
        width, height, s = self.winfo_width() * neon.K, self.winfo_height() * neon.K, self.s * neon.K
        if width < 60 * neon.K:
            return
        picture, step = Image.new("RGB", (width, height), self["bg"]), width / len(self.looks)
        for index, (_, (first, second, third)) in enumerate(self.looks):
            left, wide = round(index * step), round((index + 1) * step) - round(index * step)
            size, inset = neon.corner(height - 8 * s, s), round(4 * s)
            form, liquid = neon.outline(wide, height, inset, size), neon.gradient(wide, height, first, third, second)
            picture.paste(liquid, (left, 0), form.point(neon.dimmed(.2)))
            level = .3 + .7 * self.levels[index]
            picture.paste(liquid, (left, 0), ImageChops.multiply(form, neon.surge(wide, height, level, self.clock + index)).point(neon.dimmed(.45 + .5 * self.levels[index])))
            rim = ImageChops.subtract(form, neon.outline(wide, height, inset + max(1, round(1.6 * s)), size))
            picture.paste("#FFFFFF" if index == self.chosen else first, (left, 0, left + wide, height), rim.point(neon.dimmed(.9 if index == self.chosen else .4)))
        self.put(self.picture, picture)


class Installer:
    """One window, one press. What can be chosen is already filled in."""

    def __init__(self, root):
        self.root, self.busy, self.before = root, False, registered()
        self.folder, self.servers = home(), servers()
        self.desktop = tk.BooleanVar(root, value=not self.before or links()[1].exists())
        root.title(version.NAME)
        root.geometry(f"980x640+{(root.winfo_screenwidth() - 980) // 2}+{max(0, (root.winfo_screenheight() - 640) // 3)}")
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", lambda: None if self.busy else root.destroy())
        neon.guard(root)
        self.build()

    def build(self):
        root = self.root
        for child in root.winfo_children():
            child.destroy()
        neon.setup(root)
        root.configure(fg_color=neon.BG)
        frame.Bar(root).pack(fill="x")
        page = tk.Frame(root, bg=neon.BG)
        page.pack(fill="both", expand=True, padx=30, pady=(0, 22))
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(0, weight=1)
        left, s = tk.Frame(page, bg=neon.BG), neon.scale_of(root)
        left.grid(row=0, column=0, sticky="ew", padx=(0, 26))
        head = tk.Frame(left, bg=neon.BG)
        head.pack(fill="x")
        self.sign = neon.photo(neon.logo(round(64 * s * neon.K)))
        tk.Label(head, image=self.sign, bg=neon.BG, bd=0).pack(side="left", padx=(6, 12))
        neon.words(head, version.NAME, 36, bold=True).pack(side="left")
        neon.Picker(head, list(lang.NAMES.values()), self.speak, lang.NAMES[lang.NOW], 160).pack(side="right", padx=4)
        self.note = tk.StringVar(root, value="Your own Minecraft server, ready in one press. Installs only for you and needs no administrator.")
        neon.words(left, var=self.note, size=15, color=neon.TEXT_SOFT, fit=True).pack(fill="x", padx=8, pady=(12, 14))
        line = tk.Frame(left, bg=neon.BG)
        line.pack(fill="x", padx=8)
        neon.words(line, "Colors", 16, bold=True).pack(side="left")
        neon.words(line, neon.LOOK[0], 13.5, neon.CYAN).pack(side="right")
        Looks(left, self.wear).pack(fill="x", padx=4, pady=(4, 12))
        self.rows = neon.Rows(left, on_button=self.change, height=62)
        self.rows.configure(height=round(126 * s))
        self.rows.pack(fill="x")
        self.show_folders()
        neon.LitTile(left, "Icon on the desktop", "The Start menu always gets one.", self.desktop).pack(fill="x", pady=(8, 0))
        neon.words(left, f"Version {version.VERSION}", 13, neon.MUTED).pack(anchor="w", padx=8, pady=(10, 0))
        self.orb = neon.LiquidOrb(page, 270, command=self.press)
        self.orb.grid(row=0, column=1)
        self.rest()

    def show_folders(self):
        self.rows.set([neon.Row("Voxtide goes to", str(self.folder), symbol="package", button="Change", kind="secondary", data="folder"),
                       neon.Row("New servers are saved in", str(self.servers), symbol="folder-open", button="Change", kind="secondary", data="servers")])

    def repaint(self):
        neon.repaint(self.root, self.build)

    def speak(self, name):
        if not self.busy:
            neon.speak(next(code for code, own in lang.NAMES.items() if own == name))
            self.root.after(1, self.repaint)

    def wear(self, name):
        if not self.busy:
            neon.use(name)
            self.root.after(1, self.repaint)

    def change(self, row):
        if self.busy:
            return
        if row.data == "servers":
            self.servers = ask_servers(self.root, self.servers) or self.servers
        else:
            near = next((folder for folder in (self.folder, *self.folder.parents) if folder.is_dir()), Path.home())
            path = filedialog.askdirectory(parent=self.root, title=lang.t("Where should Voxtide go?"), initialdir=str(near))
            if path:
                self.folder = proper(path)
        self.show_folders()

    def rest(self):
        self.orb.show("play", "Update" if self.before else "Install", (neon.CYAN, neon.MAGENTA), .42)

    def press(self):
        if self.busy:
            return
        self.busy = True
        self.orb.show("", "Installing", (neon.CYAN, neon.VIOLET), .7, True, False)
        folder, place, desktop, result = self.folder, self.servers, self.desktop.get(), []

        def work():
            try:
                install(folder, desktop)
                if place != servers():
                    keep_servers(place)
                result.append(None)
            except Exception as error:
                result.append(error)

        def wait():
            if not result:
                self.root.after(80, wait)
            elif result[0] is None:
                neon.save_look()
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
        update.start(self.folder / FILE)
        self.root.destroy()


def farewell():
    """The window behind Uninstall."""
    if neon.notice("Remove Voxtide?", "The app and its icons go away. Your servers, worlds and settings stay where they are.", "danger", ("Remove", "Keep it")) != 0:
        return
    remove()
    neon.notice("Voxtide is removed", f"Your servers are still in their folders, usually in {servers()}. Each one can be opened with Open Console.bat.")
