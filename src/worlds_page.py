"""The Worlds page: backups, and bringing an own world."""
import os
import shutil
import threading
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog

from PIL import Image

import hosting
import lang
import neon
import system
import trust
import worlds
from lang import t


class WorldsPage:
    def _page_worlds(self, page):
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)
        top = tk.Frame(page, bg=neon.BG)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.world_nav = neon.LiquidNav(top, ["Backups", "Bring a world"], command=self.show_worlds, size=15)
        self.world_nav.pack(side="left")
        neon.push(top, "Back up now", self.backup, "primary", 130, 42).pack(side="right")
        neon.push(top, "New world", self.new_world, "pink", 116, 42).pack(side="right", padx=(8, 0))
        neon.push(top, "Open folder", self.open_backups, "quiet", 104, 42).pack(side="right")
        self.world_stage = neon.Stage(page)
        self.world_stage.grid(row=1, column=0, sticky="nsew")
        mine, fresh = self.world_stage.add("Backups"), self.world_stage.add("Bring a world")
        for each in (mine, fresh):
            each.grid_columnconfigure(0, weight=1)
        mine.grid_rowconfigure(1, weight=1)
        self.backup_tile = neon.LitTile(mine, "Back up after every session", "A copy is made each time the server stops.", self.auto_backup_var, self.persist_config)
        self.backup_tile.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.backup_rows = neon.Rows(mine, on_button=self.restore, on_extra=self.delete_backup, raw=True, empty="No backups yet. Press Back up now to save a copy of your world.")
        self.backup_rows.grid(row=1, column=0, sticky="nsew")
        fresh.grid_rowconfigure(3, weight=1)
        line = tk.Frame(fresh, bg=neon.BG)
        line.grid(row=0, column=0, sticky="ew", padx=6)
        neon.push(line, "Choose a ZIP", self.choose_world_zip, "primary", 140, 44).pack(side="left", padx=(0, 8))
        neon.push(line, "Choose a folder", self.choose_world_folder, "secondary", 150, 44).pack(side="left")
        neon.words(line, "Or drop it onto this window. Your current world moves to the backups.", 13.5, neon.TEXT_SOFT, fit=True).pack(side="left", fill="x", expand=True, padx=16)
        line = tk.Frame(fresh, bg=neon.BG)
        line.grid(row=1, column=0, sticky="ew", padx=6, pady=(18, 8))
        neon.words(line, "Worlds on this PC", 16, bold=True).pack(side="left", padx=(2, 16))
        self.world_filter = neon.field(line, hint="Find a world", size=14, height=40)
        self.world_filter.pack(side="left", fill="x", expand=True)
        self.world_filter.bind("<KeyRelease>", lambda event: self.list_worlds(keep=False))
        self.world_rows = neon.Rows(fresh, on_button=lambda row: self.use_world(row.data["path"], row.title), raw=True, height=66, empty="Looking for your worlds…")
        self.world_rows.grid(row=3, column=0, sticky="nsew")
        self.found_worlds = None
        self.show_worlds("Backups")

    def show_worlds(self, name):
        if name == "Bring a world":
            self.find_worlds()
        self.world_stage.show(name)

    # Backups

    def refresh_worlds(self):
        if "Worlds" not in self.built:
            return
        rows = []
        for path, when in self.backups():
            note = t("Your world before it was replaced") if path.is_dir() else f"{path.stat().st_size / 2 ** 20:,.0f} MB"
            rows.append(neon.Row(lang.day(when) if when else path.stem, note, symbol="globe" if path.is_dir() else "archive-restore", button="Restore", kind="secondary", extra="trash-2", data=path))
        self.backup_rows.set(rows, keep=True)

    def backups(self):
        """Every kept world with its time, the newest first."""
        try:
            paths = [path for path in (self.folder / "backups/worlds").iterdir() if path.suffix == ".zip" or path.name.startswith("before") and path.is_dir()]
        except OSError:
            return []

        def when(path):
            try:
                return datetime.strptime(path.stem.partition("_")[2] if path.is_dir() else path.stem, "%Y-%m-%d_%H-%M-%S")
            except ValueError:
                return None
        return [(path, when(path)) for path in sorted(paths, key=lambda path: path.stem.rpartition("before")[2].partition("_")[2] if path.is_dir() else path.stem, reverse=True)]

    def open_backups(self):
        path = self.folder / "backups/worlds"
        path.mkdir(parents=True, exist_ok=True)
        system.show(path)

    def backup(self, sure=False):
        if not self.backing_up:
            self.when_stopped("Back up now?", "The server saves the world, makes the copy and starts again.", "Restart and back up",
                              lambda: self.world_job("Backing up your world…", hosting.backup_world, lambda path: "Backup made and checked."), sure=sure)

    def restore(self, row):
        if neon.ask(self.root, "Go back to this backup?", f"{row.title}\n\nYour current world is moved to the backups folder, not deleted.", ("Restore", "Cancel")) == 0:
            self.bring_world(row.data)

    def bring_world(self, path, sure=False):
        bring = worlds.bring if path.is_dir() else hosting.restore_world
        self.when_stopped("Restore now?", "The server has to stop for this and starts again afterwards.", "Restart and restore",
                          lambda: self.world_job("Restoring the backup…", lambda server, name, status: bring(server, name, path, status), lambda kept: self.moved_places(kept, path, "World restored.")), sure=sure)

    def new_world(self, seed=None, sure=False):
        """Minecraft only makes a world where none is. The old one goes to the backups, so nobody has to delete folders by hand."""
        if self.backing_up:
            return
        if not sure:
            there = self.world_folder().is_dir()
            answer = neon.ask(self.root, "A new world?", "\n\n".join(t(text) for text in (
                "Your current world moves to the backups, where you can bring it back." if there else "This server has no world right now. Minecraft makes one at the next start.",
                "If you want a certain world, type its seed. Leave it empty for a surprise.")), ("Make a new world", "Cancel"), entry="")
            if not answer or answer[0] != 0:
                return
            seed = answer[1]

        def job():
            try:
                self.update_property_value("level-seed", self.core.encode_motd_value(" ".join((seed or "").split())))
            except OSError as exc:
                self.say(trust.explain(exc, "server.properties"), neon.RED)
                self.resume = False
                return
            self.rules_later = {}  # They were meant for the old world.
            self.save_note("rules.json", {})
            self.world_job("Making room for the new world…", worlds.renew, lambda kept: self.moved_places(kept, None, "Ready. Minecraft makes the new world at the next start."))
        self.when_stopped("Change the world now?", "The server stops, the old world moves to the backups, and Minecraft makes a new one.", "Restart and change", job, sure=sure)

    def moved_places(self, kept, source, text):
        """Homes and warps belong to one world, although every world of this server has the same name. Returns the text."""
        def move():
            every, name = self.commander.data.setdefault("worlds", {}), self.world_name()
            back = every.get(source.name) if source else None
            if source and source.suffix == ".zip" and source.parent == self.folder / "backups/worlds":
                return  # An older copy of the same world.
            old = every.pop(name, None)
            if old and kept and kept.exists():
                every[kept.name] = old
            if back:
                every[name] = back
            self.commander.save()
        self._post_ui(move)
        return text

    def delete_backup(self, row):
        if neon.ask(self.root, "Delete this backup?", f"{row.title}\n\nThis cannot be undone.", ("Delete", "Cancel"), kind="danger") == 0:
            self.drop_backup(row.data)

    def drop_backup(self, path):
        try:
            shutil.rmtree(path) if path.is_dir() else path.unlink()
        except OSError as exc:
            self.say(trust.explain(exc, path.stem), neon.RED)
        self.refresh_worlds()
        return not path.exists()

    def world_job(self, text, work, done):
        if self.backing_up:
            return
        self.backing_up = True
        self.say(text)
        self.set_status(self.status_var.get())
        name = self.world_name()

        def run():
            good, message = True, ""
            try:
                message = done(work(self.folder, name, lambda text: self._post_ui(lambda: self.say(text))))
            except Exception as exc:
                neon.log(exc)
                good, message = False, trust.explain(exc)

            def finish():
                self.backing_up = False
                self.read_rules, self.rules_now = None, {}
                self.set_status(self.status_var.get())
                self.refresh_worlds()
                self.say(message, neon.LIME if good else neon.RED)
                self.tell_news(message, good)
                if good:
                    self.maybe_resume()
                else:
                    self.resume = False
            self._post_ui(finish)
        threading.Thread(target=run, daemon=True).start()

    # An own world

    def find_worlds(self):
        """Look through the usual folders in the background."""
        servers = [server for server in hosting.recent_servers() if server.resolve() != self.folder.resolve()]

        def work():
            found = worlds.on_this_pc(servers)
            for world in found:
                try:
                    with Image.open(world["path"] / "icon.png") as picture:
                        world["art"] = picture.convert("RGBA").resize((64, 64), Image.LANCZOS)
                except (OSError, ValueError):
                    world["art"] = None
            self._post_ui(lambda: (setattr(self, "found_worlds", found), self.list_worlds()))
        threading.Thread(target=work, daemon=True).start()

    def list_worlds(self, keep=True):
        if self.found_worlds is None or not self.world_rows.winfo_exists():
            return
        find, rows = self.world_filter.get().strip().lower(), []
        game = self.core.SERVER_GAME_VERSION
        for world in self.found_worlds:
            source = t("Server") if world["source"] == "Server" else world["source"]
            note = "  ·  ".join(part for part in (world["version"], source, lang.day(world["when"]) if world["when"] else "") if part)
            if find and find not in (world["name"] + note).lower():
                continue
            late = worlds.newer(world["version"], game)
            rows.append(neon.Row(world["name"], note, art=world["art"], symbol="globe", button="Use", kind="secondary" if late else "primary",
                                 badge="Too new for this server" if late else "", color=neon.AMBER if late else "", data=world))
        self.world_rows.empty = "No world matches." if find else "No worlds found. Choose a ZIP or a folder above."
        self.world_rows.set(rows, keep)

    def choose_world_zip(self):
        path = filedialog.askopenfilename(parent=self.root, title=t("Choose a world"), filetypes=[("ZIP", "*.zip")])
        if path:
            self.use_world(Path(path))

    def choose_world_folder(self):
        path = filedialog.askdirectory(parent=self.root, title=t("Choose a world"))
        if path:
            self.use_world(Path(path))

    def use_world(self, source, title="", sure=False):
        """Look at the world first, then ask, then swap it in."""
        if self.backing_up:
            return
        try:
            info = worlds.peek(source)
        except (ValueError, OSError) as exc:
            self.say(trust.explain(exc), neon.RED)
            return
        title, game = title or info["name"], self.core.SERVER_GAME_VERSION
        kept = "Your current world moves to the backups. The original stays where it is."
        if worlds.newer(info["version"], game):
            text, choices, kind = f"It was last played in Minecraft {info['version']}. This server runs {game} and will probably not open it.", ("Try it anyway", "Cancel"), "danger"
        elif info["version"] and worlds.number(info["version"]) != worlds.number(game):
            text, choices, kind = f"It comes from Minecraft {info['version']}. Minecraft {game} updates it at the first start.", ("Use this world", "Cancel"), "primary"
        else:
            text, choices, kind = "", ("Use this world", "Cancel"), "primary"
        if not sure and neon.ask(self.root, title, "\n\n".join(filter(None, (t(text) if text else "", t(kept)))), choices, kind=kind) != 0:
            return

        def job():
            self.rules_later = {}  # They were meant for the old world.
            self.save_note("rules.json", {})
            self.world_job("Copying the world…", lambda server, name, status: worlds.bring(server, name, source, status), lambda kept: self.moved_places(kept, source, "Your world is ready. Press Start."))
        self.when_stopped("Change the world now?", "The server saves the old world, swaps in the new one and starts again.", "Restart and change", job, sure=sure)