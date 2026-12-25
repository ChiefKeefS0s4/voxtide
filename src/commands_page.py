"""The Commands page: what players can type in the game, and the host's own commands."""
import re
import tkinter as tk

import commander
import neon
import players
import trust
import worlds
from lang import t

NAME = re.compile(r"[a-z0-9_-]{2,24}")


class CommandsPage:
    """Mixed into MinecraftLauncherApp. What a command does is written in commander.py."""

    def make_commander(self):
        return commander.Commander(
            self.core.SERVER_GAME_VERSION, self.load_note("commands.json"), self.load_note("players.json"), self.whisper, self.save_note, lambda: list(self.online),
            lambda: [entry["name"] for entry in players.read(self.folder, "op")], lambda name: next((entry.get("uuid") for entry in players.read(self.folder, "seen") if entry["name"].lower() == name.lower()), None),
            self.world_folder, self.asked_in_game, self.refresh_commands)

    def asked_in_game(self, what):
        """An operator typed /restart or /backup."""
        if self.process is not None and self.ready and self._shutdown_process is None:
            if not self.counting:
                self.backup_too = what == "backup"
            self.count_down()

    def _commands(self, page):
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)
        self.commands_on = tk.BooleanVar(value=self.commander.on)
        self.commands_tile = neon.LitTile(page, "Commands for everyone", "Players type them in the chat, such as /home. They work on every server, and nobody has to install anything.", self.commands_on, self.switch_commands)
        self.commands_tile.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        game = self.core.SERVER_GAME_VERSION
        self.command_rows = neon.Rows(page, on_button=self.change_group, on_toggle=self.flip_group, on_extra=self.drop_command, raw=True, height=68, lines=2,
                                      empty="With the switch above, players can go home, visit each other, vote and more." if commander.supported(game) else
                                      f"Commands for everyone need Minecraft 1.13 or newer. Your server runs {game}.")
        self.command_rows.grid(row=1, column=0, sticky="nsew")
        self.refresh_commands()

    def refresh_commands(self):
        if "Players" not in self.built or not hasattr(self, "command_rows") or not self.command_rows.winfo_exists():
            return
        brain, rows = self.commander, []
        for group in commander.GROUPS if brain.on else ():
            taken = [name for name, item in commander.COMMANDS.items() if item.group == group.key and name in brain.taken]
            rows.append(neon.Row(t(group.title), t(group.note), symbol=group.symbol, toggle=brain.has(group.key), button="Change" if group.change else "", kind="secondary",
                                 badge="A mod has it too" if taken else "", color=neon.AMBER if taken else "", data=group))
        for name, text in brain.own().items() if brain.on else ():
            rows.append(neon.Row("/" + name, text.replace("{player}", "<player>"), symbol="terminal" if text.startswith("/") else "message", button="Change", kind="secondary", extra="trash-2",
                                 color=neon.MAGENTA, data=name))
        self.command_rows.set(rows, keep=True)
        if self.commands_on.get() != brain.on:
            self.commands_on.set(brain.on)
        if brain.on:
            self.own_button.pack(side="right")
        else:
            self.own_button.pack_forget()

    def commands_changed(self, now):
        """Tell the host when it counts."""
        self.refresh_commands()
        if self.process is not None and not now:
            self.say("Saved. It counts from the next start.", neon.AMBER, "Restart", self.restart_server)

    def switch_commands(self):
        on = self.commands_on.get()
        if on and not commander.supported(self.core.SERVER_GAME_VERSION):
            self.commands_on.set(False)
            self.say(f"Commands for everyone need Minecraft 1.13 or newer. Your server runs {self.core.SERVER_GAME_VERSION}.", neon.AMBER, seconds=8)
            return
        self.commands_changed(self.commander.change(on=on))
        if on and self.process is None:
            self.say("They are there from the next start. Type /menu in the game to see them all.", neon.LIME)

    def flip_group(self, row):
        off = [name for name in self.commander.settings.get("off", []) if name != row.data.key]
        self.commands_changed(self.commander.change(off=off + [row.data.key] if row.toggle else off))

    def change_group(self, row):
        if isinstance(row.data, str):
            self.edit_own(row.data)
            return
        brain = self.commander
        if row.data.change == "homes":
            answer = neon.ask(self.root, "Homes", "How many places may every player save?", ("Save", "Cancel"), entry=str(brain.settings.get("homes", commander.HOMES)))
            if answer and answer[0] == 0:
                if not re.fullmatch(r"[1-9]\d?", answer[1].strip()):
                    self.say("Type a number from 1 to 99.", neon.RED)
                else:
                    self.commands_changed(brain.change(homes=int(answer[1])))
        elif row.data.change == "gifts":
            answer = neon.ask(self.root, "Daily gift", "One gift for each day in a row, with commas between them. After the last one, that one is given every day. Use the English names.",
                              ("Save", "Cancel"), entry=", ".join(brain.settings.get("gifts") or commander.GIFTS))
            if answer and answer[0] == 0:
                try:
                    self.commands_changed(brain.change(gifts=commander.gifts(answer[1])))
                except ValueError as exc:
                    self.say(str(exc), neon.RED, seconds=8)
        else:
            answer = neon.ask(self.root, "Welcome", "Your line below the greeting. Leave it empty for the greeting alone.", ("Save", "Cancel"), entry=brain.settings.get("welcome", ""))
            if answer and answer[0] == 0:
                self.commands_changed(brain.change(welcome=answer[1].strip()[:120]))

    # The host's own

    def add_own(self):
        answer = neon.ask(self.root, "Your own command", "What should players type? One word, such as discord or rules.", ("Next", "Cancel"), entry="")
        name = answer[1].strip().lstrip("/").lower() if answer and answer[0] == 0 else ""
        if not name:
            return
        if not NAME.fullmatch(name):
            self.say("A command is one word of 2 to 24 small letters, numbers and dashes.", neon.RED)
        elif name in commander.COMMANDS or name == "voxtide":
            self.say(f"/{name} already exists here. Choose another word.", neon.RED)
        else:
            self.edit_own(name)

    def edit_own(self, name):
        own = self.commander.own()
        answer = neon.ask(self.root, "/" + name, "Write the text the player gets, with links if you like. Or start with / and write a server command. ; separates several, and <player> stands for whoever typed it.",
                          ("Save", "Cancel"), entry=own.get(name, "").replace("{player}", "<player>"))
        text = answer[1].strip().replace("<player>", "{player}") if answer and answer[0] == 0 else ""
        if text:
            self.commands_changed(self.commander.change(own=dict(own, **{name: text})))

    def drop_command(self, row):
        self.commands_changed(self.commander.change(own={name: text for name, text in self.commander.own().items() if name != row.data}))

    # In the running server

    def whisper(self, command):
        """Type into the server without showing it. These lines are not the host's."""
        try:
            with self._stdin_lock:
                self.process.stdin.write(command + "\n")
                self.process.stdin.flush()
        except (AttributeError, OSError, ValueError):
            pass  # It is stopping.

    def with_commands(self, command, server):
        """The start command and its surroundings, with the helper for the commands."""
        brain = self.commander
        if "on" not in brain.settings and commander.supported(self.core.SERVER_GAME_VERSION) and not self.world_folder().is_dir():
            brain.change(on=True)  # A brand new server has them from its first day.
        option = brain.prepare(server, self.core.DESIGN_DIR / "server" / commander.JAR)
        if not option:
            return command, None
        if re.split(r"[\\/]", command[0])[-1].lower() in ("java", "java.exe", "javaw.exe"):
            return [command[0], option, *command[1:]], None
        return command, option  # A script starts Java, which then finds the option in its surroundings.

    def meet(self, before):
        """Players came or left."""
        for name in set(self.online) - before:
            new = name.lower() not in self.known and not self.commander.before(name)
            self.known.add(name.lower())
            self.commander.came(name, new)
        for name in before - set(self.online):
            self.commander.left(name)

    def tell_commands(self):
        """Once, for servers that are older than this feature."""
        brain = self.commander
        if self._closing or self.process is not None or "on" in brain.settings or brain.settings.get("told") or not commander.supported(self.core.SERVER_GAME_VERSION) or not self.world_folder().is_dir():
            return
        brain.settings["told"] = True
        self.save_note("commands.json", brain.settings)
        self.say("New: players can type /home, /spawn, /vote and more. Nobody has to install anything.", neon.LIME, "Have a look", self.open_commands, seconds=12)

    def open_commands(self):
        self.go("Players")
        self.player_nav.pick("Commands")