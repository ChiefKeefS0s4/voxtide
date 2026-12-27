"""Every page of the server console. The server's logic lives in mc_server_launcher.py."""
import dataclasses
import json
import os
import platform
import re
import subprocess
import shutil
import sys
import threading
import time
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

import catalog
import commands_page
import doctor
import door
import drops
import export_page
import follow
import follow_page
import hosting
import list_page
import gamerules
import market
import mod_catalog
import modinfo
import frame
import neon
import packs_page
import phone_page
import players
import provision
import quick
import rules_page
import studio
import system
import trust
import update
import update_page
import version
import worlds
import worlds_page
from lang import t

PAGES = [("Home", "power"), ("Console", "terminal"), ("Players", "users"), ("Mods", "package"), ("Rules", "settings"),
         ("Server list", "image"), ("Friends", "globe"), ("Worlds", "database-backup"), ("Phone", "smartphone"), ("Launcher", "wrench")]
# Word on the rail, orb symbol, orb word, liquid level, busy
STATES = {
    "IDLE": ("Off", "play", "START", .32, False),
    "OFFLINE": ("Off", "play", "START", .32, False),
    "STARTING": ("Starting", "stop", "STARTING", .55, True),
    "CHECKING": ("Checking", "", "CHECKING", .42, True),
    "REPAIRING": ("Repairing", "", "REPAIRING", .42, True),
    "UPDATING": ("Updating", "", "UPDATING", .42, True),
    "READY": ("Online", "stop", "STOP", .8, False),
    "STOPPING": ("Saving", "", "SAVING", .45, True),
    "KILLING": ("Force stopping", "", "STOPPING", .2, True),
    "FAILED": ("Crashed", "play", "TRY AGAIN", .2, False),
    "KILLED": ("Off", "play", "START", .2, False),
    "PORT BUSY": ("Port in use", "play", "START", .32, False),
}
GAMES = ["1.21.1", "1.20.1", "1.19.2", "1.18.2", "1.16.5", "1.12.2", "1.7.10"]  # Until the full list has arrived.


class Pages(rules_page.RulesPage, list_page.ListPage, worlds_page.WorldsPage, packs_page.PacksPage, export_page.ExportPage, commands_page.CommandsPage, follow_page.FollowPage, phone_page.PhoneConsole, update_page.UpdatePage, drops.Drops, door.Door):
    """Mixed into MinecraftLauncherApp."""

    @property
    def core(self):
        return sys.modules[type(self).__module__]

    @property
    def folder(self):
        return Path(self.server_dir_var.get().strip())

    def _build_ui(self):
        for child in self.root.winfo_children():
            child.destroy()
        neon.setup(self.root)
        self.root.configure(fg_color=neon.BG)
        page = getattr(self, "page", "Home")
        kind = self.core.SERVER_MOD_LOADER
        self.rail = neon.LiquidRail(self.root, self.folder.name, f"{self.core.LOADER_NAMES.get(kind, kind.capitalize())} {self.core.SERVER_GAME_VERSION}",
                                    [("My servers", "arrow-left")] + PAGES, self.show_page, doors={"My servers": self.back_to_servers})
        self.rail.pack(side="left", fill="y")
        self.mark_version()
        frame.Bar(self.root).pack(fill="x")
        self.stage = neon.Stage(self.root, make=self.build_early)
        self.stage.pack(fill="both", expand=True)
        self.toast = neon.Toast(self.stage)
        self.toast.lift = self.above_chips
        self.built, self.early = set(), {}
        for name, _ in PAGES:
            self.stage.add(name)
        self.stage.add("Updates")
        self.stage.add("Pack")
        self.build_page("Home")
        self.build_page("Console")  # Always exists, so output has somewhere to go.
        self.rail.choice = page
        self.show_page(page)
        self.set_status(self.status_var.get())

    def recolor(self):
        neon.repaint(self.root, self._build_ui)

    def build_page(self, name):
        if name not in self.built:
            self.built.add(name)
            page = tk.Frame(self.stage.pages[name], bg=neon.BG)
            page.pack(fill="both", expand=True, padx=(22, 20), pady=(6, 14))
            getattr(self, "_page_" + name.lower().replace(" ", "_"))(page)

    def stamp(self):
        """What the pages are made from."""
        files = [file for folder in (self.folder, self.console_folder()) if folder.is_dir() for file in os.scandir(folder) if file.name.endswith((".json", ".properties", ".txt"))]
        return sorted((file.path, file.stat().st_mtime_ns) for file in files), self.process is None, self.active_port, tuple(self.lan)

    def build_early(self, name):
        """In a quiet moment, before anyone opens the page. Not when that would search the internet."""
        if name not in self.built and name not in ("Updates", "Phone", "Pack") and not (name == "Mods" and self.mod_tab == "Get mods"):
            self.build_page(name)
            self.early[name] = self.stamp()

    def show_page(self, name):
        self.page = name
        if name in self.early and self.early.pop(name) != self.stamp() or name == "Phone":  # Something changed since. Make it again.
            self.built.discard(name)
            for child in self.stage.pages[name].winfo_children():
                child.destroy()
        self.build_page(name)
        refresh = {"Players": self.refresh_players, "Worlds": self.refresh_worlds, "Mods": self.refresh_mods, "Friends": self.refresh_friends}.get(name)
        if refresh:
            refresh()
        self.stage.show(name)
        if name == "Phone":
            self.show_code()

    def go(self, name):
        self.rail.pick(name)

    def occupied(self):
        """Whether something is going on that needs this window."""
        return bool(self.checking or self.backing_up or self.installing_mods or self.install_queue or self.install_states or self.after_stop or self.renewing or self.updating or
                    self._shutdown_process is not None)

    def back_to_servers(self):
        """The list of servers opens in the place of this window. A server that runs goes on, and its window waits in the taskbar."""
        def away():
            if self.process is not None or self.occupied():
                frame.ask(self.root, frame.MINIMIZE)
            else:
                self.on_close()
        self.leave("Opening your servers…", door.open_launcher, away)

    def say(self, text, color=None, action=None, command=None, seconds=5):
        self.last_message = text
        self.toast.say(text, color, action, command, seconds)
        self.echo(text, color != neon.RED, bool(color or action))

    def copy(self, text, message=None):
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update_idletasks()
        self.say(message or t("Copied {}").format(text))

    # Home

    def _page_home(self, page):
        page.grid_columnconfigure(1, weight=1)
        page.grid_rowconfigure(0, weight=1)
        left = tk.Frame(page, bg=neon.BG)
        left.grid(row=0, column=0, padx=(0, 24))
        self.orb = neon.LiquidOrb(left, 288, command=self.orb_pressed)
        self.orb.pack()
        self.under = tk.Frame(left, bg=neon.BG, height=1)
        self.under.pack(pady=(4, 0))
        self.restart_button = neon.push(self.under, "Restart", self.restart_server, "secondary", 116)
        self.force_button = neon.push(self.under, "Force stop", self.kill_server, "danger", 116)
        right = tk.Frame(page, bg=neon.BG)
        right.grid(row=0, column=1, sticky="ew")
        right.grid_columnconfigure(0, weight=1)
        neon.words(right, var=self.summary_var, size=27, bold=True, fit=True).grid(row=0, column=0, sticky="ew", padx=8)
        neon.words(right, var=self.overview_note, size=14, color=neon.TEXT_SOFT, fit=True).grid(row=1, column=0, sticky="ew", padx=8, pady=(4, 0))
        self.trouble = tk.Frame(right, bg=neon.BG)
        self.trouble.grid(row=2, column=0, sticky="ew", pady=(14, 0))
        neon.words(right, "Join with this address", 16, bold=True).grid(row=3, column=0, sticky="w", padx=8, pady=(16, 6))
        self.join_rows = neon.Rows(right, on_button=self.join_pressed, on_open=lambda row: self.pack_line_pressed(True) if row.data == "pack" else self.join_pressed(row), height=68)
        self.join_rows.grid(row=4, column=0, sticky="ew")
        line = tk.Frame(right, bg=neon.BG)
        line.grid(row=5, column=0, sticky="w", padx=2, pady=(14, 0))
        self.backup_button = neon.push(line, "Back up world", self.backup, "pink", 136)
        self.backup_button.pack(side="left", padx=(4, 8))
        neon.push(line, "Open folder", self.choose_server_dir, "secondary", 116).pack(side="left")
        self.refresh_join()
        self.show_trouble()

    def orb_pressed(self):
        if self.process is None:
            self.start_server()
        else:
            self.stop_server()

    def join_addresses(self):
        port = self.active_port or self.get_server_port()
        rows = [neon.Row(f"localhost:{port}" if port != 25565 else "localhost", "For you, on this PC", symbol="server", button="Copy", kind="secondary")]
        for address in self.lan:
            rows.append(neon.Row(f"{address}:{port}" if port != 25565 else address, "For friends on your Wi-Fi", symbol="network", button="Copy", kind="secondary"))
        public = self.playit_address_var.get().strip()
        rows.append(neon.Row(public or "Friends far away", "For friends anywhere" if public else "Get an address that works over the internet", symbol="globe",
                             button="Copy" if public else "Set up", kind="primary", color=neon.MAGENTA, data=public or "setup"))
        return rows

    def refresh_join(self):
        rows = self.join_addresses() + [row for row in [self.pack_row()] if row]
        self.join_rows.configure(height=round((68 * len(rows) + 2) * neon.scale_of(self.root)))
        self.join_rows.set(rows)
        if "Friends" in self.built:
            self.friend_rows.set(self.join_addresses()[:-1])
            port = self.active_port or self.get_server_port()
            self.tunnel_text.set(f"Make a Minecraft Java tunnel to 127.0.0.1:{port}, then paste the address Playit gives you.")
            self.show_tunnel()

    def join_pressed(self, row):
        if row.data == "setup":
            self.go("Friends")
        elif row.data == "pack":
            self.pack_line_pressed()
        else:
            self.copy(row.title, f"Copied {row.title}. Friends paste it under Multiplayer, Direct Connection.")

    def show_trouble(self):
        """Say what was repaired. Explain a crash and offer what helps as a button."""
        for child in self.trouble.winfo_children():
            child.destroy()
        failed = self.status_var.get() == "FAILED"
        if not failed and not self.fixes:
            self.trouble.grid_remove()
            return
        self.trouble.grid()
        if self.fixes:
            card = neon.Panel(self.trouble, neon.mix(neon.CARD, neon.CYAN, .10))
            card.pack(fill="x", padx=4, pady=4)
            many = len(self.fixes)
            neon.push(card, "Show all" if many > 1 else "OK", self.show_fixes if many > 1 else self.forget_fixes, "secondary", 92).pack(side="right", padx=14, pady=14)
            neon.words(card, self.fixes[0] if many == 1 else f"{many} problems were fixed for you", 13, bold=many > 1, fit=True).pack(side="left", fill="x", expand=True, padx=(18, 8), pady=14)
        if not failed:
            return
        causes = self.causes[:3] or [doctor.Cause(doctor.NOTHING_KNOWN)]
        self.blamed = [mod for mod in (self.blame(cause) for cause in self.causes) if mod]
        if len(self.blamed) > 1:
            neon.push(self.trouble, "Turn them all off and start", self.repair_disable, "primary", 220).pack(anchor="w", padx=4, pady=(0, 6))
        for cause in causes:
            card = neon.Panel(self.trouble, neon.mix(neon.CARD, neon.RED, .16))
            card.pack(fill="x", padx=4, pady=4)
            button = self.repair(card, cause)
            if button:
                button.pack(side="right", padx=14, pady=14)
            neon.words(card, cause, 13, fit=True).pack(side="left", fill="x", expand=True, padx=(18, 8), pady=14)

    def show_fixes(self):
        text = "\n\n".join(t(note) for note in self.fixes[:9])
        if len(self.fixes) > 9:
            text += "\n\n" + t(f"And {len(self.fixes) - 9} more. Turned off mods are in the list under Mods.")
        if neon.ask(self.root, "Fixed for you", text, ("OK", "Open Mods")) == 1:
            self.go("Mods")
        self.forget_fixes()

    def forget_fixes(self):
        self.fixes = []
        self.show_trouble()

    def blame(self, cause):
        """The mod to turn off, if the cause names one."""
        if cause.kind == "missing" or not (cause.mod or cause.jar):
            return None
        return next((mod for mod in self.core.list_mod_files(self.folder) if mod["name"] == cause.jar), None) or self.find_mod_file(cause.mod)

    def repair(self, parent, cause):
        mod = self.blame(cause)
        if mod:
            alone = len(self.blamed) == 1
            return neon.push(parent, "Turn it off and start" if alone else "Turn it off", lambda: self.repair_disable(mod, alone), "primary", 104)
        if cause.kind == "missing":
            return neon.push(parent, "Find it", lambda: self.find_mod(cause.needs), "primary", 92)
        if cause.kind == "duplicate":
            return neon.push(parent, "Open Mods", lambda: self.go("Mods"), "primary", 108)
        if cause.kind == "world":
            return neon.push(parent, "Open Worlds", lambda: self.go("Worlds"), "primary", 116)
        if cause.kind in ("command", "less memory", "more memory"):
            return neon.push(parent, "Change it" if cause.kind == "command" else "Change memory", lambda: self.go("Launcher"), "primary", 124)
        return neon.push(parent, "Show console", lambda: self.go("Console"), "secondary", 120)

    def repair_disable(self, mod=None, start=True):
        """Turn off one mod, or every mod the crash names, and try again."""
        for each in [mod] if mod else self.blamed:
            self.toggle_mod(each)
        if start:
            self.start_server()
        else:
            self.show_trouble()

    def find_mod(self, query):
        self.mod_tab = "Get mods"
        self.mod_memory.update(query=query, source=catalog.MR)
        self.built.discard("Mods")
        for child in self.stage.pages["Mods"].winfo_children():
            child.destroy()
        self.go("Mods")

    # Console

    def _page_console(self, page):
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)
        top = tk.Frame(page, bg=neon.BG)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.view_nav = neon.LiquidNav(top, ["Everything", "Problems", "Chat"], command=lambda _: self.render_console())
        self.view_nav.pack(side="left")
        for text, command in (("Clear", self.clear_console), ("Last log", self.load_latest_log), ("Copy all", self.copy_console)):
            neon.push(top, text, command, "quiet", 78).pack(side="right", padx=(6, 0))
        self.filter_entry = neon.field(top, hint="Find in console", height=40)
        self.filter_entry.pack(side="left", fill="x", expand=True, padx=12)
        self.filter_entry.bind("<KeyRelease>", lambda event: self.render_console())
        shell = neon.Panel(page, neon.CARD)
        shell.grid(row=1, column=0, sticky="nsew")
        shell.grid_columnconfigure(0, weight=1)
        shell.grid_rowconfigure(0, weight=1)
        self.console = tk.Text(shell, wrap="word", bg=neon.CARD, fg=neon.TEXT, relief="flat", bd=0, highlightthickness=0, font=(neon.MONO, 10),
                               selectbackground=neon.SELECT, padx=8, pady=6, state="disabled")
        self.console.grid(row=0, column=0, sticky="nsew", padx=(14, 0), pady=14)
        for tag, color in (("plain", neon.TEXT_SOFT), ("error", "#FF6B88"), ("warn", neon.AMBER), ("command", neon.mix(neon.MAGENTA, "#FFFFFF", .35)),
                           ("ready", neon.LIME), ("chat", neon.mix(neon.CYAN, "#FFFFFF", .35))):
            self.console.tag_configure(tag, foreground=color)
        bar = ctk.CTkScrollbar(shell, command=self.console.yview, fg_color=neon.CARD, width=12)
        bar.grid(row=0, column=1, sticky="ns", padx=(0, 8), pady=20)
        self.console.configure(yscrollcommand=bar.set)
        line = tk.Frame(page, bg=neon.BG)
        line.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        self.command_entry = neon.field(line, hint="Type a command, for example: say Hello", height=42)
        self.command_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.command_entry.bind("<Return>", lambda event: self.send_typed())
        self.command_entry.bind("<Up>", lambda event: self.recall(-1))
        self.command_entry.bind("<Down>", lambda event: self.recall(1))
        neon.push(line, "Send", self.send_typed, "primary", 84, 42).pack(side="left")
        bar = tk.Frame(page, bg=neon.BG)
        bar.grid(row=3, column=0, sticky="ew", pady=(8, 4))
        neon.LiquidNav(bar, quick.GROUPS, self.show_quick, height=42, size=13, start=self.quick_group).pack(side="left")
        self.quick_side = tk.Frame(bar, bg=neon.BG)
        self.quick_side.pack(side="right")
        self.quick_picker = None
        self.chips = neon.Flow(page)
        self.chips.grid(row=4, column=0, sticky="ew", padx=(4, 0))
        self.show_quick(self.quick_group)
        self.render_console()

    # Quick commands

    quick_group, quick_player, counting, removing = "World", quick.EVERYONE, None, False

    def show_quick(self, group):
        """The buttons of one group, and for whom they count."""
        if not self.chips.winfo_exists():
            return  # The page is just being drawn again.
        self.removing = self.removing and group == self.quick_group
        self.quick_group = group
        for child in self.chips.winfo_children() + self.quick_side.winfo_children():
            child.destroy()
        self.quick_picker = None
        own = self.own_commands()
        if group == "Players" or group == "Own" and any("{player}" in command for command in own):
            names = [quick.EVERYONE, *sorted(self.online, key=str.lower)]
            self.quick_player = self.quick_player if self.quick_player in names else quick.EVERYONE
            neon.words(self.quick_side, "For", 13, neon.TEXT_SOFT).pack(side="left", padx=(0, 8))
            self.quick_picker = neon.Picker(self.quick_side, names, lambda name: setattr(self, "quick_player", name), self.quick_player, 170, 40)
            self.quick_picker.pack(side="left")
        chip = lambda text, command, kind="secondary": neon.push(self.chips, text, command, kind, 84, 34)
        if group == "Own":
            for command in own:
                each = quick.Quick(command, command)
                chip(command.replace("{player}", "<player>"), lambda each=each: self.forget_command(each.command) if self.removing else self.run_quick(each), "danger" if self.removing else "secondary")
            chip("Add a command", self.add_command, "pink")
            if own:
                chip("Done" if self.removing else "Remove one", self.switch_removing, "quiet")
        else:
            spark = next(self.core.get_mods_dir(self.folder).glob("spark*.jar"), None) is not None
            for each in quick.commands(self.core.SERVER_GAME_VERSION, self.core.SERVER_MOD_LOADER, spark)[group]:
                chip(self.quick_name(each), lambda each=each: self.run_quick(each), each.kind)
        self.chips.lay()

    def above_chips(self):
        """Messages rest above the buttons, so that several can be pressed in a row."""
        if self.page != "Console" or "Console" not in self.built or not self.chips.winfo_exists():
            return 0
        return self.stage.winfo_rooty() + self.stage.winfo_height() - self.command_entry.winfo_rooty()

    def quick_name(self, each):
        """Switches say what a press does now."""
        if each.job == "restart" and self.counting:
            return "Call off the restart"
        if each.rule:
            on = self.game_rules().get(each.rule, gamerules.normal(each.rule)) == "true"
            return {"Stop time": ("Let time run", "Stop time"), "Keep items on death": ("Keep items on death", "Lose items on death"),
                    "Protect from creepers": ("Let creepers destroy", "Protect from creepers")}[each.text][on]
        return each.text

    def run_quick(self, each):
        if each.job == "restart":
            self.count_down()
            return
        if each.rule:
            on = self.game_rules().get(each.rule, gamerules.normal(each.rule)) == "true"
            self.set_game_rule(each.rule, str(not on).lower())
            self.show_quick(self.quick_group)
            return
        command, everyone = each.command, self.quick_player == quick.EVERYONE
        if self.process is None or not self.ready:
            if self.process is None:
                self.dispatch_server_command(command)  # Says that the server is off and offers to start it.
            else:
                self.say("Wait until the server is online.", neon.AMBER)
            return
        if "{player}" in command:
            if not self.online:
                self.say("Nobody is online right now.", neon.AMBER)
                return
            if each.alone and everyone:
                self.say("Choose one player on the right first.", neon.AMBER)
                return
        if each.ask:
            title, note, start = each.ask
            answer = neon.ask(self.root, title, note, ("Send", "Cancel"), entry=start)
            text = answer[1].strip() if answer and answer[0] == 0 else ""
            if not text:
                return
            command = self.with_text(command, text)
        if each.sure and neon.ask(self.root, each.text, each.sure, ("Yes, do it", "Cancel"), kind="danger") != 0:
            return
        self.dispatch_server_command(self.for_player(command, self.quick_player))  # The console shows the answer.

    @staticmethod
    def for_player(command, player):
        return command.replace("{player}", "@a" if player == quick.EVERYONE else player)

    @staticmethod
    def with_text(command, text):
        return command.replace("{json}", json.dumps({"text": text})).replace("{text}", text.lstrip("/"))

    def own_commands(self):
        kept = self.load_note("quick.json").get("own")
        return [command for command in kept if isinstance(command, str) and command.strip()] if isinstance(kept, list) else []

    def add_command(self):
        answer = neon.ask(self.root, "Your own command", "Type it the way you would in the game. {player} stands for the player chosen on the right.".replace("{player}", "<player>"),
                          ("Save", "Cancel"), entry=self.command_entry.get().strip())
        if answer and answer[0] == 0:
            self.keep_command(answer[1])

    def keep_command(self, text):
        command = text.strip().lstrip("/").replace("<player>", "{player}")
        if command:
            self.save_note("quick.json", {"own": [old for old in self.own_commands() if old != command] + [command]})
            self.show_quick("Own")

    def forget_command(self, command):
        self.save_note("quick.json", {"own": [old for old in self.own_commands() if old != command]})
        self.show_quick("Own")

    def switch_removing(self):
        self.removing = not self.removing
        self.show_quick("Own")

    def count_down(self, left=None):
        """Warn everyone in the chat, then restart. A second press calls it off."""
        if left is None and self.counting:
            self.root.after_cancel(self.counting)
            self.counting, self.backup_too = None, False
            self.dispatch_server_command("say " + t("The restart is called off."), "The restart is called off.")
        elif self.process is None or not self.ready or self._shutdown_process is not None:
            self.counting = None
            if left is None:
                self.dispatch_server_command("list") if self.process is None else self.say("Wait until the server is online.", neon.AMBER)
        elif left == 0:
            self.counting = None
            if self.backup_too:
                self.after_stop.append(lambda: self.world_job("Backing up your world…", hosting.backup_world, lambda path: "Backup made and checked."))
            self.backup_too = False
            self.restart_server()
        else:
            left = left or 60
            if self.dispatch_server_command("say " + t(f"The server restarts in {left} seconds."), "Everyone is warned. The server restarts in a minute." if left == 60 else None):
                after = {60: 30, 30: 10, 10: 5, 5: 0}[left]
                self.counting = self.root.after((left - after) * 1000, lambda: self.count_down(after))
        if self.quick_group == "Server":
            self.show_quick("Server")

    # Dropped files

    def takes(self):
        return ("pictures", "world", "server", "data") + (() if self.core.SERVER_MOD_LOADER == "vanilla" else ("mods",)) + (("pack",) if self.from_pack() else ())

    def from_pack(self):
        """Whether this server was made from a modpack, also by an older Voxtide."""
        return bool(self.followed or self.offered_pack) or any((self.folder / name).is_file() for name in ("curseforge-import.json", "modrinth-import.json"))

    def drop_words(self, kind):
        world = ("Drop to use this world", "You are asked first. Your current world moves to the backups.")
        mods = ("Drop to add mods", "They go into this server, with everything they need.")
        if self.core.SERVER_MOD_LOADER == "vanilla":
            mods = ("This server runs without mods", "Make a Fabric, Forge, NeoForge or Quilt server in Voxtide to add mods.")
        return dict(mods=mods, world=world, server=world, pictures=("Drop to use this picture", "Friends see it in their server list."),
                    data=("Drop to add a data pack", "It goes into the current world."),
                    pack=("Drop to update the modpack", "It is compared with this server first. Your own mods stay.") if self.from_pack() else
                    ("A modpack makes a new server", "Drop it onto the launcher, the window with My servers."),
                    none=("This does not fit here", "Drop mod files, a world, data packs or pictures.")).get(kind)

    def take_drop(self, kind, paths):
        """Files dropped onto the window go where they belong."""
        if kind == "mods":
            self.go("Mods")
            self.mod_nav.pick("Installed")
            self.add_files(paths)
        elif kind == "data":
            self.go("Mods")
            self.mod_nav.pick("Installed")
            self.add_data_packs(paths)
        elif kind == "pack":
            self.update_from_file(paths[0])
        elif kind == "pictures":
            self.go("Server list")
            self.add_pictures(paths)
        else:
            self.go("Worlds")
            self.world_nav.pick("Bring a world")
            self.use_world(paths[0])

    def wanted(self, line):
        view, text = self.view_nav.values[self.view_nav.index()], self.filter_entry.get().strip().lower()
        kind = self.line_kind(line)
        return (view == "Everything" or kind in (("error", "warn") if view == "Problems" else ("chat",))) and (not text or text in line.lower())

    @staticmethod
    def line_kind(line):
        if "/ERROR]" in line or "/FATAL]" in line:
            return "error"
        if "/WARN]" in line:
            return "warn"
        if line.startswith("> "):
            return "command"
        if re.search(r"\]: (\[Not Secure\] )?<[^>]+> |\]: \w{2,16} (joined|left) the game", line):
            return "chat"
        return "ready" if "INFO]" in line and ": Done (" in line else "plain"

    def write_console(self, lines, fresh=False):
        """Add lines. The view stays put while the host reads further up."""
        self.pass_lines(lines, fresh)
        follow = fresh or self.console.yview()[1] > .999
        self.console.configure(state="normal")
        if fresh:
            self.console.delete("1.0", "end")
        parts = []
        for line in lines:
            if self.wanted(line):
                parts += [t(line.strip()) + "\n" if line.startswith("Press Start") else line, self.line_kind(line)]
        if parts:
            self.console.insert("end", *parts)
        extra = int(self.console.index("end-1c").split(".")[0]) - 5000
        if extra > 0:
            self.console.delete("1.0", f"{extra + 1}.0")
        self.console.configure(state="disabled")
        if follow:
            self.console.see("end")

    def render_console(self):
        self.shown_lines = len(self.console_lines)
        self.write_console(self.console_lines[-4000:], fresh=True)

    def clear_console(self):
        self.console_lines.clear()
        self.render_console()

    def copy_console(self):
        self.copy(self.console.get("1.0", "end-1c"), "Copied the console text.")

    def send_typed(self):
        command = self.command_entry.get().strip().lstrip("/")
        if command and self.dispatch_server_command(command):
            self.history = [old for old in self.history if old != command] + [command]
            self.history_at = len(self.history)
            self.command_entry.delete(0, "end")

    def recall(self, step):
        if self.history:
            self.history_at = min(len(self.history), max(0, self.history_at + step))
            self.command_entry.delete(0, "end")
            if self.history_at < len(self.history):
                self.command_entry.insert(0, self.history[self.history_at])

    # Players

    def _page_players(self, page):
        top = tk.Frame(page, bg=neon.BG)
        top.pack(fill="x", pady=(0, 12))
        self.player_stage = neon.Stage(page)
        self.player_nav = neon.LiquidNav(top, ["Players", "Commands"], command=self.player_stage.show, size=15)
        self.player_nav.pack(side="left")
        self.own_button = neon.push(top, "Your own command", self.add_own, "primary", 160, 42)
        self.player_stage.pack(fill="both", expand=True)
        self._people(self.player_stage.add("Players"))
        self._commands(self.player_stage.add("Commands"))
        self.player_stage.show("Players")

    def _people(self, page):
        page.grid_columnconfigure(0, weight=3, uniform="p")
        page.grid_columnconfigure(1, weight=2, uniform="p")
        page.grid_rowconfigure(1, weight=1)
        self.invite_only = tk.BooleanVar(value=self.rule("white-list", False))
        neon.LitTile(page, "Invite only", "Only players you allow can join.", self.invite_only, lambda: self.set_switch("white-list", self.invite_only)).grid(
            row=0, column=1, sticky="ew", padx=(12, 0), pady=(0, 8))
        line = tk.Frame(page, bg=neon.BG)
        line.grid(row=0, column=0, sticky="ew")
        self.player_entry = neon.field(line, hint="Minecraft name of a friend", size=15, height=44)
        self.player_entry.pack(side="left", fill="x", expand=True, padx=(6, 8))
        self.player_entry.bind("<Return>", lambda event: self.add_player())
        neon.push(line, "Allow", self.add_player, "primary", 88, 44).pack(side="left")
        self.player_rows = neon.Rows(page, on_open=lambda row: self.pick_player(row.data["name"]), raw=True, empty="Nobody has joined yet. Add friends by name, or share your address.")
        self.player_rows.grid(row=1, column=0, sticky="nsew")
        self.player_card = tk.Frame(page, bg=neon.BG)
        self.player_card.grid(row=1, column=1, sticky="nsew", padx=(12, 0))

    def refresh_players(self):
        if "Players" not in self.built:
            return
        people = players.everyone(self.folder, self.online)
        self.people = {person["name"].lower(): person for person in people}
        rows = []
        for person in people:
            words = [word for word, on in (("Online", person["online"]), ("Operator", person["op"]), ("Allowed", person["allowed"]), ("Banned", person["banned"])) if on]
            color = neon.RED if person["banned"] else neon.LIME if person["online"] else neon.VIOLET if person["op"] else ""
            rows.append(neon.Row(person["name"], ", ".join(map(t, words)) or t("Has played here"), symbol="user-cog" if person["op"] else "users", color=color, data=person))
        self.player_rows.set(rows, keep=True)
        if self.picked and self.picked.lower() not in self.people:
            self.picked = ""
        if not self.picked and people:
            self.picked = people[0]["name"]
        self.pick_player(self.picked)

    def pick_player(self, name):
        self.picked = name
        state = json.dumps([self.people.get(name.lower()), neon.LOOK, self.ready]) if name else ""
        if state == getattr(self.player_card, "state", None):
            return
        self.player_card.state = state
        for child in self.player_card.winfo_children():
            child.destroy()
        if not name:
            return
        person, card = self.people[name.lower()], self.player_card
        neon.words(card, person["name"], 24, bold=True, raw=True).pack(anchor="w", padx=10, pady=(6, 6))
        for key, title, note in (("op", "Operator", "Can use every command."), ("allowed", "Allowed in", "Can join while the server is invite only."),
                                 ("banned", "Banned", "Cannot join.")):
            variable = tk.BooleanVar(value=bool(person[key]))
            neon.LitTile(card, title, note, variable, lambda key=key, variable=variable: self.set_player(name, key, variable.get()), height=74).pack(fill="x", pady=0)
        grid = tk.Frame(card, bg=neon.BG)
        grid.pack(fill="x", padx=6, pady=(8, 0))
        grid.grid_columnconfigure((0, 1), weight=1)
        actions = [("Kick", "warn", lambda: self.player_reason("Kick", "kick")), ("Ban for a while", "danger", self.temporary_ban),
                   ("Creative", "secondary", lambda: self.dispatch_server_command(f"gamemode creative {name}", f"{name} is in Creative.")),
                   ("Survival", "secondary", lambda: self.dispatch_server_command(f"gamemode survival {name}", f"{name} is in Survival.")),
                   ("Empty inventory", "warn", self.clear_inventory), ("Ban their network", "danger", self.ban_network)]
        for index, (text, kind, command) in enumerate(actions):
            button = neon.push(grid, text, command, kind, 60)
            button.grid(row=index // 2, column=index % 2, sticky="ew", padx=3, pady=3)
            if not person["online"] and text != "Ban for a while" or not self.ready:
                button.configure(state="disabled")
        if person["op"]:
            neon.words(card, "Operator level", 13, neon.TEXT_SOFT).pack(anchor="w", padx=10, pady=(10, 4))
            levels = neon.LiquidNav(card, ["1", "2", "3", "4"], lambda level: self.set_player(name, "op", True, int(level)), height=40, start=str(person["op"]))
            levels.pack(anchor="w", padx=8)

    def add_player(self):
        name = self.player_entry.get().strip()
        if name:
            self.player_entry.delete(0, "end")
            self.picked = name
            self.set_player(name, "allowed", True)

    def set_player(self, name, key, on, level=4):
        """Works with the server on or off."""
        words = {("op", True): f"{name} is an operator.", ("op", False): f"{name} is no longer an operator.", ("allowed", True): f"{name} can join.",
                 ("allowed", False): f"{name} is off the invite list.", ("banned", True): f"{name} is banned.", ("banned", False): f"{name} can join again."}
        if self.process is not None and self.ready and not (key == "op" and on and level != 4):
            command = {"op": ("deop", "op"), "allowed": ("whitelist remove", "whitelist add"), "banned": ("pardon", "ban")}[key][on]
            if key == "banned" and not on:
                self.bans.pop(name.lower(), None)
                self.save_bans()
            self.dispatch_server_command(f"{command} {name}", words[key, on])
            self.root.after(900, self.refresh_players)
            return
        if self.process is not None:
            self.say("Stop the server first to change this level." if self.ready else "Wait until the server is online.", neon.AMBER)
            self.player_card.state = None
            self.refresh_players()
            return
        verified = self.rule("online-mode", True)

        def work():
            try:
                real, account = players.identity(self.folder, name, verified)
                players.write(self.folder, key, real, account, on, level)
                self._post_ui(lambda: (setattr(self, "picked", real), self.say(words[key, on].replace(name, real), neon.LIME), self.refresh_players()))
            except Exception as exc:
                self._post_ui(lambda message=trust.explain(exc): (self.say(message, neon.RED), setattr(self.player_card, "state", None), self.refresh_players()))
        threading.Thread(target=work, daemon=True).start()

    def player_reason(self, title, command):
        name = self.picked
        answer = neon.ask(self.root, f"{title}: {name}", "Reason, if you want to give one.", (title, "Cancel"), entry="", kind="danger")
        if answer and answer[0] == 0:
            self.dispatch_server_command(f"{command} {name} {answer[1].strip()}".strip(), f"{title} sent for {name}.")
            self.root.after(900, self.refresh_players)

    def shares_network(self, name):
        return self.hosts.get(name, "").startswith(("127.", "0:0:0:0:0:0:0:1", "::1"))

    def ban_network(self):
        if self.shares_network(self.picked):
            self.say("Friends who come through Playit or the living entry all share one network. Ban the player instead.", neon.AMBER, seconds=8)
        else:
            self.player_reason("Ban network", "ban-ip")

    def clear_inventory(self):
        name = self.picked
        if neon.ask(self.root, f"Empty {name}'s inventory?", "Every item they carry is deleted. This cannot be undone.", ("Empty it", "Cancel"), kind="danger") == 0:
            self.dispatch_server_command(f"clear {name}", f"{name}'s inventory is empty.")

    def temporary_ban(self):
        name = self.picked
        answer = neon.ask(self.root, f"Ban {name} for a while", "How many hours? The ban ends by itself while the server runs, or the next time it starts.",
                          ("Ban", "Cancel"), entry="24", kind="danger")
        if answer and answer[0] == 0:
            if not re.fullmatch(r"\d{1,5}", answer[1].strip()) or not int(answer[1]):
                self.say("Enter whole hours, such as 24.", neon.RED)
                return
            self.ban_for(name, int(answer[1]))

    def ban_for(self, name, hours):
        if self.dispatch_server_command(f"ban {name} Banned for {hours} hours", f"{name} is banned for {hours} hours."):
            self.bans[name.lower()] = [name, time.time() + hours * 3600]
            self.save_bans()
            self.root.after(900, self.refresh_players)

    # Mods

    def _page_mods(self, page):
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)
        self.mod_frame = page
        self.mod_loader = loader = next((name for name in catalog.LOADERS if name.lower() == self.core.SERVER_MOD_LOADER), None)
        tabs = ["Installed"] + (["Get mods"] if loader else []) + self.pack_tabs() + (["Modpack"] if self.pack_loader() else [])
        top = tk.Frame(page, bg=neon.BG)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.mod_nav = nav = neon.LiquidNav(top, tabs, command=self.show_mod_tab, size=15, gap=28 if len(tabs) > 4 else 36)
        nav.pack(side="left")
        self.mod_stage = neon.Stage(page)
        self.mod_stage.grid(row=1, column=0, sticky="nsew")
        mine = self.mod_stage.add("Installed")
        self.shops, self.markets = {name: self.mod_stage.add(name) for name in tabs[1:]}, {}
        mine.grid_columnconfigure(0, weight=1)
        mine.grid_rowconfigure(1, weight=1)
        line = tk.Frame(mine, bg=neon.BG)
        line.grid(row=0, column=0, sticky="ew", padx=4, pady=(0, 10))
        neon.push(line, "Add a file", self.import_local_mod, "secondary", 100).pack(side="right", padx=(6, 4))
        neon.push(line, "Open folder", self.open_mod_folder, "quiet", 100).pack(side="right", padx=(10, 0))
        self.mod_filter = neon.field(line, hint="Find an installed mod" if loader else "Find an installed pack", size=15, height=44)
        self.mod_filter.pack(side="left", fill="x", expand=True)
        self.mod_filter.bind("<KeyRelease>", lambda event: self.render_mods(keep=False))
        self.mod_rows = neon.Rows(mine, on_toggle=lambda row: self.toggle_pack(row.data) if row.data.get("kind") else self.toggle_mod(row.data),
                                  on_extra=lambda row: self.remove_pack(row.data) if row.data.get("kind") else self.remove_mod(row.data),
                                  on_open=self.open_mod, on_button=self.pack_pressed, height=76, raw=True)
        self.mod_rows.grid(row=1, column=0, sticky="nsew")
        neon.words(mine, "You can also just drop files here: mods, data packs, worlds and pictures." if loader else "You can also just drop files here: data packs, worlds and pictures.",
                   13, neon.MUTED).grid(row=2, column=0, sticky="w", padx=8, pady=(8, 0))
        if self.mod_tab in tabs[1:]:
            nav.pick(self.mod_tab)
        else:
            self.show_mod_tab("Installed")

    def open_mod_folder(self):
        folder = self.core.get_mods_dir(self.folder) if self.mod_loader else self.world_folder() / "datapacks"
        folder.mkdir(parents=True, exist_ok=True)
        system.show(folder)

    def show_mod_tab(self, name):
        self.mod_tab = name
        if name in self.shops:
            self.need_market(name)
        self.mod_stage.show(name)

    def need_market(self, name):
        if name not in self.markets:
            if name == "Modpack":
                self.markets[name] = self
                self.build_export(self.shops[name])
                return
            self.markets[name] = self.mod_market(self.shops[name]) if name == "Get mods" else self.pack_market(name)
            if not self.all_games:
                threading.Thread(target=self.find_games, daemon=True).start()

    def mod_market(self, page):
        game, loader = self.core.SERVER_GAME_VERSION, self.mod_loader
        shop = market.Market(page, self.mod_memory, [catalog.MR, catalog.CF], self.find_mods, self.mod_look, self.install_project, self._post_ui, self.say,
                             outside=self.browse_curseforge, hint="Search mods", home=dict(game=[game], kind=mod_catalog.family(loader, game)), builds=Builds(self),
                             filters=(("game", self.mod_games()), ("kind", [loader, "Any loader"] + [name for name in catalog.LOADERS if name != loader])))
        shop.pack(fill="both", expand=True)
        return shop

    all_games = ()

    def mod_games(self):
        """The server's version first, then any, then all others."""
        return [game for game in dict.fromkeys([self.core.SERVER_GAME_VERSION, "Any version", *(self.all_games or GAMES)]) if game]

    def find_games(self):
        try:
            found = [game for game in provision.releases() if worlds.number(game) >= (1, 7, 10)]
        except Exception:
            return  # The common versions are offered anyway.

        def arrived():
            self.all_games = found
            for name, shop in self.markets.items():
                if name != "Modpack" and shop.winfo_exists():
                    shop.filters["game"].values = self.mod_games()
        self._post_ui(arrived)

    def open_mod(self, row):
        """Pictures and description of an installed mod or pack."""
        if row.data.get("kind"):
            self.open_pack(row.data)
            return
        known = (self.mod_info.get(modinfo.name_of(row.data)) or {}).get("online")
        self.mod_nav.pick("Get mods")
        if known:
            project = modinfo.project(known)
            if row.art is not None:
                market.PICTURES.setdefault(project.icon, row.art)
            self.markets["Get mods"].open(project, back=lambda: self.mod_nav.pick("Installed"))
        else:
            self.markets["Get mods"].look_up(row.title)

    def find_mods(self, provider, query, offset, game, loader, key=""):
        return mod_catalog.search(provider, query, game, loader, key, offset, True)

    def mod_look(self, project):
        state = self.install_states.get((project.provider, project.id))
        if state in ("wait", "busy"):
            return dict(button="Waiting" if state == "wait" else "Installing", kind="secondary")
        files = self.mod_record.get(f"{project.provider}:{project.id}")
        if files and any((self.core.get_mods_dir(self.folder) / name).is_file() or (self.core.get_mods_dir(self.folder) / (name + ".disabled")).is_file() for name in files[:1]):
            return dict(badge="Installed", color=neon.LIME)
        here = {(info.get("online") or {}).get("id") for info in (self.mod_info.get(modinfo.name_of(mod)) or {} for mod in self.mods_cache)}
        if project.provider == catalog.MR and project.id in here:
            return dict(badge="Installed", color=neon.LIME)
        return dict(button="Install", kind="primary")

    def refresh_mods(self):
        self.mods_cache = self.core.list_mod_files(self.folder) if self.core.SERVER_MOD_LOADER != "vanilla" else []
        self.refresh_packs()
        self.learn_mods(self.mods_cache, 600)  # When the page has flowed in.
        self.render_mods()

    def learn_mods(self, mods, wait=1):
        """Read name, picture and description of every mod that is not known yet, in the background."""
        fresh = [mod for mod in mods if modinfo.name_of(mod) not in self.mod_info]
        for mod in fresh:
            self.mod_info[modinfo.name_of(mod)] = {}

        def work():
            for mod in fresh:
                self.mod_info[modinfo.name_of(mod)] = modinfo.read(mod["path"], self.core.inspect_mod_jar)
            self._post_ui(self.render_mods)
            if modinfo.complete([self.mod_info[modinfo.name_of(mod)] for mod in fresh]):
                self._post_ui(self.render_mods)
        if fresh:
            self.root.after(wait, threading.Thread(target=work, daemon=True).start)

    def render_mods(self, keep=True):
        if "Mods" not in self.built:
            return
        text, rows = self.mod_filter.get().strip().lower(), []
        old = {row.data["path"]: row for row in self.mod_rows.rows if "path" in row.data}
        for mod in self.mods_cache:
            info = self.mod_info.get(modinfo.name_of(mod)) or {}
            file = mod["name"] if mod["enabled"] else mod["name"][:-9]
            name = info.get("name") or file
            if text and text not in (name + file).lower():
                continue
            note = [info.get("version"), info.get("about") or (file if file != name else ""), "" if info.get("about") else f"{mod['size_mb']:.1f} MB"]
            if not mod["enabled"] and file in self.care.off:
                note = [t(self.care.off[file])]
            row = neon.Row(name, "  ·  ".join(part for part in note if part), art=info.get("art"), symbol="package", toggle=mod["enabled"], extra="trash-2", data=mod)
            rows.append(row)
        rows = self.pack_rows(text) + sorted(rows, key=lambda row: row.title.lower())
        for row in rows:
            before = old.get(row.data.get("path"))
            if before is not None and before.art is row.art:
                row.photo = before.photo
        self.mod_rows.empty = ("Nothing installed matches." if text else "No mods yet. Open Get mods and press Install on anything you like." if self.mod_loader else
                               "This server runs without mods. Data packs and texture packs work all the same, and players need to install nothing.")
        self.mod_rows.set(rows, keep)
        for name, shop in self.markets.items():
            self.show_export() if name == "Modpack" else shop.refresh()

    def toggle_mod(self, mod):
        self.switch_mods([mod])

    def switch_mods(self, mods, sure=False):
        def job():
            for mod in mods:
                source = Path(mod["path"])
                target = source.with_name(source.name[:-9] if not mod["enabled"] else source.name + ".disabled")
                try:
                    source.rename(target)
                except OSError as exc:
                    self.say(trust.explain(exc, source.name), neon.RED)
                    self.tell_news(trust.explain(exc, source.name), False)
                    return
                self.care.switched(target.name if not mod["enabled"] else source.name, not mod["enabled"])
            self.refresh_mods()
            self.maybe_resume()
        self.when_stopped("Change this mod?", "The server restarts so the change can take effect.", "Restart now", job, sure=sure)

    def remove_mod(self, mod, sure=False):
        def job():
            source = Path(mod["path"])
            try:
                kept = self.new_mod_backup_dir("remove") / source.name
                shutil.move(str(source), str(kept))
            except OSError as exc:
                self.say(trust.explain(exc, source.name), neon.RED)
                return
            self.refresh_mods()

            def undo():
                if self.process is None and not source.exists():
                    shutil.move(str(kept), str(source))
                    self.refresh_mods()
            self.say(f"Removed {source.name}", action="Undo", command=undo)
            self.maybe_resume()
        self.when_stopped("Remove this mod?", "The server restarts without it.", "Restart now", job, sure=sure)

    def import_local_mod(self):
        paths = filedialog.askopenfilenames(parent=self.root, title=t("Choose mods or data packs"), filetypes=[("Mods, ZIP", ("*.jar", "*.zip"))])
        if paths:
            self.sort_out(tuple(paths), self.dropped)

    def add_files(self, paths):
        """Check and add JAR files, plus what they need when Modrinth knows them."""
        self.queue_install(("files", tuple(paths)), None)

    def curseforge_site(self, query=""):
        return market.website("mc-mods", query, self.core.SERVER_GAME_VERSION, self.mod_loader)

    def browse_curseforge(self, query=""):
        """The normal browser opens and the Downloads folder is watched."""
        webbrowser.open(self.curseforge_site(query))
        self.watch_downloads()
        self.say("Press Download on the website. New mod files are added by themselves for the next 30 minutes.")

    def watch_downloads(self, links=()):
        """Add new JAR files. Every one that arrives opens the next page that still needs a click."""
        if self.watch:
            self.watch.stop()
        links = list(links)

        def found(path):
            self.add_files([path])
            if links:
                webbrowser.open(links.pop(0))
        self.watch = market.Watch(self.root, (".jar",), found)

    def install_build(self, project, build):
        """A version the host picked. Another Minecraft version can work, so that is asked."""
        game = self.core.SERVER_GAME_VERSION
        if not mod_catalog.fits(build, game, self.mod_loader)[0] and neon.ask(
                self.root, "Made for another Minecraft version", f"This version is for Minecraft {', '.join(build.games[-3:])}. Your server runs {game}. It will probably not start with it. "
                "If so, turn the mod off under Installed.", ("Try it anyway", "Cancel"), kind="danger") != 0:
            return
        self.install_project(dataclasses.replace(project, extra=build))

    def install_project(self, project, sure=False):
        if self.install_states.get((project.provider, project.id)) not in ("wait", "busy"):
            self.queue_install((project.provider, project.id), project, sure)

    def open_pages(self, links):
        links = [link for link in links if link.startswith("https://www.curseforge.com/")][:20]
        if links:
            self.watch_downloads(links[1:])
            webbrowser.open(links[0])
            self.say("Press Download on the page in your browser. The launcher does the rest.")

    def queue_install(self, key, project, sure=False):
        def job():
            self.install_queue.append((key, project))
            self.install_states[key] = "wait"
            self.render_mods()
            self.next_install()
        self.when_stopped("Add mods now?", "The server saves the world, installs the mod and starts again.", "Restart and install", job, sure=sure)

    def next_install(self):
        if self.installing_mods or not self.install_queue:
            return
        key, project = self.install_queue.pop(0)
        self.installing_mods = True
        self.install_states[key] = "busy"
        self.render_mods()
        folder, game, loader = self.folder, self.core.SERVER_GAME_VERSION, self.mod_loader
        tell = lambda text: self._post_ui(lambda: self.say(text))

        def work():
            blocked = None
            try:
                if project is None:
                    names, players = self.add_local_files(key[1], folder, tell)
                    text = t("Added {}").format(", ".join(names)) if names else ""
                    if players:
                        text = "\n".join(filter(None, (t(text), t(f"Left out, because only players need it: {', '.join(players)}"))))
                else:
                    tell(f"Getting {project.title}")
                    try:
                        files = mod_catalog.resolve(project.provider, project.id, game, loader, hosting.load_key(), project.extra)
                    except mod_catalog.Restricted as exc:
                        files, blocked = exc.files, exc
                    names = self.install_mod_files(files, folder, tell)
                    if not blocked:
                        self.remember_mod(project, files)
                    extra = len(files) - 1
                    text = f"{project.title} is installed" + (f", plus {extra} it needs." if extra > 0 else ".")
                self._post_ui(lambda: self.installed(key, text, blocked))
            except Exception as exc:
                self._post_ui(lambda message=trust.explain(exc): self.installed(key, message, None, False))
        threading.Thread(target=work, daemon=True).start()

    def installed(self, key, text, blocked=None, good=True):
        self.installing_mods = False
        self.install_states.pop(key, None)
        self.refresh_mods()
        if blocked and key in self.phone_installs:  # Nobody sits in front of this screen.
            self.say(f"The authors only allow downloads from the website: {', '.join(blocked.names)}.", neon.RED, "Open the page", lambda: self.open_pages(blocked.links), 60)
        elif blocked:
            self.resume = False
            if neon.ask(self.root, "One more click on CurseForge", f"The authors only allow downloads from the website: {', '.join(blocked.names)}.\n\n"
                        "Press Download on the page that opens. The launcher adds the file by itself.", ("Open the page", "Cancel")) == 0:
                self.open_pages(blocked.links)
        else:
            self.say(text, neon.LIME if good else neon.RED)
        from_phone = key in self.phone_installs
        self.phone_installs.discard(key)
        self.next_install()
        if good and not blocked or from_phone:
            self.maybe_resume()

    # Friends

    def _page_friends(self, page):
        page = neon.scroller(page)
        page.grid_columnconfigure(0, weight=1)
        neon.words(page, "Friends on your Wi-Fi", 24, bold=True).grid(row=0, column=0, sticky="w", padx=8)
        self.friend_rows = neon.Rows(page, on_button=self.join_pressed, on_open=self.join_pressed, height=68)
        self.friend_rows.configure(height=round((68 * (1 + len(self.lan)) + 2) * neon.scale_of(self.root)))
        self.friend_rows.grid(row=1, column=0, sticky="ew", pady=(8, 18))
        neon.words(page, "Friends anywhere", 24, bold=True).grid(row=2, column=0, sticky="w", padx=8)
        neon.words(page, "Playit is a free service that gives your PC a public address. You do this once.", 14, neon.TEXT_SOFT, fit=True).grid(
            row=3, column=0, sticky="ew", padx=8, pady=(2, 10))
        self.tunnel_text = tk.StringVar()
        steps = [("Install Playit and link it to your free account.", [("Get Playit", self.get_playit)]),
                 (None, [("Copy target", self.copy_target), ("Open tunnels", lambda: webbrowser.open("https://playit.gg/account/tunnels"))])]
        for number, (text, buttons) in enumerate(steps, 1):
            card = neon.Panel(page, neon.CARD)
            card.grid(row=3 + number, column=0, sticky="ew", padx=4, pady=4)
            neon.words(card, str(number), 30, neon.MAGENTA, True).pack(side="left", padx=(20, 14), pady=14)
            for name, command in reversed(buttons):
                neon.push(card, name, command, "secondary", 108).pack(side="right", padx=(0, 12))
            neon.words(card, text or "", 14, fit=True, var=None if text else self.tunnel_text).pack(side="left", fill="x", expand=True, padx=(0, 10), pady=12)
        self.port_card = tk.Frame(page, bg=neon.BG)
        self.port_card.grid(row=6, column=0, sticky="ew")
        self.port_shown = None
        line = tk.Frame(page, bg=neon.BG)
        line.grid(row=7, column=0, sticky="ew", padx=4, pady=(10, 4))
        self.address_entry = neon.field(line, hint="Paste the public address here", size=16, height=46)
        self.address_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        if self.playit_address_var.get():
            self.address_entry.insert(0, self.playit_address_var.get())
        self.address_entry.bind("<Return>", lambda event: self.save_address())
        neon.push(line, "Save", self.save_address, "primary", 90, 46).pack(side="left", padx=(0, 8))
        neon.push(line, "Copy invitation", self.copy_invitation, "pink", 130, 46).pack(side="left")
        neon.LitTile(page, "Start Playit with the server", "Turn this on if Playit does not already start with Windows.", self.auto_start_playit_var, self.switch_playit).grid(
            row=8, column=0, sticky="ew", padx=0, pady=(6, 0))
        if self.core.SERVER_MOD_LOADER in ("fabric", "forge", "neoforge", "quilt"):
            card = neon.Panel(page, neon.CARD)
            card.grid(row=9, column=0, sticky="ew", padx=4, pady=(8, 4))
            neon.push(card, "Make a modpack", self.open_export, "pink", 150).pack(side="right", padx=12)
            neon.words(card, "Your server has mods, so friends need the same ones. One file brings them everything.", 14, fit=True).pack(side="left", fill="x", expand=True, padx=(20, 10), pady=16)

    # Playit has to lead to the port of this server

    def refresh_friends(self):
        self.refresh_join()
        self.look_at_tunnels()

    tunnels = None  # Addresses and ports as Playit names them, None if it does not run
    tunnel_asked, tunnel_shown = 0, 0  # How often Playit was asked, and which answer is shown

    def astray(self):
        """The tunnel that leads past this server, or None."""
        return hosting.tunnel_for(self.active_port or self.get_server_port(), self.playit_address_var.get().strip(), self.tunnels)

    def show_tunnel(self):
        """The port of this server, and whether the tunnel leads there."""
        if "Friends" not in self.built or not self.port_card.winfo_exists():
            return
        port, wrong = self.active_port or self.get_server_port(), self.astray()
        fits = bool(self.tunnels) and any(at == port for _, at in self.tunnels)
        if self.port_shown == (port, wrong, fits):
            return
        self.port_shown = port, wrong, fits
        for child in self.port_card.winfo_children():
            child.destroy()
        card = neon.Panel(self.port_card, neon.mix(neon.CARD, neon.AMBER, .14) if wrong else neon.CARD)
        card.pack(fill="x", padx=4, pady=4)
        neon.push(card, "Change port", self.change_port, "secondary", 116).pack(side="right", padx=(0, 12), pady=14)
        if wrong:
            neon.push(card, f"Use port {wrong[1]}", self.follow_tunnel, "primary", 130).pack(side="right", padx=(0, 8), pady=14)
        neon.words(card, f"Your tunnel leads to port {wrong[1]}, but this server uses port {port}. Friends far away can't join like this." if wrong else
                   f"This server uses port {port}, and your tunnel leads there." if fits else f"This server uses port {port}. The tunnel has to lead to the same one.", 14, fit=True).pack(
            side="left", fill="x", expand=True, padx=(20, 10), pady=14)

    def follow_tunnel(self):
        wrong = self.astray()
        if wrong:
            self.set_rule("server-port", str(wrong[1]))

    def look_at_tunnels(self, told=True):
        """Ask Playit in the background. With told=False the server has just started, and somebody who uses Playit should hear about a wrong port."""
        uses, server = bool(self.playit_address_var.get().strip() or self.auto_start_playit_var.get()), self.process
        self.tunnel_asked += 1
        number = self.tunnel_asked

        def work():
            for tries in range(1 if told or not uses else 15):  # Playit may have been started a moment ago as well.
                if tries:
                    time.sleep(2)
                found = hosting.playit_tunnels()
                if found or self._closing or self.process is not server:
                    break

            def show():
                if number >= self.tunnel_shown:  # A slow answer never replaces a newer one.
                    self.tunnel_shown, self.tunnels = number, found
                    self.show_tunnel()
                if told or not found or self.process is not server or server is None:
                    return
                wrong, port = self.astray(), self.active_port
                if wrong and uses:
                    self.say(f"Your tunnel leads to port {wrong[1]}, but this server uses port {port}. Friends far away can't join like this.", neon.AMBER,
                             f"Use port {wrong[1]}", self.follow_tunnel, seconds=20)
                fitting = [address for address, at in found if at == port and ":" not in address]
                if len(fitting) == 1:
                    self.offer_address(fitting[0])
            self._post_ui(show)
        threading.Thread(target=work, daemon=True).start()

    def open_export(self):
        self.go("Mods")
        self.mod_nav.pick("Modpack")

    def copy_target(self):
        self.copy(f"127.0.0.1:{self.active_port or self.get_server_port()}")

    def save_address(self):
        self.set_address(self.address_entry.get())

    def set_address(self, text):
        address = re.sub(r"^\w+://", "", text.strip()).rstrip("/")
        if address and not re.fullmatch(r"[\w.-]+(:\d{1,5})?", address):
            self.say("That does not look like an address. It is something like name.playit.gg.", neon.RED)
            return
        self.playit_address_var.set(address)
        self.persist_config()
        self.refresh_join()
        self.say("Saved. Send it to your friends." if address else "Address removed.", neon.LIME)

    def copy_invitation(self):
        address = self.playit_address_var.get().strip()
        if not address:
            self.say("Save your public address first.", neon.AMBER)
            return
        self.copy(self.invitation(address), "Copied a message with the address and version.")

    def invitation(self, address, say=t):
        kind = self.core.SERVER_MOD_LOADER
        return (say(f"Join my Minecraft server: {address}") + f"\nMinecraft {self.core.SERVER_GAME_VERSION}" + (f", {self.core.LOADER_NAMES.get(kind, kind)}" if kind != "vanilla" else "") +
                (f"\n{self.pack_name()}\n{follow.page(self.followed)}".rstrip() if self.followed else ""))

    def get_playit(self):
        if not system.MAC:
            webbrowser.open("https://playit.gg/download/windows")
            return
        neon.ask(self.root, "Playit for your Mac", "Playit's own page has no finished download for Macs, but its makers publish one on GitHub. Three steps, and you only do this once.", ("Done",), body=self.playit_steps)
        path = hosting.playit_path()
        if path:
            def look():
                trouble = hosting.playit_trouble(path)
                self._post_ui(lambda: self.explain_playit(trouble, path) if trouble else self.say("Playit is installed. Next, press Open tunnels.", neon.LIME, seconds=8))
            threading.Thread(target=look, daemon=True).start()

    def playit_steps(self, card):
        """What to press on a Mac. The browser loads the file, so macOS checks it like any other download."""
        def load():
            threading.Thread(target=lambda: webbrowser.open(hosting.playit_download()), daemon=True).start()

        def settings():
            subprocess.Popen(["open", "x-apple.systempreferences:com.apple.preference.security?Security"])
        allow = int(platform.mac_ver()[0].split(".")[0] or 15) >= 15
        steps = [("Download the installer. It ends in .pkg and lands in your Downloads folder.", "Download", load),
                 ("Open it. macOS stops it, because Apple has not checked Playit. Close the message, open Privacy & Security, scroll down and press Open Anyway.", "Privacy & Security", settings) if allow else
                 ("Hold the Control key, click the file, choose Open and then Open again. macOS asks because Apple has not checked Playit.", None, None),
                 ("Follow the installer. Then Playit opens and shows you a link. Sign in there with your free account.", None, None)]
        for number, (text, name, command) in enumerate(steps, 1):
            line = tk.Frame(card, bg=neon.CARD)
            line.pack(fill="x", padx=12, pady=(12, 0))
            neon.words(line, str(number), 26, neon.MAGENTA, True).pack(side="left", anchor="n", padx=(0, 14))
            side = tk.Frame(line, bg=neon.CARD)
            side.pack(side="left", fill="x", expand=True)
            label = neon.words(side, text, 14, wrap=390)
            label.configure(justify="left")
            label.pack(anchor="w")
            if name:
                neon.push(side, name, command, "primary" if number == 1 else "secondary", 150).pack(anchor="w", pady=(8, 0))

    def switch_playit(self):
        if self.auto_start_playit_var.get():
            path = self.playit_path_var.get().strip()
            if not Path(path).is_file():
                path = hosting.playit_path() or system.WINDOWS and filedialog.askopenfilename(parent=self.root, title=t("Where is playit.exe?"), filetypes=[("Playit", "*.exe")])
            if not path:
                self.auto_start_playit_var.set(False)
                self.say("Install Playit first.", neon.AMBER, "Get Playit", self.get_playit)
                return
            self.playit_path_var.set(path)
        self.persist_config()

    # Launcher

    def _page_launcher(self, page):
        page = neon.scroller(page)
        page.grid_columnconfigure(0, weight=1)
        neon.words(page, "Colors", 24, bold=True).grid(row=0, column=0, sticky="w", padx=8)
        neon.LanguageCard(page, self.recolor).grid(row=6, column=0, sticky="ew", pady=(20, 0))
        studio.ColorCards(page, self.recolor).grid(row=1, column=0, sticky="ew", pady=(8, 18))
        total = self.memory[0]
        neon.LiquidSlider(page, "Memory for Minecraft", f"This PC has {total} GB. Leave some for Windows and your own game.", self.max_ram_var, 1, max(2, total - 2),
                          self.save_memory, unit=" GB").grid(row=2, column=0, sticky="ew", padx=2)
        neon.LitTile(page, "Fix start problems by itself", "Turns off mods that cannot run on a server, installs what is missing and tries again. Nothing is deleted.", self.auto_repair_var,
                     self.persist_config).grid(row=8, column=0, sticky="ew", pady=(4, 0))
        neon.words(page, "Start command", 16, bold=True).grid(row=3, column=0, sticky="w", padx=10, pady=(20, 0))
        neon.words(page, "Only change this if you know Java options.", 12, neon.MUTED).grid(row=4, column=0, sticky="w", padx=10, pady=(2, 6))
        line = tk.Frame(page, bg=neon.BG)
        line.grid(row=5, column=0, sticky="ew", padx=8)
        entry = neon.field(line, self.start_command_var)
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        neon.push(line, "Save", lambda: self.persist_config() and self.say("Saved", neon.LIME), "secondary", 80, 40).pack(side="left")
        line = tk.Frame(page, bg=neon.BG)
        line.grid(row=7, column=0, sticky="w", padx=8, pady=(20, 10))
        neon.push(line, "CurseForge key", self.curseforge_key, "secondary", 130).pack(side="left", padx=(0, 8))
        neon.push(line, "Open server folder", self.choose_server_dir, "secondary", 150).pack(side="left", padx=(0, 8))
        neon.push(line, "Force stop server", self.kill_server, "danger", 150).pack(side="left", padx=(0, 8))
        neon.push(line, f"Version {version.VERSION}", self.open_updates, "quiet", 130).pack(side="left")

    # Updates

    def post(self, callback):
        self._post_ui(callback)

    def finish_update(self, file):
        def job():
            if self.backing_up or self.installing_mods:
                self.update_waits()
                return
            try:  # The new console waits until this one has closed.
                update.replace(file, "--updated", *(["--start"] if self.was_on else []))
            except (OSError, ValueError) as error:
                self.update_failed(error)
                return
            self.on_close()
        self.update_note("The new version is downloaded.")
        self.when_stopped("Install the new version?", "The server saves the world, stops and starts again with the new version. That takes a moment.", "Update now", job, self.update_waits, sure=self.update_sure)

    def save_memory(self):
        if int(self.min_ram_var.get()) > int(self.max_ram_var.get()):
            self.min_ram_var.set(self.max_ram_var.get())
        if not self.persist_config():
            return ""
        self.waits = self.waits or self.process is not None
        self.say("Saved" if self.process is None else "Saved. The server uses it after a restart.", None, None if self.process is None else "Restart now", self.restart_server)
        return "saved" if self.process is None else "restart"

    def curseforge_key(self):
        if not hosting.load_key():
            market.sign_in(self.root, self.say)
        elif neon.ask(self.root, "CurseForge is connected", "Your key is saved encrypted for this Windows account.", ("Keep it", "Forget the key")) == 1:
            hosting.save_key("")
            self.say("The key is forgotten.")


class Builds:
    """What the shop needs to know about the versions of a mod."""

    def __init__(self, app):
        self.app, self.game, self.loader = app, app.core.SERVER_GAME_VERSION, app.mod_loader

    def load(self, project):
        chosen = tuple("" if self.app.mod_memory[name].startswith("Any") else self.app.mod_memory[name] for name in ("game", "kind"))
        wanted = [(self.game, loader) for loader in mod_catalog.family(self.loader, self.game)] + [chosen, ("", "")]
        return mod_catalog.builds(project.provider, project.id, wanted, hosting.load_key())

    def suits(self, build):
        return all(mod_catalog.fits(build, self.game, self.loader))

    def order(self, build):
        memory = self.app.mod_memory
        return not self.suits(build), not (memory["game"] in build.games or memory["game"].startswith("Any")) or not (memory["kind"] in build.loaders or memory["kind"].startswith("Any"))

    def look(self, project, build):
        folder, state = self.app.core.get_mods_dir(self.app.folder), self.app.install_states.get((project.provider, project.id))
        if (folder / build.file).is_file() or (folder / (build.file + ".disabled")).is_file():
            return dict(badge="Installed", color=neon.LIME)
        if state in ("wait", "busy"):
            return {}
        game, loader = mod_catalog.fits(build, self.game, self.loader)
        if not loader:
            return dict(badge="Other loader", color=neon.MUTED)
        return dict(button="Install") if game else dict(button="Try it", kind="secondary", badge="Other Minecraft version", color=neon.AMBER)

    def install(self, project, build):
        self.app.install_build(project, build)

    def explain(self, build):
        if not mod_catalog.fits(build, self.game, self.loader)[1]:
            self.app.say(f"This version is made for {', '.join(build.loaders)}. Your server runs {self.loader} and cannot load it.", neon.AMBER)
