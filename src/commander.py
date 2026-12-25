"""What players can type in the game: /home, /spawn, /vote and more, on every server from Minecraft 1.13 and without a mod.

A small helper inside the server (see the folder helper) adds the names to Minecraft's list of commands and reports who used
one. Everything else happens here, with commands that Minecraft has anyway. Nothing in this file knows about windows.
"""
import json
import random
import re
import secrets
import shutil
import time
from datetime import date, timedelta
from pathlib import Path
from typing import NamedTuple

import worlds
from lang import t

FIRST = (1, 13)  # Older versions have no such list of commands.
JAR, STATE = "voxtide-commands.jar", "commands.txt"
MARK = "\x01voxtide\t"
PLAYER = re.compile(r"[\w.\-*]{1,20}")
ANSWER = re.compile(r"\]: (?P<who>[^<\r\n]{1,80}?) has the following entity data: (?P<data>.+?)\s*$")
NOTHING = re.compile(r"\]: Found no elements matching LastDeathLocation\s*$")
NOBODY = re.compile(r"\]: No entity was found\s*$")
DECIMAL = re.compile(r"-?\d+(?:\.\d+)?(?:E-?\d+)?", re.I)
ITEM = re.compile(r"(?:[a-z0-9_.-]+:)?[a-z0-9_./-]+(?: [1-9]\d{0,3})?")
LINK = re.compile(r"(https?://\S+)")
WORLD = "minecraft:overworld"
OLD_WORLDS = {"0": WORLD, "-1": "minecraft:the_nether", "1": "minecraft:the_end"}
GIFTS = ["bread 8", "iron_ingot 6", "golden_carrot 8", "emerald 8", "diamond 2", "golden_apple 2", "diamond 5"]
VOTES = {"day": ("Make it day?", "time set day"), "night": ("Make it night?", "time set night"), "sun": ("Clear the sky?", "weather clear"),
         "rain": ("Let it rain?", "weather rain"), "storm": ("Bring a thunderstorm?", "weather thunder")}
HOMES = 3


class Group(NamedTuple):
    key: str
    title: str
    note: str
    symbol: str
    change: str = ""  # What the host can set


class Command(NamedTuple):
    group: str
    note: str  # For /menu, so written for players
    word: str = ""  # What may follow
    source: str = ""  # Where suggestions for it come from
    host: bool = False  # Only for operators


GROUPS = [
    Group("homes", "Homes", "/sethome saves a place, /home brings the player back to it.", "house", "homes"),
    Group("spawn", "Spawn", "/spawn leads to the start of the world. Operators can move it with /setspawn.", "compass"),
    Group("warps", "Warps", "/warp leads to places for everyone. Operators add them with /setwarp.", "map-pin"),
    Group("visits", "Visits", "/tpa asks another player: may I come over?", "users"),
    Group("back", "Way back", "/back leads to where the player died or came from.", "undo-2"),
    Group("gift", "Daily gift", "/daily has a gift every day. It gets better day after day.", "gift", "gifts"),
    Group("votes", "Votes", "/vote lets everyone decide on day, night and weather.", "vote"),
    Group("fun", "Fun", "/hug, /dice, /firework, and /here to say where you are.", "sparkles"),
    Group("time", "Playing time", "/playtime shows the hours of a player and the top three.", "clock"),
    Group("welcome", "Welcome", "A greeting on the screen for everyone who joins. New players are introduced.", "heart", "welcome"),
    Group("host", "For operators", "/restart, /backup and /broadcast work right in the game.", "wrench"),
]
COMMANDS = {
    "home": Command("homes", "Back to a place of yours", "name", "homes"),
    "sethome": Command("homes", "Save the place where you stand", "name", "homes"),
    "delhome": Command("homes", "Forget one of your places", "name", "homes"),
    "spawn": Command("spawn", "To the start of the world"),
    "setspawn": Command("spawn", "Let /spawn lead here", host=True),
    "warp": Command("warps", "To a place for everyone", "name", "warps"),
    "setwarp": Command("warps", "Make this a place for everyone", "name", "warps", True),
    "delwarp": Command("warps", "Remove a place for everyone", "name", "warps", True),
    "tpa": Command("visits", "Ask a player whether you may come over", "player", "players"),
    "tpaccept": Command("visits", "Let the player come", "player", "guests"),
    "tpdeny": Command("visits", "Say no to the player", "player", "guests"),
    "back": Command("back", "To where you died or came from"),
    "daily": Command("gift", "Your gift of the day"),
    "vote": Command("votes", "Let everyone decide on day, night or weather", "choice", "votes"),
    "hug": Command("fun", "Hug somebody", "player", "players"),
    "dice": Command("fun", "Roll the dice", "sides", "dice"),
    "firework": Command("fun", "Light a firework"),
    "here": Command("fun", "Tell everyone where you are"),
    "playtime": Command("time", "How long you have played", "player", "players"),
    "restart": Command("host", "Warn everyone and restart in a minute", host=True),
    "backup": Command("host", "Restart in a minute and back up the world", host=True),
    "broadcast": Command("host", "A big title for everyone", "text", "", True),
    "menu": Command("", "Everything you can do here"),
}


def supported(game):
    """Unknown versions count as new ones."""
    return (worlds.number(game) or (99,)) >= FIRST


def gifts(text):
    """The host's list, checked. Raises an explanation if an entry makes no sense."""
    items = [re.sub(r"\s+", " ", item.strip().lower()) for item in text.split(",") if item.strip()]
    for item in items:
        if not ITEM.fullmatch(item):
            raise ValueError(f"{item} is not a gift. Write the English name of the item and how many, such as bread 8.")
    if not items:
        raise ValueError("Write at least one gift, such as bread 8.")
    return items


class Commander:
    """send types into the server, keep saves a note, online and hosts name players, account knows their numbers, level finds the world's folder."""

    def __init__(self, game, settings, data, send, keep, online, hosts, account, level, act, changed=lambda: None, clock=time.time):
        self.version = worlds.number(game) or (99,)
        self.settings, self.data = settings, data
        self.send, self.keep, self.online, self.hosts, self.account, self.level, self.act, self.changed, self.clock = send, keep, online, hosts, account, level, act, changed, clock
        self.folder, self.password, self.state = None, "", None
        self.reset()

    def reset(self):
        """The server is off."""
        self.loaded = self.ready = self.fixed = False  # Whether the helper is inside the server, whether players can join, and whether the list of commands can still grow.
        self.there = set()  # The commands in that list.
        self.taken, self.trouble = [], ""
        self.asked, self.plans, self.later, self.recent, self.guests, self.away, self.since = [], {}, [], {}, {}, {}, {}
        self.vote, self.looked, self.lit = None, 0, {}

    # Settings

    @property
    def on(self):
        return bool(self.settings.get("on")) and self.version >= FIRST

    def has(self, group):
        return not group or group not in self.settings.get("off", [])

    def own(self):
        kept = self.settings.get("own")
        return {name: text for name, text in kept.items() if isinstance(text, str)} if isinstance(kept, dict) else {}

    def change(self, **values):
        """True if it counts at once, False if it waits for the next start."""
        self.settings.update(values)
        self.keep("commands.json", self.settings)
        self.write()
        if self.loaded and self.ready and not self.fixed:
            self.send("voxtide refresh")
            return True
        return set(self.commands()) <= self.there if self.loaded else False

    def commands(self):
        """Name, word, source and host of everything that is on."""
        found = {name: item for name, item in COMMANDS.items() if self.has(item.group)} if self.on else {}
        return dict(found, **{name: Command("own", "") for name in self.own()}) if self.on else {}

    # The helper inside the server

    def prepare(self, server, jar):
        """The option that brings the helper along. Empty if it stays away."""
        self.reset()
        self.folder = Path(server) / "Console"
        if not self.on:
            return ""
        try:
            self.folder.mkdir(exist_ok=True)
            target = self.folder / JAR
            if not target.is_file() or target.read_bytes() != Path(jar).read_bytes():
                shutil.copyfile(jar, target)
        except OSError:
            if not (self.folder / JAR).is_file():
                return ""
        self.password, self.state = secrets.token_hex(12), None
        self.write()
        return f"-javaagent:Console/{JAR}={self.password},Console/{STATE}"

    def write(self):
        """What the helper needs to know. It looks again whenever the file has changed."""
        if self.folder is None or not self.password:
            return
        lines = [["command", name, item.word, item.source, "1" if item.host else "0"] for name, item in self.commands().items()]
        lines += [["hosts", *self.hosts()], ["list", "players", *self.online()], ["list", "warps", *self.places("warps")], ["list", "votes", *VOTES], ["list", "dice", "6", "20", "100"]]
        lines += [["list", "homes of " + name, *self.homes(name)] for name in self.online()]
        lines += [["list", "guests of " + name, *self.waiting(name)] for name in self.online()]
        text = "".join("\t".join(line) + "\n" for line in lines)
        if text != self.state:
            try:
                partial = self.folder / (STATE + ".tmp")
                partial.write_bytes(text.encode("utf-8"))
                partial.replace(self.folder / STATE)
                self.state = text
            except OSError:
                pass  # The server reads it at this moment. The next look is soon.

    def run(self, command, otherwise=""):
        """Without a word in the log or to operators."""
        if otherwise:
            self.plans[command] = otherwise
        self.send("voxtide run " + command)

    def started(self):
        self.ready = True
        if self.loaded and not self.fixed:  # Some old mods add their commands very late.
            self.send("voxtide refresh")

    def hear(self, lines):
        """Pick out what is meant for this class. The rest belongs into the console."""
        rest = []
        for line in lines:
            before, mark, told = line.partition(MARK)
            if mark:
                words = told.rstrip("\r\n").split("\t")
                if self.password and words[0] == self.password and len(words) > 1:
                    self.told(*words[1:])
                line = before
                if not line.strip():
                    continue
            if not self.asked or not self.answered(line):
                rest.append(line)
        return rest

    def told(self, what, *words):
        if what == "new" and words:
            self.loaded, self.fixed, self.taken, self.there = True, words[0] == "fixed", list(words[1:]), set(self.commands())
            self.changed()
        elif what == "ready":
            self.taken, self.there = list(words), set(self.commands())
            self.changed()
        elif what == "failed" and words:
            plan = self.plans.pop(words[0], None)
            if plan:
                self.run(plan)
        elif what == "trouble":
            self.trouble = " ".join(words)
            self.changed()
        elif what == "used" and len(words) == 3:
            self.used(*words)

    def used(self, player, command, word):
        name = next((name for name in self.online() if name == player), None)
        if name is None or not PLAYER.fullmatch(name):
            return
        if command not in self.commands():
            if command in COMMANDS:
                self.say(name, "{} is switched off at the moment.", "/" + command)
            return
        if command in COMMANDS and COMMANDS[command].host and name not in self.hosts():
            return
        now = self.clock()
        recent = self.recent[name] = [each for each in self.recent.get(name, []) if now - each < 5] + [now]
        if len(recent) > 6:
            return  # Somebody holds the key down.
        if command in self.own():
            self.do_own(name, command)
        else:
            getattr(self, "do_" + command)(name, " ".join(word.split())[:60])
        self.write()

    def tick(self):
        """Called several times a second."""
        now = self.clock()
        for item in [item for item in self.later if item[0] <= now]:
            self.later.remove(item)
            item[1]()
        for query in {id(query): query for query, _ in self.asked if query["until"] <= now}.values():
            self.asked = [each for each in self.asked if each[0] is not query]
            query["then"](None)
        if self.vote and self.vote["until"] <= now:
            self.count(True)
        if self.loaded and now - self.looked > 3:
            self.looked = now
            self.write()

    def wait(self, seconds, then):
        self.later.append((self.clock() + seconds, then))

    # Asking Minecraft

    def locate(self, player, then):
        """Where a player is and where they died. Minecraft answers in its log. then gets None if it does not."""
        paths = ["Pos", "Dimension"] + (["LastDeathLocation"] if self.version >= (1, 19) else [])
        query = dict(player=player, left=len(paths), then=then, until=self.clock() + 4)
        for path in paths:
            self.asked.append((query, path))
            self.send(f"data get entity {player} {path}")

    def answered(self, line):
        match, nothing = ANSWER.search(line), NOTHING.search(line)
        if NOBODY.search(line):
            query = self.asked[0][0]
            self.asked = [each for each in self.asked if each[0] is not query]
            query["then"](None)
            return True
        if not match and not nothing:
            return False
        for index, (query, path) in enumerate(self.asked):
            if nothing:
                value = None
                fits = path == "LastDeathLocation"
            else:
                value = self.value(path, match["data"])
                fits = value is not None and query["player"] in match["who"]
            if fits:
                del self.asked[index]
                query[path] = value
                query["left"] -= 1
                if not query["left"]:
                    query["then"](dict(place=[*query["Pos"], query["Dimension"]], death=query.get("LastDeathLocation")))
                return True
        return False

    @staticmethod
    def value(path, text):
        if path == "Pos":
            numbers = DECIMAL.findall(text) if text.startswith("[") else []
            return [round(float(number), 2) for number in numbers] if len(numbers) == 3 else None
        if path == "Dimension":
            word = text.strip('"')
            return OLD_WORLDS.get(word) or (word if re.fullmatch(r"[a-z0-9_.-]+:[a-z0-9_./-]+", word) else None)
        world, place = re.search(r'dimension: ?"([a-z0-9_.:/-]+)"', text), re.search(r"pos: ?\[I;([^\]]+)\]", text)
        numbers = DECIMAL.findall(place[1]) if place else []
        return [float(numbers[0]) + .5, float(numbers[1]), float(numbers[2]) + .5, world[1]] if world and len(numbers) == 3 else None

    # Talking to players

    def parts(self, text, values=(), buttons=(), sign=True):
        """A translated text in the console's colors. Buttons are pairs of a label and the command behind it."""
        fine = self.version >= (1, 16)
        first, second, soft = ("#4DEBFF", "#FF5CDB", "#E8ECFF") if fine else ("aqua", "light_purple", "white")
        pieces = t(text).split("{}")
        line = [""] + ([dict(text="✦ ", color=second)] if sign else [])
        for index, piece in enumerate(pieces):
            if piece:
                line.append(dict(text=piece, color=soft))
            if index < len(pieces) - 1:
                line.append(dict(text=str(values[index]), color=first))
        for label, command in buttons:
            line += [dict(text="  "), dict(text=f"[{label}]", color=second, bold=True, **self.click(command))]
        return line

    def click(self, command):
        kind = "open_url" if command.startswith("http") else "suggest_command" if command.endswith(" ") else "run_command"
        if self.version >= (1, 21, 5):
            return dict(click_event={"action": kind, "url" if kind == "open_url" else "command": command})
        return dict(clickEvent=dict(action=kind, value=command))

    def say(self, player, text, *values, buttons=()):
        self.run(f"tellraw {player} {json.dumps(self.parts(text, values, buttons))}")

    def all(self, text, *values, buttons=()):
        self.say("@a", text, *values, buttons=buttons)

    def sound(self, player, name, pitch=1.0):
        self.run(f"execute at {player} run playsound minecraft:{name} master {player} ~ ~ ~ 0.7 {pitch}")

    def sparkle(self, player, name, count=30, high=1):
        self.run(f"execute at {player} run particle minecraft:{name} ~ ~{high} ~ 0.4 0.6 0.4 0.1 {count}")

    # Places

    def places(self, kind):
        """Homes and warps belong to the world they were made in."""
        return self.data.setdefault("worlds", {}).setdefault(self.level().name, {}).setdefault(kind, {})

    def homes(self, player):
        return self.places("homes").get(player.lower(), {})

    def person(self, player):
        return self.data.setdefault("players", {}).setdefault(player.lower(), dict(name=player))

    def save(self):
        self.keep("players.json", self.data)

    def go(self, player, command, text, *values, otherwise=""):
        """Teleport, and remember where the player came from."""
        def then(found):
            if found:
                self.person(player)["back"] = [found["place"], found["death"]]
                self.save()
            self.run(command, otherwise)
            self.say(player, text, *values)
            self.sound(player, "entity.enderman.teleport")
            self.sparkle(player, "portal")
        self.locate(player, then)

    def to(self, player, place, text, *values):
        x, y, z, world = place
        self.go(player, f"execute in {world} run tp {player} {x} {y} {z}", text, *values)

    def here(self, player, then):
        """Go on with the player's place, or say that it did not work."""
        self.locate(player, lambda found: then(found["place"]) if found else self.say(player, "That did not work. Try again in a moment."))

    @staticmethod
    def named(word, places):
        return next((name for name in places if name.lower() == word.lower()), None)

    def pick(self, player, word, places, command, missing):
        """The place that was meant, or a list to click on."""
        name = self.named(word, places) if word else next(iter(places)) if len(places) == 1 else self.named("home", places)
        if name is None:
            self.say(player, missing if not places else "Where to?" if not word else "There is no place called {} here.", *([word] if word and places else []),
                     buttons=[(each, f"/{command} {each}") for each in list(places)[:12]])
        return name

    def do_home(self, player, word):
        homes = self.homes(player)
        if not homes:
            self.say(player, "You have no home yet. Stand where it should be and press here.", buttons=[("/sethome", "/sethome")])
            return
        name = self.pick(player, word, homes, "home", "")
        if name:
            self.to(player, homes[name], "Welcome home, {}.", player)

    def do_sethome(self, player, word):
        homes, name, most = self.homes(player), word[:24] or "home", int(self.settings.get("homes", HOMES))
        name = self.named(name, homes) or name
        if name not in homes and len(homes) >= most:
            self.say(player, "You already have {} homes. Remove one first.", len(homes), buttons=[(each, f"/delhome {each}") for each in homes])
            return

        def then(place):
            self.places("homes").setdefault(player.lower(), {})[name] = place
            self.save()
            self.write()
            self.say(player, "This is now your home {}.", name, buttons=[(f"/home {name}", f"/home {name}")])
            self.sound(player, "block.note_block.chime", 1.4)
        self.here(player, then)

    def do_delhome(self, player, word):
        homes = self.homes(player)
        name = self.pick(player, word, homes, "delhome", "You have no home yet.")
        if name:
            del homes[name]
            self.save()
            self.say(player, "Your home {} is gone.", name)

    def do_spawn(self, player, word):
        place = self.places("spawn").get("place")
        if place:
            self.to(player, place, "Welcome to the spawn.")
            return
        try:
            data = worlds.read(self.level() / "level.dat").get("Data", {})
            new = data.get("spawn") or {}
            x, y, z = new.get("pos") or (data["SpawnX"], data["SpawnY"], data["SpawnZ"])
        except (KeyError, TypeError, ValueError, OSError):
            self.say(player, "Nobody has chosen the spawn yet. An operator can do it with {}.", "/setspawn")
            return
        # The surface is always safe to stand on. Minecraft refuses if there is only water.
        world = new.get("dimension") or WORLD
        self.go(player, f"execute in {world} run spreadplayers {x} {z} 0 1 false {player}", "Welcome to the spawn.",
                otherwise=f"execute in {world} run tp {player} {x + .5} {y} {z + .5}")

    def do_setspawn(self, player, word):
        self.here(player, lambda place: (self.places("spawn").update(place=place), self.save(), self.say(player, "{} now leads here.", "/spawn")))

    def do_warp(self, player, word):
        warps = self.places("warps")
        name = self.pick(player, word, warps, "warp", "There are no warps yet. An operator can add one with /setwarp.")
        if name:
            self.to(player, warps[name], "Welcome to {}.", name)

    def do_setwarp(self, player, word):
        if not word:
            self.say(player, "Give the place a name, such as {}.", "/setwarp market", buttons=[("/setwarp", "/setwarp ")])
            return
        warps = self.places("warps")
        name = self.named(word[:24], warps) or word[:24]
        self.here(player, lambda place: (warps.update({name: place}), self.save(), self.write(), self.all("There is a new place for everyone: {}", name, buttons=[(f"/warp {name}", f"/warp {name}")])))

    def do_delwarp(self, player, word):
        warps = self.places("warps")
        name = self.pick(player, word, warps, "delwarp", "There are no warps yet. An operator can add one with /setwarp.")
        if name:
            del warps[name]
            self.save()
            self.say(player, "The warp {} is gone.", name)

    def do_back(self, player, word):
        came, died = self.person(player).get("back") or [None, None]

        def then(found):
            death = found and found["death"]
            place = death if death and death != died else came
            if not place:
                self.say(player, "There is no way back yet.")
                return
            x, y, z, world = place
            self.person(player)["back"] = [found["place"], death] if found else [None, None]
            self.save()
            self.run(f"execute in {world} run tp {player} {x} {y} {z}")
            self.say(player, "Here is the place where you died. Good luck." if place is death else "You are back.")
            self.sound(player, "entity.enderman.teleport")
            self.sparkle(player, "portal")
        self.locate(player, then)

    # Players among themselves

    def other(self, player, word):
        """Another player who is online, also by the first letters."""
        names = [name for name in self.online() if name != player]
        found = next((name for name in names if name.lower() == word.lower()), None) or next((name for name in names if word and name.lower().startswith(word.lower())), None)
        return found or (names[0] if len(names) == 1 and not word else None)

    def ask_who(self, player, word, command):
        names = [name for name in self.online() if name != player]
        self.say(player, "{} is not online." if word and names else "Who do you mean?" if names else "Nobody else is online.", *([word] if word and names else []),
                 buttons=[(name, f"/{command} {name}") for name in names[:12]])

    def waiting(self, player):
        now = self.clock()
        return [name for name, until in self.guests.get(player, {}).items() if until > now and name in self.online()]

    def do_tpa(self, player, word):
        host = self.other(player, word)
        if not host:
            self.ask_who(player, word, "tpa")
            return
        self.guests.setdefault(host, {})[player] = self.clock() + 90
        self.say(player, "{} has been asked.", host)
        self.say(host, "{} wants to come to you.", player, buttons=[(t("Accept"), f"/tpaccept {player}"), (t("No"), f"/tpdeny {player}")])
        self.sound(host, "block.note_block.chime", 1.2)

    def guest(self, player, word):
        waiting = self.waiting(player)
        name = self.named(word, waiting) if word else waiting[-1] if waiting else None
        if name is None:
            self.say(player, "Nobody is waiting for your answer.")
        else:
            del self.guests[player][name]
        return name

    def do_tpaccept(self, player, word):
        guest = self.guest(player, word)
        if guest:
            self.go(guest, f"tp {guest} {player}", "You are now with {}.", player)
            self.say(player, "{} is on the way.", guest)

    def do_tpdeny(self, player, word):
        guest = self.guest(player, word)
        if guest:
            self.say(guest, "{} would rather be alone right now.", player)
            self.say(player, "{} knows.", guest)

    def do_hug(self, player, word):
        friend = self.other(player, word)
        if not friend:
            self.ask_who(player, word, "hug")
            return
        self.all("{} hugs {}.", player, friend)
        for name in (player, friend):
            self.sparkle(name, "heart", 8, 2)
            self.sound(name, "entity.cat.purr")

    def do_dice(self, player, word):
        sides = min(1000, max(2, int(word))) if re.fullmatch(r"\d{1,4}", word) else 6
        self.all("{} rolls the dice (1 to {}): {}", player, sides, random.randint(1, sides))

    def do_firework(self, player, word):
        if self.clock() - self.lit.get(player, 0) < 8:
            self.say(player, "The next rocket needs a moment.")
            return
        self.lit[player] = self.clock()
        self.rocket(player)

    def rocket(self, player):
        colors, shape = random.sample([0x4DEBFF, 0xFF5CDB, 0xB8FF1F, 0x8B5CFF, 0xFFD447], 2), random.randint(0, 4)
        inside = f"[I;{colors[0]},{colors[1]}]"
        if self.version >= (1, 20, 5):
            shapes = ("small_ball", "large_ball", "star", "creeper", "burst")
            item = f'{{id:"minecraft:firework_rocket",count:1,components:{{"minecraft:fireworks":{{flight_duration:1,explosions:[{{shape:"{shapes[shape]}",colors:{inside},has_twinkle:true}}]}}}}}}'
        else:
            item = f'{{id:"minecraft:firework_rocket",Count:1b,tag:{{Fireworks:{{Flight:1b,Explosions:[{{Type:{shape}b,Colors:{inside},Flicker:1b}}]}}}}}}'
        self.run(f"execute at {player} run summon minecraft:firework_rocket ~ ~2 ~ {{LifeTime:22,FireworksItem:{item}}}")

    def do_here(self, player, word):
        names = {WORLD: "", "minecraft:the_nether": "Nether", "minecraft:the_end": "End"}

        def then(place):
            x, y, z = (int(number // 1) for number in place[:3])
            world = names.get(place[3], place[3].split(":")[-1].replace("_", " "))
            self.all("{} is at {}", player, f"{x} {y} {z}" + (f" ({world})" if world else ""))
        self.here(player, then)

    # Votes

    def do_vote(self, player, word):
        word = word.lower()
        if self.vote and word in ("", "yes", "no"):
            self.vote["yes" if word != "no" else "no"].add(player)
            self.vote["no" if word != "no" else "yes"].discard(player)
            self.count()
        elif word not in VOTES:
            self.say(player, "What should everyone vote on?", buttons=[(each, f"/vote {each}") for each in VOTES])
        elif self.vote:
            self.say(player, "One vote is still going on. Wait until it is over.")
        else:
            self.vote = dict(what=word, yes={player}, no=set(), until=self.clock() + 45)
            if len(self.online()) > 1:
                self.all("{} asks everyone: {}", player, t(VOTES[word][0]), buttons=[(t("Yes"), "/vote yes"), (t("No"), "/vote no")])
            self.count()

    def count(self, over=False):
        """More than half decides. When the time is up, those who answered do."""
        vote, names = self.vote, set(self.online())
        yes, no = len(vote["yes"] & names), len(vote["no"] & names)
        if yes * 2 > len(names) or over and yes > no:
            self.vote = None
            self.run(VOTES[vote["what"]][1])
            self.all("Decided: {} for it, {} against it.", yes, no)
        elif no * 2 >= len(names) or over or yes + no >= len(names):
            self.vote = None
            self.all("Not enough votes: {} for it, {} against it.", yes, no)

    # Gifts, time and greetings

    def do_daily(self, player, word):
        person, today = self.person(player), date.today()
        if person.get("day") == today.isoformat():
            self.say(player, "You already have your gift of today. Come back tomorrow.")
            return
        row = person.get("row", 0) + 1 if person.get("day") == (today - timedelta(days=1)).isoformat() else 1
        person.update(day=today.isoformat(), row=row)
        self.save()
        items = self.settings.get("gifts") or GIFTS
        item, _, count = items[min(row, len(items)) - 1].partition(" ")
        self.run(f"give {player} {item} {count or 1}")
        self.say(player, "Your gift is in your inventory. Days in a row: {}", row)
        self.sound(player, "entity.player.levelup")
        self.sparkle(player, "happy_villager")

    def seconds(self, name):
        person = self.data.get("players", {}).get(name.lower(), {})
        return person.get("seconds", 0) + (self.clock() - self.since[name] if name in self.since else 0)

    @staticmethod
    def hours(seconds):
        return t("{} h {} min").format(int(seconds // 3600), int(seconds // 60 % 60))

    def do_playtime(self, player, word):
        known = {person.get("name", key): 0 for key, person in self.data.get("players", {}).items()}
        name = self.named(word, known) if word else player
        if name is None:
            self.say(player, "{} has not played here yet.", word)
            return
        self.say(player, "{} has played for {}.", name, self.hours(self.seconds(name)))
        best = sorted(known, key=self.seconds, reverse=True)[:3]
        if len(best) > 1:
            self.say(player, "Most played: {}", "  ".join(f"{place}. {each} ({self.hours(self.seconds(each))})" for place, each in enumerate(best, 1)))

    def came(self, player, new=False):
        """new says that this player has never been here."""
        self.since[player] = self.clock()
        person = self.person(player)
        if "seconds" not in person:
            person["seconds"] = self.before(player)
        self.save()
        self.write()
        if self.loaded and self.has("welcome") and PLAYER.fullmatch(player):
            self.wait(2.5, lambda: self.greet(player, new) if player in self.online() else None)

    def before(self, player):
        """What Minecraft itself has counted so far, in twentieths of a second."""
        account = self.account(player)
        for folder in ("stats", "players/stats"):
            try:
                counted = json.loads((self.level() / folder / f"{account}.json").read_text(encoding="utf-8"))["stats"]["minecraft:custom"]
                return max(counted.get("minecraft:play_time", 0), counted.get("minecraft:play_one_minute", 0)) // 20
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                pass
        return 0

    def left(self, player):
        if player in self.since:
            self.person(player)["seconds"] = int(self.seconds(player))
            del self.since[player]
            self.save()

    def stopped(self):
        for player in list(self.since):
            self.left(player)
        self.reset()

    def greet(self, player, new):
        note = self.settings.get("welcome", "").strip()
        title = json.dumps(self.parts("Welcome, {}" if new else "Welcome back, {}", [player], sign=False))
        self.run(f"title {player} times 10 70 20")
        if note:
            self.run(f"title {player} subtitle {json.dumps(['', dict(text=note, color='#FF5CDB' if self.version >= (1, 16) else 'light_purple')])}")
        self.run(f"title {player} title {title}")
        self.sound(player, "block.note_block.chime", 1.2)
        self.say(player, "See what you can do here:", buttons=[("/menu", "/menu")])
        if new and len(self.online()) > 1:
            for name in self.online():
                if name != player and PLAYER.fullmatch(name):
                    self.say(name, "{} is here for the first time. Say hello!", player)
        if new:
            self.rocket(player)

    def do_menu(self, player, word):
        host = player in self.hosts()
        self.say(player, "Click on what you want to do:")
        for name, item in self.commands().items():
            if name != "menu" and name not in self.taken and (host or not item.host) and name not in ("tpaccept", "tpdeny"):
                needs = name in ("setwarp", "broadcast")
                line = ["", dict(text="  /" + name, color="#4DEBFF" if self.version >= (1, 16) else "aqua", **self.click(f"/{name}" + (" " if needs else "")))]
                line += [dict(text="  " + t(item.note), color="gray")] if item.note else []
                self.run(f"tellraw {player} {json.dumps(line)}")

    # For the host

    def do_restart(self, player, word):
        self.act("restart")

    def do_backup(self, player, word):
        self.act("backup")

    def do_broadcast(self, player, word):
        if not word:
            self.say(player, "Write the text after it: {}", "/broadcast ", buttons=[("/broadcast", "/broadcast ")])
            return
        self.run(f"title @a title {json.dumps(['', dict(text=word, color='#4DEBFF' if self.version >= (1, 16) else 'aqua')])}")

    def do_own(self, player, command):
        """A text for the player, or the host's own server commands."""
        text = self.own()[command].replace("{player}", player)
        if text.startswith("/"):
            for each in text.split(";"):
                if each.strip().lstrip("/"):
                    self.send(each.strip().lstrip("/"))
            return
        line = [""]
        for piece in LINK.split(text):
            if piece:
                line.append(dict(text=piece, color="aqua", underlined=True, **self.click(piece)) if piece.startswith("http") else dict(text=piece))
        self.run(f"tellraw {player} {json.dumps(line)}")