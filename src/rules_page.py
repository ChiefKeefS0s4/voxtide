"""The Rules page: handy settings, every game rule, and all of server.properties."""
import re
import threading
import tkinter as tk

import gamerules
import neon
import trust
import worlds
from lang import t

GAME_MODES = ["Survival", "Creative", "Adventure", "Spectator"]
DIFFICULTIES = ["Peaceful", "Easy", "Normal", "Hard"]
# Key, title, note, default
SWITCHES = {
    "Play": [("pvp", "Player fights", "Players can hurt each other.", True),
             ("hardcore", "Hardcore", "One life. Dead players can only watch.", False),
             ("allow-flight", "Allow flying", "Turn on if mods or jetpacks get players kicked.", False),
             ("force-gamemode", "Reset game mode", "Everyone gets the default mode when they join.", False)],
    "World": [("spawn-monsters", "Monsters", "Zombies, creepers and friends appear.", True),
              ("spawn-animals", "Animals", "Cows, sheep and pigs appear.", True),
              ("spawn-npcs", "Villagers", "Villages have people in them.", True),
              ("allow-nether", "Nether", "Portals to the Nether work.", True),
              ("enable-command-block", "Command blocks", "Needed by many adventure maps.", False)],
    "Access": [("white-list", "Invite only", "Only players you allow can join.", False),
               ("online-mode", "Check accounts", "Only real Minecraft accounts can join. Keep this on.", True),
               ("hide-online-players", "Hide who is online", "The server list shows no names.", False),
               ("enable-status", "Show in server list", "Friends see the server as online.", True)],
}
# Key, title, note, default, slider range, allowed range
NUMBERS = {
    "Play": [("max-players", "Player limit", "How many can be online at once.", 20, (1, 60), (1, 10000)),
             ("spawn-protection", "Protected spawn", "Blocks around the spawn that only operators can change. 0 turns it off.", 16, (0, 64), (0, 10000)),
             ("player-idle-timeout", "Kick when away", "Minutes without moving. 0 never kicks.", 0, (0, 60), (0, 100000))],
    "World": [("view-distance", "View distance", "Chunks players can see. Lower it if the server lags.", 10, (2, 32), (2, 32)),
              ("simulation-distance", "Active distance", "Chunks where mobs move and crops grow.", 10, (2, 32), (2, 32))],
}
LIVE = {"white-list": lambda v: "whitelist " + ("on" if v == "true" else "off"), "difficulty": lambda v: "difficulty " + v,
        "gamemode": lambda v: "defaultgamemode " + v}
WRITTEN = "level-name", "level-seed"  # Words of the user. Outside ASCII they are written the way every Minecraft reads them.
CHOICES = {"gamemode": GAME_MODES, "difficulty": DIFFICULTIES}
CHOOSERS = (("gamemode", "Game mode", GAME_MODES, "survival"), ("difficulty", "Difficulty", DIFFICULTIES, "easy"))
UNCHECKED = ("Let unchecked accounts in?", "Anyone could join under any name, including yours. Operators are not safe either. Only do this for a server on your own network.", "Turn off checks", "Keep checking")
# Settings that newer versions keep as game rules.
MOVED = {"pvp": "minecraft:pvp", "spawn-monsters": "minecraft:spawn_monsters", "allow-nether": "minecraft:allow_entering_nether_using_portals",
         "enable-command-block": "minecraft:command_blocks_work"}
SET = re.compile(r"\]: (?:\[[^\]]*: )?Game ?rule (\S+) is now set to: (\S+?)\]?\s*$", re.I)


class RulesPage:
    rule_texts = None, {}  # Language, then names and explanations of the game rules
    rule_shown = {}  # The variables behind the switches on the page

    def chosen(self, key, choices, default):
        now = self.rule(key, default).capitalize()
        now = choices[int(now)] if now.isdigit() and int(now) < len(choices) else now  # Old versions use numbers.
        return now if now in choices else default.capitalize()

    def rule(self, key, default):
        moved = MOVED.get(key)
        value = self.game_rules().get(moved) if moved else None
        value = (value or self.read_property_value(key, str(default))).strip()
        return value.lower() == "true" if isinstance(default, bool) else value

    def world_folder(self):
        return self.folder / self.world_name()

    def _page_rules(self, page):
        self.read_rules = None
        self.port_text = tk.StringVar(value=f"Port {self.get_server_port()}")
        nav = neon.LiquidNav(page, ["Play", "World", "Access", "Game rules", "Everything"], command=self.show_rules, size=15)
        nav.pack(anchor="w", pady=(0, 12))
        self.rule_stage, self.rules_made = neon.Stage(page, make=self.make_rules), set()
        self.rule_stage.pack(fill="both", expand=True)
        for name in ("Play", "World", "Access"):
            self.rule_stage.add(name)
        self._game_rules(self.rule_stage.add("Game rules"))
        last = self.rule_stage.add("Everything")
        last.grid_columnconfigure(0, weight=1)
        last.grid_rowconfigure(1, weight=1)
        self.rule_filter = neon.field(last, hint="Find any setting", size=15, height=44)
        self.rule_filter.grid(row=0, column=0, sticky="ew", padx=4, pady=(0, 10))
        self.rule_filter.bind("<KeyRelease>", lambda event: self.list_rules())
        self.rule_rows = neon.Rows(last, on_button=self.edit_rule, on_toggle=self.flip_rule, on_step=self.step_rule, on_value=self.edit_rule, on_open=self.open_rule, height=62, raw=True,
                                   empty="Start the server once. Minecraft then writes all its settings here.")
        self.rule_rows.grid(row=1, column=0, sticky="nsew")
        self.show_rules("Play")

    def make_rules(self, name):
        if name in SWITCHES and name not in self.rules_made:
            self.rules_made.add(name)
            self._rules(neon.scroller(self.rule_stage.pages[name]), name)

    def show_rules(self, name):
        self.make_rules(name)
        if name == "Everything":
            self.list_rules()
        elif name == "Game rules":
            self.read_rules = None
            self.need_rule_texts()
            self.list_game_rules()
        self.rule_stage.show(name)

    def exists(self, key):
        """Settings that this Minecraft version no longer has would do nothing."""
        if MOVED.get(key) in self.game_rules():
            return True
        keys = {record["key"] for record in self.core.load_server_properties(self.server_properties_path()) if record["type"] == "prop"}
        return key in keys or len(keys) < 20  # Minecraft completes the file at its first start.

    def _rules(self, page, name):
        page.grid_columnconfigure((0, 1), weight=1, uniform="r")
        row = 0
        if name == "Play":
            for key, title, choices, default in CHOOSERS:
                line = tk.Frame(page, bg=neon.BG)
                line.grid(row=row, column=0, columnspan=2, sticky="ew", padx=8, pady=(4, 10))
                neon.words(line, title, 16, bold=True).pack(side="left")
                nav = neon.LiquidNav(line, choices, lambda value, key=key: self.set_rule(key, value.lower()), start=self.chosen(key, choices, default))
                nav.pack(side="right")
                self.rule_shown = {**self.rule_shown, key: nav.variable}
                row += 1
        switches = [rule for rule in SWITCHES[name] if self.exists(rule[0])]
        for index, (key, title, note, default) in enumerate(switches):
            variable = tk.BooleanVar(value=self.rule(key, default))
            self.rule_shown = {**self.rule_shown, key: variable}
            neon.LitTile(page, title, note, variable, lambda key=key, variable=variable: self.set_switch(key, variable)).grid(
                row=row + index // 2, column=index % 2, sticky="ew", padx=2, pady=1)
        row += (len(switches) + 1) // 2
        for key, title, note, default, (low, high), limits in NUMBERS.get(name, ()):
            if not self.exists(key):
                continue
            variable = tk.StringVar(value=self.rule(key, default))
            self.rule_shown = {**self.rule_shown, key: variable}
            neon.LiquidSlider(page, title, note, variable, low, high, lambda key=key, variable=variable: self.set_rule(key, variable.get()), limits).grid(
                row=row, column=0, columnspan=2, sticky="ew", padx=2, pady=(12, 0))
            row += 1
        if name == "Access":
            line = tk.Frame(page, bg=neon.BG)
            line.grid(row=row, column=0, columnspan=2, sticky="ew", padx=10, pady=(16, 0))
            neon.words(line, var=self.port_text, size=16, bold=True).pack(side="left")
            neon.push(line, "Change port", self.change_port, "secondary", 110).pack(side="right")

    def set_switch(self, key, variable):
        on = variable.get()
        if key == "online-mode" and not on and neon.ask(self.root, *UNCHECKED[:2], UNCHECKED[2:], kind="danger") != 0:
            variable.set(True)
            return
        self.turn(key, on)

    def turn(self, key, on):
        if key == "white-list":
            self.update_property_value("enforce-whitelist", str(on).lower())
            self.keep_rule("enforce-whitelist", str(on).lower())
        return self.set_rule(key, str(on).lower())

    def keep_rule(self, key, value):
        if self.process is not None:
            self.kept_rules[key] = value  # Minecraft can rewrite the file while it runs, so this is written again after it stops.

    def set_rule(self, key, value):
        """Returns when it counts: now, from the next start (saved), after a restart, or nothing if it could not be saved."""
        if MOVED.get(key) in self.game_rules():
            return self.set_game_rule(MOVED[key], value)
        if key in WRITTEN:
            value = self.core.encode_motd_value(value)
        try:
            self.update_property_value(key, value)
        except OSError as exc:
            self.say(trust.explain(exc, "server.properties"), neon.RED)
            return ""
        self.keep_rule(key, value)
        if key == "server-port":
            self.show_port()
        if self.process is None:
            self.say("Saved")
            return "saved"
        if self.ready and key in LIVE:
            self.dispatch_server_command(LIVE[key](value), "Changed. It already counts.")
            return "now"
        self.waits = True
        self.say("Saved. The server uses it after a restart.", None, "Restart now", self.restart_server)
        return "restart"

    @staticmethod
    def rule_name(key):
        """The name used on the other tabs, or the key made readable."""
        titles = {"gamemode": "Game mode", "difficulty": "Difficulty", "server-port": "Server port", "motd": "Server list"}
        titles.update((rule[0], rule[1]) for group in (*SWITCHES.values(), *NUMBERS.values()) for rule in group)
        return t(titles.get(key, key.replace("-", " ").replace(".", " ").capitalize()))

    def list_rules(self):
        text, rows = self.rule_filter.get().strip().lower(), []
        notes = {rule[0]: rule[2] for group in (*SWITCHES.values(), *NUMBERS.values()) for rule in group}
        for record in self.core.load_server_properties(self.server_properties_path()):
            if record["type"] != "prop":
                continue
            key, value = record["key"], record["value"].strip()
            name = self.rule_name(key)
            if text not in (key + name + value).lower():
                continue
            row = neon.Row(name, t(notes[key]) if key in notes else key, data=key)
            if value in ("true", "false"):
                row.toggle = value == "true"
            elif re.fullmatch(r"-?\d{1,9}", value) and key not in ("server-port", *WRITTEN) and key not in CHOICES:
                row.number = value
            else:
                shown = "••••••" if value and self.secret(key) else self.core.decode_motd_value(value).replace("\n", "  ") if key in ("motd", *WRITTEN) else value
                row.note, row.button, row.kind = re.sub("§.", "", shown) or t("Empty"), "Change", "secondary"
            rows.append(row)
        self.rule_rows.set(rows, keep=True)

    @staticmethod
    def secret(key):
        return "password" in key or "secret" in key

    def open_rule(self, row):
        if row.toggle is not None:
            self.flip_rule(row)
        else:
            self.edit_rule(row)

    def flip_rule(self, row):
        variable = tk.BooleanVar(value=not row.toggle)
        self.set_switch(row.data, variable)
        row.toggle = variable.get()
        self.rule_rows.redraw()

    def step_rule(self, row, way):
        row.number = self.stepped(row.number, way)
        self.rule_rows.redraw()
        self.settle("rule " + row.data, lambda: self.set_rule(row.data, row.number))

    @staticmethod
    def stepped(value, way):
        """Small numbers change by one, large ones by a sensible amount."""
        size = 10 ** max(0, len(value.lstrip("-")) - 2)
        now = int(value)
        return str(max(min(now, 0), now + way * size))

    def settle(self, key, job):
        """Run a job once the clicking stops."""
        self.settling = getattr(self, "settling", {})
        if key in self.settling:
            self.root.after_cancel(self.settling[key])
        self.settling[key] = self.root.after(600, lambda: (self.settling.pop(key), job()))

    def edit_rule(self, row):
        key = row.data
        if key in ("motd", "server-port"):
            self.go("Server list") if key == "motd" else self.change_port()
            return
        now = self.read_property_value(key)
        if key in WRITTEN:
            now = self.core.decode_motd_value(now)
        if key in CHOICES:
            choices = CHOICES[key]
            picked = neon.choose(self.root, row.title, choices, now.capitalize() if now.capitalize() in choices else choices[int(now)] if now in ("0", "1", "2", "3") else choices[0])
            if picked:
                self.set_rule(key, picked.lower())
                self.list_rules()
            return
        answer = neon.ask(self.root, row.title, "", ("Save", "Cancel"), entry=now, secret=self.secret(key))
        if answer and answer[0] == 0:
            value = answer[1].strip()
            if row.number is not None and not re.fullmatch(r"-?\d{1,9}", value):
                self.say("Type a whole number.", neon.RED)
                return
            self.set_rule(key, value)
            self.list_rules()

    def change_port(self):
        answer = neon.ask(self.root, "Server port", "25565 is the normal one. If you use Playit, change the tunnel to match.", ("Save", "Cancel"), entry=str(self.get_server_port()))
        if answer and answer[0] == 0:
            if not answer[1].strip().isdigit() or not 1 <= int(answer[1]) <= 65535:
                self.say("Use a number from 1 to 65535.", neon.RED)
                return
            self.set_rule("server-port", str(int(answer[1])))

    def show_port(self):
        """The port was changed somewhere. Every page that names it says the new one."""
        if "Rules" in self.built:
            self.port_text.set(f"Port {self.get_server_port()}")
            if self.rule_stage.current == "Everything":
                self.list_rules()
        if self.process is None and not self.checking:
            self.overview_note.set(self.idle_note())
        self.refresh_join()
        self.look_at_tunnels()

    # Game rules

    def _game_rules(self, page):
        page.grid_columnconfigure(0, weight=1)
        page.grid_rowconfigure(1, weight=1)
        line = tk.Frame(page, bg=neon.BG)
        line.grid(row=0, column=0, sticky="ew", padx=4, pady=(0, 10))
        self.game_group = "All"

        def pick(name):
            self.game_group = name
            self.list_game_rules(keep=False)
        tabs = ["All", *gamerules.GROUPS] + (["From mods"] if self.core.SERVER_MOD_LOADER != "vanilla" else [])
        neon.LiquidNav(line, tabs, pick, height=42, size=13).pack(side="right")
        self.game_filter = neon.field(line, hint="Find a game rule", size=15, height=42)
        self.game_filter.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.game_filter.bind("<KeyRelease>", lambda event: self.list_game_rules(keep=False))
        self.game_rows = neon.Rows(page, on_toggle=self.flip_game_rule, on_step=self.step_game_rule, on_value=self.type_game_rule,
                                   on_open=lambda row: self.flip_game_rule(row) if row.toggle is not None else self.type_game_rule(row), height=78, raw=True, lines=2,
                                   empty="Start the server once. Mods then list their rules here.")
        self.game_rows.grid(row=1, column=0, sticky="nsew")

    def game_rules(self):
        """All rules with the values that count: from the world, plus what was changed since it was saved."""
        if getattr(self, "read_rules", None) is None:
            self.read_rules = worlds.rules(self.world_folder()) or gamerules.expected(self.core.SERVER_GAME_VERSION)
        return {**self.read_rules, **{name: value for name, value in self.rules_now.items() if name in self.read_rules}, **self.rules_later}

    def need_rule_texts(self):
        """Names and explanations in the chosen language, read in the background."""
        key = neon.lang.NOW
        if self.rule_texts[0] == key:
            return
        self.rule_texts = key, {}
        game, mods = self.core.SERVER_GAME_VERSION, self.core.get_mods_dir(self.folder)

        def work():
            texts = gamerules.of_mods(mods)
            try:
                texts = {**texts, **gamerules.official(game)}
            except Exception:
                self.rule_texts = None, {}  # Without internet the names are readable English. The next visit tries again.
            index = gamerules.index(texts)

            def show():
                self.rule_texts = self.rule_texts[0], index
                self.list_game_rules()
            self._post_ui(show)
        threading.Thread(target=work, daemon=True).start()

    def list_game_rules(self, keep=True):
        if "Rules" not in self.built:
            return
        find, rows = self.game_filter.get().strip().lower(), []
        order = {name: index for index, name in enumerate(gamerules.KNOWN)}
        tabs = {name: index for index, name in enumerate(gamerules.TABS)}
        found = self.game_rules()
        for name in sorted(found, key=lambda name: (tabs[gamerules.group(name)], order.get(gamerules.plain(name), 999), name.lower())):
            title, note = gamerules.describe(name, self.rule_texts[1])
            if self.game_group not in ("All", gamerules.group(name)) or find not in (name + title + note).lower():
                continue
            value, usual = found[name], gamerules.normal(name)
            row = neon.Row(title, note or name.rpartition(":")[2], data=name)
            if value in ("true", "false"):
                row.toggle = value == "true"
            else:
                row.number = value
            if name in self.rules_later:
                row.badge, row.color = "From the next start", neon.AMBER
            elif usual is not None and usual != value:
                row.badge, row.color = "Changed", neon.MAGENTA
            rows.append(row)
        self.game_rows.set(rows, keep)

    def flip_game_rule(self, row):
        self.set_game_rule(row.data, "false" if row.toggle else "true")

    def step_game_rule(self, row, way):
        if re.fullmatch(r"-?\d+", row.number):
            row.number = self.stepped(row.number, way)
            self.game_rows.redraw()
            self.settle(row.data, lambda: self.set_game_rule(row.data, row.number))

    def type_game_rule(self, row):
        usual = gamerules.normal(row.data)
        answer = neon.ask(self.root, row.title, f"Minecraft's own value is {usual}." if usual else "", ("Save", "Cancel"), entry=row.number)
        if answer and answer[0] == 0:
            if not re.fullmatch(r"-?\d{1,10}(\.\d+)?", answer[1].strip()):
                self.say("Type a whole number.", neon.RED)
                return
            self.set_game_rule(row.data, answer[1].strip())

    def set_game_rule(self, name, value):
        """Online it counts at once. Otherwise it waits for the next start."""
        live = self.process is not None and self.ready
        done = not live or self.dispatch_server_command(f"gamerule {name} {value}", "Changed. It already counts.")
        if live and done:
            self.rules_now[name] = value
        elif not live:
            self.rules_later[name] = value
            if (self.read_rules or {}).get(name) == value and self.process is None:
                del self.rules_later[name]
            self.save_note("rules.json", self.rules_later)
            self.say("Saved. It counts from the next start.")
        self.list_game_rules()
        return "now" if live and done else "" if live else "saved"

    def send_rules(self):
        """The rules that waited for the server."""
        waiting, self.rules_later = self.rules_later, {}
        for name, value in waiting.items():
            if self.dispatch_server_command(f"gamerule {name} {value}"):
                self.rules_now[name] = value
        if waiting:
            self.save_note("rules.json", {})
            self.list_game_rules()

    def hear_rules(self, lines):
        """Somebody changed a rule, here or in the game."""
        heard = False
        for line in lines:
            match = SET.search(line) if "rule" in line.lower() else None
            if match:
                name = next((name for name in self.game_rules() if name == match[1] or name == "minecraft:" + match[1]), None)
                if name:
                    heard = heard or self.rules_now.get(name) != match[2]
                    self.rules_now[name] = match[2]
        if heard:
            self.list_game_rules()