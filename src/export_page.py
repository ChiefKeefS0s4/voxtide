"""The console's page that makes a modpack for the players."""
import threading
import tkinter as tk
import tkinter.filedialog as filedialog
from pathlib import Path

import catalog
import cursepack
import hosting
import market
import mod_catalog
import modpack
import modinfo
import neon
import sides
import system
import trust
import worlds
from lang import t

SHOPS = {"Mods for players": "players", "Texture packs": "textures", "Shaders": "shaders"}
WORDS = {"players": "Mod", "textures": "Texture pack", "shaders": "Shader"}


class ExportPage:
    """Mixed into the console window."""

    def pack_loader(self):
        """The loader players need. A server without mods gets Fabric, so its players can use shaders and mods for their game."""
        if self.mod_loader:
            return self.mod_loader
        number = worlds.number(self.core.SERVER_GAME_VERSION)
        return "Fabric" if self.core.SERVER_MOD_LOADER == "vanilla" and number >= (1, 14) else ""

    def build_export(self, page):
        self.export_stage = neon.Stage(page)
        self.export_stage.pack(fill="both", expand=True)
        self.export_shops = {}
        page = neon.scroller(self.export_stage.add("Pack"))
        page.grid_columnconfigure(0, weight=1)
        wish, s = self.wish, neon.scale_of(self.root)
        neon.words(page, "A modpack for your friends", 24, bold=True).grid(row=0, column=0, sticky="w", padx=8)
        neon.words(page, "One file with everything they need to join: the same mods and settings, plus whatever you add for their game. "
                   "They open it in the launcher they already use.", 14, neon.TEXT_SOFT, fit=True).grid(row=1, column=0, sticky="ew", padx=8, pady=(4, 12))
        line = tk.Frame(page, bg=neon.BG)
        line.grid(row=2, column=0, sticky="ew", padx=4, pady=(0, 12))
        self.export_button = neon.push(line, "Save modpack", self.export_modpack, "primary", 150, 46)
        self.export_button.pack(side="right")
        kinds = list(modpack.ENDINGS)
        neon.LiquidNav(line, kinds, command=lambda kind: self.save_wish(kind=kind), start=wish["kind"]).pack(side="right", padx=10)
        self.export_name = neon.field(line, hint="Name of the modpack", size=16, height=46)
        self.export_name.insert(0, wish["name"])
        self.export_name.pack(side="left", fill="x", expand=True)
        self.export_name.bind("<KeyRelease>", lambda event: self.save_wish(name=self.export_name.get().strip()))
        self.export_rows = neon.Rows(page, on_toggle=lambda row: self.save_wish(**{row.data: not wish[row.data]}), on_button=lambda row: self.go("Friends"), height=68)
        self.export_rows.grid(row=3, column=0, sticky="ew")
        line = tk.Frame(page, bg=neon.BG)
        line.grid(row=4, column=0, sticky="ew", pady=(20, 8))
        neon.words(line, "Only for their game", 20, bold=True).pack(side="left", padx=8)
        neon.push(line, "Add mods, textures or shaders", self.open_export_shop, "pink", 230, 42).pack(side="right", padx=4)
        self.extra_rows = neon.Rows(page, on_toggle=self.toggle_extra, on_extra=self.remove_extra, height=70, raw=True,
                                    empty="Nothing yet. Shaders, texture packs, a minimap or a mod for more FPS: your server does not need them, but your friends like them.")
        self.extra_rows.grid(row=5, column=0, sticky="ew")
        shop = self.export_stage.add("Shop")
        shop.grid_columnconfigure(0, weight=1)
        shop.grid_rowconfigure(1, weight=1)
        line = tk.Frame(shop, bg=neon.BG)
        line.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        neon.push(line, "Back", self.close_export_shop, "secondary", 76).pack(side="left", padx=(4, 14))
        self.export_nav = neon.LiquidNav(line, list(SHOPS), command=self.show_export_shop, height=42)
        self.export_nav.pack(side="left")
        self.shop_stage = neon.Stage(shop)
        self.shop_stage.grid(row=1, column=0, sticky="nsew")
        self.shop_pages = {name: self.shop_stage.add(name) for name in SHOPS}
        self.show_export()
        self.export_stage.show("Pack")

    def wishes(self):
        """What the host chose for the modpack, kept for the next time."""
        kind = modpack.CURSE if (self.folder / "curseforge-import.json").exists() or cursepack.INSTANCES.is_dir() else modpack.MODRINTH
        wish = dict(name=self.folder.name, kind=kind, settings=True, players=True, address=True, extras=[])
        wish.update((name, value) for name, value in self.load_note("modpack.json").items() if type(value) is type(wish.get(name)))
        wish["kind"] = wish["kind"] if wish["kind"] in modpack.ENDINGS else kind
        return wish

    def save_wish(self, **changes):
        self.wish.update(changes)
        self.save_note("modpack.json", self.wish)
        if "name" not in changes:
            self.show_export()

    def set_aside(self):
        """Mods for players that the import has kept out of the server."""
        return list((self.folder / sides.FOLDER).glob("*.jar"))

    def show_export(self):
        if "Modpack" not in self.markets or not self.export_rows.winfo_exists():
            return
        wish, count, aside = self.wish, sum(mod["enabled"] for mod in self.mods_cache), len(self.set_aside())
        rows = [neon.Row(f"{count} mods from this server" if count != 1 else "1 mod from this server", "Mods that only work on the server stay out by themselves.", symbol="package")] if self.mod_loader else [
            neon.Row(f"Fabric for Minecraft {self.core.SERVER_GAME_VERSION}", "Your server has no mods. With this loader, friends can still use shaders and mods for their game.", symbol="package")]
        if self.mod_loader:
            rows.append(neon.Row("Settings of the mods", "Files with a password or key inside stay out, and you are told which.", symbol="settings", toggle=wish["settings"], data="settings"))
        if aside:
            rows.append(neon.Row(f"{aside} mods from the original modpack", "Your server left them out because only players need them.", symbol="users", toggle=wish["players"], data="players"))
        address = self.playit_address_var.get().strip()
        rows.append(neon.Row("Your server in their list", f"They see {address} under Multiplayer right after the first start.", symbol="globe", toggle=wish["address"], data="address") if address else
                    neon.Row("Your server in their list", "This needs an address that works over the internet.", symbol="globe", button="Set up", kind="secondary"))
        s = neon.scale_of(self.root)
        self.export_rows.configure(height=round((68 * len(rows) + 2) * s))
        self.export_rows.set(rows, keep=True)
        extras = []
        for extra in wish["extras"]:
            more = len(extra["files"]) - 1
            note = [t(WORDS[extra["kind"]])]
            if extra["kind"] == "players":
                note += [t(f"plus {more} it needs")] if more else []
            else:
                note.append(t("On from the start" if extra["on"] else "In the pack, but off"))
            extras.append(neon.Row(extra["title"], "  ·  ".join(note), art=market.PICTURES.get(extra.get("icon")), symbol="image" if extra["kind"] != "players" else "package",
                                   toggle=None if extra["kind"] == "players" else extra["on"], extra="trash-2", data=extra))
        self.extra_rows.configure(height=round((70 * max(1, len(extras)) + (2 if extras else 20)) * s))
        self.extra_rows.set(extras, keep=True)
        for shop in self.export_shops.values():
            shop.refresh()
        missing = [extra["icon"] for extra in wish["extras"] if extra.get("icon") and extra["icon"] not in market.PICTURES]
        if missing:
            def work():
                for address in missing:
                    try:
                        market.PICTURES[address] = catalog.image(address)
                    except Exception:  # Any unreadable picture. The symbol stays.
                        market.PICTURES[address] = None
                self._post_ui(self.show_export)
            self.root.after(600, threading.Thread(target=work, daemon=True).start)

    # For their game

    def open_export_shop(self):
        self.show_export_shop(list(SHOPS)[self.export_nav.index()])
        self.export_stage.show("Shop")

    def close_export_shop(self):
        self.export_stage.show("Pack")

    def show_export_shop(self, name):
        if name not in self.export_shops:
            kind, game, loader = SHOPS[name], self.core.SERVER_GAME_VERSION, self.pack_loader()
            shop = market.Market(self.shop_pages[name], self.pack_memory.setdefault("for " + kind, {}), [catalog.MR, catalog.CF],
                                 lambda provider, query, offset, key="": mod_catalog.search(provider, query, game, loader if kind == "players" else "", key, offset, True, kind),
                                 lambda project: self.extra_look(kind, project), lambda project: self.add_extra(kind, project), self._post_ui, self.say,
                                 hint={"players": "Search mods for players", "textures": "Search texture packs", "shaders": "Search shaders"}[kind], mods=kind == "players")
            shop.pack(fill="both", expand=True)
            self.export_shops[name] = shop
        self.shop_stage.show(name)

    def extra_look(self, kind, project):
        if ("extra", project.provider, project.id) in self.install_states:
            return dict(button="Adding", kind="secondary")
        if any((extra["provider"], extra["id"]) == (project.provider, project.id) for extra in self.wish["extras"]):
            return dict(badge="In the modpack", color=neon.LIME)
        here = {(info.get("online") or {}).get("id") for info in (self.mod_info.get(modinfo.name_of(mod)) or {} for mod in self.mods_cache)}
        if kind == "players" and (project.id in here or f"{project.provider}:{project.id}" in self.mod_record):
            return dict(badge="Already on the server", color=neon.LIME)
        return dict(button="Add", kind="primary")

    def add_extra(self, kind, project):
        key, game, loader = ("extra", project.provider, project.id), self.core.SERVER_GAME_VERSION, self.pack_loader()
        if key in self.install_states:
            return
        self.install_states[key] = "busy"
        self.show_export()
        shaders = any(self.shows_shaders(extra) for extra in self.wish["extras"])
        names = [path for path in self.set_aside()] + [mod["path"] for mod in self.mods_cache if mod["enabled"]]

        def entry(kind, project, files):
            return dict(kind=kind, provider=project.provider, id=project.id, title=project.title, icon=project.icon, link=project.link, on=True,
                        files=[dict(title=file.title, name=file.name, url=file.url, hashes=file.hashes, size=file.size, ids=list(file.ids)) for file in files])

        def work():
            fresh, text, good = [], "", True
            try:
                if kind == "players":
                    fresh = [entry(kind, project, mod_catalog.resolve(project.provider, project.id, game, loader, hosting.load_key()))]
                else:
                    fresh = [entry(kind, project, [mod_catalog.pack(project.provider, project.id, game, hosting.load_key(), None, kind)[0]])]
                text = t(f"{project.title} is in the modpack.")
                if kind == "shaders" and not shaders and not any(self.jar_shows_shaders(path, loader) for path in names):
                    slug = "oculus" if loader == "Forge" else "iris"
                    try:
                        found = catalog.api(catalog.MR, "/project/" + slug, {})
                        helper = catalog.Project(catalog.MR, found["id"], found["title"], "", "", 0, found.get("icon_url") or "", "https://modrinth.com/mod/" + slug)
                        fresh.append(entry("players", helper, mod_catalog.modrinth(found["id"], game, loader)))
                        text += "\n" + t(f"{found['title']} came along, because the game needs it to show shaders.")
                    except ValueError:
                        text, good = text + "\n" + t("To show shaders, the game needs a mod such as Iris or Oculus. There is none for this version."), False
            except mod_catalog.Restricted as error:
                text, good = t(f"The author of {', '.join(error.names)} only allows downloads from CurseForge's website. Friends have to add it themselves."), False
            except Exception as error:
                text, good = trust.explain(error), False

            def arrived():
                self.install_states.pop(key, None)
                for item in fresh:
                    if not any((extra["provider"], extra["id"]) == (item["provider"], item["id"]) for extra in self.wish["extras"]):
                        if item["kind"] == "shaders":  # Only one can be on.
                            for extra in self.wish["extras"]:
                                extra["on"] = extra["on"] and extra["kind"] != "shaders"
                        self.wish["extras"].append(item)
                self.save_wish()
                self.say(text, neon.LIME if good else neon.AMBER, seconds=5 if good else 9)
            self._post_ui(arrived)
        threading.Thread(target=work, daemon=True).start()

    @staticmethod
    def shows_shaders(extra):
        return extra["kind"] == "players" and any(file["name"].lower().startswith(tuple(modpack.SHADERS)) for file in extra["files"])

    @staticmethod
    def jar_shows_shaders(path, loader):
        if not any(word in path.name.lower() for word in modpack.SHADERS):
            return False
        try:
            return bool({name.lower() for name in sides.read(path, loader).main} & modpack.SHADERS)
        except Exception:  # Not a readable mod.
            return False

    def toggle_extra(self, row):
        on = not row.data["on"]
        for extra in self.wish["extras"]:
            if on and row.data["kind"] == "shaders" and extra["kind"] == "shaders":
                extra["on"] = False
        row.data["on"] = on
        self.save_wish()

    def remove_extra(self, row):
        self.wish["extras"].remove(row.data)
        self.save_wish()

    # Writing it

    def export_modpack(self):
        wish, server, game, loader = self.wish, self.folder, self.core.SERVER_GAME_VERSION, self.pack_loader()
        if "modpack" in self.install_states:
            return
        kind, name = wish["kind"], wish["name"] or server.name
        ending = modpack.ENDINGS[kind]
        path = filedialog.asksaveasfilename(parent=self.root, title=t("Save modpack"), defaultextension=ending, initialdir=str(market.downloads_folder()),
                                            initialfile=cursepack.BAD_COMPONENT.sub("-", name).strip(" .") + ending, filetypes=[(kind, "*" + ending)])
        if not path:
            return
        path = Path(path) if path.lower().endswith(ending) else Path(path + ending)
        self.install_states["modpack"] = "busy"
        self.export_button.configure(text="Packing", state="disabled")
        pinned = str(self.core.preset_value("loader_version"))
        address = self.playit_address_var.get().strip() if wish["address"] else ""
        extras, options = [dict(extra) for extra in wish["extras"]], (wish["settings"] and bool(self.mod_loader), wish["players"])
        known = self.load_note("curseforge-files.json")

        def work():
            tell = lambda text: self._post_ui(lambda: self.say(text, seconds=60))
            try:
                build = modpack.loader_version(server, game, loader, pinned)
                report, message = modpack.make(path, kind, name, server, game, loader, build, extras, *options, address, hosting.load_key(), known, tell), ""
            except Exception as error:
                report, message = None, trust.explain(error, path.name)
            self._post_ui(lambda: self.exported_modpack(path, kind, report, message))
        threading.Thread(target=work, daemon=True).start()

    def exported_modpack(self, path, kind, report, message):
        self.install_states.pop("modpack", None)
        if self.export_button.winfo_exists():
            self.export_button.configure(text="Save modpack", state="normal")
        if report is None:
            self.say(message, neon.RED, seconds=9)
            return
        self.toast.hide()
        text = [t("In the CurseForge app, friends choose Create Custom Profile and then Import." if kind == modpack.CURSE else
                  "Friends open the file with the Modrinth app, or drag it into Prism.")]
        if report["inside"]:
            text.append(t(f"{len(report['inside'])} files travel inside the pack itself. Before you publish it for everyone, check that their authors allow that. Among friends there is nothing to do."))
        if report["private"]:
            more = len(report["private"]) - 4
            text.append(t(f"Left out, because a password or key may be inside: {', '.join(report['private'][:4])}") + (" …" if more > 0 else ""))
        if neon.ask(self.root, "Your modpack is ready", "\n\n".join(text), ("Show the file", "Close")) == 0:
            system.show(path)