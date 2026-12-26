"""What a phone can change on a server besides starting it: settings, game rules, backups and mods.

The computer sends names and explanations along, in the language of the phone. So the app only has to know what a switch, a
choice and a number look like, and shows new settings without an update of its own.
"""
import base64
import io
import json
import re
import threading
import time

import gamerules
import lang
import modinfo
import neon
import rules_page

NUMBER = re.compile(r"-?\d{1,10}(\.\d{1,6})?")


class PhoneOptions:
    """Mixed into the console. Every wish answers with a word that says why not, with a dict, or with work for another thread."""

    phone_words, phone_art, phone_news, told_news, waits = {}, {}, None, 0.0, False
    patience = 7  # Seconds. After twelve the phone would hear that the console does not answer.

    def grant_option(self, wish):
        do, busy = wish["do"], self.checking or self.backing_up or self.installing_mods or bool(self.after_stop)
        if do in ("restore", "drop", "mod") and busy:
            return "busy"
        return dict(pages=self.phone_places, page=self.describe_page, act=self.act_from_phone, options=self.phone_settings, option=self.set_from_phone, rules=self.phone_rules, rule=self.rule_from_phone, backups=self.phone_backups,
                    restore=self.restore_from_phone, drop=self.drop_from_phone, mods=self.phone_mods, mod=self.mods_from_phone)[do](wish)

    # Settings

    def phone_settings(self, wish):
        def say(text):
            return lang.into(wish.get("lang"), text)
        groups = []
        for name in ("Play", "World", "Access"):
            rows = []
            if name == "Play":
                rows += [dict(kind="choice", key=key, title=say(title), value=self.chosen(key, choices, default).lower(), choices=[[choice.lower(), say(choice)] for choice in choices])
                         for key, title, choices, default in rules_page.CHOOSERS]
            for key, title, note, default in rules_page.SWITCHES[name]:
                if self.exists(key):
                    row = dict(kind="switch", key=key, title=say(title), note=say(note), value=str(self.rule(key, default)).lower())
                    if key == "online-mode":
                        row["ask"] = dict(zip(("title", "text", "yes"), map(say, rules_page.UNCHECKED[:3])), at="false")
                    rows.append(row)
            for key, title, note, default, (low, high), (least, most) in rules_page.NUMBERS.get(name, ()):
                if self.exists(key):
                    rows.append(dict(kind="number", key=key, title=say(title), note=say(note), value=self.rule(key, default), low=low, high=high, least=least, most=most))
            groups.append(dict(title=say(name), rows=rows))
        top = self.most_memory()
        groups.append(dict(title="Voxtide", rows=[
            dict(kind="number", key="@memory", title=say("Memory for Minecraft"), note=say("This PC has {} GB. Leave some for Windows and your own game.").format(self.memory[0]),
                 value=self.max_ram_var.get(), low=1, high=top, least=1, most=top, unit="GB"),
            dict(kind="switch", key="@repair", title=say("Fix start problems by itself"),
                 note=say("Turns off mods that cannot run on a server, installs what is missing and tries again. Nothing is deleted."), value=str(bool(self.auto_repair_var.get())).lower())]))
        return dict(ok=True, groups=groups)

    def most_memory(self):
        return max(2, self.memory[0] - 2)

    def set_from_phone(self, wish):
        key, value = wish.get("key", ""), wish.get("value", "")
        if key in ("@repair", "@backup"):
            if value not in ("true", "false"):
                return "unknown"
            (self.auto_repair_var if key == "@repair" else self.auto_backup_var).set(value == "true")
            return dict(ok=True, effect="saved") if self.persist_config() else "failed"
        if key == "@memory":
            if not value.isdigit() or not 1 <= int(value) <= self.most_memory():
                return "value"
            self.max_ram_var.set(str(int(value)))
            return self.effect(self.save_memory())
        switches = {rule[0] for group in rules_page.SWITCHES.values() for rule in group}
        limits = {rule[0]: rule[5] for group in rules_page.NUMBERS.values() for rule in group}
        choices = {key: [choice.lower() for choice in names] for key, _, names, _ in rules_page.CHOOSERS}
        if key in switches:
            if value not in ("true", "false"):
                return "value"
            effect = self.turn(key, value == "true")
        elif key in limits:
            if not value.isdigit() or not limits[key][0] <= int(value) <= limits[key][1]:
                return "value"
            effect = self.set_rule(key, str(int(value)))
        elif key in choices:
            if value not in choices[key]:
                return "value"
            effect = self.set_rule(key, value)
        else:
            return "unknown"
        shown = self.rule_shown.get(key)  # The page on the computer shows it as well.
        if shown is not None:
            shown.set(value == "true" if key in switches else value.capitalize() if key in choices else value)
        return self.effect(effect)

    @staticmethod
    def effect(effect):
        return dict(ok=True, effect=effect) if effect else "failed"

    # Game rules

    def phone_rules(self, wish):
        found, later, code, folder = self.game_rules(), set(self.rules_later), wish.get("lang"), self.core.get_mods_dir(self.folder)
        game, mods = self.core.SERVER_GAME_VERSION, self.core.SERVER_MOD_LOADER != "vanilla"

        def work():
            texts = self.rule_words(code, game, folder)
            order, groups = {name: index for index, name in enumerate(gamerules.KNOWN)}, []
            for group in gamerules.TABS:
                rows = []
                for name in sorted((name for name in found if gamerules.group(name) == group), key=lambda name: (order.get(gamerules.plain(name), 999), name.lower())):
                    title, note = gamerules.describe(name, texts)
                    value, usual = found[name], gamerules.normal(name)
                    rows.append(dict(kind="switch" if value in ("true", "false") else "number", key=name, title=title, note=note, value=value, later=name in later,
                                     **(dict(usual=usual) if usual is not None else {})))
                if rows and (mods or group != "From mods"):
                    groups.append(dict(title=lang.into(code, group), rows=rows))
            return dict(ok=True, groups=groups)
        return work

    def rule_words(self, code, game, mods):
        """Names and explanations of the rules in the phone's language. Without internet, or when it takes too long, the names are readable English."""
        if code not in self.phone_words:
            found, until = {}, time.time() + self.patience

            def learn(name, *source):
                try:
                    found[name] = source[0](*source[1:])
                except Exception as error:
                    neon.log(error)
                if len(found) == 2:  # Only what is complete is kept. Until then every visit tries again.
                    self.phone_words = {**self.phone_words, code: gamerules.index({**found["mods"], **found["official"]})}
            workers = [threading.Thread(target=learn, args=args, daemon=True) for args in (("official", gamerules.official, game, code), ("mods", gamerules.of_mods, mods, code))]
            for worker in workers:
                worker.start()
            for worker in workers:
                worker.join(max(0, until - time.time()))
            if code not in self.phone_words:
                return gamerules.index({**found.get("mods", {}), **found.get("official", {})})
        return self.phone_words[code]

    def rule_from_phone(self, wish):
        name, value, now = wish.get("key", ""), wish.get("value", ""), self.game_rules()
        if name not in now:
            return "unknown"
        if not (value in ("true", "false") if now[name] in ("true", "false") else NUMBER.fullmatch(value)):
            return "value"
        return self.effect(self.set_game_rule(name, value))

    # Backups

    def phone_backups(self, wish):
        rows = [dict(key=path.name, before=path.is_dir(), name=path.stem, when=int(when.timestamp()) if when else 0, size=0 if path.is_dir() else path.stat().st_size) for path, when in self.backups()]
        return dict(ok=True, backups=rows, after=bool(self.auto_backup_var.get()))

    def backup_named(self, name):
        """Only what is in the list. A phone never names a path."""
        return next((path for path, _ in self.backups() if path.name == name), None)

    def restore_from_phone(self, wish):
        path = self.backup_named(wish.get("key"))
        if not path:
            return "missing"
        if self.process is None and self.is_server_reachable():
            return "port"
        self.root.after(1, lambda: self.bring_world(path, sure=True))
        return ""

    def drop_from_phone(self, wish):
        path = self.backup_named(wish.get("key"))
        return "missing" if not path else "" if self.drop_backup(path) else "failed"

    # Mods

    def phone_mods(self, wish):
        mods = self.core.list_mod_files(self.folder) if self.core.SERVER_MOD_LOADER != "vanilla" else []
        care, code, until = dict(self.care.off), wish.get("lang"), time.time() + self.patience
        self.learn_mods(mods)

        def work():
            rows = []
            while time.time() < until and not all(self.mod_info.get(modinfo.name_of(mod)) for mod in mods):
                time.sleep(.05)
            for mod in mods:  # Whatever is not read by then shows the name of its file.
                name, info = modinfo.name_of(mod)[0], self.mod_info.get(modinfo.name_of(mod)) or {}
                rows.append(dict(key=name, title=info.get("name") or name, version=info.get("version") or "", note=lang.into(code, care[name]) if not mod["enabled"] and name in care else info.get("about") or "",
                                 on=mod["enabled"], art=self.small(name, info.get("art"))))
            return dict(ok=True, mods=sorted(rows, key=lambda row: row["title"].lower()))
        return work

    def small(self, name, art):
        """A mod's picture for the phone, small enough that a hundred of them arrive at once."""
        if art is None:
            return ""
        known = self.phone_art.get(name)
        if not known or known[0] is not art:
            out, picture = io.BytesIO(), art.convert("RGBA")
            picture.thumbnail((88, 88))
            picture.save(out, "WEBP", quality=80)
            known = art, base64.b64encode(out.getvalue()).decode()
            self.phone_art = {**self.phone_art, name: known}
        return known[1]

    def mods_from_phone(self, wish):
        """Several at once, so that the server restarts only once."""
        try:
            wanted = {str(name): on is True for name, on in json.loads(wish.get("value") or "{}").items()}
        except (ValueError, AttributeError):
            return "value"
        mods = [mod for mod in self.core.list_mod_files(self.folder) if wanted.get(modinfo.name_of(mod)[0], mod["enabled"]) != mod["enabled"]]
        if self.process is None and self.is_server_reachable():
            return "port"
        if mods:
            self.root.after(1, lambda: self.switch_mods(mods, sure=True))
        return ""

    def tell_news(self, text, good):
        """The end of something that took a while. The phone shows it once."""
        words = lang.into(self.phone_lang or lang.NOW, text)
        if self.phone_news and self.phone_news[1] == words and time.time() - self.told_news < 3:
            return
        self.told_news = time.time()
        self.phone_news = [(self.phone_news or [0])[0] + 1, words, good]
        self.tell_phone(True)
