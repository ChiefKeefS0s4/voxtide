"""The pages of the console, for a phone.

The computer describes every page: its rows, the words on them and the questions before something serious. The app only knows
how a switch, a button, a text field or a list of mods looks. That is why a new page needs no new app.

  pages  tells which pages there are
  page   describes one of them
  act    does what a row stands for. Its key says what that is, such as "packs/drop/Terralith.zip"

A phone names things only by what a page has shown. It never names a path, and nothing it does opens a question on the computer.
"""
import base64
import binascii
import dataclasses
import hashlib
import io
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, wait
from pathlib import Path

from PIL import Image

import article
import catalog
import commander
import commands_page
import doctor
import follow
import gamerules
import hosting
import lang
import list_page
import listing
import market
import mod_catalog
import modinfo
import neon
import packs
import players
import quick
import rules_page
import system
import trust
import update
import version
import worlds

CODES = re.compile("§(?:#[0-9A-Fa-f]{6}|.)", re.S)
TUNNELS = "https://playit.gg/account/tunnels"
SHOPS = {"mods": ("Get mods", "Search mods"), "data": ("Data packs", "Search data packs"), "textures": ("Texture packs", "Search texture packs")}
STAYS = 20  # Seconds a phone goes on hearing what became of its wish, after the console is done with it.


def row(kind, key, title, note="", **more):
    """One line of a page. What is empty is left out."""
    return dict(kind=kind, key=key, title=title, note=note, **{name: value for name, value in more.items() if value not in (None, "", [], False)})


def form(title, text="", yes="OK", danger=False, fields=(), who=()):
    """What the phone asks before it sends the wish: a question, fields to fill in, or which player is meant."""
    return dict(title=title, text=text, yes=yes, danger=danger, fields=[dict(hint=hint, value=value, lines=lines) for hint, value, lines in fields], who=[list(each) for each in who])


def mark_of(text):
    """A short name for something with a long or private one, such as a path."""
    return hashlib.sha256(str(text).encode("utf-8")).hexdigest()[:16]


def painted(text, colors=(), styles=""):
    """A text in one color, or with a blend from its first letter to its last one."""
    bare = CODES.sub("", text)
    count, at, result, last = len(bare.replace("\n", "")), 0, "", None
    for letter in bare:
        if letter == "\n":
            result, last = result + letter, None
            continue
        if len(colors) > 1:
            place = at / max(1, count - 1) * (len(colors) - 1)
            step = min(len(colors) - 2, int(place))
            color = neon.mix(colors[step], colors[step + 1], place - step).upper()
        else:
            color = colors[0] if colors else ""
        at += 1
        code = next((code for code, known in listing.MC_COLORS.items() if known == color), color) + styles
        if code != last:
            head = next((code for code, known in listing.MC_COLORS.items() if known == color), "") or color
            result += ("§" + head if head else "§r" if last else "") + "".join("§" + style for style in styles)
            last = code
        result += letter
    return result


class PhonePages:
    """Mixed into the console. What stands on a page is found by page_…, what a row does is in act_…"""

    heard, phone_follow, phone_lang, phone_found, phone_worlds = None, 0.0, None, {}, None

    # Asking and answering

    def phone_say(self, wish):
        code = wish.get("lang") or "en"
        return lambda text: lang.into(code, text)

    def describe_page(self, wish):
        name, _, rest = wish.get("key", "").partition(" ")
        pages = dict(quick=self.page_quick, players=self.page_players, player=self.page_player, commands=self.page_commands, packs=self.page_packs, store=self.page_store,
                     builds=self.page_builds, pack=self.page_pack, all=self.page_all, list=self.page_list, text=self.page_text, worlds=self.page_worlds, friends=self.page_friends,
                     trouble=self.page_trouble, voxtide=self.page_voxtide)
        if name not in pages:
            return "unknown"
        found = pages[name](self.phone_say(wish), rest, wish)
        return found if isinstance(found, str) or callable(found) else dict(ok=True, **found)

    def act_from_phone(self, wish):
        """The answer carries everything the console says meanwhile. What it says later follows as news."""
        area, _, rest = wish.get("key", "").partition("/")
        what, _, name = rest.partition("/")
        value, say = wish.get("value", ""), self.phone_say(wish)
        areas = dict(quick=self.act_quick, player=self.act_player, commands=self.act_commands, packs=self.act_packs, mods=self.act_mods, store=self.act_store, pack=self.act_pack,
                     all=self.act_all, list=self.act_list, worlds=self.act_worlds, friends=self.act_friends, trouble=self.act_trouble, voxtide=self.act_voxtide)
        if area not in areas:
            return "unknown"
        if area != "list":  # Only there a text can have several lines.
            value = " ".join(value.split("\n"))
        self.heard, neon.FAR = [], True
        try:
            answer = areas[area](what, name, value, wish.get("name", ""))
        finally:
            heard, self.heard, neon.FAR = self.heard, None, False
        self.phone_follow = time.time() + STAYS
        if isinstance(answer, str) and answer:
            return answer
        if callable(answer):
            return answer
        if self.waits:  # The phone shows these words above its own button for the restart.
            heard = [text for text in heard if text not in ("Saved. It counts from the next start.", "Saved. The server uses it after a restart.")]
        return dict(answer or {}, ok=True, text="\n".join(dict.fromkeys(say(text) for text in heard)))

    def echo(self, text, good, matters):
        """What the console says is also meant for the phone that caused it."""
        if self.heard is not None:
            self.heard.append(text)
        elif matters and time.time() < self.phone_follow and not text.startswith("Your server is online"):  # The phone sees that by itself.
            self.tell_news(text, good)

    def follow_wish(self):
        """While something from the phone is still going on, its end is worth telling."""
        if time.time() < self.phone_follow and self.occupied():
            self.phone_follow = time.time() + STAYS

    def fresh_page(self, name):
        """The page on the computer shows it as well."""
        if name in self.built:
            self.built.discard(name)
            for child in self.stage.pages[name].winfo_children():
                child.destroy()
            if self.stage.current == name:
                self.build_page(name)

    def restarts(self, say, title, text, yes="Restart now"):
        """The question before something that needs the server off. Nothing to ask while it is off anyway."""
        return form(say(title), say(text), say(yes)) if self.process is not None else None

    def pictures(self, addresses, until):
        """Pictures from the stores. Whatever does not arrive in time is shown the next time."""
        missing = [address for address in dict.fromkeys(addresses) if address and address not in market.PICTURES]

        def fetch(address):
            try:
                market.PICTURES[address] = catalog.image(address, (88, 88))
            except Exception:  # Any unreadable picture. The symbol stays.
                market.PICTURES[address] = None
        if missing:
            pool = ThreadPoolExecutor(12)
            for late in wait([pool.submit(fetch, address) for address in missing], max(0, until - time.time())).not_done:
                late.cancel()
            pool.shutdown(wait=False)

    # Which pages there are

    def phone_places(self, wish):
        say, state = self.phone_say(wish), self.status_var.get()
        old, modded = (1,) < worlds.number(self.core.SERVER_GAME_VERSION) < (1, 13), self.core.SERVER_MOD_LOADER != "vanilla"
        place = lambda key, title, note, symbol, **more: dict(key=key, title=say(title), note=say(note), symbol=symbol, **more)
        found = []
        if state == "FAILED" or self.fixes:
            found.append(place("trouble", "What went wrong" if state == "FAILED" else "Fixed for you", self.causes[0] if state == "FAILED" and self.causes else self.fixes[0] if self.fixes else
                               doctor.NOTHING_KNOWN, "stethoscope", tone="alarm" if state == "FAILED" else "ready"))
        found.append(place("friends", "Friends", "The address and an invitation for everyone who should join.", "person.2.wave.2"))
        if commander.supported(self.core.SERVER_GAME_VERSION):
            found.append(place("commands", "Commands for everyone", "Players type them in the chat, such as /home. They work on every server, and nobody has to install anything.", "text.bubble"))
        found.append(place("packs", "Texture packs" if old else "Data packs and texture packs", "New looks for everyone, and more for the world without a mod.", "paintpalette"))
        note = self.followed or self.offered_pack
        if note and modded:
            fresh = self.followed and self.fresh_pack and self.fresh_pack.id not in note.get("failed", {})
            found.append(dict(place("pack", "Modpack", "", "shippingbox.circle"), note=self.pack_name(note), **(dict(mark=say("New")) if fresh else {})))
        found.append(place("list", "Server list", "What friends see before they join: texts, colors and pictures.", "list.star"))
        found.append(place("worlds", "Bring a world", "Use another world from this PC for this server.", "globe.europe.africa"))
        found.append(place("all", "All settings", "Every line of server.properties, for those who know what they are looking for.", "slider.horizontal.below.rectangle"))
        found.append(dict(place("voxtide", "Voxtide on the PC", f"Version {version.VERSION}", "arrow.down.app"), **(dict(mark=say("New")) if self.fresh_release else {})))
        return dict(ok=True, pages=found)

    # Quick commands

    def quick_groups(self):
        spark = next(self.core.get_mods_dir(self.folder).glob("spark*.jar"), None) is not None
        return quick.commands(self.core.SERVER_GAME_VERSION, self.core.SERVER_MOD_LOADER, spark)

    def page_quick(self, say, _, wish):
        here, online = self.process is not None and self.ready, [[name, name] for name in sorted(self.online)]
        groups = []

        def line(key, title, each, **more):
            person = "{player}" in each.command
            who = (online if each.alone else [["", say(quick.EVERYONE)]] + online) if person else []
            asked = None
            if each.ask or each.sure or person:
                asked = form(title, say(each.sure or (each.ask[1] if each.ask else "")), say("Yes, do it" if each.sure else "Send"), bool(each.sure), [("", each.ask[2], 1)] if each.ask else (), who)
            return row("button", key, title, say("Nobody is online right now.") if here and person and not online else "", off=not each.rule and (not here or person and not online), form=asked, **more)
        for group, members in self.quick_groups().items():
            groups.append(dict(title=say(group), rows=[line("quick/do/" + each.text, say(self.quick_name(each)), each) for each in members]))
        rows = [line("quick/own/" + command, command.replace("{player}", "<player>"), quick.Quick(command, command), symbol="terminal",
                     buttons=[row("button", "quick/forget/" + command, say("Delete"), symbol="trash", form=form(say("Delete"), command.replace("{player}", "<player>"), say("Delete"), True))])
                for command in self.own_commands()]
        rows.append(row("button", "quick/keep", say("Your own command"), say("Type it the way you would in the game. <player> stands for the player you choose afterwards."), symbol="plus",
                        form=form(say("Your own command"), say("Type it the way you would in the game. <player> stands for the player you choose afterwards."), say("Save"), fields=[("say <player>", "", 1)])))
        groups.append(dict(title=say("Own"), rows=rows))
        return dict(title=say("Quick commands"), note="" if here else say("The server is off." if self.process is None else "Wait until the server is online."), groups=groups)

    def act_quick(self, what, name, value, who):
        if what == "keep":
            if not value:
                return "value"
            self.keep_command(value)
            return None
        if what == "forget":
            self.forget_command(name)
            return None
        if what == "own":
            each = quick.Quick(name, name) if name in self.own_commands() else None
        else:
            each = next((each for members in self.quick_groups().values() for each in members if each.text == name), None)
        if each is None:
            return "unknown"
        if each.job == "restart":
            if self.process is None or not self.ready:
                return "off" if self.process is None else "busy"
            self.count_down()
            return None
        if each.rule:
            now = self.game_rules().get(each.rule, gamerules.normal(each.rule)) == "true"
            return None if self.set_game_rule(each.rule, str(not now).lower()) else "failed"
        if self.process is None or not self.ready:
            return "off" if self.process is None else "busy"
        command = each.command
        if "{player}" in command:
            if who and who not in self.online or each.alone and not who:
                return "name"
            if not self.online:
                self.say("Nobody is online right now.", neon.AMBER)
                return None
        if each.ask:
            if not value:
                return "value"
            command = self.with_text(command, value)
        return self.typed(self.for_player(command, who or quick.EVERYONE))

    def typed(self, command):
        """Send a command and hand back what the server answers."""
        before = len(self.console_lines)
        if not self.dispatch_server_command(command):
            return "off"

        def work():
            until = time.time() + 1.6
            while time.time() < until:
                time.sleep(.08)
                for line in self.console_lines[before:]:
                    found = re.search(r"\]: (.+)", line)
                    if found and not line.lstrip().startswith(">"):
                        return dict(ok=True, text=CODES.sub("", found[1]).strip()[:300])
            return dict(ok=True, text="")
        return work

    # Players

    def page_players(self, say, _, wish):
        return dict(title=say("Players"), groups=[dict(title="", rows=[
            row("button", "player/add", say("Add a player"), say("The friend can join from then on, also while the server is invite only."), symbol="person.badge.plus",
                form=form(say("Add a player"), say("The Minecraft name of your friend."), say("Allow"), fields=[(say("Minecraft name of a friend"), "", 1)])),
            row("switch", "player/invited", say("Invite only"), say("Only players you allow can join."), value=str(self.rule("white-list", False)).lower())])])

    def page_player(self, say, name, wish):
        person = next((person for person in players.everyone(self.folder, self.online) if person["name"].lower() == name.lower()), None)
        if person is None:
            return "missing"
        name = person["name"]
        here = self.process is not None and self.ready and person["online"]
        reason = say("Reason, if you want to give one.")
        switches = [row("switch", f"player/{key}/{name}", say(title), say(note), value=str(bool(person[key])).lower(), symbol=symbol) for key, title, note, symbol in
                    (("op", "Operator", "Can use every command.", "shield.lefthalf.filled"), ("allowed", "Allowed in", "Can join while the server is invite only.", "person.badge.plus"),
                     ("banned", "Banned", "Cannot join.", "hand.raised.slash"))]
        if person["op"]:
            switches.insert(1, row("choice", f"player/level/{name}", say("Operator level"), say("4 can do everything. Other levels can only be set while the server is off."), value=str(person["op"]),
                                   choices=[[level, level] for level in "1234"]))
        actions = [row("button", f"player/creative/{name}", say("Creative"), symbol="paintbrush", off=not here), row("button", f"player/survival/{name}", say("Survival"), symbol="heart", off=not here),
                   row("button", f"player/clear/{name}", say("Empty inventory"), symbol="bag.badge.minus", off=not here,
                       form=form(say(f"Empty {name}'s inventory?"), say("Every item they carry is deleted. This cannot be undone."), say("Empty it"), True)),
                   row("button", f"player/kick/{name}", say("Kick"), symbol="door.right.hand.open", off=not here, form=form(f"{say('Kick')}: {name}", reason, say("Kick"), True, [("", "", 1)])),
                   row("button", f"player/while/{name}", say("Ban for a while"), symbol="hourglass", off=not (self.process is not None and self.ready),
                       form=form(say(f"Ban {name} for a while"), say("How many hours? The ban ends by itself while the server runs, or the next time it starts."), say("Ban"), True, [("24", "24", 1)])),
                   row("button", f"player/network/{name}", say("Ban their network"), symbol="network.slash", off=not here, form=form(f"{say('Ban network')}: {name}", reason, say("Ban network"), True, [("", "", 1)]))]
        return dict(title=name, groups=[dict(title="", rows=switches), dict(title="", rows=actions)])

    def act_player(self, what, name, value, _):
        if what == "invited":
            return self.set_from_phone(dict(key="white-list", value=value))
        if what == "add":
            name = value
        if not re.fullmatch(r"[\w.*]{1,20}", name):
            return "name"
        running = self.process is not None
        if running and not self.ready:
            return "busy"
        later = dict(again=1.2)  # Minecraft writes its lists a moment later.
        if what == "add":
            self.set_player(name, "allowed", True)
            return later
        if what in ("op", "allowed", "banned"):
            if value not in ("true", "false"):
                return "value"
            self.set_player(name, what, value == "true")
            return later
        if what == "level":
            if value not in ("1", "2", "3", "4"):
                return "value"
            self.set_player(name, "op", True, int(value))
            return later
        if not running:
            return "off"
        if what == "while":
            if not re.fullmatch(r"\d{1,5}", value) or not int(value):
                self.say("Enter whole hours, such as 24.", neon.RED)
            else:
                self.ban_for(name, int(value))
            return later
        if name not in self.online:
            return "missing"
        if what in ("creative", "survival"):
            self.dispatch_server_command(f"gamemode {what} {name}", f"{name} is in {what.capitalize()}.")
        elif what == "clear":
            self.dispatch_server_command(f"clear {name}", f"{name}'s inventory is empty.")
        elif what == "kick":
            self.dispatch_server_command(f"kick {name} {value}".strip(), f"Kick sent for {name}.")
        elif what == "network" and self.shares_network(name):
            self.say("Friends who come through Playit or the living entry all share one network. Ban the player instead.", neon.AMBER)
        elif what == "network":
            self.dispatch_server_command(f"ban-ip {name} {value}".strip(), f"Ban network sent for {name}.")
        else:
            return "unknown"
        return later

    # Commands for everyone

    def page_commands(self, say, _, wish):
        brain = self.commander
        groups = [dict(title="", rows=[row("switch", "commands/on", say("Commands for everyone"),
                                           say("Players type them in the chat, such as /home. They work on every server, and nobody has to install anything."), value=str(brain.on).lower())])]
        if brain.on:
            rows = []
            for group in commander.GROUPS:
                taken = any(item.group == group.key and name in brain.taken for name, item in commander.COMMANDS.items())
                rows.append(row("switch", "commands/group/" + group.key, say(group.title), say(group.note), value=str(brain.has(group.key)).lower(), mark=say("A mod has it too") if taken else ""))
                if group.change and brain.has(group.key):
                    rows.append(row("number", "commands/homes", say("Homes"), say("How many places may every player save?"), value=str(brain.settings.get("homes", commander.HOMES)), low=1, high=20, least=1, most=99)
                                if group.change == "homes" else
                                row("text", "commands/gifts", say("Daily gift"), say("One gift for each day in a row, with commas between them. After the last one, that one is given every day. Use the English names."),
                                    value=", ".join(brain.settings.get("gifts") or commander.GIFTS)) if group.change == "gifts" else
                                row("text", "commands/welcome", say("Welcome"), say("Your line below the greeting. Leave it empty for the greeting alone."), value=brain.settings.get("welcome", "")))
            groups.append(dict(title=say("Commands"), rows=rows))
            hint = say("Write the text the player gets, with links if you like. Or start with / and write a server command. ; separates several, and <player> stands for whoever typed it.")
            own = [row("text", "commands/text/" + name, "/" + name, value=text.replace("{player}", "<player>"),
                       buttons=[row("button", "commands/drop/" + name, say("Delete"), symbol="trash", form=form(say("Delete"), "/" + name, say("Delete"), True))]) for name, text in brain.own().items()]
            own.append(row("button", "commands/own", say("Your own command"), say("What should players type? One word, such as discord or rules."), symbol="plus",
                           form=form(say("Your own command"), hint, say("Save"), fields=[("discord", "", 1), ("https://discord.gg/…", "", 3)])))
            groups.append(dict(title=say("Own"), rows=own))
        return dict(title=say("Commands for everyone"), groups=groups)

    def act_commands(self, what, name, value, _):
        brain = self.commander
        if what == "on":
            if value == "true" and not commander.supported(self.core.SERVER_GAME_VERSION):
                return "value"
            self.commands_changed(brain.change(on=value == "true"))
            if value == "true" and self.process is None:
                self.say("They are there from the next start. Type /menu in the game to see them all.", neon.LIME)
        elif what == "group" and name in {group.key for group in commander.GROUPS}:
            off = [key for key in brain.settings.get("off", []) if key != name]
            self.commands_changed(brain.change(off=off if value == "true" else off + [name]))
        elif what == "homes":
            if not re.fullmatch(r"[1-9]\d?", value):
                return "value"
            self.commands_changed(brain.change(homes=int(value)))
        elif what == "gifts":
            try:
                self.commands_changed(brain.change(gifts=commander.gifts(value)))
            except ValueError as error:
                self.say(str(error), neon.RED)
                return dict(refused=True)
        elif what == "welcome":
            self.commands_changed(brain.change(welcome=value.strip()[:120]))
        elif what in ("own", "text"):
            text = value
            if what == "own":
                try:
                    name, text = (str(part) for part in json.loads(value))
                except (ValueError, TypeError):
                    return "value"
                name = name.strip().lstrip("/").lower()
                if not commands_page.NAME.fullmatch(name):
                    self.say("A command is one word of 2 to 24 small letters, numbers and dashes.", neon.RED)
                    return dict(refused=True)
                if name in commander.COMMANDS or name == "voxtide":
                    self.say(f"/{name} already exists here. Choose another word.", neon.RED)
                    return dict(refused=True)
            elif name not in brain.own():
                return "unknown"
            text = re.sub(r"\s+", " ", text).strip().replace("<player>", "{player}")
            if not text:
                return "value"
            self.commands_changed(brain.change(own=dict(brain.own(), **{name: text})))
        elif what == "drop":
            self.commands_changed(brain.change(own={key: text for key, text in brain.own().items() if key != name}))
        else:
            return "unknown"
        self.waits = self.waits or self.process is not None and "Saved. It counts from the next start." in (self.heard or ())
        return None

    # Data packs and texture packs

    def page_packs(self, say, _, wish):
        must, running = self.read_property_value("require-resource-pack").strip() == "true", self.process is not None
        old = (1,) < worlds.number(self.core.SERVER_GAME_VERSION) < (1, 13)
        textures, record = self.textures(), self.pack_record.get("data", {})
        data, until = [] if old else packs.installed(self.world_folder()), time.time() + self.patience

        def work():
            for item in data:
                if self.pack_key(item) not in self.pack_info:
                    self.pack_info[self.pack_key(item)] = packs.about(item["path"])
            self.pictures([item.get("icon") for item in (*textures, *record.values())], until)
            drop = lambda key, text, ask: row("button", key, say("Remove"), symbol="trash", form=ask or form(say("Remove"), text, say("Remove"), True))
            rows = []
            for item in textures:
                key = mark_of(item["url"])
                note = say("Not in use" if not item["active"] else "Nobody joins without it" if must else "Players are asked when they join")
                buttons = [drop("packs/lose/" + key, item["title"], None)]
                if item["active"] and worlds.number(self.core.SERVER_GAME_VERSION or "9.9") >= (1, 17):
                    buttons.insert(0, row("button", "packs/must", say("Let players choose" if must else "Make it a must")))
                rows.append(row("switch", "packs/wear/" + key, item["title"], note, value=str(item["active"]).lower(), art=self.small("wear " + key, market.PICTURES.get(item.get("icon"))), symbol="photo", buttons=buttons))
            rows.append(row("page", "store textures", say("Get texture packs"), say("Every player is offered the pack when joining. Nobody has to install it."), symbol="plus"))
            groups = [dict(title=say("Texture packs"), rows=rows)]
            if not old:
                rows = []
                for item in data:
                    info, known = self.pack_info.get(self.pack_key(item)) or {}, record.get(item["name"]) or {}
                    ask = dict(title=say("Turn this data pack off?"), text=say("The server restarts without it."), yes=say("Restart now"), at="false") if running else None
                    rows.append(row("switch", "packs/data/" + item["name"], known.get("title") or item["name"], info.get("about") or "", value=str(item["enabled"]).lower(), symbol="doc.text", ask=ask,
                                    art=self.small("data " + item["name"], info.get("art") or market.PICTURES.get(known.get("icon"))),
                                    buttons=[drop("packs/drop/" + item["name"], known.get("title") or item["name"],
                                                  form(say("Remove this data pack?"), say("The server restarts without it."), say("Restart now"), True) if running and item["enabled"] else None)]))
                rows.append(row("page", "store data", say("Get data packs"), say("They change the world and the rules, and players need nothing for them."), symbol="plus"))
                groups.insert(0, dict(title=say("Data packs"), rows=rows))
            return dict(ok=True, title=say("Texture packs" if old else "Data packs and texture packs"), groups=groups)
        return work

    def act_packs(self, what, name, value, _):
        if what == "must":
            self.pack_pressed(None)
        elif what in ("wear", "lose"):
            item = next((item for item in self.textures() if mark_of(item["url"]) == name), None)
            if item is None:
                return "missing"
            if what == "wear":
                self.use_texture(item if value == "true" else None)
            else:
                self.remove_pack(dict(item, kind="textures"), sure=True)
        elif what in ("data", "drop"):
            item = next((item for item in packs.installed(self.world_folder()) if item["name"] == name), None)
            if item is None:
                return "missing"
            if what == "drop":
                self.remove_pack(item, sure=True)
            elif item["enabled"] != (value == "true"):
                self.toggle_pack(item, sure=True)
            return dict(again=.8)
        else:
            return "unknown"
        self.waits = self.waits or self.process is not None  # A texture pack counts from the next start.
        return None

    # The stores

    def act_mods(self, what, name, value, _):
        mod = next((mod for mod in self.core.list_mod_files(self.folder) if modinfo.name_of(mod)[0] == name), None)
        if what != "drop":
            return "unknown"
        if mod is None:
            return "missing"
        self.remove_mod(mod, sure=True)
        return dict(again=.8)

    def store_loader(self):
        return next((name for name in catalog.LOADERS if name.lower() == self.core.SERVER_MOD_LOADER), None)

    def page_store(self, say, rest, wish):
        """What the phone looks for. The key names the kind, the store and where the list goes on."""
        kind, provider, offset = (rest.split(" ") + ["", "", ""])[:3]
        provider, key, loader = provider or catalog.MR, hosting.load_key(), self.store_loader()
        if kind not in SHOPS or provider not in (catalog.MR, catalog.CF) or offset and not offset.isdigit() or kind == "mods" and not loader:
            return "unknown"
        if provider == catalog.CF and not key:
            return "unknown"
        query, game, until = wish.get("text", ""), self.core.SERVER_GAME_VERSION, time.time() + self.patience
        self.mod_loader = self.mod_loader or loader
        tabs = [[f"store {kind} {name}", name] for name in (catalog.MR, catalog.CF)] if key else []

        def work():
            try:
                found, total, after = mod_catalog.search(provider, query, game, loader if kind == "mods" else "", key, int(offset or 0), True, kind)
            except Exception as error:
                return dict(ok=True, title=say(SHOPS[kind][0]), find=say(SHOPS[kind][1]), tabs=tabs, at=f"store {kind} {provider}", note=say(trust.explain(error)), groups=[])
            if len(self.phone_found) > 2000:
                self.phone_found = {}
            self.phone_found.update({f"{project.provider}:{project.id}": project for project in found})
            self.pictures([project.icon for project in found], until)
            return dict(ok=True, title=say(SHOPS[kind][0]), find=say(SHOPS[kind][1]), tabs=tabs, at=f"store {kind} {provider}", next=f"store {kind} {provider} {after}" if after < total else "",
                        groups=[dict(title="", rows=[self.offer(say, kind, project) for project in found])])
        return work

    def offer(self, say, kind, project):
        """A mod or pack with the button to install it."""
        name = f"{project.provider}:{project.id}"
        look = self.mod_look(project) if kind == "mods" else self.pack_look(kind, project)
        words = look.get("badge") or (look["button"] if look.get("button") in ("Waiting", "Installing") else "")
        buttons = [] if words else [row("button", f"store/{kind}/{name}", say("Install"), style="main", form=self.before_install(say, kind))]
        buttons += [row("page", f"builds {kind} {name}", say("Versions")), row("link", project.link, say("Open the page"))] if project.link.startswith("https://") else []
        count = say(f"{project.downloads:,} downloads") if project.downloads else ""
        return row("item", "project " + name, project.title, project.description, more="  ·  ".join(filter(None, (project.author, count))), symbol="shippingbox" if kind == "mods" else "photo" if kind == "textures" else "doc.text",
                   art=self.small("store " + name, market.PICTURES.get(project.icon)), mark=say(words) if words else "", buttons=buttons)

    def before_install(self, say, kind):
        """Only mods need the server off."""
        return self.restarts(say, "Add mods now?", "The server saves the world, installs the mod and starts again.", "Restart and install") if kind == "mods" else None

    def page_builds(self, say, rest, wish):
        kind, _, name = rest.partition(" ")
        project = self.phone_found.get(name)
        if project is None or kind not in SHOPS:
            return "missing"
        game, loader = self.core.SERVER_GAME_VERSION, self.store_loader()
        wanted = [(game, each) for each in mod_catalog.family(loader, game)] if kind == "mods" else [(game, "")]

        def work():
            try:
                found = mod_catalog.builds(project.provider, project.id, wanted, hosting.load_key(), kind)
            except Exception as error:
                return dict(ok=True, title=project.title, note=say(trust.explain(error)), groups=[])
            fits = [build for build in found if (all(mod_catalog.fits(build, game, loader)) if kind == "mods" else not game or game in build.games)][:40]
            self.phone_builds = {build.file: build for build in fits}
            rows = [row("item", "build " + build.file, build.name, build.file, more="  ·  ".join(filter(None, (build.date[:10], build.stage and say(build.stage)))), symbol="shippingbox",
                        buttons=[row("button", f"store/{kind}/{name} {build.file}", say("Install"), form=self.before_install(say, kind))]) for build in fits]
            return dict(ok=True, title=project.title, note="" if rows else say("There is no version for this server."), groups=[dict(title="", rows=rows)])
        return work

    phone_builds = {}

    def act_store(self, what, name, value, _):
        name, _, file = name.partition(" ")
        project, build = self.phone_found.get(name), self.phone_builds.get(file) if file else None
        if what not in SHOPS or project is None or file and build is None:
            return "missing"
        if what == "mods":
            self.mod_loader = self.mod_loader or self.store_loader()
            self.phone_installs.add((project.provider, project.id))
            self.install_project(dataclasses.replace(project, extra=build) if build else project, sure=True)
        else:
            self.install_pack(what, project, build, sure=True)
        self.say(f"Getting {project.title}")
        return dict(again=1)

    # The modpack

    def page_pack(self, say, _, wish):
        note, fresh, change = self.followed, self.fresh_pack, self.pack_change
        if not note:
            if not self.offered_pack:
                return "missing"
            return dict(title=say("Modpack"), groups=[dict(title="", rows=[
                row("item", "offered", self.pack_name(self.offered_pack), say("Was this server made from this modpack?"), symbol="shippingbox", buttons=[row("button", "pack/yes", say("Yes"), style="main")])])])
        rows, groups = [row("item", "state", self.pack_name(whole=True), "\n".join(map(say, self.pack_state().split("\n"))), symbol="shippingbox")], []
        if fresh and not self.renewing:
            self.preview_pack()
            gone = change.gone if change else []
            text = say("The new version no longer has them. Their blocks and items disappear from your world. A backup is made first, so you can go back.") if gone else say(
                "The server saves the world, makes a backup and starts again with the new version. Your friends need it too before they can join.")
            rows.append(row("button", "pack/update/" + mark_of("\n".join(sorted(gone))), say("Try it again" if fresh.id in note.get("failed", {}) else "Update now"), symbol="arrow.up.circle", style="main",
                            form=form(say("These mods disappear") if gone else say("Update the modpack now?"), (", ".join(gone[:12]) + ("…" if len(gone) > 12 else "") + "\n\n" if gone else "") + text,
                                      say("Update anyway" if gone else "Update now"), bool(gone))))
        before = follow.way_back(self.folder, note)
        if before and not self.renewing:
            rows.append(row("button", "pack/back", say(f"Go back to {before[1].get('number') or lang.t('the earlier version')}"), symbol="arrow.uturn.backward",
                            form=form(say(f"Go back to {self.pack_name(before[1])}?"), say(self.what_returns(before[0])), say("Go back"), True)))
        if note.get("project"):
            rows.append(row("switch", "pack/auto", say("Update this modpack by itself"), say("Only while nobody is playing. If mods would disappear from your world, you are asked first."), value=str(bool(note.get("auto"))).lower()))
        link = follow.page(note)
        if link:
            rows += [row("share", "pack/link", say("Copy link for friends"), text=link, symbol="square.and.arrow.up"), row("link", link, say("Open the page"), symbol="safari")]
        groups.append(dict(title="", rows=rows))
        for title, names in (("These mods disappear", change.gone), ("New mods", change.added), ("Newer versions", change.newer)) if fresh and change else ():
            if names:
                groups.append(dict(title=f"{say(title)}  ·  {len(names)}", rows=[row("info", title, "", ", ".join(names[:80]) + ("…" if len(names) > 80 else ""))]))
        if fresh and self.pack_words:
            words = re.sub(r"(?s)<[^>]+>", "", re.sub(r"(?i)<(br|/p|/li|/h\d)[^>]*>", "\n", self.pack_words if self.pack_html else article.to_html(self.pack_words)))
            groups.append(dict(title=say("What its author writes"), rows=[row("info", "words", "", re.sub(r"\n{3,}", "\n\n", words).strip()[:4000])]))
        if not fresh and self.other_pack:
            groups.append(dict(title="", rows=[row("info", "other", "", say(f"For Minecraft {self.other_pack.game} there is already version {self.other_pack.number}. Worlds do not always survive such a step, so make a new server from the pack for it."))]))
        return dict(title=say("Modpack"), groups=groups, again=3 if self.renewing or fresh and change is None and not self.pack_words else 0)

    def act_pack(self, what, name, value, _):
        if what == "yes" and self.offered_pack:
            self.accept_pack()
        elif what == "update" and self.fresh_pack:
            gone = set(self.pack_change.gone) if self.pack_change else set()
            if name != mark_of("\n".join(sorted(gone))):
                return "changed"  # The phone has asked about another list of mods.
            self.phone_agreed = gone
            self.update_pack()
        elif what == "back":
            self.leave_version(sure=True)
        elif what == "auto" and self.followed.get("project"):
            self.keep_pack(auto=value == "true")
        else:
            return "missing"
        return None

    # Every line of server.properties

    def page_all(self, say, _, wish):
        notes = {rule[0]: rule[2] for group in (*rules_page.SWITCHES.values(), *rules_page.NUMBERS.values()) for rule in group}
        titles = {"gamemode": "Game mode", "difficulty": "Difficulty", "server-port": "Server port",
                  **{rule[0]: rule[1] for group in (*rules_page.SWITCHES.values(), *rules_page.NUMBERS.values()) for rule in group}}
        rows = []
        for record in self.core.load_server_properties(self.server_properties_path()):
            if record["type"] != "prop" or record["key"] == "motd":
                continue
            key, value = record["key"], record["value"].strip()
            if key in rules_page.WRITTEN:
                value = self.core.decode_motd_value(value)
            hidden = self.secret(key)
            title, note = say(titles[key]) if key in titles else key.replace("-", " ").replace(".", " ").capitalize(), say(notes[key]) if key in notes else key
            if value in ("true", "false"):
                ask = dict(zip(("title", "text", "yes"), map(say, rules_page.UNCHECKED[:3])), at="false") if key == "online-mode" else None
                rows.append(row("switch", "all/" + key, title, note, value=value, ask=ask))
            elif key in rules_page.CHOICES:
                choices = rules_page.CHOICES[key]
                rows.append(row("choice", "all/" + key, title, note, value=self.chosen(key, choices, choices[0]).lower(), choices=[[choice.lower(), say(choice)] for choice in choices]))
            elif key == "server-port":
                rows.append(row("number", "all/" + key, title, say("25565 is the normal one. If you use Playit, change the tunnel to match."), value=value, least=1, most=65535))
            elif re.fullmatch(r"-?\d{1,9}", value) and not hidden and key not in rules_page.WRITTEN:  # Those only look like numbers.
                rows.append(row("number", "all/" + key, title, note, value=value))
            else:
                rows.append(dict(row("text", "all/" + key, title, note, hint="••••••" if hidden and value else say("Empty"), secret=hidden), value="" if hidden else value))
        return dict(title=say("All settings"), here=say("Find a setting"), groups=[dict(title="", rows=rows)])

    def act_all(self, key, _, value, __):
        records = {record["key"]: record["value"].strip() for record in self.core.load_server_properties(self.server_properties_path()) if record["type"] == "prop"}
        if key not in records or key == "motd":
            return "unknown"
        known = {rule[0] for group in (*rules_page.SWITCHES.values(), *rules_page.NUMBERS.values()) for rule in group} | set(rules_page.CHOICES)
        if key in known:
            return self.set_from_phone(dict(key=key, value=value))
        old = records[key]
        if old in ("true", "false") and value not in ("true", "false") or key not in rules_page.WRITTEN and re.fullmatch(r"-?\d{1,9}", old) and not re.fullmatch(r"-?\d{1,9}", value):
            return "value"
        if key == "server-port" and not 1 <= int(value) <= 65535 or key == "level-name" and not re.fullmatch(r"\w[\w .()-]{0,60}(?<![ .])", value):
            return "value"  # The name of the world is a folder on this computer. A phone must not lead out of the server with it.
        answer = self.effect(self.set_rule(key, value))
        if key == "level-name":
            self.read_rules, self.rules_now = None, {}
        return answer

    # The entry in the server list

    def page_list(self, say, _, wish):
        entry, rows = self.load_list(), []
        for index, frame in enumerate(entry["frames"]):
            bare = "  /  ".join(filter(None, (" ".join(line.split()) for line in CODES.sub("", frame).split("\n"))))
            rows.append(row("page", f"text {index}", bare or say("Empty"), motd=frame, symbol="textformat"))
        rows.append(row("button", "list/add", say("Add a text"), symbol="plus", form=form(say("Add a text"), say("Two lines have room. The color comes afterwards."), say("Save"), fields=[(listing.PLAIN, "", 2)])))
        icons = listing.pictures(self.console_folder(), entry)
        pictures = []
        for index, path in enumerate(icons):
            pictures.append(row("item", f"icon {index}", say("Picture") + (f" {index + 1}" if len(icons) > 1 else ""), art=self.icon(path), symbol="photo", buttons=[
                row("button", f"list/turn/{index}", say("Turn"), symbol="rotate.right"),
                row("button", f"list/lose/{index}", say("Remove"), symbol="trash", form=form(say("Remove"), say("This cannot be undone."), say("Remove"), True))]))
        pictures.append(row("picture", "list/picture", say("Add a picture"), say("Choose one from your photos. Several take turns in the living entry."), symbol="photo.badge.plus"))
        live = [row("switch", "list/on", say("Living entry"), say("Shows the next text and picture at every refresh, with exact colors. Changes count without a restart. "
                                                                  "Off: only the first text and picture, in Minecraft's 16 colors."), value=str(entry["on"]).lower())]
        if entry["on"] and max(len(entry["frames"]), len(icons)) > 1:
            live.append(row("choice", "list/order", say("Order"), value=entry["order"], choices=[[order, say(order)] for order in listing.ORDERS]))
        live.append(row("text", "list/hover", say("When friends point at the player count"), value=entry["hover"], lines=3))
        return dict(title=say("Server list"), groups=[dict(title=say("Texts"), rows=rows), dict(title=say("Pictures"), rows=pictures), dict(title="", rows=live)])

    def page_text(self, say, rest, wish):
        frames = self.load_list()["frames"]
        if not rest.isdigit() or int(rest) >= len(frames):
            return "missing"
        frame = frames[int(rest)]
        parts = listing.parse(frame)
        styles = parts[0][2] if parts else ""
        swatches = [[color, color] for color in listing.MC_COLORS.values()] + [[",".join(blend), ",".join(blend)] for blend in list_page.BLENDS]
        rows = [dict(row("motd", "shown", ""), motd=frame),
                row("text", f"list/text/{rest}", say("Text"), say("Two lines have room."), value=CODES.sub("", frame), lines=2),
                row("colors", f"list/paint/{rest}", say("Colors"), say("Exact colors and blends need the living entry. Without it, Minecraft shows the closest of its 16 colors."), choices=swatches)]
        rows += [row("switch", f"list/{code}/{rest}", say(title), value=str(code in styles).lower()) for title, code in list_page.STYLES]
        if len(frames) > 1:
            rows.append(row("button", f"list/drop/{rest}", say("Remove"), symbol="trash", style="danger", form=form(say("Remove"), say("This cannot be undone."), say("Remove"), True)))
        return dict(title=say("Text"), groups=[dict(title="", rows=rows)])

    @staticmethod
    def icon(path):
        try:
            data = path.read_bytes()
            return base64.b64encode(data).decode() if len(data) < 40000 else ""
        except OSError:
            return ""

    def act_list(self, what, name, value, _):
        entry = self.load_list()
        frames, at = entry["frames"], int(name) if name.isdigit() else 0
        clean = lambda text: "\n".join(line.rstrip() for line in text.replace("§", "").split("\n")[:2])
        if what in ("text", "paint", "drop", *(code for _, code in list_page.STYLES)):
            if at >= len(frames):
                return "missing"
            parts = listing.parse(frames[at])
            styles, colors = parts[0][2] if parts else "", [color for _, color, _ in parts if color]
            if what == "drop":
                if len(frames) < 2:
                    return "value"
                del frames[at]
            elif what == "text":
                if not clean(value).strip():
                    return "value"
                first, last = (colors or [""])[0], (colors or [""])[-1]
                blend = next((blend for blend in list_page.BLENDS if (blend[0], blend[-1]) == (first, last)), (first, last) if first != last else (first,) if first else ())
                frames[at] = painted(clean(value), blend, styles)
            elif what == "paint":
                blend = tuple(value.split(","))
                if value and not all(re.fullmatch("#[0-9A-F]{6}", color) for color in blend) or len(blend) > 8:
                    return "value"
                frames[at] = painted(frames[at], blend if value else (), styles)
            else:
                kept = "".join(code for _, code in list_page.STYLES if (value == "true" if code == what else code in styles))
                text = "".join(f"{'§' + (next((code for code, known in listing.MC_COLORS.items() if known == color), color)) if color else '§r'}{''.join('§' + style for style in kept)}{text}"
                               for text, color, _ in parts)
                frames[at] = text[2:] if text.startswith("§r") else text
        elif what == "add":
            if not clean(value).strip() or len(frames) > 49:
                return "value"
            frames.append(clean(value))
        elif what == "on":
            entry["on"] = value == "true"
            if entry["on"] and self.read_property_value("prevent-proxy-connections") == "true":
                self.update_property_value("prevent-proxy-connections", "false")  # It would turn away everyone who comes through the relay.
                self.keep_rule("prevent-proxy-connections", "false")
        elif what == "order" and value in listing.ORDERS:
            entry["order"] = value
        elif what == "hover":
            entry["hover"] = value.replace("§", "").strip()[:600]
        elif what in ("picture", "turn", "lose"):
            return self.change_icon(entry, what, at, value)
        else:
            return "unknown"
        answer = self.save_entry(entry)
        return dict(answer or {}, gone=True) if what == "drop" and not isinstance(answer, str) else answer  # Its page has nothing left to show.

    def save_entry(self, entry):
        if not self.store_list(entry):
            return None
        first = self.core.encode_motd_value(listing.classic(entry["frames"][0]) or listing.PLAIN)
        changed = first != self.read_property_value("motd")
        if changed:
            self.update_property_value("motd", first)
            self.keep_rule("motd", first)
        running = self.process is not None
        if running and (bool(self.relay) != entry["on"] or changed and not self.relay):
            self.waits = True
            self.say("Saved. The server uses it after a restart.")
        elif self.relay:
            self.say("Saved. Friends see it at their next refresh.", neon.LIME)
        elif not entry["on"] and (len(entry["frames"]) > 1 or entry["pictures"] or entry["hover"] or any("§#" in frame for frame in entry["frames"])):
            self.say("Turn on the living entry so friends see this.")
        else:
            self.say("Saved", neon.LIME)
        self.fresh_page("Server list")
        return None

    def change_icon(self, entry, what, at, value):
        """Pictures belong to the entry that is saved, not to one that is being written on the computer."""
        self.entry, icons = entry, listing.pictures(self.console_folder(), entry)
        if what == "picture":
            try:
                with Image.open(io.BytesIO(base64.b64decode(value, validate=True))) as image:
                    if image.format not in ("PNG", "JPEG") or image.width * image.height > 2048 ** 2:
                        return "value"
                    self.add_icon(image)
            except (binascii.Error, OSError, ValueError):
                return "value"
        elif at >= len(icons):
            return "missing"
        elif what == "turn":
            with Image.open(icons[at]) as image:
                turned = image.convert("RGBA").rotate(-90)
            self.write_icon(turned, icons[at])
        elif icons[at] == self.server_icon_path() and entry["pictures"]:  # The next one moves up.
            (self.console_folder() / "pictures" / entry["pictures"].pop(0)).replace(icons[at])
        else:
            entry["pictures"] = [name for name in entry["pictures"] if name != icons[at].name]
            icons[at].unlink()
        return self.save_entry(entry)

    # Another world

    def page_worlds(self, say, _, wish):
        servers = [server for server in hosting.recent_servers() if server.resolve() != self.folder.resolve()]
        game, code, running = self.core.SERVER_GAME_VERSION, wish.get("lang") or "en", self.process is not None

        def work():
            rows, found = [], worlds.on_this_pc(servers)
            self.phone_worlds = {mark_of(world["path"]): world for world in found}
            for world in found[:200]:
                key, late = mark_of(world["path"]), worlds.newer(world["version"], game)
                art = ""
                if (world["path"] / "icon.png").is_file():
                    art = self.icon(world["path"] / "icon.png")
                other = world["version"] and worlds.number(world["version"]) != worlds.number(game)
                text = (f"It was last played in Minecraft {world['version']}. This server runs {game} and will probably not open it." if late else
                        f"It comes from Minecraft {world['version']}. Minecraft {game} updates it at the first start." if other else "")
                text = "\n\n".join(filter(None, (say(text) if text else "", say("Your current world moves to the backups. The original stays where it is."),
                                                 say("The server saves the old world, swaps in the new one and starts again.") if running else "")))
                source = "  ·  ".join(filter(None, (world["version"], say(world["source"]), lang.day(world["when"], code) if world["when"] else "")))
                rows.append(row("item", key, world["name"], source, art=art, symbol="globe.europe.africa", mark=say("Too new for this server") if late else "", tone="waiting" if late else "",
                                buttons=[row("button", "worlds/use/" + key, say("Use"), style="" if late else "main",
                                             form=form(world["name"], text, say("Try it anyway" if late else "Use this world"), bool(late)))]))
            fresh = row("button", "worlds/new", say("New world"), symbol="sparkles", form=form(say("A new world?"), "\n\n".join(map(say, filter(None, (
                "Your current world moves to the backups, where you can bring it back." if self.world_folder().is_dir() else "This server has no world right now. Minecraft makes one at the next start.",
                "If you want a certain world, type its seed. Leave it empty for a surprise.",
                "The server stops, the old world moves to the backups, and Minecraft makes a new one." if running else "")))), say("Make a new world"), fields=[(say("Seed"), "", 1)]))
            return dict(ok=True, title=say("Bring a world"), here=say("Find a world"), note="" if rows else say("No worlds were found on the PC. A ZIP or a folder can be chosen there, under Worlds."), groups=[dict(title="", rows=[fresh]), dict(title="", rows=rows)])
        return work

    def act_worlds(self, what, name, value, _):
        if what == "new":
            if self.process is None and self.is_server_reachable():
                return "port"
            if self.backing_up:
                return "busy"
            self.new_world(value, sure=True)
            return None
        world = (self.phone_worlds or {}).get(name)
        if what != "use" or world is None or not world["path"].is_dir():
            return "missing"
        if self.process is None and self.is_server_reachable():
            return "port"
        if self.backing_up:
            return "busy"
        self.use_world(world["path"], world["name"], sure=True)
        return None

    # Friends

    def page_friends(self, say, _, wish):
        port, address = self.active_port or self.get_server_port(), self.playit_address_var.get().strip()
        near = [f"{each}:{port}" if port != 25565 else each for each in self.lan]
        rows = [row("text", "friends/address", say("Public address"), say("The address your friends type into Minecraft, wherever they are."), value=address, hint="name.playit.gg")]
        if address:
            rows.insert(0, row("share", "friends/invite", say("Invitation"), self.invitation(address, say), text=self.invitation(address, say), symbol="envelope"))
        tail = [row("number", "all/server-port", say("Server port"), say("25565 is the normal one. If you use Playit, change the tunnel to match."), value=str(self.get_server_port()), least=1, most=65535)]
        wrong = self.astray()
        if wrong:
            tail.insert(0, row("button", "friends/port", say(f"Use port {wrong[1]}"), say(f"Your tunnel leads to port {wrong[1]}, but this server uses port {port}. Friends far away can't join like this."),
                               symbol="arrow.triangle.branch", style="main"))
        home = [row("share", "friends/near/" + each, each, say("For friends on your Wi-Fi"), text=self.invitation(each, say), symbol="wifi") for each in near]
        tunnel = [row("switch", "friends/playit", say("Start Playit with the server"), say("Turn this on if Playit does not already start with Windows."), value=str(bool(self.auto_start_playit_var.get())).lower()),
                  row("link", TUNNELS, say("Open tunnels"), say(f"The tunnel leads to 127.0.0.1:{port} on the PC."), symbol="safari")]
        return dict(title=say("Friends"), groups=[dict(title=say("Friends anywhere"), rows=rows), dict(title=say("Friends on your Wi-Fi"), rows=home),
                                                  dict(title="Playit", note=say("Playit is a free service that gives your PC a public address. You do this once."), rows=tunnel + tail)])

    def act_friends(self, what, _, value, __):
        if what == "address":
            self.set_address(value)
            return None if self.playit_address_var.get() == re.sub(r"^\w+://", "", value.strip()).rstrip("/") else dict(refused=True)
        if what == "port":
            wrong = self.astray()
            return self.effect(self.set_rule("server-port", str(wrong[1]))) if wrong else "missing"
        if what != "playit":
            return "unknown"
        if value == "true" and not Path(self.playit_path_var.get().strip()).is_file() and not hosting.playit_path():
            self.say("Install Playit first.", neon.AMBER)
            return dict(refused=True)
        self.auto_start_playit_var.set(value == "true")
        self.switch_playit()
        return None

    # What went wrong

    def page_trouble(self, say, _, wish):
        groups, failed = [], self.status_var.get() == "FAILED"
        if failed:
            causes, rows = self.causes[:3] or [doctor.Cause(doctor.NOTHING_KNOWN)], []
            self.blamed = [mod for mod in (self.blame(cause) for cause in self.causes) if mod]
            for index, cause in enumerate(causes):
                mod, buttons = self.blame(cause), []
                if mod:
                    alone = len(self.blamed) == 1
                    buttons = [row("button", f"trouble/{'solve' if alone else 'off'}/{modinfo.name_of(mod)[0]}", say("Turn it off and start" if alone else "Turn it off"), style="main")]
                elif cause.kind == "missing" and cause.needs and self.store_loader():
                    buttons = [row("page", "store mods", say("Find it"), text=str(cause.needs), style="main")]
                elif cause.kind in ("less memory", "more memory"):
                    buttons = [row("page", "settings", say("Change memory"), style="main")]
                elif cause.kind == "duplicate":
                    buttons = [row("page", "mods", say("Open Mods"), style="main")]
                elif cause.kind == "world":
                    buttons = [row("page", "backups", say("Backups"), style="main")]
                rows.append(row("item", f"cause {index}", "", say(cause), symbol="exclamationmark.triangle", tone="alarm", buttons=buttons))
            if len(self.blamed) > 1:
                rows.insert(0, row("button", "trouble/all", say("Turn them all off and start"), symbol="wand.and.stars", style="main"))
            groups.append(dict(title=say("What went wrong"), rows=rows))
        if self.fixes:
            groups.append(dict(title=say("Fixed for you"), rows=[row("info", f"fix {index}", "", say(text), symbol="checkmark.circle", tone="ready") for index, text in enumerate(self.fixes[:20])] +
                               [row("button", "trouble/read", say("OK"))]))
        return dict(title=say("What went wrong" if failed else "Fixed for you"), groups=groups, note="" if groups else say("Everything is fine again."))

    def act_trouble(self, what, name, value, _):
        if what == "read":
            self.forget_fixes()
            return None
        if self.status_var.get() != "FAILED" or self.process is not None:
            return "busy"
        self.blamed = [mod for mod in (self.blame(cause) for cause in self.causes) if mod]
        if what == "all" and self.blamed:
            self.repair_disable()
        elif what in ("solve", "off"):
            mod = next((mod for mod in self.blamed if modinfo.name_of(mod)[0] == name), None)
            if mod is None:
                return "missing"
            self.repair_disable(mod, what == "solve")
        else:
            return "unknown"
        return None

    # Voxtide itself

    def page_voxtide(self, say, _, wish):
        fresh, rows = self.fresh_release, []
        note = say("Installing. Voxtide opens again in a moment.") if self.updating else say(
            f"Version {fresh.version} is ready. You have {version.VERSION}." if fresh else f"You have version {version.VERSION}. Windows installs new ones by itself." if system.STORE else
            f"You have version {version.VERSION}. That is the newest one known.")
        rows.append(row("item", "state", "Voxtide", note, symbol="arrow.down.app"))
        if fresh and not self.updating and self.can_update():
            rows.append(row("button", "voxtide/update", say("Update now"), symbol="arrow.up.circle", style="main", form=form(
                say("Install the new version?"), say("The server saves the world, stops and starts again with the new version. That takes a moment.") if self.process is not None else
                say("The console closes for a moment and opens again with the new version."), say("Update now"))))
        elif not self.updating:
            rows.append(row("button", "voxtide/look", say("Check again"), symbol="arrow.clockwise"))
        rows.append(row("link", version.PAGE + "/releases", say("On GitHub"), symbol="safari"))
        groups = [dict(title="", rows=rows)]
        if fresh:
            words = update.mine(fresh.notes, wish.get("lang") or "en")
            groups.append(dict(title=say("What's new") + f"  ·  {fresh.version}", rows=[row("info", "notes", "", re.sub(r"[*_`#]+", "", words).strip()[:4000])]))
        return dict(title=say("Voxtide on the PC"), groups=groups, again=3 if self.updating else 0)

    def can_update(self):
        """Only the finished program can replace itself, and the one from the Store leaves that to Windows."""
        return bool(getattr(sys, "frozen", False)) and not system.STORE

    def act_voxtide(self, what, _, value, __):
        if what == "look":
            self.look_for_updates(True)
            return dict(again=2.5)
        if what != "update" or not self.fresh_release or not self.can_update():
            return "unknown"
        self.update_sure = True
        self.start_update()
        return None
