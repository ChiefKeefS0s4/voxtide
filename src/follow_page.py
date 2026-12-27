"""The modpack a server was made from: the line on Home, its page, and the update with one press or all by itself."""
import dataclasses
import json
import re
import tempfile
import threading
import time
import tkinter as tk
import webbrowser
import zipfile
from datetime import datetime
from pathlib import Path

import article
import catalog
import cursepack
import doctor
import follow
import hosting
import lang
import modrinth_pack
import neon
import trust
from lang import t

EVERY = 60 * 60  # Seconds between two looks at the store.
QUIET = 3 * 60   # How long nobody has been playing before a server updates its modpack by itself.
# With these the new version is not to blame, so going back would not help.
INNOCENT = {"java", "command", "less memory", "port", "lock", "disk", "net"}


class Closed(Exception):
    """The window closed while a new version was on its way."""


class FollowPage:
    """Mixed into the console window."""

    followed, fresh_pack, other_pack, renewal, renewing, offered_pack = {}, None, None, None, "", {}
    pack_change, pack_words, pack_html, empty_since = None, "", False, None
    phone_agreed = None  # The mods that may disappear, when the wish for an update came from a phone.

    # Finding out

    def watch_pack(self, mended):
        """Called once when the window is up."""
        self.followed = follow.read_note(self.folder)
        if mended:
            self.root.after(1500, lambda: self.say("The last update of the modpack was interrupted. The earlier version is back, and nothing is lost.", neon.AMBER, seconds=12))
        self.refresh_join()

        def work():
            follow.sweep(self.folder)
            if not self.followed:
                try:
                    found = follow.recognise(self.folder, self.core.SERVER_GAME_VERSION, self.mod_kind())
                except (OSError, ValueError, KeyError, TypeError):
                    return  # Offline. It is tried again the next time.
                self._post_ui(lambda: (setattr(self, "offered_pack", found), self.refresh_join()))
        threading.Thread(target=work, daemon=True).start()
        self.root.after(2500, self.look_for_pack)
        self.root.after(20000, self.pack_by_itself)

    def mod_kind(self):
        return self.core.LOADER_NAMES.get(self.core.SERVER_MOD_LOADER, "")

    def look_for_pack(self, again=True):
        if again:
            self.root.after(EVERY * 1000, self.look_for_pack)
        note = self.followed
        if not note.get("project") or self.renewing:
            return

        def work():
            try:
                best, other = follow.look(note, hosting.load_key())
            except (OSError, ValueError, KeyError, TypeError):
                return  # Without being asked, a missing connection is no news.
            self._post_ui(lambda: self.pack_found(note, best, other))
        threading.Thread(target=work, daemon=True).start()

    def pack_found(self, note, best, other):
        if note is not self.followed:
            return
        new = best and (self.fresh_pack is None or best.id != self.fresh_pack.id)
        self.fresh_pack, self.other_pack = best, other
        if new:
            self.pack_change, self.pack_words = None, ""
            if self.renewal is not None and not self.renewing:
                self.forget_renewal()
        self.refresh_join()
        if self.stage.current == "Pack":
            self.fill_pack()

    def accept_pack(self):
        """The host says that the pack was recognised correctly."""
        self.followed, self.offered_pack = dict(self.offered_pack, auto=False), {}
        self.keep_pack()
        self.refresh_join()
        self.look_for_pack(False)

    def keep_pack(self, **changes):
        self.followed.update(changes)
        try:
            follow.save_note(self.folder, self.followed)
        except OSError as exc:
            self.say(trust.explain(exc, follow.NOTE), neon.RED)

    # The line on Home

    def pack_name(self, note=None, number=None, whole=False):
        """Name and version. "Cobbleverse - Pokemon Adventure [Fabric]" is only "Cobbleverse" here, so the version stays readable."""
        note = note or self.followed
        name = note.get("title") or note.get("name") or t("Modpack")
        if not whole:
            short = re.split(r"\s+[-\u2013\u2014|~]\s+|:\s+|\s*[\[(]", name)[0].strip()
            name = short if len(short) > 2 else name
            name = name if len(name) < 33 else name[:31].rstrip() + "\u2026"
        return f"{name} {note.get('number') or '' if number is None else number}".strip()

    def pack_row(self):
        note, fresh = self.followed or self.offered_pack, self.fresh_pack
        if not note:
            return None
        row = lambda text, button="", kind="secondary", color="": neon.Row(self.pack_name(note), text, symbol="package", button=button, kind=kind, color=color, data="pack")
        if self.offered_pack:
            return row("Was this server made from this modpack?", "Yes", "primary")
        if self.renewing:
            return row(self.renewing)
        if fresh and fresh.id in note.get("failed", {}):
            return row(f"Version {fresh.number} did not start here, so this one stays.", "Details")
        if fresh:
            return row(f"Version {fresh.number} is out, also for your friends.", "Update", "primary", neon.LIME)
        mods = self.core.get_mods_dir(self.folder)
        own = sum(f"mods/{path.name}" not in note["files"] for path in mods.glob("*.jar")) if mods.is_dir() and note["files"] else 0
        text = f"Your friends need this version. Own mods: {own}" if own else "Your friends need this version."
        return row(text, "Copy link" if follow.page(note) else "")

    def pack_line_pressed(self, opened=False):
        if self.offered_pack:
            self.accept_pack()
        elif opened or self.renewing or self.fresh_pack and self.fresh_pack.id in self.followed.get("failed", {}):
            self.open_pack_page()
        elif self.fresh_pack:
            self.update_pack()
        elif follow.page(self.followed):
            self.copy_pack_link()
        else:
            self.open_pack_page()

    def copy_pack_link(self):
        self.copy(follow.page(self.followed), "Copied the page of this version. Your friends install the modpack from there.")

    # Its page

    def open_pack_page(self):
        page = self.stage.pages["Pack"]
        for child in page.winfo_children():
            child.destroy()
        inner = tk.Frame(page, bg=neon.BG)
        inner.pack(fill="both", expand=True, padx=(22, 20), pady=(6, 14))
        inner.grid_columnconfigure(0, weight=1)
        inner.grid_rowconfigure(4, weight=1)
        top = tk.Frame(inner, bg=neon.BG)
        top.grid(row=0, column=0, sticky="ew")
        neon.push(top, "Back", lambda: self.show_page(self.rail.choice), "quiet", 80, 42).pack(side="right")
        neon.words(top, self.pack_name(whole=True), 28, bold=True, fit=True, raw=True).pack(side="left", fill="x", expand=True, padx=8)
        self.pack_text = tk.StringVar(self.root)
        neon.words(inner, var=self.pack_text, size=14, color=neon.TEXT_SOFT, fit=True).grid(row=1, column=0, sticky="ew", padx=10, pady=(4, 10))
        self.pack_buttons = tk.Frame(inner, bg=neon.BG)
        self.pack_buttons.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 8))
        self.auto_pack_var = tk.BooleanVar(self.root, value=bool(self.followed.get("auto")))
        if self.followed.get("project"):
            neon.LitTile(inner, "Update this modpack by itself", "Only while nobody is playing. If mods would disappear from your world, you are asked first.", self.auto_pack_var,
                         self.switch_auto_pack).grid(row=3, column=0, sticky="ew", pady=(0, 10))
        self.pack_article = article.Article(inner, self._post_ui, lambda work: threading.Thread(target=work, daemon=True).start())
        self.pack_article.grid(row=4, column=0, sticky="nsew", padx=2)
        self.stage.show("Pack")
        self.fill_pack()
        self.preview_pack()

    def switch_auto_pack(self):
        self.keep_pack(auto=bool(self.auto_pack_var.get()))

    def pack_state(self):
        """One sentence about where things stand."""
        note, fresh = self.followed, self.fresh_pack
        if self.renewing:
            return self.renewing
        if fresh and fresh.id in note.get("failed", {}):
            return "\n".join(filter(None, (t(f"Version {fresh.number} did not start here, so Voxtide went back."), t(note["failed"][fresh.id]))))
        if fresh:
            return f"Version {fresh.number} is out. This server has {note['number']}."
        if note.get("provider") == catalog.CF and not hosting.load_key():
            return "Connect CurseForge under Launcher, then Voxtide finds new versions by itself. You can also drop the new ZIP onto this window."
        if not note.get("project"):
            return "This modpack came from a file. When there is a newer one, drop it onto this window."
        return "That is the newest version for this Minecraft."

    def fill_pack(self):
        self.pack_text.set(self.pack_state())
        for child in self.pack_buttons.winfo_children():
            child.destroy()
        if self.renewing:
            pass
        elif self.fresh_pack:
            neon.push(self.pack_buttons, "Try it again" if self.fresh_pack.id in self.followed.get("failed", {}) else "Update now", self.update_pack, "primary", 130, 42).pack(side="left", padx=4)
        before = follow.way_back(self.folder, self.followed)
        if before and not self.renewing:
            neon.push(self.pack_buttons, f"Go back to {before[1].get('number') or t('the earlier version')}", self.leave_version, "secondary", 160, 42).pack(side="left", padx=4)
        if follow.page(self.followed):
            neon.push(self.pack_buttons, "Copy link for friends", self.copy_pack_link, "secondary", 170, 42).pack(side="left", padx=4)
            neon.push(self.pack_buttons, f"On {self.followed['provider']}", lambda: webbrowser.open(follow.page(self.followed)), "quiet", 120, 42).pack(side="left", padx=4)
        self.tell_pack_change()

    def preview_pack(self):
        """Ask the store what the new version changes."""
        note, fresh = self.followed, self.fresh_pack
        if not fresh or self.pack_change is not None or self.pack_words:
            return

        def work():
            try:
                change, words, html = follow.preview(note, fresh, hosting.load_key())
            except (OSError, ValueError, KeyError, TypeError):
                return

            def show():
                if fresh is self.fresh_pack:
                    self.pack_change, self.pack_words, self.pack_html = self.pack_change or change, words, html
                    if self.stage.current == "Pack":
                        self.tell_pack_change()
            self._post_ui(show)
        threading.Thread(target=work, daemon=True).start()

    def tell_pack_change(self):
        fresh, change = self.fresh_pack, self.pack_change
        if not fresh:
            if self.other_pack:
                self.pack_article.note(f"For Minecraft {self.other_pack.game} there is already version {self.other_pack.number}. Worlds do not always survive such a step, so make a new server from the pack for it.")
            else:
                self.pack_article.note("Nothing new. When a new version comes out, you see here what it changes.")
            return
        if change is None and not self.pack_words:
            self.pack_article.note("Looking up what is new…")
            return
        esc = lambda name: name.replace("&", "&amp;").replace("<", "&lt;")
        parts = []
        if change is not None:
            for title, names in (("These mods disappear", change.gone), ("New mods", change.added), ("Newer versions", change.newer)):
                if names:
                    more = f"<li>{t(f'and {len(names) - 40} more')}</li>" if len(names) > 40 else ""
                    parts.append(f"<h2>{t(title)}  ·  {len(names)}</h2>" + "".join(f"<li>{esc(name)}</li>" for name in names[:40]) + more)
                    if names is change.gone:
                        parts.append("<p>" + t("Blocks and items from them disappear from your world. A backup of it is made first.") + "<p>")
        if self.pack_words:
            parts.append(f"<h2>{t('What its author writes')}</h2><p>" + (self.pack_words if self.pack_html else article.to_html(self.pack_words)))
        self.pack_article.show("".join(parts), True)

    # Getting the new version ready while the server still runs

    def tell_renewal(self, text):
        if self._closing:
            raise Closed()

        def show():
            if self.renewing:
                self.renewing = text
                self.refresh_join()
                if self.stage.current == "Pack":
                    self.pack_text.set(text)
        self._post_ui(show)

    def forget_renewal(self):
        gone, self.renewal = self.renewal, None
        if gone is not None:
            threading.Thread(target=gone[0].drop, daemon=True).start()

    def update_pack(self, alone=False):
        """One press: download, compare, then swap. alone means that the server does it by itself."""
        fresh, note = self.fresh_pack, self.followed
        if self.renewing or not fresh:
            return
        if self.renewal is not None and self.renewal[2] == fresh.id:
            self.renewal_ready(alone)
            return

        def bring(folder, tell):
            return follow.obtain(note, fresh, folder, hosting.load_key(), tell)
        self.get_ready(bring, fresh.id, alone)

    def update_from_file(self, path):
        """A newer pack was dropped onto the window."""
        note = self.followed
        if self.renewing:
            return

        def bring(folder, tell):
            pack = (modrinth_pack if path.suffix.lower() == ".mrpack" else cursepack).inspect(path)
            if isinstance(pack, modrinth_pack.Pack):
                try:
                    return dataclasses.replace(pack, origin=follow.identify(path))
                except (OSError, ValueError, KeyError, TypeError):
                    pass
            known = {key: note[key] for key in ("provider", "project", "title", "link") if note.get(key)}
            return dataclasses.replace(pack, origin=dict(known, version="", number=follow.number_in(pack, note.get("title") or ""), date=datetime.utcnow().isoformat(), stage=note.get("stage") or "release"))
        self.go("Home")
        self.get_ready(bring, "", False, True)

    def get_ready(self, bring, mark, alone, file=False):
        folder, key, world = self.folder, hosting.load_key(), self.world_name()
        preset = json.loads(self.core.PROFILE.read_text(encoding="utf-8-sig"))
        note = self.followed or dict(game=preset["minecraft_version"], loader=preset["loader"], build=preset.get("loader_version") or "", files={}, mods={})
        java = (self.core.split_windows_command(self.start_command_var.get()) or ["java"])[0]
        self.forget_renewal()
        self.renewing = "Getting the new version"
        self.refresh_join()
        if self.stage.current == "Pack":
            self.fill_pack()

        def work():
            renewal = None
            try:
                with tempfile.TemporaryDirectory(dir=folder, prefix=follow.WORK) as temp:
                    pack = bring(Path(temp), self.tell_renewal)
                    old = follow.baseline(folder, note, self.tell_renewal)
                    renewal = follow.prepare(folder, old, pack, preset, java, world, key, self.tell_renewal)
                    if file and not follow.related(old, renewal, folder):
                        raise ValueError("This is a different modpack. Drop it onto Voxtide's start window, then it becomes a server of its own.")
                    self.tell_renewal("Comparing it with your server")
                    change = follow.plan(folder, old, renewal, self.care.title).change
            except Closed:
                return
            except Exception as exc:
                if renewal is not None:
                    renewal.drop()
                if not isinstance(exc, (OSError, ValueError)):
                    neon.log(exc)
                message = trust.PACK if isinstance(exc, zipfile.BadZipFile) else trust.explain(exc)
                self._post_ui(lambda: self.renewal_failed(message, mark, alone))
                return
            self._post_ui(lambda: self.renewal_came(renewal, old, mark, change, alone, file))
        threading.Thread(target=work, daemon=True).start()

    def renewal_failed(self, message, mark, alone):
        self.renewing, self.phone_agreed = "", None
        self.refresh_join()
        if self.stage.current == "Pack":
            self.fill_pack()
        if alone:  # The host did not ask for it. It is tried again after the next look at the store.
            self.log(t(f"The new version of the modpack could not be prepared: {message}") + "\n")
            self.fresh_pack = None
        else:
            self.say(message, neon.RED, seconds=12)

    def renewal_came(self, renewal, note, mark, change, alone, file):
        self.renewing, self.renewal = "", (renewal, note, mark, change, file)
        if mark and self.fresh_pack and mark == self.fresh_pack.id:
            self.pack_change = change  # More exact than what the store said.
        self.refresh_join()
        if self.stage.current == "Pack":
            self.fill_pack()
        self.renewal_ready(alone)

    # The swap

    def world_name(self):
        """The name of its folder. Minecraft writes umlauts in the file as \\u00FC and the like."""
        return self.core.decode_motd_value(self.read_property_value("level-name", "world")).strip() or "world"

    def renewal_ready(self, alone=False):
        renewal, _, mark, change, file = self.renewal
        number = (renewal.pack.origin or {}).get("number") or renewal.pack.name
        if alone and change.gone:
            self.keep_pack(asks=mark)
            text = f"With {self.pack_name(number=number)} some mods would disappear, so it waits for you."
            self.log(t(text) + "\n")
            self.say(text, neon.AMBER, "Details", self.open_pack_page, 20)
            return
        if alone:
            self.pack_by_itself(False)
            return
        if self.phone_agreed is not None:  # The phone has seen a list of what disappears. More than that must not go.
            agreed, self.phone_agreed = self.phone_agreed, None
            if set(change.gone) <= agreed:
                self.when_stopped("", "", "", self.swap_pack, sure=True)
            else:
                self.say(f"With {self.pack_name(number=number)} some mods would disappear, so it waits for you.", neon.AMBER, "Details", self.open_pack_page, 20)
            return
        if change.gone:
            names = ", ".join(change.gone[:9]) + (t(f" and {len(change.gone) - 9} more") if len(change.gone) > 9 else "")
            if neon.ask(self.root, f"{len(change.gone)} mods disappear" if len(change.gone) > 1 else "One mod disappears", names + "\n\n" + t(
                    "The new version no longer has them. Their blocks and items disappear from your world. A backup is made first, so you can go back."), ("Update anyway", "Not now"), kind="danger") != 0:
                return
        elif file and neon.ask(self.root, f"Change to {self.pack_name(number=number)}?", f"Newer mods: {len(change.newer)}. Added mods: {len(change.added)}. A backup of your world is made first.",
                               ("Update now", "Not now")) != 0:
            return
        self.when_stopped("Update the modpack now?", "The server saves the world, makes a backup and starts again with the new version. Your friends need it too before they can join.",
                          "Update now", self.swap_pack)

    def swap_pack(self):
        """The server is off. The world is saved, the files change places."""
        if self.renewal is None:
            return
        renewal, note, mark, _, _ = self.renewal
        folder, world = self.folder, self.world_name()
        note = dict(note, auto=bool(self.followed.get("auto")))

        def work(tell):
            try:
                saved = ""
                if (folder / world / "level.dat").is_file():
                    tell("Backing up your world…")
                    saved = hosting.backup_world(folder, world, tell)
                tell("Changing the files…")
                found = follow.plan(folder, note, renewal, self.care.title)  # The host may have added something since.
                fresh = follow.renew(folder, note, renewal, found, saved)
                renewal.drop()
                return fresh, found.change
            except Exception as exc:
                neon.log(exc)
                return exc, None

        def done(result):
            fresh, change = result or (ValueError("The update stopped with an unknown error. Nothing was changed. Try again."), None)
            self.set_status("IDLE", "Ready when you are")
            if isinstance(fresh, Exception):
                self.say(trust.explain(fresh), neon.RED, seconds=12)
            else:
                self.renewal = None
                self.take_over(fresh, follow.read_steps(folder, fresh["last"])["args"])
                text = t(f"{self.pack_name()} is in place.")
                if change.edited:
                    text += "\n" + t(f"The new version also brings its own settings, where you had changed some ({len(change.edited)}). Yours are in the folder backups.")
                self.log(text + "\n")
                self.say(text, neon.LIME, *(("Start", self.start_server) if not self.resume else (None, None)), 9)
            self.maybe_resume()
        self.in_background("UPDATING", "Updating the modpack", work, done)

    def take_over(self, note, swapped):
        """Everything that remembers the earlier version learns the new one."""
        self.followed, self.fresh_pack, self.pack_change, self.pack_words = note, None, None, ""
        command = self.start_command_var.get()
        for old, new in swapped:
            command = command.replace(old, new)
        self.start_command_var.set(command)
        self.persist_config()
        self.care = doctor.Doctor(self.care.folder, self.care.file, self.care.loader, self.care.game, self.care.inspect)
        self.refresh_mods()
        self.refresh_join()
        if self.stage.current == "Pack":
            self.open_pack_page()
        self.look_for_pack(False)

    # The first start with it, and the way back

    def pack_started(self):
        """The server is online. If a new version was on trial, it has passed."""
        if self.followed.get("trial"):
            self.keep_pack(trial="")
            threading.Thread(target=follow.slim, args=(self.folder,), daemon=True).start()
            text = f"{self.pack_name()} runs. Tell your friends that they need this version now."
            self.root.after(1200, lambda: self.say(text, neon.LIME, "Copy link" if follow.page(self.followed) else None, self.copy_pack_link, 15))

    def pack_broke(self):
        """The server did not start with the new version. Returns whether the earlier one comes back."""
        name = self.followed.get("trial")
        if not name or self.close_after_stop or self.after_stop or self.causes and self.causes[0].kind in INNOCENT:
            return False
        bad, folder, world = dict(self.followed), self.folder, self.world_name()
        reason = str(self.causes[0]) if self.causes else doctor.NOTHING_KNOWN

        def done(result):
            if not isinstance(result, dict) or not result:
                self.keep_pack(trial="")
                self.show_failure()
                if isinstance(result, Exception):
                    self.say(trust.explain(result), neon.RED, seconds=12)
                return
            self.after_return(result, bad, reason)
            self.fixes = [f"{self.pack_name(bad)} did not start here. Voxtide went back to {result.get('number') or t('the earlier version')}, and your world is as it was before."]
            self.causes, self.rounds = [], 0
            self.care.tried.clear()
            self.start_server(again=True)
        self.in_background("UPDATING", "Going back to the earlier version", lambda tell: self.bring_back(folder, name, world, tell, True), done)
        return True

    @staticmethod
    def bring_back(folder, name, world, tell, trial):
        try:
            return follow.back(folder, name, world, tell, trial)
        except Exception as exc:
            neon.log(exc)
            return exc

    def after_return(self, note, bad, reason):
        """The earlier version counts again. The one that failed is not tried by itself a second time."""
        steps = follow.read_steps(self.folder, bad["last"])
        note["failed" if reason else "skipped"] = dict(note.get("failed" if reason else "skipped") or {}, **{bad.get("version") or "file": reason})
        self.take_over(note, [(new, old) for old, new in steps["args"]])
        self.keep_pack()

    def leave_version(self, sure=False):
        """The host wants the earlier version back."""
        found = follow.way_back(self.folder, self.followed)
        if not found or self.renewing:
            return
        name, before = found
        bad, folder, world, text = dict(self.followed), self.folder, self.world_name(), self.what_returns(name)
        if not sure and neon.ask(self.root, f"Go back to {self.pack_name(before)}?", text, ("Go back", "Cancel"), kind="danger") != 0:
            return

        def done(result):
            self.set_status("IDLE", "Ready when you are")
            if isinstance(result, dict) and result:
                self.after_return(result, bad, "")
                self.say(f"{self.pack_name()} is back.", neon.LIME)
            else:
                self.say(trust.explain(result) if isinstance(result, Exception) else "That did not work", neon.RED, seconds=12)
            self.maybe_resume()
        self.when_stopped("", "", "", lambda: self.in_background("UPDATING", "Going back to the earlier version", lambda tell: self.bring_back(folder, name, world, tell, False), done), sure=True)

    def what_returns(self, name):
        steps = follow.read_steps(self.folder, name)
        saved = steps.get("world") and (self.folder / "backups/worlds" / Path(steps["world"]).name).is_file()
        return (f"The mods and settings from before the update return. Your world also goes back, to {lang.day(datetime.fromtimestamp(steps['time']))}. The world you have now moves to the backups." if saved else
                "The mods and settings from before the update return. There is no backup of the world from that day, so it stays as it is. Blocks from new mods disappear.")

    def leave_pack(self):
        """The window closes. A version that still waits is thrown away."""
        if self.renewal is not None:
            self.renewal[0].drop()

    # All by itself

    def pack_by_itself(self, again=True):
        """Looks every few seconds whether this is a good moment."""
        if again:
            self.root.after(20000, self.pack_by_itself)
        if self.online or self.process is None:
            self.empty_since = None
        elif self.empty_since is None:
            self.empty_since = time.time()
        note, fresh = self.followed, self.fresh_pack
        if not note.get("auto") or not fresh or self.renewing or fresh.id == note.get("asks") or fresh.id in note.get("failed", {}) or fresh.id in note.get("skipped", {}):
            return
        if self.checking or self.installing_mods or self.backing_up or self.install_queue or self.after_stop or self._shutdown_process is not None or self.root.grab_current():
            return
        if self.process is not None and (not self.ready or self.empty_since is None or time.time() - self.empty_since < QUIET):
            return
        if self.process is None and self.is_server_reachable():
            return
        if self.renewal is None or self.renewal[2] != fresh.id:
            self.update_pack(True)
        elif not self.renewal[3].gone:
            self.log(t(f"The modpack updates itself to version {fresh.number}, because nobody is playing.") + "\n")
            self.when_stopped("", "", "", self.swap_pack, sure=True)
