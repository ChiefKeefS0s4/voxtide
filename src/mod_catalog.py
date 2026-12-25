"""Find single mods and packs on Modrinth or CurseForge and resolve their required dependencies.

Resolving downloads nothing, so a missing or restricted dependency never leaves a half-installed mod.
"""
import json
import urllib.parse
from dataclasses import dataclass, field

import catalog
from catalog import CF, LOADERS, MR, Project, api

@dataclass(frozen=True)
class Kind:
    """What a store calls one sort of content."""
    type: str       # On Modrinth
    loaders: tuple  # Tags its files carry there. Mods carry their loader instead.
    number: int     # Class on CurseForge
    page: str       # The same on its website
    ending: str = ".zip"


KINDS = {"mods": Kind("mod", (), 6, "mc-mods", ".jar"),        # For the server
         "players": Kind("mod", (), 6, "mc-mods", ".jar"),     # For the game of each player
         "data": Kind("datapack", ("datapack",), 6945, "data-packs"),
         "textures": Kind("resourcepack", ("minecraft",), 12, "texture-packs"),
         "shaders": Kind("shader", ("iris", "optifine", "canvas", "vanilla"), 6552, "shaders")}
CLIENT_ONLY = "{} only works in the player's game, so the server does not need it. Install it in your own Minecraft instead."


@dataclass
class ModFile:
    title: str
    name: str
    url: str
    hashes: dict
    size: int
    ids: tuple = ()  # Its project and file number on CurseForge.


@dataclass
class Build:
    """One version of a mod, as its author published it."""
    name: str
    file: str
    games: list
    loaders: list
    date: str = ""
    stage: str = ""  # Beta or Alpha
    entry: object = field(default=None, repr=False)


class Restricted(ValueError):
    """Authors can limit downloads to CurseForge itself. That choice is respected."""
    def __init__(self, blocked, files=()):
        self.links = [link for _, link in blocked]
        self.names = [name for name, _ in blocked]
        self.files = list(files)  # The rest, which can be downloaded normally.
        super().__init__("Only available from CurseForge itself: " + ", ".join(name for name, _ in blocked))


def family(loader, game):
    """Loaders whose mods run on this one, itself first."""
    return [loader] + (["Fabric"] if loader == "Quilt" else ["Forge"] if loader == "NeoForge" and game == "1.20.1" else [])


def fits(build, game, loader):
    """Whether a version is made for the server: (Minecraft version, loader)."""
    return game in build.games, not build.loaders or bool(set(build.loaders) & set(family(loader, game)))


def builds(provider, project_id, wanted, key="", kind="mods"):
    """Versions of a mod or pack, the newest first. `wanted` lists (game, loader), empty for any. CurseForge is asked for each."""
    found, sort = {}, KINDS[kind]
    if provider == CF:
        for game, loader in dict.fromkeys(wanted):
            params = dict(pageSize=50)
            params.update({"gameVersion": game} if game else {}, **({"modLoaderType": LOADERS[loader]} if loader else {}))
            for item in api(CF, f"/mods/{int(project_id)}/files", params, key)["data"]:
                if item["fileName"].lower().endswith(sort.ending) and item.get("isAvailable", True):
                    tags = item.get("gameVersions") or []
                    found[item["id"]] = Build(item.get("displayName") or item["fileName"], item["fileName"], [tag for tag in tags if tag[:1].isdigit()],
                                              [name for name in LOADERS if name in tags], item.get("fileDate") or "", {2: "Beta", 3: "Alpha"}.get(item.get("releaseType"), ""), item)
    else:
        for item in api(MR, f"/project/{urllib.parse.quote(str(project_id), safe='')}/version", dict(include_changelog="false")):
            jars = [file for file in item["files"] if file["filename"].lower().endswith(sort.ending)]
            loaders = [name for name in LOADERS if name.lower() in item["loaders"]] if not sort.loaders else []
            if jars and (loaders or set(sort.loaders) & set(item["loaders"])):  # One project can offer mods, plugins and data packs.
                jar = next((file for file in jars if file.get("primary")), jars[0])
                found[item["id"]] = Build(item["name"], jar["filename"], item["game_versions"], loaders, item.get("date_published") or "",
                                          {"beta": "Beta", "alpha": "Alpha"}.get(item.get("version_type"), ""), item)
    return sorted(found.values(), key=lambda build: build.date, reverse=True)


def search(provider, query, game, loader, key="", offset=0, counted=False, kind="mods"):
    """Mods or packs for one game version and loader, or any if they are empty. Without a query, the most popular ones.

    counted=True also tells how many there are, and where the next page begins.
    """
    sort = KINDS[kind]
    if provider == CF:
        params = dict(gameId=432, classId=sort.number, searchFilter=query, sortField=6, sortOrder="desc", pageSize=40, index=offset)
        if game:
            params["gameVersion"] = game
        if loader:
            params["modLoaderType"] = LOADERS[loader]
        data = api(CF, "/mods/search", params, key)
        total, data = min(data["pagination"]["totalCount"], 10000), data["data"]
        found = [Project(CF, str(i["id"]), i["name"], ", ".join(a["name"] for a in i.get("authors") or []),
                        i.get("summary") or "", int(i.get("downloadCount") or 0), (i.get("logo") or {}).get("thumbnailUrl") or "",
                        (i.get("links") or {}).get("websiteUrl") or "") for i in data]
        return (found, total, offset + 40) if counted else found
    facets, side = [["project_type:" + sort.type]], {"mods": "server_side", "players": "client_side"}.get(kind)
    if side:
        facets.append([f"{side}:{state}" for state in ("required", "optional", "unknown")])
    if loader:
        facets.append(["categories:" + name.lower() for name in family(loader, game)])
    if game:
        facets.append(["versions:" + game])
    data = api(MR, "/search", dict(query=query, facets=json.dumps(facets), limit=40, offset=offset, index="relevance" if query else "downloads"))
    total, data = data["total_hits"], data["hits"]
    found = [Project(MR, i["project_id"], i["title"], i["author"], i.get("description") or "", i["downloads"], i.get("icon_url") or "",
                    f"https://modrinth.com/{sort.type}/" + i["slug"]) for i in data if not side or i.get(side) != "unsupported"]
    return (found, total, offset + 40) if counted else found


def resolve(provider, project_id, game, loader, key="", build=None):
    """Files of a mod and of everything it needs. `build` is a version the host chose."""
    return (curseforge if provider == CF else modrinth)(project_id, game, loader, key, build and build.entry)


def pack(provider, project_id, game, key="", build=None, kind="data"):
    """The newest file of a data pack, texture pack or shader, and the names of other things it needs."""
    chosen, title = build and build.entry, ""
    if provider == CF:
        info = api(CF, f"/mods/{int(project_id)}", {}, key)["data"]
        title = info["name"]
    if not chosen:
        found = [item for item in builds(provider, project_id, [(game, "")], key, kind) if not game or game in item.games]
        if not found:
            raise ValueError(f"{title or 'It'} has no version for Minecraft {game}. Its author has not made one. Look for a similar one, or open it and try another version.")
        chosen = min(found, key=lambda item: ("", "Beta", "Alpha").index(item.stage)).entry  # The newest finished one.
    if provider == CF:
        if not chosen.get("downloadUrl") or info.get("allowModDistribution") is False:
            page = (info.get("links") or {}).get("websiteUrl") or f"https://www.curseforge.com/minecraft/{KINDS[kind].page}/" + info["slug"]
            raise Restricted([(title, f"{page}/files/{chosen['id']}")])
        digest = next((h["value"] for h in chosen.get("hashes") or [] if h["algo"] == 1), "")
        needs = [api(CF, f"/mods/{d['modId']}", {}, key)["data"]["name"] for d in (chosen.get("dependencies") or [])[:8] if d.get("relationType") == 3]
        return ModFile(title, chosen["fileName"], catalog.cursepack.clean_url(chosen["downloadUrl"]), {"sha1": digest}, chosen["fileLength"], (int(project_id), chosen["id"])), needs
    files = [file for file in chosen["files"] if file["filename"].lower().endswith(KINDS[kind].ending)]
    file = next((file for file in files if file.get("primary")), files[0])
    wanted = [d["project_id"] for d in chosen.get("dependencies") or [] if d.get("dependency_type") == "required" and d.get("project_id")]
    needs = [item["title"] for item in api(MR, "/projects", dict(ids=json.dumps(wanted[:8])))] if wanted else []
    return ModFile(chosen["name"], file["filename"], file["url"], file["hashes"], file["size"]), needs


def modrinth(project_id, game, loader, key="", chosen=None):
    kinds, files, seen, pending = [name.lower() for name in family(loader, game)], [], set(), [(project_id, None)]

    def newest(project):
        choices = api(MR, f"/project/{urllib.parse.quote(str(project), safe='')}/version", dict(loaders=json.dumps(kinds), game_versions=json.dumps([game])))
        choices.sort(key=lambda v: (kinds[0] not in v["loaders"], v.get("version_type") != "release"))  # Keeps the newest first otherwise.
        return choices[0] if choices else None
    while pending:
        project, version_id = pending.pop(0)
        if chosen:
            version, chosen = chosen, None
        elif version_id:
            version = api(MR, "/version/" + urllib.parse.quote(str(version_id), safe=""), {})
            if version["project_id"] in seen:
                continue
            if not set(kinds) & set(version["loaders"]) or game not in version["game_versions"]:
                name, version = version["name"], newest(version["project_id"])
                if version is None:
                    raise ValueError(f"The mod needs {name}, and that has no version for {loader} {game}. Choose another mod.")
        elif project in seen:
            continue
        else:
            version = newest(project)
            if version is None:
                raise ValueError(f"{project} has no version for {loader} {game}. Its author has not made one. Look for a similar mod.")
        if version["project_id"] in seen:
            continue
        seen.add(version["project_id"])
        jars = [f for f in version["files"] if f["filename"].lower().endswith(".jar")]
        if not jars:
            raise ValueError(f"{version['name']} contains no mod file. Its author uploaded something else. Choose another mod.")
        jar = next((f for f in jars if f.get("primary")), jars[0])
        files.append(ModFile(version["name"], jar["filename"], jar["url"], jar["hashes"], jar["size"]))
        pending += [(d.get("project_id"), d.get("version_id")) for d in version.get("dependencies") or []
                    if d.get("dependency_type") == "required" and (d.get("project_id") or d.get("version_id"))]
    return files


def needs(sha1, game, loader):
    """What a hand-picked JAR requires, if Modrinth knows that exact file."""
    try:
        version = api(MR, "/version_file/" + sha1, dict(algorithm="sha1"))
    except ValueError:
        return []
    found = {}
    for item in version.get("dependencies") or []:
        if item.get("dependency_type") == "required" and item.get("project_id"):
            for file in modrinth(item["project_id"], game, loader):
                found[file.name] = file
    return list(found.values())


def curseforge(project_id, game, loader, key="", chosen=None):
    files, blocked, seen, pending = [], [], set(), [int(project_id)]
    while pending:
        project = pending.pop(0)
        if project in seen:
            continue
        seen.add(project)
        info = api(CF, f"/mods/{project}", {}, key)["data"]
        title = info["name"]
        choices = [(chosen, set(chosen.get("gameVersions") or []))] if chosen else []
        chosen = None
        for name in family(loader, game):
            if choices:
                break
            for item in api(CF, f"/mods/{project}/files", dict(gameVersion=game, modLoaderType=LOADERS[name], pageSize=50), key)["data"]:
                tags = set(item.get("gameVersions") or [])
                kinds = tags & set(LOADERS)
                if (item["fileName"].lower().endswith(".jar") and item.get("isAvailable", True)
                        and game in tags and (not kinds or name in kinds)):
                    choices.append((item, tags))
        if not choices:
            raise ValueError(f"{title} has no version for {loader} {game}. Its author has not made one. Look for a similar mod.")
        choices.sort(key=lambda c: c[0].get("fileDate") or "", reverse=True)
        item, tags = min(choices, key=lambda c: c[0].get("releaseType") or 1)  # Release, then beta, then alpha.
        if "Client" in tags and "Server" not in tags:
            raise ValueError(CLIENT_ONLY.format(title))
        if not item.get("downloadUrl") or info.get("allowModDistribution") is False:
            page = (info.get("links") or {}).get("websiteUrl") or "https://www.curseforge.com/minecraft/mc-mods/" + info["slug"]
            blocked.append((title, f"{page}/files/{item['id']}"))
        else:
            digest = next((h["value"] for h in item.get("hashes") or [] if h["algo"] == 1), "")
            files.append(ModFile(title, item["fileName"], catalog.cursepack.clean_url(item["downloadUrl"]),
                                 {"sha1": digest}, item["fileLength"], (project, item["id"])))
        pending += [d["modId"] for d in item.get("dependencies") or [] if d.get("relationType") == 3]
    if blocked:
        raise Restricted(blocked, files)
    return files
