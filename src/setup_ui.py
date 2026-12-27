"""The launcher: your servers, a new server in one press, and modpacks."""
import json
import os
import queue
import re
import sys
import tempfile
import threading
import tkinter as tk
import webbrowser
import zipfile
from pathlib import Path
from tkinter import filedialog

from PIL import Image

import catalog
import console_ui
import cursepack
import door
import drops
import hosting
import market
import modrinth_pack
import frame
import installer
import neon
import phone_page
import provision
import studio
import system
import trust
import update
import update_page
import version
import worlds
from lang import t

EXE = Path(sys.executable).resolve()
BASE = EXE.parents[2] if hosting.console_copy(EXE) else EXE.parent if getattr(sys, "frozen", False) else Path(__file__).parent  # Without a launcher, a console shows the list, and new servers go beside its own.
DOCS = Path(getattr(sys, "_MEIPASS", BASE))
PAGES = [("My servers", "server"), ("New server", "play"), ("Modpacks", "package"), ("Phone", "smartphone"), ("Launcher", "wrench")]
KINDS = {"No mods": "Vanilla", "Fabric": "Fabric", "Forge": "Forge", "NeoForge": "NeoForge", "Quilt": "Quilt"}
NOTES = {"Vanilla": "Plain Minecraft. Friends join with the normal game.",
         "Fabric": "Light and fast. Has most newer mods.",
         "Forge": "The classic. Best for older and bigger mods.",
         "NeoForge": "Forge's successor, for Minecraft 1.20.2 and newer.",
         "Quilt": "Runs Quilt mods and most Fabric mods.",
         "Custom": "Runs the server JAR you chose."}
MODDED = "1.20.1"  # The version most mods exist for.
SHORT = ["1.21.1", "1.20.1", "1.19.2", "1.16.5"]


class Setup(update_page.UpdatePage, phone_page.PhonePage, drops.Drops, door.Door):
    def __init__(self, root):
        self.root = root
        root.title("Voxtide")
        frame.open_at(root, 1120, 740, 1060)
        root.minsize(1060, 600)
        root.protocol("WM_DELETE_WINDOW", self.close)
        neon.guard(root)
        self.events = queue.Queue()
        self.busy = self.closed = False
        file = BASE / "preset.json"
        data = json.loads(file.read_text(encoding="utf-8-sig")) if file.exists() and not door.back() else {}  # Who comes back from a server has used the setup already.
        self.memory = hosting.memory_gb()
        self.saved = hosting.recent_servers()
        self.seed_port = int(data.get("port", 25565))
        self.root_folder = tk.StringVar(value=str(installer.servers() if installer.installed() else BASE))
        self.name = tk.StringVar(value=data.get("server_name") or t("My Server"))
        self.name.set(self.free_name(self.name.get()))
        self.loader = data.get("loader", "Vanilla")
        self.releases = []
        self.game = data.get("minecraft_version", "")  # Empty means the newest release.
        self.jar = str(BASE / "loader.jar") if data.get("local_jar") else ""
        self.java = tk.StringVar()
        self.auto_ram = tk.BooleanVar(value=data.get("auto_ram", "max_ram_gb" not in data))
        self.auto_port = data.get("auto_port", "port" not in data)
        self.ram = tk.StringVar(value=str(data.get("max_ram_gb", 4)))
        self.port = tk.StringVar(value=str(self.seed_port))
        self.launch = tk.BooleanVar(value=True)
        self.pack = self.pack_temp = self.setup_temp = self.watch = None
        self.pack_profile = ""
        self.world = None  # A world to put into the new server: (path, name, version)
        self.directory = None
        self.pack_memory = {}
        self.states = {}  # What the servers with an open console are doing.
        self.page = "My servers" if self.saved or door.back() else "New server"
        self.pick_port()
        if data.get("modrinth") or data.get("curseforge"):
            self.page = "New server"
            root.after(200, lambda: self.load_pack(BASE / ("modrinth.mrpack" if data.get("modrinth") else "curseforge.zip"), shared=True))
        self.build()
        installer.refresh()
        door.note_launcher()
        door.arrive(root)
        self.watch_updates()
        self.watch_phone()
        threading.Thread(target=self.find_releases, daemon=True).start()
        frame.accept_files(root)
        root.after(100, self.poll)
        self.watch_servers()

    # Window

    def build(self):
        for child in self.root.winfo_children():
            child.destroy()
        neon.setup(self.root)
        self.root.configure(fg_color=neon.BG)
        self.rail = neon.LiquidRail(self.root, "Voxtide", "Minecraft servers", PAGES, self.show_page)
        self.rail.pack(side="left", fill="y")
        self.mark_version()
        frame.Bar(self.root).pack(fill="x")
        self.stage = neon.Stage(self.root, make=self.build_early)
        self.stage.pack(fill="both", expand=True)
        self.toast = neon.Toast(self.stage)
        self.built, self.early = set(), None
        for name in [name for name, _ in PAGES] + ["Options", "Pack", "Updates", "Working"]:
            self.stage.add(name)
        self.rail.choice = self.page
        self.show_page(self.page)

    def recolor(self):
        neon.repaint(self.root, self.build)

    def fresh(self, name):
        """An empty page to draw on."""
        page = self.stage.pages[name]
        for child in page.winfo_children():
            child.destroy()
        inner = tk.Frame(page, bg=neon.BG)
        inner.pack(fill="both", expand=True, padx=(22, 20), pady=(6, 14))
        return inner

    def stamp(self):
        """What the Launcher page is made from."""
        return bool(hosting.load_key()), self.directory, self.fresh_release, self.root_folder.get()

    def build_early(self, name):
        """In a quiet moment, before anyone opens the page."""
        if name == "Launcher" and name not in self.built:
            self.built.add(name)
            self.draw_launcher(self.fresh(name))
            self.early = self.stamp()

    def show_page(self, name):
        self.page = name
        if name == "Launcher" and self.early is not None:
            if self.early != self.stamp():  # Something changed since. Make it again.
                self.built.discard(name)
            self.early = None
        draw = {"My servers": self.draw_library, "New server": self.draw_new, "Modpacks": self.draw_packs, "Phone": self.draw_phone, "Launcher": self.draw_launcher}[name]
        if name not in self.built or name in ("My servers", "New server", "Phone"):
            self.built.add(name)
            if name == "New server":
                self.pick_port()  # Servers may have come or gone since.
            draw(self.fresh(name))
        self.stage.show(name)
        if name == "Phone":
            self.show_code()

    def go(self, name):
        if self.page == name:
            self.show_page(name)  # Back from a page that is not on the rail.
        else:
            self.rail.pick(name)

    def say(self, text, color=None, action=None, command=None, seconds=5):
        self.last_message = text
        self.toast.say(text, color, action, command, seconds)

    def post(self, callback):
        self.events.put(callback)

    def poll(self):
        while not self.events.empty() and not self.closed:
            try:
                self.events.get()()
            except Exception:  # One result that cannot be shown must not keep back all that follow.
                self.root.report_callback_exception(*sys.exc_info())
        if not self.closed:
            if self.busy:
                frame.dropped(self.root)  # Not now. Nothing may pop up when the work is done.
            else:
                self.watch_drops()
            self.root.after(50, self.poll)

    # Dropped files

    def takes(self):
        return "pack", "world", "server", "setup"

    def drop_words(self, kind):
        return dict(pack=("Drop to use this modpack", "It becomes a new server."),
                    world=("Drop to make a server with this world", "The world is copied. The original stays where it is."),
                    server=("Drop to open this server", "Its console opens."),
                    setup=("Drop to use your friend's setup", "Name, version and mods are filled in for you."),
                    mods=("Mods belong to a server", "Open the server, then drop them onto its window."),
                    data=("Data packs belong to a server", "Open the server, then drop them onto its window."),
                    pictures=("Pictures belong to a server", "Open the server, then drop them onto its window."),
                    none=("This does not fit here", "Drop a modpack, a world or a server folder.")).get(kind)

    def take_drop(self, kind, paths):
        if self.busy:
            return
        if kind == "pack":
            self.load_pack(paths[0])
        elif kind == "server":
            self.open_server(paths[0])
        elif kind == "setup":
            self.use_setup(paths[0])
        else:
            self.use_world(paths[0])

    def use_setup(self, path):
        """A setup ZIP from a friend. What the friend decided is filled in, the rest is chosen for this computer."""
        temp = tempfile.TemporaryDirectory(prefix="VoxtideSetup-")
        base, pack = Path(temp.name), None
        try:
            with zipfile.ZipFile(path) as z:
                for name in {"preset.json", "loader.jar", "modrinth.mrpack", "curseforge.zip"} & set(z.namelist()):
                    z.extract(name, base)
            try:
                data = json.loads((base / "preset.json").read_text(encoding="utf-8-sig"))
                wishes = str(data["server_name"]), str(data["minecraft_version"]), data["loader"], int(data.get("port", 25565)), int(data.get("max_ram_gb", 4))
                parts = [base / name for key, name in (("local_jar", "loader.jar"), ("modrinth", "modrinth.mrpack"), ("curseforge", "curseforge.zip")) if data.get(key)]
                if not all(part.is_file() for part in parts):
                    raise ValueError("incomplete")
            except (AttributeError, KeyError, TypeError, ValueError) as exc:
                raise ValueError("This setup ZIP cannot be used. Something in it is missing or damaged. Ask your friend to make a new one.") from exc
            preset = provision.validate(*wishes)
            if data.get("modrinth") or data.get("curseforge"):
                pack, origin = self.read_pack(parts[-1]), data.get("origin")
                if isinstance(origin, dict) and all(isinstance(value, str) for value in origin.values()) and {"provider", "project", "version", "number", "date", "title", "link", "stage"} <= set(origin):
                    pack.origin = origin  # Then the friend's server finds new versions as well.
        except Exception as exc:
            temp.cleanup()
            self.say(trust.explain(exc, path.name), neon.RED)
            return
        if self.pack:
            self.remove_pack()
        if self.setup_temp:
            self.setup_temp.cleanup()
        self.setup_temp = temp
        self.loader, self.game, self.jar = preset["loader"], preset["minecraft_version"], str(base / "loader.jar") if data.get("local_jar") else ""
        self.auto_ram.set(data.get("auto_ram", False))
        self.ram.set(str(preset["max_ram_gb"]))
        self.auto_port, self.seed_port = data.get("auto_port", False), preset["port"]
        self.port.set(str(preset["port"]))
        self.pick_port()
        self.name.set(self.free_name(preset["server_name"]))
        if pack:
            self.use_pack(pack, shared=True)
        self.go("New server")

    def use_world(self, path):
        """The new server starts with this world, in the version it was played in."""
        try:
            info = worlds.peek(path)
        except (ValueError, OSError) as exc:
            self.say(trust.explain(exc), neon.RED)
            return
        self.world = path, info["name"], info["version"]
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]|§.', "", info["name"]).strip(" .")[:48]
        if name:
            self.name.set(self.free_name(name))
        if not (self.pack and self.pack.manifest) and info["version"] in (self.releases or [info["version"]]) and len(worlds.number(info["version"])) > 1:
            self.game = info["version"]
        self.go("New server")

    def remove_world(self):
        self.world = None
        self.show_page("New server")

    # My servers

    def draw_library(self, page):
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)
        top = tk.Frame(page, bg=neon.BG)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        neon.words(top, "My servers", 28, bold=True).pack(side="left", padx=8)
        neon.push(top, "Add a server folder", self.choose_folder, "quiet", 150).pack(side="right")
        rows, self.saved = [], hosting.recent_servers()
        for folder in self.saved:
            row = neon.Row(folder.name, "", symbol="server", button="Start", extra="folder-open", data=folder, bin=True)
            try:
                info = json.loads((folder / "server-preset.json").read_text(encoding="utf-8-sig"))
                row.note = f"{'Minecraft' if info['loader'] == 'Vanilla' else info['loader']} {info['minecraft_version']}   ·   {folder.parent}"
            except (KeyError, ValueError, OSError):
                row.note, row.button, row.extra = t(f"Not found at {folder}"), "", ""
            try:
                with Image.open(folder / "server-icon.png") as image:
                    row.art = image.convert("RGBA")
            except (OSError, ValueError):
                pass
            self.show_state(row)
            rows.append(row)
        self.server_rows = neon.Rows(page, on_button=lambda row: self.open_server(row.data, not self.states.get(row.data)), on_open=lambda row: self.open_server(row.data),
                                     on_extra=lambda row: system.show(row.data), on_bin=self.take_off, height=84, raw=True,
                                     empty="No servers yet. Open New server and press Create.")
        self.server_rows.grid(row=1, column=0, sticky="nsew")
        self.server_rows.set(rows)

    def show_state(self, row):
        """Whether the server runs, and what its button does then."""
        state = self.states.get(row.data)
        if row.button:
            row.button, row.kind = ("Open", "secondary") if state else ("Start", "primary")
        row.badge = "" if state in (None, "", "IDLE", "OFFLINE") else console_ui.STATES.get(state, console_ui.STATES["IDLE"])[0]
        row.color = "" if not row.badge else neon.LIME if state == "READY" else neon.RED if state == "FAILED" else neon.AMBER

    def watch_servers(self):
        """While the list can be seen, it knows which servers run. The drive may be slow, so someone else looks."""
        def work(folders):
            found = {folder: door.state(folder) for folder in folders}
            self.post(lambda: show(found))

        def show(found):
            changed = [row for row in self.server_rows.rows if row.data in found and found[row.data] != self.states.get(row.data, "")] if self.server_rows.winfo_exists() else []
            self.states.update(found)
            for row in changed:
                self.show_state(row)
            if changed:
                self.server_rows.redraw()
            self.root.after(900, self.watch_servers)
        if self.closed:
            return
        if self.page == "My servers" and self.stage.current == "My servers" and self.saved and not self.leaving:
            threading.Thread(target=work, args=(list(self.saved),), daemon=True).start()
        else:
            self.root.after(300, self.watch_servers)

    def take_off(self, row):
        """One press takes a server off the list. Nothing is deleted, and the message brings it back."""
        folder, name = row.data, row.title
        if door.is_open(folder):
            self.say(f"{name} is still open. Close its window first.", neon.AMBER)
            return
        before = hosting.recent_servers()
        try:
            hosting.keep_servers([path for path in before if path != folder])
        except OSError as exc:
            self.say(trust.explain(exc), neon.RED)
            return
        at = self.server_rows.rows.index(row)
        self.saved = hosting.recent_servers()
        self.server_rows.part_with(row)

        def undo():
            now = hosting.recent_servers()
            if folder in now:
                return
            now.insert(before.index(folder) if folder in before else 0, folder)
            try:
                hosting.keep_servers(now)
            except OSError as exc:
                self.say(trust.explain(exc), neon.RED)
                return
            self.saved = hosting.recent_servers()
            if self.server_rows.winfo_exists() and row not in self.server_rows.rows:
                self.server_rows.make_room(min(at, len(self.server_rows.rows)), row)
        self.say(f"{name} is off the list. Its folder and the world in it are still there." if folder.is_dir() else f"{name} is off the list.", neon.LIME, "Undo", undo, 8)

    def choose_folder(self):
        path = filedialog.askdirectory(parent=self.root, title=t("Choose the folder with Open Console.bat in it"))
        if path:
            self.open_server(Path(path))

    def open_server(self, folder, start=False):
        """The console opens in the place of this window. If it is open already, it comes forward."""
        if self.leaving:
            return
        if door.call(folder, start):
            self.shut()
        else:
            self.leave(f"Opening {folder.name}…", lambda words: hosting.open_console(folder, start, words), self.shut)

    # New server

    def newest(self):
        return self.releases[0] if self.releases else "1.21.1"

    def wanted_game(self):
        if self.pack and self.pack.manifest:
            return self.pack.game
        return self.game or (self.newest() if self.loader == "Vanilla" else MODDED)

    def draw_new(self, page):
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(0, weight=1)
        left = tk.Frame(page, bg=neon.BG)
        left.grid(row=0, column=0, sticky="ew")
        neon.words(left, "New server", 30, bold=True).pack(anchor="w", padx=8)
        entry = neon.field(left, self.name, size=20, height=54)
        entry.pack(fill="x", padx=6, pady=(16, 18))
        entry.bind("<Return>", lambda event: self.submit())
        if self.pack:
            card = neon.Panel(left, neon.mix(neon.CARD, neon.MAGENTA, .16))
            card.pack(fill="x", padx=6, pady=(0, 14))
            neon.push(card, "Remove", self.remove_pack, "secondary", 90).pack(side="right", padx=16)
            text = f"{self.pack.loader} {self.pack.game}" if self.pack.manifest else "Choose the version and loader its author names."
            neon.words(card, self.pack.name, 17, bold=True, fit=True, raw=True).pack(fill="x", padx=20, pady=(16, 0))
            neon.words(card, text, 13, neon.TEXT_SOFT, fit=True).pack(fill="x", padx=20, pady=(2, 16))
        if self.world:
            card = neon.Panel(left, neon.mix(neon.CARD, neon.CYAN, .12))
            card.pack(fill="x", padx=6, pady=(0, 14))
            neon.push(card, "Remove", self.remove_world, "secondary", 90).pack(side="right", padx=16)
            neon.words(card, self.world[1], 17, bold=True, fit=True, raw=True).pack(fill="x", padx=20, pady=(16, 0))
            neon.words(card, f"World from Minecraft {self.world[2]}. The server starts with a copy of it." if self.world[2] else "The server starts with a copy of this world.",
                       13, neon.TEXT_SOFT, fit=True).pack(fill="x", padx=20, pady=(2, 16))
        if not (self.pack and self.pack.manifest):
            words = {value: key for key, value in KINDS.items()}
            neon.words(left, "Mods", 16, bold=True).pack(anchor="w", padx=8)
            if self.loader in words:
                neon.LiquidNav(left, list(KINDS), self.choose_loader, start=words[self.loader]).pack(anchor="w", pady=(6, 2))
            self.loader_note = tk.StringVar(value=NOTES[self.loader])
            neon.words(left, var=self.loader_note, size=13, color=neon.TEXT_SOFT).pack(anchor="w", padx=9, pady=(0, 16))
            neon.words(left, "Minecraft version", 16, bold=True).pack(anchor="w", padx=8)
            self.version_line = tk.Frame(left, bg=neon.BG)
            self.version_line.pack(anchor="w", pady=(6, 0))
            self.draw_versions()
            neon.words(left, "Pick the version you and your friends play.", 13, neon.TEXT_SOFT).pack(anchor="w", padx=9)
        if not self.world and not self.pack:
            neon.words(left, "Drop a world or a modpack here to start with it.", 13, neon.MUTED).pack(anchor="w", padx=9, pady=(14, 0))
        right = tk.Frame(page, bg=neon.BG)
        right.grid(row=0, column=1, padx=(26, 0))
        self.orb = neon.LiquidOrb(right, 270, command=self.submit)
        self.orb.pack()
        self.orb.show("play", "CREATE", (neon.CYAN, neon.MAGENTA), .42)
        self.summary = tk.StringVar()
        neon.words(right, var=self.summary, size=13, color=neon.TEXT_SOFT, wrap=250).pack(pady=(2, 10))
        neon.push(right, "Options", self.show_options, "quiet", 110).pack()
        self.sum_up()

    def draw_versions(self):
        for child in self.version_line.winfo_children():
            child.destroy()
        game = self.wanted_game()
        values = list(dict.fromkeys([self.newest()] + SHORT))
        if game not in values:
            values = [game] + values[:-1]
        self.version_nav = neon.LiquidNav(self.version_line, values + ["Other"], self.choose_version, start=game)
        self.version_nav.pack()

    def choose_loader(self, name):
        self.loader, self.jar = KINDS[name], ""
        self.loader_note.set(NOTES[self.loader])
        self.draw_versions()
        self.sum_up()

    def choose_version(self, version):
        if version == "Other":
            answer = neon.ask(self.root, "Minecraft version", "Type any release, for example 1.18.2.", ("Use it", "Cancel"), entry="")
            typed = answer[1].strip() if answer and answer[0] == 0 else ""
            if typed and self.releases and typed not in self.releases:
                self.say(f"Minecraft {typed} does not exist as a release. Check the number, for example 1.21.1.", neon.RED)
            elif typed:
                self.game = typed
            self.root.after(1, self.draw_versions)
        else:
            self.game = version
        self.sum_up()

    def find_releases(self):
        try:
            found = list(provision.releases())
        except Exception:
            return  # The common versions are offered anyway.

        def arrived():
            self.releases = found
            if "Modpacks" in self.built:
                self.market.filters["game"].values = self.pack_games()
            if self.page == "New server" and self.stage.current == "New server" and not (self.pack and self.pack.manifest):
                self.draw_versions()
                self.sum_up()
        self.post(arrived)

    def sum_up(self):
        if self.auto_ram.get():
            self.ram.set(str(hosting.suggested_ram(self.loader, self.memory)))
        java = hosting.java_target(self.wanted_game())
        text = f"{'Java ' + str(java) if java else 'Java'}, {self.ram.get()} GB memory and port {self.port.get()} are set up for you."
        if hasattr(self, "summary"):
            self.summary.set(text)

    def free_name(self, name):
        result, number = name, 2
        while (Path(self.root_folder.get()) / result).exists() and number < 1000:
            result, number = f"{name} {number}", number + 1
        return result

    @staticmethod
    def ports_of_servers():
        """The ports of all servers on the list, read anew each time. One that was taken off the list gives its port back."""
        found = set()
        for folder in hosting.recent_servers():
            try:
                lines = (folder / "server.properties").read_text(encoding="utf-8", errors="ignore").splitlines()
                found.update(int(line.split("=", 1)[1]) for line in lines if line.startswith("server-port="))
            except (OSError, ValueError):
                continue
        return found

    def pick_port(self):
        if self.auto_port:
            try:
                self.port.set(str(hosting.suggest_port(self.seed_port, self.ports_of_servers())))
            except ValueError:
                self.auto_port = False

    # Options

    def show_options(self):
        page = neon.scroller(self.fresh("Options"))
        page.grid_columnconfigure(0, weight=1)
        line = tk.Frame(page, bg=neon.BG)
        line.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        neon.words(line, "Options", 28, bold=True).pack(side="left", padx=8)
        neon.push(line, "Done", lambda: self.go("New server"), "primary", 100).pack(side="right", padx=6)
        neon.LitTile(page, "Choose memory for me", "Leaves enough for Windows and your own game.", self.auto_ram, self.show_options).grid(row=1, column=0, sticky="ew")
        if not self.auto_ram.get():
            neon.LiquidSlider(page, "Memory for Minecraft", f"This PC has {self.memory[0]} GB.", self.ram, 1, max(2, self.memory[0] - 2), unit=" GB").grid(
                row=2, column=0, sticky="ew", pady=(8, 4))
        neon.LitTile(page, "Start it right away", "Opens the console and starts Minecraft after setup.", self.launch).grid(row=3, column=0, sticky="ew")
        rows = [("root", "Save in", self.root_folder.get(), "Change"),
                ("port", "Port", t(self.port.get() + "  (chosen for you)") if self.auto_port else self.port.get(), "Change"),
                ("java", "Java", self.java.get() or "Found or downloaded for you", "Change"),
                ("jar", "Server file", self.jar or "Downloaded from the official source", "Change")]
        if self.pack and self.pack.manifest and not isinstance(self.pack, modrinth_pack.Pack):
            rows.append(("profile", "CurseForge profile", self.pack_profile or "Matched for you when the pack is installed on this PC", "Change"))
        table = neon.Rows(page, on_button=self.change_option, height=68)
        table.configure(height=round((68 * len(rows) + 2) * neon.scale_of(self.root)))
        table.grid(row=4, column=0, sticky="ew", pady=(10, 0))
        table.set([neon.Row(title, note, symbol={"root": "folder-open", "port": "network", "java": "terminal", "jar": "file-text", "profile": "package"}[key],
                            button=button, kind="secondary", data=key) for key, title, note, button in rows])
        neon.push(page, "Make a setup ZIP for a friend instead", lambda: self.submit(True), "pink", 280, 42).grid(row=5, column=0, sticky="w", padx=6, pady=(16, 4))
        self.stage.show("Options")

    def change_option(self, row):
        key = row.data
        if key == "root":
            path = filedialog.askdirectory(parent=self.root, mustexist=True)
            if path:
                self.root_folder.set(path)
                self.name.set(self.free_name(self.name.get()))
        elif key == "port":
            answer = neon.ask(self.root, "Server port", "25565 is the normal one.", ("Save", "Choose for me", "Cancel"), entry=self.port.get())
            if answer and answer[0] == 1:
                self.auto_port = True
                self.pick_port()
            elif answer and answer[0] == 0:
                if not answer[1].strip().isdigit() or not 1 <= int(answer[1]) <= 65535:
                    self.say("Use a number from 1 to 65535.", neon.RED)
                    return
                self.auto_port = False
                self.port.set(str(int(answer[1])))
        elif key == "java":
            self.java.set(filedialog.askopenfilename(parent=self.root, title=t("Choose java.exe, or cancel for automatic"), filetypes=[("Java", system.JAVA)]))
        elif key == "profile":
            path = filedialog.askdirectory(parent=self.root, title=t("Choose the profile folder with minecraftinstance.json"), mustexist=True)
            if path and not (Path(path) / "minecraftinstance.json").is_file():
                self.say("That folder is not a CurseForge profile. A profile contains a file named minecraftinstance.json.", neon.RED)
                return
            self.pack_profile = path or ""
        elif self.pack and self.pack.manifest:
            self.say("The modpack decides this.", neon.AMBER)
            return
        else:
            path = filedialog.askopenfilename(parent=self.root, title=t("Choose a server JAR, or cancel for automatic"), filetypes=[("Server JAR", "*.jar")])
            self.jar = path or ""
        self.show_options()

    # Modpacks

    def draw_packs(self, page):
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)
        top = tk.Frame(page, bg=neon.BG)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        neon.words(top, "Modpacks", 28, bold=True).pack(side="left", padx=8)
        neon.words(top, "Install makes a finished server. You can also drop a pack here.", 14, neon.TEXT_SOFT).pack(side="left", padx=10, pady=(8, 0))
        neon.push(top, "Import a file", self.pick_pack, "secondary", 116).pack(side="right")
        self.market = market.Market(page, self.pack_memory, [catalog.MR, catalog.CF, catalog.LOCAL], self.find_packs, lambda project: dict(button="Install", kind="primary"),
                                    self.install_pack, self.post, self.say, opened=self.show_pack, outside=self.browse_curseforge,
                                    filters=(("game", self.pack_games()), ("kind", ["Any loader"] + list(catalog.LOADERS))), hint="Search modpacks")
        self.market.grid(row=1, column=0, sticky="nsew")

    def pack_games(self):
        return ["Any version"] + ([game for game in self.releases if worlds.number(game) >= (1, 7, 10)] or ["1.21.1", "1.20.1", "1.19.2", "1.18.2", "1.16.5", "1.12.2", "1.7.10"])

    def find_packs(self, provider, query, offset, game, loader, key=""):
        if provider == catalog.LOCAL and not (self.directory or cursepack.INSTANCES).is_dir():
            raise ValueError("The CurseForge app was not found here. Choose its Instances folder under Launcher, or use Import a file.")
        return catalog.search(provider, query, game, loader, "Relevance" if query else "Popular", offset, key, self.directory)

    def chosen_filters(self):
        return [value if value and not value.startswith("Any") else "" for value in (self.pack_memory.get("game"), self.pack_memory.get("kind"))]

    def install_pack(self, project, version=None):
        """One press: newest matching version, download, server."""
        if self.busy:
            return
        temp, key = tempfile.TemporaryDirectory(prefix="VoxtidePack-"), hosting.load_key()
        game, loader = self.chosen_filters()
        self.set_busy(project.title, "Getting the newest version" if version is None else "Getting the pack")

        def work():
            try:
                chosen = version or catalog.versions(project, game, loader, key)[0]
                pack = catalog.obtain(project, chosen, Path(temp.name), key, self.tell)
            except Exception as exc:
                temp.cleanup()
                self.post(lambda message=trust.explain(exc): self.pack_failed(project, message))
            else:
                self.post(lambda: self.pack_ready(pack, temp))
        threading.Thread(target=work, daemon=True).start()

    def pack_ready(self, pack, temp):
        self.busy = False
        self.use_pack(pack, temp=temp)
        if pack.manifest:
            self.submit()
        else:
            self.set_free("New server")
            self.say("This pack does not name its version. Choose it, then press Create.", neon.AMBER)

    def pack_failed(self, project, message):
        self.set_free("Modpacks")
        if project.provider == catalog.CF and "unavailable to third-party" in message and project.link.startswith("https://www.curseforge.com/"):
            if neon.ask(self.root, "One more click on CurseForge", "The author only allows downloads from the website. Download the pack there, and the launcher picks it up by itself.",
                        ("Open the page", "Cancel")) == 0:
                webbrowser.open(project.link + "/files")
                self.watch_downloads()
            return
        self.say(message, neon.RED)

    def show_pack(self, project):
        """All versions of one pack."""
        page = self.fresh("Pack")
        page.grid_columnconfigure(1, weight=1)
        page.grid_rowconfigure(3, weight=1)
        line = tk.Frame(page, bg=neon.BG)
        line.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        neon.push(line, "Back", lambda: self.go("Modpacks"), "quiet", 80).pack(side="left")
        if project.link.startswith("https://"):
            neon.push(line, "Open website", lambda: webbrowser.open(project.link), "quiet", 120).pack(side="right")
        market.portrait(page, project, 92).grid(row=1, column=0, padx=(8, 18), sticky="n")
        text = tk.Frame(page, bg=neon.BG)
        text.grid(row=1, column=1, sticky="ew")
        neon.push(text, "Install", lambda: self.install_pack(project), "primary", 140, 46).pack(side="right", padx=(12, 6))
        neon.words(text, project.title, 26, bold=True, fit=True, raw=True).pack(fill="x")
        neon.words(text, "  ·  ".join(part for part in (project.author, market.downloads(project)) if part), 13, neon.MUTED, raw=True).pack(anchor="w", pady=2)
        neon.words(text, project.description, 14, neon.TEXT_SOFT, fit=True, raw=True).pack(fill="x")
        nav = neon.LiquidNav(page, ["About", "Versions"], lambda name: stage.show(name))
        nav.grid(row=2, column=0, columnspan=2, sticky="w", pady=(14, 8))
        stage = self.pack_stage = neon.Stage(page)
        stage.grid(row=3, column=0, columnspan=2, sticky="nsew")
        market.show_article(stage.add("About"), project, self.post).pack(fill="both", expand=True, padx=4)
        stage.show("About")
        rows = neon.Rows(stage.add("Versions"), on_button=lambda row: self.install_pack(project, row.data), height=62, empty="Loading versions…", raw=True)
        rows.pack(fill="both", expand=True)
        rows.set([])
        self.version_rows = rows
        self.stage.show("Pack")
        key, (game, loader) = hosting.load_key(), self.chosen_filters()

        def work():
            try:
                found = catalog.versions(project, game, loader, key)
                show = lambda: rows.set([neon.Row(item.label, symbol="package", button="Install", data=item) for item in found])
            except Exception as exc:
                message = trust.explain(exc)

                def show():
                    rows.empty = message
                    rows.set([])
            self.post(lambda: show() if rows.winfo_exists() else None)
        threading.Thread(target=work, daemon=True).start()

    def curseforge_site(self, query=""):
        return market.website("modpacks", query, *self.chosen_filters())

    def got_pack(self, path):
        """A pack arrived from a website."""
        try:
            pack = self.read_pack(path)
        except Exception as exc:
            self.say(trust.explain(exc, path.name), neon.RED)
            return
        if self.busy:
            return
        player = pack.manifest and pack.required and not isinstance(pack, modrinth_pack.Pack)
        if player and not hosting.load_key() and len(cursepack.local_files(set(pack.required), None)) < len(pack.required):
            choice = neon.ask(self.root, "This is the player version", "It only lists its mods. The Server Pack of the same version has them inside. "
                              "Or connect CurseForge once, then every version works.", ("Connect CurseForge", "Find the Server Pack", "Cancel"))
            if choice == 1:
                self.browse_curseforge(pack.name)
            elif choice == 0:
                market.sign_in(self.root, self.say, lambda: self.pack_ready(pack, None))
            return
        if neon.ask(self.root, "Make a server from this pack?", pack.name, ("Create server", "Not now")) == 0:
            self.pack_ready(pack, None)

    def browse_curseforge(self, query=""):
        webbrowser.open(self.curseforge_site(query))
        self.watch_downloads()
        self.say("Open a pack, then Files, and download its Server Pack if it has one. The launcher picks the file up by itself.")

    def watch_downloads(self):
        if self.watch:
            self.watch.stop()

        def found(path):
            try:
                self.read_pack(path)
            except Exception:
                return  # Some other ZIP.
            self.got_pack(path)
        self.watch = market.Watch(self.root, (".zip", ".mrpack"), found)

    @staticmethod
    def read_pack(path):
        try:
            return (modrinth_pack if path.suffix.lower() == ".mrpack" else cursepack).inspect(path)
        except zipfile.BadZipFile:
            raise ValueError(trust.PACK)

    def pick_pack(self):
        path = filedialog.askopenfilename(parent=self.root, title=t("Choose a modpack"), filetypes=[("Modpacks", "*.zip *.mrpack")])
        if path:
            self.load_pack(Path(path))

    def load_pack(self, path, shared=False):
        try:
            pack = self.read_pack(path)
        except Exception as exc:
            self.say("The pack is missing or damaged. Extract the whole ZIP first." if shared else trust.explain(exc), neon.RED)
            return
        self.use_pack(pack, shared)
        self.go("New server")

    def use_pack(self, pack, shared=False, temp=None):
        if self.pack is None:
            self.before = (self.name.get(), self.loader, self.game)
        self.cleanup_pack()
        self.pack, self.pack_temp, self.pack_profile = pack, temp, ""
        if not shared:
            self.name.set(self.free_name(pack.name))
        if pack.manifest:
            self.loader, self.game, self.jar = pack.loader, pack.game, ""

    def remove_pack(self):
        self.cleanup_pack()
        self.pack = None
        name, self.loader, self.game = self.before
        self.name.set(self.free_name(name))
        self.show_page("New server")

    def cleanup_pack(self):
        if self.pack_temp:
            self.pack_temp.cleanup()
            self.pack_temp = None

    # Launcher

    def draw_launcher(self, page):
        page = neon.scroller(page)
        page.grid_columnconfigure(0, weight=1)
        neon.words(page, "Colors", 28, bold=True).grid(row=0, column=0, sticky="w", padx=8)
        neon.words(page, "Used here and in every server console.", 14, neon.TEXT_SOFT).grid(row=1, column=0, sticky="w", padx=8, pady=(2, 10))
        studio.ColorCards(page, self.recolor).grid(row=2, column=0, sticky="ew")
        neon.LanguageCard(page, self.recolor).grid(row=4, column=0, sticky="ew", pady=(18, 0))
        connected = bool(hosting.load_key())
        table = neon.Rows(page, on_button=self.change_launcher, height=68)
        table.configure(height=round((68 * 4 + 2) * neon.scale_of(self.root)))
        table.grid(row=3, column=0, sticky="ew", pady=(18, 0))
        table.set([neon.Row("CurseForge search", "Connected" if connected else "Optional. Lets the launcher search CurseForge by itself. Sign in once.", symbol="search",
                            button="Forget key" if connected else "Connect", kind="secondary", data="key"),
                   neon.Row("New servers are saved in", self.root_folder.get(), symbol="folder-open", button="Change", kind="secondary", data="servers"),
                   neon.Row("CurseForge app folder", str(self.directory or cursepack.INSTANCES), symbol="folder-open", button="Change", kind="secondary", data="folder"),
                   neon.Row(f"Version {version.VERSION}", f"Version {self.fresh_release.version} is ready." if self.fresh_release else "Looks for new versions by itself.", symbol="refresh-cw",
                            button="What's new", kind="primary" if self.fresh_release else "secondary", data="version")])

    def change_launcher(self, row):
        if row.data == "version":
            self.open_updates()
            return
        if row.data == "key":
            if hosting.load_key():
                hosting.save_key("")
                self.say("The key is forgotten.")
            else:
                market.sign_in(self.root, self.say, self.launcher_changed)
        elif row.data == "servers":
            folder = installer.ask_servers(self.root, self.root_folder.get())
            if folder is None:
                return
            try:
                folder.mkdir(parents=True, exist_ok=True)
                if installer.installed():  # The portable copy always starts next to itself.
                    installer.keep_servers(folder)
            except OSError as exc:
                self.say(trust.explain(exc, folder.name), neon.RED)
                return
            self.root_folder.set(str(folder))
            self.name.set(self.free_name(self.name.get()))
        else:
            path = filedialog.askdirectory(parent=self.root, title=t("Choose the CurseForge Instances folder"))
            if not path:
                return
            self.directory = Path(path)
        self.launcher_changed()

    def launcher_changed(self):
        self.pack_memory.get("found", {}).clear()
        self.built.discard("Modpacks")
        self.built.discard("Launcher")
        self.show_page("Launcher")

    # Creating

    def tell(self, text):
        self.post(lambda: self.progress.set(text) if self.busy else None)

    def set_busy(self, title, text):
        self.busy = True
        self.rail.enabled = False
        if self.stage.current != "Working":
            page = self.fresh("Working")
            box = tk.Frame(page, bg=neon.BG)
            box.place(relx=.5, rely=.47, anchor="center")
            neon.LiquidOrb(box, 250).pack()
            self.working = tk.StringVar()
            self.progress = tk.StringVar()
            neon.words(box, var=self.working, size=27, bold=True, wrap=620).pack(pady=(12, 4))
            neon.words(box, var=self.progress, size=15, color=neon.TEXT_SOFT, wrap=620).pack()
        self.working.set(title)
        self.progress.set(text)
        self.stage.show("Working")

    def set_free(self, page):
        self.busy = False
        self.rail.enabled = True
        self.go(page)

    def submit(self, share=False):
        if self.busy:
            return
        try:
            name = self.name.get().strip()
            if not share:
                name = self.free_name(name)
                self.name.set(name)
                if self.auto_port:
                    self.pick_port()
            self.sum_up()
            preset = provision.validate(name, self.wanted_game(), self.loader, self.port.get(), self.ram.get())
            preset.update(auto_ram=self.auto_ram.get(), auto_port=self.auto_port)
            pack, profile = self.pack, Path(self.pack_profile) if self.pack_profile else None
            if pack:
                pack.check(preset)
            if self.world and not share and worlds.newer(self.world[2], preset["minecraft_version"]) and neon.ask(
                    self.root, self.world[1], f"It was last played in Minecraft {self.world[2]}. This server runs {preset['minecraft_version']} and will probably not open it.",
                    ("Try it anyway", "Cancel"), kind="danger") != 0:
                return
            source = Path(self.jar) if self.jar else None
            if source:
                provision.inspect_jar(source, preset["minecraft_version"], preset["loader"])
            elif self.loader == "Custom":
                raise ValueError("Choose the server file under Options.")
            if share:
                if pack and neon.ask(self.root, "Include the modpack?", "The ZIP contains the pack's settings, scripts and bundled mods. Only share what its author allows, "
                                     "and check that no private settings are inside.", ("Include it", "Cancel")) != 0:
                    return
                if self.auto_port:
                    preset["port"] = 25565
                if self.auto_ram.get():
                    preset["max_ram_gb"] = 4
                path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".zip", initialfile=name + " - Setup.zip", filetypes=[("ZIP", "*.zip")])
                if not path:
                    return
            else:
                if installer.installed() and self.root_folder.get() == str(installer.servers()):
                    installer.servers().mkdir(parents=True, exist_ok=True)
                if not Path(self.root_folder.get()).is_dir():
                    raise ValueError("Choose an existing folder under Options.")
                if not hosting.free_port(preset["port"]):
                    raise ValueError(f"Port {preset['port']} is in use. Choose another one under Options.")
                if preset["max_ram_gb"] >= self.memory[0]:
                    raise ValueError(f"This PC has {self.memory[0]} GB memory. Choose less under Options.")
        except Exception as exc:
            if self.stage.current == "Working":
                self.set_free("New server")
            self.say(trust.explain(exc), neon.RED)
            return
        self.set_busy(name, "Building your ZIP" if share else "Getting everything ready")
        java_choice, root, start, key = self.java.get(), Path(self.root_folder.get()), self.launch.get(), hosting.load_key()
        world = self.world

        def work():
            try:
                if share:
                    provision.export(Path(path), preset, source, EXE, DOCS, pack)
                    self.post(lambda: self.exported(path))
                else:
                    java = hosting.resolve_java(preset["minecraft_version"], java_choice, self.tell)
                    folder = provision.create(root, preset, source, java, "", "", EXE, self.tell, pack, profile, key)
                    if world:
                        try:
                            worlds.bring(folder, "world", world[0], self.tell)
                        except Exception as exc:
                            self.post(lambda message=trust.explain(exc): self.without_world(folder, message))
                            return
                    self.post(lambda: self.created(folder, start))
            except Exception as exc:
                self.post(lambda message=trust.explain(exc): self.failed(message))
        threading.Thread(target=work, daemon=True).start()

    def exported(self, path):
        self.set_free("New server")
        self.say("The ZIP is ready. Your friend extracts it and opens Voxtide." if not system.ONE_APP else "The ZIP is ready. Your friend drops it onto the window of Voxtide.", neon.LIME, "Show it", lambda: system.show(Path(path).parent))

    def created(self, folder, start):
        self.open_server(folder, start)
        if not (self.leaving or self.closed):  # It could not be opened, and the message says why.
            self.set_free("New server")

    def without_world(self, folder, message):
        """The server is there, but the world could not be copied. Nothing starts, so no new world is made in its place."""
        self.world = None
        self.set_free("New server")
        if neon.ask(self.root, "The server is ready, but without your world", message, ("Open the server", "Later"), kind="danger") == 0:
            self.open_server(folder)

    def failed(self, message):
        self.set_free("New server")
        neon.ask(self.root, "That did not work", message, kind="danger")

    # Closing

    def shut(self):
        self.closed = True
        self.phone_line.close()
        if self.watch:
            self.watch.stop()
        self.cleanup_pack()
        if self.setup_temp:
            self.setup_temp.cleanup()
        self.root.destroy()

    def finish_update(self, file):
        if self.busy:  # A server is being made. The new version comes right after it.
            self.root.after(500, self.finish_update, file)
            return
        try:
            update.replace(file, "--updated", *(["--servers"] if door.back() else []))
        except (OSError, ValueError) as error:
            self.update_failed(error)
            return
        self.shut()

    def close(self):
        if self.busy:
            self.say("Setup is still working. Wait until it is done.", neon.AMBER)
        else:
            self.shut()
