"""Find single mods on Modrinth or CurseForge and resolve their required dependencies.

Resolving downloads nothing, so a missing or restricted dependency never leaves a half-installed mod.
"""
import json
import urllib.parse
from dataclasses import dataclass

import catalog
from catalog import CF, LOADERS, MR, Project, api

CLIENT_ONLY = "{} only works in the player's game, so the server does not need it. Install it in your own Minecraft instead."


@dataclass
class ModFile:
    title: str
    name: str
    url: str
    hashes: dict
    size: int


class Restricted(ValueError):
    """Authors can limit downloads to CurseForge itself. That choice is respected."""
    def __init__(self, blocked, files=()):
        self.links = [link for _, link in blocked]
        self.names = [name for name, _ in blocked]
        self.files = list(files)  # The rest, which can be downloaded normally.
        super().__init__("Only available from CurseForge itself: " + ", ".join(name for name, _ in blocked))


def search(provider, query, game, loader, key="", offset=0, counted=False):
    """Mods for one game version and loader. Without a query, the most popular ones."""
    if provider == CF:
        data = api(CF, "/mods/search", dict(gameId=432, classId=6, searchFilter=query, gameVersion=game,
                   modLoaderType=LOADERS[loader], sortField=6, sortOrder="desc", pageSize=40, index=offset), key)
        total, data = min(data["pagination"]["totalCount"], 10000), data["data"]
        found = [Project(CF, str(i["id"]), i["name"], ", ".join(a["name"] for a in i.get("authors") or []),
                        i.get("summary") or "", int(i.get("downloadCount") or 0), (i.get("logo") or {}).get("thumbnailUrl") or "",
                        (i.get("links") or {}).get("websiteUrl") or "") for i in data]
        return (found, total) if counted else found
    facets = [["project_type:mod"], ["server_side:required", "server_side:optional", "server_side:unknown"], ["categories:" + loader.lower()], ["versions:" + game]]
    data = api(MR, "/search", dict(query=query, facets=json.dumps(facets), limit=40, offset=offset, index="relevance" if query else "downloads"))
    total, data = data["total_hits"], data["hits"]
    found = [Project(MR, i["project_id"], i["title"], i["author"], i.get("description") or "", i["downloads"], i.get("icon_url") or "",
                    "https://modrinth.com/mod/" + i["slug"]) for i in data if i.get("server_side") != "unsupported"]
    return (found, total) if counted else found


def resolve(provider, project_id, game, loader, key=""):
    return (curseforge if provider == CF else modrinth)(project_id, game, loader, key)


def modrinth(project_id, game, loader, key=""):
    kind, files, seen, pending = loader.lower(), [], set(), [(project_id, None)]
    while pending:
        project, version_id = pending.pop(0)
        if version_id:
            version = api(MR, "/version/" + urllib.parse.quote(str(version_id), safe=""), {})
            if kind not in version["loaders"] or game not in version["game_versions"]:
                raise ValueError(f"The mod needs {version['name']}, and that has no version for {loader} {game}. Choose another mod.")
        elif project in seen:
            continue
        else:
            choices = api(MR, f"/project/{urllib.parse.quote(str(project), safe='')}/version",
                          dict(loaders=json.dumps([kind]), game_versions=json.dumps([game])))
            if not choices:
                raise ValueError(f"{project} has no version for {loader} {game}. Its author has not made one. Look for a similar mod.")
            version = next((v for v in choices if v.get("version_type") == "release"), choices[0])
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


def curseforge(project_id, game, loader, key=""):
    files, blocked, seen, pending = [], [], set(), [int(project_id)]
    while pending:
        project = pending.pop(0)
        if project in seen:
            continue
        seen.add(project)
        info = api(CF, f"/mods/{project}", {}, key)["data"]
        title = info["name"]
        choices = []
        for item in api(CF, f"/mods/{project}/files",
                        dict(gameVersion=game, modLoaderType=LOADERS[loader], pageSize=50), key)["data"]:
            tags = set(item.get("gameVersions") or [])
            kinds = tags & set(LOADERS)
            if (item["fileName"].lower().endswith(".jar") and item.get("isAvailable", True)
                    and game in tags and (not kinds or loader in kinds)):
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
                                 {"sha1": digest}, item["fileLength"]))
        pending += [d["modId"] for d in item.get("dependencies") or [] if d.get("relationType") == 3]
    if blocked:
        raise Restricted(blocked, files)
    return files
