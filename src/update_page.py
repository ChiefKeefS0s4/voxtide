"""The version on the side bar, the page with all patch notes, and the update itself. Shared by launcher and server console."""
import sys
import threading
import time
import tkinter as tk
import webbrowser

import article
import neon
import system
import trust
import update
import version
from lang import t

EVERY = 5 * 60  # Seconds between two looks at GitHub while the window is open. GitHub answers 60 an hour, and all windows share an answer.
BACK = 2 * 60  # When the host comes back to the window, an older answer is not good enough.


class UpdatePage:
    """Mixed into both windows. They bring root, rail, stage, say(), post() and finish_update()."""

    published, fresh_release, told, updating, notes_open, looked = (), None, "", False, False, 0.0
    update_sure = False  # Someone with a phone has already said yes to stopping the server.

    def mark_version(self):
        """Show the version beside the sign. A new one glows there, and one press installs it."""
        fresh = self.fresh_release
        self.rail.mark(t(f"Update {fresh.version}") if fresh else "v" + version.VERSION, self.update_now if fresh else self.open_updates, bool(fresh))

    def watch_updates(self):
        """Called once when the window is up."""
        threading.Thread(target=update.tidy, daemon=True).start()
        if "--updated" in sys.argv[1:]:
            self.root.after(1200, lambda: self.say(f"Voxtide is now version {version.VERSION}.", neon.LIME, "What's new", self.open_updates, 12))

        def again(age):
            self.look_for_updates(age=age)
            self.root.after(EVERY * 1000, again, EVERY - 20)
        self.root.after(1500, again, 60)
        self.root.bind("<FocusIn>", self.came_back, add="+")

    def came_back(self, event):
        if event.widget is self.root and self.looked and time.monotonic() - self.looked > BACK:
            self.look_for_updates(age=BACK)

    def look_for_updates(self, asked=False, age=0):
        self.looked = time.monotonic()

        def work():
            try:
                found = update.look(age)
            except Exception as error:
                if asked:
                    self.post(lambda error=error: (self.update_note(trust.explain(error)), self.draw_update_buttons()))
                    return
                found = update.remembered()[2]  # Without being asked, a missing connection is no news. What was known still counts.
            self.post(lambda: self.updates_found(found, asked))
        threading.Thread(target=work, daemon=True).start()

    def updates_found(self, found, asked=True):
        if self.updating or not asked and found == self.published:
            return
        self.published = found
        self.fresh_release = fresh = update.newest(found)
        self.mark_version()
        if self.notes_open and self.stage.current == "Updates":
            self.fill_updates()
        elif fresh and self.told != fresh.version:
            self.say(f"Voxtide {fresh.version} is here.", neon.CYAN, "Update now", self.update_now, 20)
        self.told = fresh.version if fresh else self.told

    def update_now(self):
        """One press on the corner or on the message: the page with what is new opens, and the new version installs itself."""
        self.open_updates()
        if self.notes_open:
            self.start_update()

    # The page

    def open_updates(self):
        if getattr(self, "busy", False):
            self.say("Setup is still working. Wait until it is done.", neon.AMBER)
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
        if not self.updating:
            self.update_note(f"Version {fresh.version} is ready. You have {version.VERSION}." if fresh
                             else f"You have version {version.VERSION}. Windows installs new ones by itself." if system.STORE
                             else f"You have version {version.VERSION}. That is the newest one known.")
        self.update_article.show(update.story(self.published))
        self.draw_update_buttons(self.updating)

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

        def tell(percent):
            self.update_note(f"Downloading version {fresh.version}  ·  {percent}%")
            self.rail.mark(f"{percent}%", self.open_updates, True)

        def work():
            shown = [-1]

            def progress(percent):
                if percent != shown[0]:
                    shown[0] = percent
                    self.post(lambda: tell(percent))
            try:
                update.obstacle()
                file = update.download(fresh, progress)
                self.post(lambda: self.update_note("Installing. Voxtide opens again in a moment."))
                file = update.unpack(file)
            except Exception as error:
                self.post(lambda error=error: self.update_failed(error))
                return
            self.post(lambda: self.finish_update(file))
        tell(0)
        threading.Thread(target=work, daemon=True).start()

    def update_failed(self, error):
        neon.log(error)
        self.updating = self.update_sure = False
        self.mark_version()
        self.draw_update_buttons()
        text = trust.explain(error)
        self.update_note(text)
        self.say(text, neon.RED)

    def update_waits(self):
        """The host does not want to stop the server now."""
        self.updating = self.update_sure = False
        self.mark_version()
        self.draw_update_buttons()
        self.update_note("The new version is installed when you press Update now again.")
