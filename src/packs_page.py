"""Data packs and texture packs in the console: what the server uses, and a shop for each kind.

Data packs lie in the world. A texture pack stays where its author put it. The server only tells every player who joins
where to get it, so nobody has to install anything.
"""
import shutil
import tempfile
import threading
import webbrowser
from pathlib import Path

import catalog
import drops
import hosting
import market
import mod_catalog
import modrinth_pack
import neon
import packs
import trust
import worlds
from lang import t

SHOPS = {"Get mods": "mods", "Data packs": "data", "Texture packs": "textures"}


class PacksPage:
    """Mixed into the console window."""

    def pack_tabs(self):
        """Data packs came with Minecraft 1.13."""
        old = (1,) < worlds.number(self.core.SERVER_GAME_VERSION) < (1, 13)
        return ["Texture packs"] if old else ["Data packs", "Texture packs"]

    def pack_market(self, name):
        kind, game = SHOPS[name], self.core.SERVER_GAME_VERSION
        memory = self.pack_memory.setdefault(kind, {})
        shop = market.Market(self.shops[name], memory, [catalog.MR, catalog.CF],
                             lambda provider, query, offset, game, key="": mod_catalog.search(provider, query, game, "", key, offset, True, kind),
                             lambda project: self.pack_look(kind, project), lambda project: self.install_pack(kind, project), self._post_ui, self.say,
                             outside=self.browse_data_packs if kind == "data" else None, hint="Search data packs" if kind == "data" else "Search texture packs",
                             home=dict(game=[game]) if game else None, builds=PackBuilds(self, kind), filters=(("game", self.mod_games()),), mods=False)
        shop.pack(fill="both", expand=True)
        return shop

    # What the server uses

    def textures(self):
        """Texture packs this server knows. At most one is in use, because Minecraft only sends one."""
        address = self.core.decode_motd_value(self.read_property_value("resource-pack"))
        known = [dict(item, active=item["url"] == address) for item in self.pack_record.get("textures", [])]
        if address and not any(item["active"] for item in known):  # Set by hand.
            known.insert(0, dict(title=address.rsplit("/", 1)[-1] or address, url=address, active=True))
        return known

    def pack_rows(self, text):
        """Rows for the list of everything installed."""
        rows, must = [], self.read_property_value("require-resource-pack").strip() == "true"
        for item in self.textures():
            note = t("Texture pack") + "  ·  " + t("Not in use" if not item["active"] else "Nobody joins without it" if must else "Players are asked when they join")
            row = neon.Row(item["title"], note, art=market.PICTURES.get(item.get("icon")), symbol="image", toggle=item["active"], extra="trash-2", data=dict(item, kind="textures"))
            if item["active"] and worlds.number(self.core.SERVER_GAME_VERSION or "9.9") >= (1, 17):
                row.button, row.kind = t("Let players choose" if must else "Make it a must"), "secondary"
            rows.append(row)
        for item in self.data_packs:
            info, known = self.pack_info.get(self.pack_key(item)) or {}, self.pack_record.get("data", {}).get(item["name"]) or {}
            art = info.get("art") or market.PICTURES.get(known.get("icon"))
            rows.append(neon.Row(known.get("title") or item["name"], "  ·  ".join(part for part in (t("Data pack"), info.get("about")) if part), art=art, symbol="file-text",
                                 toggle=item["enabled"], extra="trash-2", data=item))
        return [row for row in rows if not text or text in row.title.lower()]

    @staticmethod
    def pack_key(item):
        try:
            return item["name"], item["path"].stat().st_mtime
        except OSError:
            return item["name"], 0

    def refresh_packs(self):
        """Read the names and pictures of new packs in the background."""
        self.data_packs = packs.installed(self.world_folder())
        fresh = [item for item in self.data_packs if self.pack_key(item) not in self.pack_info]
        icons = [item["icon"] for item in (*self.pack_record.get("textures", []), *self.pack_record.get("data", {}).values())
                 if item.get("icon") and item["icon"] not in market.PICTURES]

        def work():
            for item in fresh:
                self.pack_info[self.pack_key(item)] = packs.about(item["path"])
            for address in icons:
                try:
                    market.PICTURES[address] = catalog.image(address)
                except Exception:  # Any unreadable picture. The symbol stays.
                    market.PICTURES[address] = None
            self._post_ui(self.render_mods)
        if fresh or icons:
            self.root.after(600, threading.Thread(target=work, daemon=True).start)  # When the page has flowed in.

    def save_packs(self):
        self.save_note("packs.json", self.pack_record)

    def open_pack(self, item):
        """The page of an installed pack, if it came from a store."""
        known = item if item["kind"] == "textures" else self.pack_record.get("data", {}).get(item["name"]) or {}
        name = next(name for name, kind in SHOPS.items() if kind == item["kind"])
        self.mod_nav.pick(name)
        if known.get("id"):
            project = catalog.Project(known["provider"], known["id"], known["title"], "", "", 0, known.get("icon") or "", known.get("link") or "")
            self.markets[name].open(project, back=lambda: self.mod_nav.pick("Installed"))
        else:
            self.markets[name].look_up(Path(item.get("name") or item["title"]).stem)

    # Shops

    def pack_look(self, kind, project):
        if (project.provider, project.id) in self.install_states:
            return dict(button="Installing", kind="secondary")
        if kind == "textures":
            good = any(item["active"] and (item.get("provider"), item.get("id")) == (project.provider, project.id) for item in self.textures())
        else:
            known = {name for name, item in self.pack_record.get("data", {}).items() if (item["provider"], item["id"]) == (project.provider, project.id)}
            good = any(item["name"] in known for item in self.data_packs)
        return dict(badge="Installed", color=neon.LIME) if good else dict(button="Install", kind="primary")

    def install_pack(self, kind, project, build=None, sure=False):
        key, game, server = (project.provider, project.id), self.core.SERVER_GAME_VERSION, self.folder
        if key in self.install_states:
            return
        self.install_states[key] = "busy"
        self.render_mods()
        origin = dict(provider=project.provider, id=project.id, title=project.title, icon=project.icon, link=project.link)

        def work():
            staging = None
            try:
                self._post_ui(lambda: self.say(f"Getting {project.title}"))
                file, needs = mod_catalog.pack(project.provider, project.id, game, hosting.load_key(), build, kind)
                name = "/".join(modrinth_pack.cursepack.safe_parts(file.name))
                if "/" in name or not name.lower().endswith(".zip"):
                    raise ValueError(f"Unexpected file name: {file.name}")
                if kind == "textures":
                    most = packs.largest(game)
                    if file.size > most * 1024**2:
                        raise ValueError(f"{project.title} is too large to be sent to players. Minecraft {game} allows {most} MB. Look for a version with a lower resolution.")
                    done = lambda: self.use_texture(dict(origin, url=file.url, sha1=file.hashes.get("sha1") or ""))
                else:
                    staging = Path(tempfile.mkdtemp(dir=server, prefix=".packs-"))
                    modrinth_pack.download([file.url], staging / name, file.hashes, file.size)
                    packs.check(staging / name, kind, project.title)
                    done = lambda: self.add_data_packs([staging / name], origin, staging, needs, sure)
            except mod_catalog.Restricted as error:
                done = lambda links=error.links: self.fetch_by_hand(kind, project, links, sure)
            except Exception as error:
                if staging:
                    shutil.rmtree(staging, ignore_errors=True)
                done = lambda message=trust.explain(error): self.say(message, neon.RED)

            def arrived():
                self.install_states.pop(key, None)
                done()
                self.refresh_mods()
            self._post_ui(arrived)
        threading.Thread(target=work, daemon=True).start()

    def fetch_by_hand(self, kind, project, links, far=False):
        """The author only allows downloads from CurseForge's website."""
        if kind == "textures":
            self.say(f"The author of {project.title} only allows downloads from CurseForge's website. So the server cannot send it to players. Choose another texture pack.", neon.AMBER)
        elif far:  # Nobody sits in front of this screen.
            self.say(f"The authors only allow downloads from the website: {project.title}.", neon.RED, "Open the page", lambda: (self.watch_data_packs(), webbrowser.open(links[0])), 60)
        elif neon.ask(self.root, "One more click on CurseForge", f"The authors only allow downloads from the website: {project.title}.\n\n"
                      "Press Download on the page that opens. The launcher adds the file by itself.", ("Open the page", "Cancel")) == 0:
            self.watch_data_packs()
            webbrowser.open(links[0])

    def browse_data_packs(self, query=""):
        webbrowser.open(market.website("data-packs", query, self.core.SERVER_GAME_VERSION))
        self.watch_data_packs()
        self.say("Press Download on the website. New data packs are added by themselves for the next 30 minutes.")

    def watch_data_packs(self):
        if self.watch:
            self.watch.stop()

        def found(path):
            if drops.one(path)[0] == "data":
                self.add_data_packs([path])
            else:
                self.say(f"{path.name} contains no data pack. Read on its page how it is meant to be installed.", neon.AMBER)
        self.watch = market.Watch(self.root, (".zip",), found)

    # Data packs

    def add_data_packs(self, paths, origin=None, staging=None, needs=(), sure=False):
        """Put packs into the current world. A running server only has to restart if one of them replaces a pack it has open."""
        clean = lambda: staging and shutil.rmtree(staging, ignore_errors=True)
        if (1,) < worlds.number(self.core.SERVER_GAME_VERSION) < (1, 13):
            self.say("Data packs need Minecraft 1.13 or newer.", neon.RED)
            return clean()
        folder, record = self.world_folder() / "datapacks", self.pack_record.setdefault("data", {})
        names = {path.name for path in paths}
        if origin:  # An update often has another file name.
            names |= {name for name, item in record.items() if (item["provider"], item["id"]) == (origin["provider"], origin["id"])}
        old = [item for item in packs.installed(self.world_folder()) if item["name"] in names and item["path"].resolve() not in [path.resolve() for path in paths]]

        def job():
            terrain = any(packs.about(path)["terrain"] for path in paths)
            try:
                folder.mkdir(parents=True, exist_ok=True)
                fresh = []
                for path in paths:
                    if path.resolve() != (folder / path.name).resolve():
                        fresh.append(folder / (path.name + ".new"))
                        shutil.rmtree(fresh[-1], ignore_errors=True)
                        shutil.copytree(path, fresh[-1]) if path.is_dir() else shutil.copyfile(path, fresh[-1])
                backup = self.new_mod_backup_dir("data-pack") if old else None
                for item in old:
                    shutil.move(str(item["path"]), str(backup / item["name"]))
                    record.pop(item["name"], None)
                for path in fresh:
                    path.rename(path.with_name(path.name[:-4]))
            except OSError as error:
                self.say(trust.explain(error, "datapacks"), neon.RED)
                return
            finally:
                clean()
            if origin:
                record[paths[0].name] = origin
            self.save_packs()
            self.refresh_mods()
            title = origin["title"] if origin else paths[0].name if len(paths) == 1 else ""
            text = t(f"{title} is installed." if title else "The data packs are installed.")
            if needs:
                text += "\n" + t(f"It also needs {', '.join(needs)}. Add that as well.")
            if terrain:
                text += "\n" + t("It changes how the world is made. Places that already exist stay as they are.")
            if self.process is not None and self.ready:
                self.dispatch_server_command("reload")
                self.say(text, neon.LIME, "Restart now", self.restart_server, 9) if terrain or needs else self.say(text, neon.LIME)
            else:
                self.say(text, neon.LIME, seconds=9 if terrain or needs else 5)
            self.maybe_resume()
        if old and self.process is not None:
            self.when_stopped("Replace this data pack?", "The server saves the world, swaps the file and starts again.", "Restart now", job, clean, sure)
        else:
            job()

    def toggle_pack(self, item, sure=False):
        if item["kind"] == "textures":
            self.use_texture(None if item["active"] else item)
            return
        folder = item["path"].parent.parent / (packs.OFF if item["enabled"] else "datapacks")

        def job():
            try:
                folder.mkdir(exist_ok=True)
                shutil.move(str(item["path"]), str(folder / item["name"]))
            except OSError as error:
                self.say(trust.explain(error, item["name"]), neon.RED)
                return
            self.refresh_mods()
            if self.process is not None and self.ready:
                self.dispatch_server_command("reload")
            self.maybe_resume()
        if item["enabled"]:
            self.when_stopped("Turn this data pack off?", "The server restarts without it.", "Restart now", job, sure=sure)
        else:
            job()

    def remove_pack(self, item, sure=False):
        if item["kind"] == "textures":
            self.pack_record["textures"] = [other for other in self.pack_record.get("textures", []) if other["url"] != item["url"]]
            self.save_packs()
            if item["active"]:
                self.use_texture(None)
            self.refresh_mods()
            return

        def job():
            try:
                kept = self.new_mod_backup_dir("data-pack") / item["name"]
                shutil.move(str(item["path"]), str(kept))
            except OSError as error:
                self.say(trust.explain(error, item["name"]), neon.RED)
                return
            self.refresh_mods()

            def undo():
                if self.process is None and not item["path"].exists():
                    shutil.move(str(kept), str(item["path"]))
                    self.refresh_mods()
            self.say(f"Removed {item['name']}", action="Undo", command=undo)
            self.maybe_resume()
        if item["enabled"]:
            self.when_stopped("Remove this data pack?", "The server restarts without it.", "Restart now", job, sure=sure)
        else:
            job()

    # Texture pack

    def use_texture(self, pack):
        """Send this pack to everyone who joins, or none."""
        if pack and pack.get("id"):
            item = {name: pack[name] for name in ("provider", "id", "title", "icon", "link", "url", "sha1")}
            self.pack_record["textures"] = [item] + [other for other in self.pack_record.get("textures", []) if (other["provider"], other["id"]) != (item["provider"], item["id"])]
            self.save_packs()
        try:
            self.update_property_value("resource-pack", pack["url"] if pack else "")
            self.update_property_value("resource-pack-sha1", pack.get("sha1", "") if pack else "")
            if self.read_property_value("resource-pack-id"):  # Belongs to the pack before.
                self.update_property_value("resource-pack-id", "")
        except OSError as error:
            self.say(trust.explain(error, "server.properties"), neon.RED)
            return
        self.refresh_mods()
        text = f"Everyone who joins is offered {pack['title']}." if pack else "Players keep their own textures."
        if self.process is None:
            self.say(text, neon.LIME)
        else:
            self.say(t(text) + "\n" + t("That counts from the next start."), neon.LIME, "Restart now", self.restart_server, 9)

    def pack_pressed(self, row):
        """Whether players may join without the texture pack."""
        must = self.read_property_value("require-resource-pack").strip() == "true"
        self.update_property_value("require-resource-pack", "false" if must else "true")
        self.render_mods()
        text = "Players can join without the texture pack." if must else "Who declines the texture pack cannot join."
        if self.process is None:
            self.say(text)
        else:
            self.say(t(text) + "\n" + t("That counts from the next start."), None, "Restart now", self.restart_server, 9)


class PackBuilds:
    """What a shop needs to know about the versions of a pack."""

    def __init__(self, app, kind):
        self.app, self.kind, self.game = app, kind, app.core.SERVER_GAME_VERSION

    def load(self, project):
        return mod_catalog.builds(project.provider, project.id, [(self.game, ""), ("", "")], hosting.load_key(), self.kind)

    def suits(self, build):
        return not self.game or self.game in build.games

    def order(self, build):
        chosen = self.app.pack_memory[self.kind].get("game", "Any")
        return not self.suits(build), not (chosen in build.games or chosen.startswith("Any"))

    def look(self, project, build):
        if (project.provider, project.id) in self.app.install_states:
            return {}
        if self.kind == "data" and any(item["name"] == build.file for item in self.app.data_packs):
            return dict(badge="Installed", color=neon.LIME)
        return dict(button="Install") if self.suits(build) else dict(button="Try it", kind="secondary", badge="Other Minecraft version", color=neon.AMBER)

    def install(self, project, build):
        if not self.suits(build) and neon.ask(
                self.app.root, "Made for another Minecraft version", f"This version is for Minecraft {', '.join(build.games[-3:])}. Your server runs {self.game}. "
                "Parts of it may be missing or look wrong. You can turn it off under Installed.", ("Try it anyway", "Cancel"), kind="danger") != 0:
            return
        self.app.install_pack(self.kind, project, build)

    def explain(self, build):
        pass