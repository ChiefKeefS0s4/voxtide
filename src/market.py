"""Search, details and install for mods and modpacks, all in the launcher's own look.

CurseForge only answers searches that carry the host's own API key. Connecting takes one copied key. Without one, its
website opens in the normal browser and the launcher takes the files from the Downloads folder.
"""
import os
import re
import threading
import time
import tkinter as tk
import urllib.parse
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import article
import catalog
import hosting
import neon
import system
import trust
from lang import t

if system.WINDOWS:
    import winreg

PICTURES = {}
LOADERS = ThreadPoolExecutor(max_workers=4)
KEY = re.compile(r"\$2[aby]\$\d\d\$[./A-Za-z0-9]{53}")
CONSOLE = "https://console.curseforge.com/"


def downloads_folder():
    if system.MAC:
        return Path.home() / "Downloads"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            return Path(os.path.expandvars(winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")[0]))
    except OSError:
        return Path.home() / "Downloads"


class Watch:
    """Report files that finish downloading after the host opened the website. Older files are never touched."""

    def __init__(self, root, endings, found, minutes=30):
        self.root, self.endings, self.found = root, endings, found
        self.folder, self.until = downloads_folder(), time.time() + minutes * 60
        self.sizes, self.known = {}, set(self.files())
        self.job = root.after(1000, self.look)

    def files(self):
        try:
            return [p for p in self.folder.iterdir() if p.suffix.lower() in self.endings]
        except OSError:
            return []

    def look(self):
        for path in self.files():
            if path in self.known:
                continue
            try:
                size = path.stat().st_size
            except OSError:
                continue
            if size and self.sizes.get(path) == size:
                self.known.add(path)
                self.found(path)
            self.sizes[path] = size
        self.job = self.root.after(1000, self.look) if time.time() < self.until else None

    def stop(self):
        if self.job:
            self.root.after_cancel(self.job)
            self.job = None


def downloads(project):
    return t("{} downloads").format(f"{project.downloads:,}") if project.downloads else ""


def website(kind, query="", game="", loader=""):
    """The address of a search on CurseForge's website. `kind` is its name for a category."""
    params = {"class": kind, "search": query, "version": game, "gameVersionTypeId": catalog.LOADERS.get(loader, "")}
    return "https://www.curseforge.com/minecraft/search?" + urllib.parse.urlencode({k: v for k, v in params.items() if v})


def try_key(widget, key, say, done):
    """Ask CurseForge whether the key works, without freezing the window. done(good) runs afterwards."""
    result = []

    def work():
        try:
            catalog.api(catalog.CF, "/mods/search", dict(gameId=432, classId=6, pageSize=1), key)
            hosting.save_key(key)
            result.append("")
        except Exception as exc:
            result.append(trust.explain(exc))

    def wait():
        if not result:
            widget.after(80, wait)
            return
        say(result[0] or "CurseForge is connected.", neon.RED if result[0] else neon.LIME)
        done(not result[0])
    threading.Thread(target=work, daemon=True).start()
    wait()


def paste_key(widget, say, done):
    answer = neon.ask(widget, "Paste your key", "It stays on this PC, encrypted for your Windows account.", ("Connect", "Cancel"), entry="", secret=True)
    if answer and answer[0] == 0 and answer[1].strip():
        try_key(widget, answer[1].strip(), say, done)


def sign_in(widget, say, done=None):
    """CurseForge opens in the normal browser. The copied key is noticed and saved by itself."""
    root = widget.winfo_toplevel()
    copied = lambda: clipboard(root)
    seen = [copied()]
    cover = neon.Cover(root, neon.CYAN)
    card = tk.Frame(cover, bg=neon.CARD)
    neon.words(card, "Connect CurseForge", 24, bold=True).pack(anchor="w", padx=12, pady=(8, 10))
    for number, text in enumerate(("Sign in on the page that just opened in your browser. A free account is enough.",
                                   "Open API keys there and copy your key.", "Done. The launcher notices the key by itself."), 1):
        line = tk.Frame(card, bg=neon.CARD)
        line.pack(fill="x", padx=12, pady=5)
        neon.words(line, str(number), 24, neon.MAGENTA, True).pack(side="left", padx=(0, 14))
        neon.words(line, text, 15, wrap=0).pack(side="left")
    state = tk.StringVar(root, value="Waiting for your key…")
    neon.words(card, var=state, size=14, color=neon.CYAN).pack(anchor="w", padx=12, pady=(14, 0))
    row = tk.Frame(card, bg=neon.CARD)
    row.pack(fill="x", padx=8, pady=(20, 6))
    close = lambda: cover.winfo_exists() and cover.destroy()
    neon.push(row, "Paste a key", lambda: paste_key(root, say, ended), "secondary", 110).pack(side="right", padx=(8, 0))
    neon.push(row, "Open the page again", lambda: webbrowser.open(CONSOLE), "secondary", 150).pack(side="right", padx=(8, 0))
    neon.push(row, "Close", close, "quiet", 80).pack(side="right")

    def ended(good):
        if good:
            close()
            if done:
                done()
        elif cover.winfo_exists():
            state.set("CurseForge did not accept that key. Copy it again.")
            cover.after(700, look)

    def look():
        if not cover.winfo_exists():
            return
        text = copied()
        if text != seen[0]:
            seen[0] = text
            if KEY.fullmatch(text):
                state.set("Key found. Checking it…")
                try_key(root, text, say, ended)
                return
        cover.after(700, look)
    cover.show(card)
    cover.bind("<Escape>", lambda event: close())
    cover.focus_set()
    webbrowser.open(CONSOLE)
    look()
    return cover


def clipboard(root):
    try:
        return root.clipboard_get().strip()
    except tk.TclError:
        return ""


class Market(tk.Frame):
    """memory keeps the search across rebuilds. look(project) gives a row's button, badge and kind."""

    def __init__(self, master, memory, sources, finder, look, install, post, say, opened=None, outside=None,
                 filters=(), hint="Search", home=None, builds=None, mods=True):
        """home names the filter values that suit the server, builds(project) brings the page with all versions. Packs have no loader, so mods=False."""
        super().__init__(master, bg=neon.BG)
        self.mods = mods
        self.home, self.builds = home or {}, builds
        self.memory, self.finder, self.look, self.post, self.say = memory, finder, look, post, say
        self.outside = outside
        self.install, self.open_project = install, opened or self.open
        self.number, self.timer, self.projects, self.total = 0, None, [], 0
        self.next, self.loading, self.tired = 0, False, False  # Where the next page begins, whether it is on its way, and whether it needs a press.
        self.project = self.leave = None
        for name, value in (("source", sources[0]), ("query", ""), ("found", {})):
            memory.setdefault(name, value)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        bar = tk.Frame(self, bg=neon.BG)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.entry = neon.field(bar, hint=hint, size=16, height=44)
        self.entry.pack(side="left", fill="x", expand=True, padx=(4, 10))
        if memory["query"]:
            self.entry.insert(0, memory["query"])
        self.entry.bind("<KeyRelease>", self.typed)
        self.entry.bind("<Return>", lambda event: self.search())
        self.filters = {}
        for name, values in filters:
            memory.setdefault(name, values[0])
            menu = neon.Picker(bar, values, lambda value, name=name: self.filter({name: value}), memory[name], 146)
            menu.pack(side="left", padx=(0, 8))
            self.filters[name] = menu
        self.tabs = neon.LiquidNav(bar, sources, command=self.switch)
        self.tabs.pack(side="left")
        self.stage = neon.Stage(self)
        self.stage.grid(row=2, column=0, sticky="nsew")
        if self.home:
            self.strip = tk.Frame(self, bg=neon.BG)
            self.strip.grid(row=1, column=0, sticky="ew", padx=6, pady=(0, 8))
            self.dress_strip()
        listing, self.detail, self.gate = self.stage.add("List"), self.stage.add("Detail"), self.stage.add("Gate")
        self.rows = neon.Rows(listing, on_button=self.pressed, on_open=self.opened, height=76, raw=True, on_end=self.reached)
        self.rows.pack(fill="both", expand=True)
        if memory["source"] != sources[0]:
            self.tabs.pick(memory["source"])
        else:
            self.search()

    # Search

    def typed(self, event):
        if event.keysym == "Return" or self.entry.get().strip() == self.memory["query"]:
            return
        if self.timer:
            self.after_cancel(self.timer)
        self.timer = self.after(420, self.search)

    def switch(self, source):
        self.memory["source"] = source
        self.search()

    def filter(self, values):
        self.memory.update(values)
        for name, value in values.items():
            self.filters[name].set(value)
        if self.home:
            self.dress_strip()
        self.search()

    def away(self):
        """Whether the filters show mods that are not made for the server."""
        return any(self.memory[name] not in good for name, good in self.home.items())

    def dress_strip(self):
        """Says what the list is matched to, and brings the host back to it."""
        for child in self.strip.winfo_children():
            child.destroy()
        server = " ".join(good[0] for good in reversed(list(self.home.values())))
        if self.away():
            neon.push(self.strip, "Back to my server", lambda: self.filter({name: good[0] for name, good in self.home.items()}), "primary", 150, 34).pack(side="right")
            neon.words(self.strip, f"Just looking around. Your server runs {server}.", 13.5, neon.AMBER).pack(side="left", padx=4)
        else:
            neon.words(self.strip, f"Matched to your server: {server}. Change the version or loader above to look around." if self.mods else
                       f"Matched to your server: {server}. Change the version above to look around.", 13, neon.MUTED).pack(side="left", padx=4)

    def locked(self):
        """CurseForge needs the host's own key."""
        return self.memory["source"] == catalog.CF and not hosting.load_key()

    def connect(self):
        sign_in(self, self.say, self.search)

    def values(self, offset=0):
        chosen = [self.memory[name] if not self.memory[name].startswith("Any") else "" for name in self.filters]
        return (self.memory["source"], self.memory["query"], offset, *chosen)

    def search(self, more=False):
        if self.timer:
            self.after_cancel(self.timer)
            self.timer = None
        if not more:
            self.memory["query"] = self.entry.get().strip()
        source = self.memory["source"]
        self.number += 1
        number = self.number
        if not more:
            self.project = None
        if self.locked():
            self.projects = []
            self.show_gate()
            return
        key = hosting.load_key() if source == catalog.CF else ""
        if not more:  # More of the same list may arrive while the host looks at one project.
            self.stage.show("List")
            self.projects, self.next = [], 0
        self.loading, self.tired = True, False
        params = self.values(self.next)
        if params in self.memory["found"]:
            self.show(*self.memory["found"][params], number)
            return
        if more:
            self.mark_more()
        else:
            self.rows.empty = f"Searching {source}…"
            self.rows.set([])

        def work():
            try:
                found = self.finder(*params, key=key)
            except Exception as exc:
                self.post(lambda message=trust.explain(exc): self.stage.then(lambda: self.failed(message, number)))
            else:
                self.memory["found"][params] = found
                self.post(lambda: self.stage.then(lambda: self.show(*found, number)))
        threading.Thread(target=work, daemon=True).start()

    def failed(self, message, number):
        if not self.winfo_exists() or number != self.number:
            return
        self.loading, self.tired = False, True
        self.rows.empty = message
        if self.projects:
            self.mark_more()
            self.say(message, neon.RED)
        else:
            self.rows.set([])
        if "rejected the key" in message:
            hosting.save_key("")
            self.say(message, neon.RED)
            self.search()

    def show(self, projects, total, after, number):
        if not self.winfo_exists() or number != self.number:
            return
        fresh, known = not self.projects, {(project.provider, project.id) for project in self.projects}
        projects = [project for project in projects if (project.provider, project.id) not in known]  # The order may have changed between two pages.
        self.projects = self.projects + projects
        self.total, self.next, self.loading = total, after, False
        if not projects and self.more():  # Everything on this page was left out, so look at the next one.
            self.after(200, lambda: number == self.number and self.search(more=True))
            return
        self.rows.empty = "Nothing found. Try another word."
        self.refresh(keep=not fresh)
        for project in projects:
            if project.icon and project.icon not in PICTURES:
                LOADERS.submit(self.picture, project.icon)

    def picture(self, address):
        if address in PICTURES or not self.alive:
            return
        try:
            image = catalog.image(address)
        except Exception:
            image = None
        if len(PICTURES) > 400:
            PICTURES.clear()
        PICTURES[address] = image
        if image is not None:
            self.post(lambda: self.stage.then(lambda: self.arrived(address)))

    # The end of the list

    def more(self):
        return self.next < self.total

    def reached(self):
        """The end of the list is in sight, so it goes on by itself. After a failure it waits for a press."""
        if self.projects and self.more() and not self.loading and not self.tired and self.stage.current == "List":
            self.loading = True
            number = self.number
            self.after(1, lambda: number == self.number and self.search(more=True))

    def last_row(self):
        if self.loading:
            return neon.Row(t("More results"), t(f"Searching {self.memory['source']}…"), symbol="search")
        return neon.Row(t("More results"), symbol="search", button="Show more", kind="secondary")

    def mark_more(self):
        """The last row says whether more is on its way."""
        if self.rows.rows and self.rows.rows[-1].data is None:
            self.rows.set(self.rows.rows[:-1] + [self.last_row()], keep=True)

    alive = True

    def destroy(self):
        self.alive = False
        super().destroy()

    def arrived(self, address):
        if self.winfo_exists():
            for row in self.rows.rows:
                if row.data is not None and row.data.icon == address:
                    row.art = PICTURES.get(address)
                    self.rows.redraw()

    def refresh(self, keep=True):
        """Redraw every row from the current install states."""
        rows, old = [], {id(row.data): row for row in self.rows.rows if row.data is not None and row.art is not None}
        for project in self.projects:
            count, before = downloads(project), old.get(id(project))
            note = "  ·  ".join(part for part in (project.author, count, project.description) if part)
            row = neon.Row(project.title, note, art=before.art if before else PICTURES.get(project.icon), symbol="package", data=project)
            row.photo = before.photo if before else None
            for name, value in self.look(project).items():
                setattr(row, name, value)
            if row.button == "Install" and self.away():
                row.button, row.kind = "Versions", "secondary"
            rows.append(row)
        if self.projects and self.more():
            rows.append(self.last_row())
        self.rows.set(rows, keep)
        if self.project is not None:
            self.dress_button()
            self.list_builds()

    def pressed(self, row):
        if row.data is None:
            if not self.loading:
                self.search(more=True)
        elif row.button == "Versions":
            self.open(row.data, tab="Versions")
        else:
            self.install(row.data)

    def opened(self, row):
        if row.data is not None:
            self.open_project(row.data)

    # One project

    def open(self, project, back=None, tab="About"):
        """Pictures and description, with Install above them, and every version."""
        self.leave = back
        self.project, self.found_builds, self.build_rows = project, None, None
        for child in self.detail.winfo_children():
            child.destroy()
        head = tk.Frame(self.detail, bg=neon.BG)
        head.pack(fill="x", pady=(0, 12))
        neon.push(head, "Back", self.step_back, "secondary", 76).pack(side="left", padx=(4, 14))
        self.detail_button = neon.push(head, "Install", lambda: self.install(self.project), "primary", 130, 42)
        self.detail_button.pack(side="right", padx=4)
        if project.link.startswith("https://"):
            neon.push(head, "Open website", lambda: webbrowser.open(project.link), "quiet", 110).pack(side="right", padx=6)
        portrait(head, project).pack(side="left", padx=(0, 14))
        names = tk.Frame(head, bg=neon.BG)
        names.pack(side="left", fill="x", expand=True)
        neon.words(names, project.title, 24, bold=True, raw=True, fit=True).pack(fill="x")
        neon.words(names, "  ·  ".join(part for part in (project.author, downloads(project)) if part), 13, neon.MUTED, raw=True).pack(anchor="w")
        self.dress_button()
        if self.builds is None:
            show_article(self.detail, project, self.post).pack(fill="both", expand=True, padx=4)
            self.stage.show("Detail")
            return
        neon.LiquidNav(self.detail, ["About", "Versions"], lambda name: inner.show(name), start=tab, height=42).pack(anchor="w", pady=(0, 8))
        inner = neon.Stage(self.detail)
        inner.pack(fill="both", expand=True)
        show_article(inner.add("About"), project, self.post).pack(fill="both", expand=True, padx=4)
        rows = self.build_rows = neon.Rows(inner.add("Versions"), on_button=lambda row: self.builds.install(project, row.data), on_open=lambda row: self.builds.explain(row.data),
                                           height=66, raw=True, empty="Loading versions…")
        rows.pack(fill="both", expand=True)
        rows.set([])
        inner.show(tab)
        self.stage.show("Detail")

        def work():
            try:
                found, message = self.builds.load(project), "This mod has no versions for mod loaders." if self.mods else "Its author has not uploaded any file for this."
            except Exception as exc:
                found, message = None, trust.explain(exc)

            def show():
                if rows.winfo_exists() and self.project is project:
                    self.found_builds, rows.empty = found, message
                    self.dress_button()
                    self.list_builds()
            self.post(lambda: self.stage.then(show))
        threading.Thread(target=work, daemon=True).start()

    found_builds = build_rows = None

    def list_builds(self):
        """What suits the server first, then what the filters ask for, then the rest."""
        if self.build_rows is None or not self.build_rows.winfo_exists():
            return
        rows = []
        for build in self.found_builds or ():
            games = build.games if len(build.games) < 5 else build.games[:1] + ["…"] + build.games[-1:]
            note = "  ·  ".join(part for part in (", ".join(games), ", ".join(build.loaders), build.date[:10], build.stage) if part)
            row = neon.Row(build.name, note, symbol="package", data=build)
            for name, value in self.builds.look(self.project, build).items():
                setattr(row, name, value)
            rows.append(row)
        rows.sort(key=lambda row: self.builds.order(row.data))
        self.build_rows.set(rows[:300], keep=True)

    def look_up(self, name):
        """Search for a file nobody recognized. It is more likely on CurseForge, if that is connected."""
        self.entry.delete(0, "end")
        self.entry.insert(0, name)
        source = catalog.CF if hosting.load_key() else "Modrinth"
        if self.memory["source"] == source:
            self.search()
        else:
            self.tabs.pick(source)

    def dress_button(self):
        look = self.look(self.project)
        ready = look.get("button") in ("Install", "Add")
        if ready and self.build_rows is not None and (self.found_builds is not None or self.away()):
            good = self.found_builds is not None and any(self.builds.suits(build) for build in self.found_builds)
            if not good:
                self.detail_button.configure(text="Not for your server" if self.found_builds is not None else "Checking", state="disabled")
                return
        self.detail_button.configure(text=look.get("button") or look.get("badge") or "Install", state="normal" if ready else "disabled")

    def step_back(self):
        self.project, leave, self.leave = None, self.leave, None
        if leave:
            leave()
        if self.locked():
            self.show_gate()
        else:
            self.stage.show("List")
            if not self.projects:
                self.search()

    def show_gate(self):
        for child in self.gate.winfo_children():
            child.destroy()
        box = tk.Frame(self.gate, bg=neon.BG)
        box.place(relx=.5, rely=.44, anchor="center")
        neon.words(box, "Connect CurseForge once", 28, bold=True).pack()
        neon.words(box, "Then you search and install from CurseForge right here, like from Modrinth. It is free and takes about a minute.",
                   15, neon.TEXT_SOFT, wrap=500).pack(pady=(8, 20))
        neon.push(box, "Connect", self.connect, "primary", 190, 48).pack()
        if self.outside is not None:
            neon.words(box, "Without connecting: open the website and press Download there. The launcher installs the file by itself.",
                       13, neon.MUTED, wrap=440).pack(pady=(30, 10))
            neon.push(box, "Open CurseForge", lambda: self.outside(self.memory["query"]), "secondary", 170).pack()
        self.stage.show("Gate")


def portrait(parent, project, side=64):
    """The project's picture with round corners, or a box symbol."""
    side = round(side * neon.scale_of(parent))
    label = tk.Label(parent, bg=neon.ground(parent), bd=0)
    art = PICTURES.get(project.icon)
    if art is None:
        label.photo = neon.icon("package", neon.CYAN, side * .6)
    else:
        side *= neon.K
        art = art.convert("RGBA").resize((side, side), neon.Image.LANCZOS)
        art.putalpha(neon.ImageChops.multiply(art.getchannel("A"), neon.Pane(side, side, "#000000", "#000000", s=neon.K).shape))
        label.photo = neon.photo(art)
    label.configure(image=label.photo)
    return label


def show_article(parent, project, post):
    """The description, filled in as soon as it arrived."""
    view, key = article.Article(parent, post, LOADERS.submit), hosting.load_key()
    view.note("Loading…")

    def work():
        try:
            body, html, pictures = catalog.details(project, key)
            show = lambda: view.show(body, html, pictures)
        except Exception as exc:
            message = trust.explain(exc)
            show = lambda: view.show(project.description + "\n\n" + t(message))
        post(lambda: view.winfo_exists() and show())
    threading.Thread(target=work, daemon=True).start()
    return view
