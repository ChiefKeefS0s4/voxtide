"""The version on the side bar, the page with all patch notes, and the update itself. Shared by launcher and server console."""
import sys
import threading
import tkinter as tk
import webbrowser

import article
import neon
import system
import trust
import update
import version

EVERY = 6 * 3600  # Seconds between two looks at GitHub while the window is open.


class UpdatePage:
    """Mixed into both windows. They bring root, rail, stage, say(), post() and finish_update()."""

    published, fresh_release, told, updating, notes_open = (), None, "", False, False

    def mark_version(self):
        """Show the version beside the sign. A new one glows."""
        fresh = self.fresh_release
        self.rail.mark(f"Update {fresh.version}" if fresh else "v" + version.VERSION, self.open_updates, bool(fresh))

    def watch_updates(self):
        """Called once when the window is up."""
        threading.Thread(target=update.tidy, daemon=True).start()
        if "--updated" in sys.argv[1:]:
            self.root.after(1200, lambda: self.say(f"Voxtide is now version {version.VERSION}.", neon.LIME, "What's new", self.open_updates, 12))

        def again():
            self.look_for_updates()
            self.root.after(EVERY * 1000, again)
        self.root.after(1500, again)

    def look_for_updates(self, asked=False):
        def work():
            try:
                found = update.look(0 if asked else 3 * 3600)
            except Exception as error:
                if asked:
                    self.post(lambda error=error: (self.update_note(trust.explain(error)), self.draw_update_buttons()))
                return  # Without being asked, a missing connection is no news.
            self.post(lambda: self.updates_found(found))
        threading.Thread(target=work, daemon=True).start()

    def updates_found(self, found):
        self.published = found
        self.fresh_release = fresh = update.newest(found)
        self.mark_version()
        if self.notes_open and self.stage.current == "Updates" and not self.updating:
            self.fill_updates()
        elif fresh and self.told != fresh.version:
            self.say(f"Voxtide {fresh.version} is here.", neon.CYAN, "Take a look", self.open_updates, 10)
        self.told = fresh.version if fresh else self.told

    # The page

    def open_updates(self):
        if getattr(self, "busy", False):
            return
        self.toast.hide()
        page = self.stage.pages["Updates"]
        for child in page.winfo_children():
            child.destroy()
        inner = tk.Frame(page, bg=neon.BG)
        inner.pack(fill="both", expand=True, padx=(22, 20), pady=(6, 14))
        inner.grid_columnconfigure(0, weight=1)
        inner.grid_rowconfigure(2, weight=1)
        top = tk.Frame(inner, bg=neon.BG)
        top.grid(row=0, column=0, sticky="ew")
        neon.words(top, "What's new", 28, bold=True).pack(side="left", padx=8)
        self.update_buttons = tk.Frame(top, bg=neon.BG)
        self.update_buttons.pack(side="right")
        self.update_text = tk.StringVar(self.root)
        neon.words(inner, var=self.update_text, size=14, color=neon.TEXT_SOFT, fit=True).grid(row=1, column=0, sticky="ew", padx=10, pady=(4, 12))
        self.update_article = article.Article(inner, self.post, lambda work: threading.Thread(target=work, daemon=True).start())
        self.update_article.grid(row=2, column=0, sticky="nsew", padx=2)
        self.notes_open = True
        self.stage.show("Updates")
        self.fill_updates()

    def fill_updates(self):
        fresh = self.fresh_release
        self.update_note(f"Version {fresh.version} is ready. You have {version.VERSION}." if fresh
                         else f"You have version {version.VERSION}. Windows installs new ones by itself." if system.STORE
                         else f"You have version {version.VERSION}. That is the newest one known.")
        self.update_article.show(update.story(self.published))
        self.draw_update_buttons()

    def update_note(self, text):
        if self.notes_open and self.stage.current == "Updates":
            self.update_text.set(text)

    def draw_update_buttons(self, working=False):
        if not self.notes_open or not self.update_buttons.winfo_exists():
            return
        for child in self.update_buttons.winfo_children():
            child.destroy()
        if working:
            return
        if self.fresh_release:
            neon.push(self.update_buttons, "Update now", self.start_update, "primary", 130, 42).pack(side="right", padx=(8, 0))
        else:
            neon.push(self.update_buttons, "Check again", self.check_again, "secondary", 120, 42).pack(side="right", padx=(8, 0))
        neon.push(self.update_buttons, "On GitHub", lambda: webbrowser.open(version.PAGE + "/releases"), "quiet", 100, 42).pack(side="right", padx=(8, 0))
        neon.push(self.update_buttons, "Back", self.close_updates, "quiet", 80, 42).pack(side="right")

    def close_updates(self):
        self.notes_open = False
        self.show_page(self.rail.choice)

    def check_again(self):
        self.update_note("Looking for a new version…")
        self.draw_update_buttons(True)
        self.look_for_updates(True)

    # The update

    def start_update(self):
        fresh = self.fresh_release
        if self.updating or fresh is None:
            return
        if not getattr(sys, "frozen", False):  # Running from source.
            webbrowser.open(version.PAGE + "/releases")
            return
        self.updating = True
        self.draw_update_buttons(True)
        self.update_note(f"Downloading version {fresh.version}  ·  0%")

        def work():
            shown = [-1]

            def progress(percent):
                if percent != shown[0]:
                    shown[0] = percent
                    self.post(lambda: self.update_note(f"Downloading version {fresh.version}  ·  {percent}%"))
            try:
                file = update.download(fresh, progress)
            except Exception as error:
                self.post(lambda error=error: self.update_failed(error))
                return
            self.post(lambda: self.finish_update(file))
        threading.Thread(target=work, daemon=True).start()

    def update_failed(self, error):
        neon.log(error)
        self.updating = False
        self.draw_update_buttons()
        text = trust.explain(error)
        self.update_note(text)
        self.say(text, neon.RED)

    def update_waits(self):
        """The host does not want to stop the server now."""
        self.updating = False
        self.draw_update_buttons()
        self.update_note("The new version is installed when you press Update now again.")
