"""Modpack catalogs and download adapters. Credentials go only to api.curseforge.com."""
import io
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps

import cursepack
import modrinth_pack as mr

MR = "Modrinth"
CF = "CurseForge"
LOCAL = "On this PC"
LOADERS = {"Forge":1, "Fabric":4, "Quilt":5, "NeoForge":6}
SORT = {"Popular":("downloads",6),"Recently updated":("updated",3),"Relevance":("relevance",1)}
PAGE = 20


@dataclass
class Project:
    provider: str
    id: str
    title: str
    author: str
    description: str
    downloads: int
    icon: str
    link: str
    extra: object = None


@dataclass
class Version:
    label: str
    entry: object
    game: str = ""
    loader: str = ""
    facts: dict = None  # Which version it is, for a server that follows its pack.


def mrpack(record):
    """The pack file of a version on Modrinth, or None."""
    choices=[f for f in record["files"] if f["filename"].lower().endswith(".mrpack")]
    return max(choices,key=lambda f:bool(f.get("primary")),default=None)


def about(provider, record, title=""):
    """What identifies a version: its number for the store, its name for people, its day, and whether it is finished."""
    if provider==MR:
        return dict(version=record["id"],number=record["version_number"],date=record["date_published"],stage=record.get("version_type") or "release")
    name=re.sub(r"(?i)\.zip$","",record.get("displayName") or record["fileName"])
    short=re.sub(r"^[\s:_-]+","",name[len(title):]) if title and name.lower().startswith(title.lower()) else name  # "Homestead 1.2" is version 1.2.
    return dict(version=str(record["id"]),number=short if re.search(r"\d",short) else name,date=record.get("fileDate") or "",
                stage={2:"beta",3:"alpha"}.get(record.get("releaseType"),"release"))


def api(provider, path, params, key=""):
    headers={"User-Agent":mr.AGENT,"Accept":"application/json"}
    if provider == CF:
        if not key:
            raise ValueError("Connect CurseForge under Launcher, or install the pack in its app and choose On this PC.")
        headers["x-api-key"]=key
        base="https://api.curseforge.com/v1"
    else:
        base="https://api.modrinth.com/v2"
    url=base+path+("?"+urllib.parse.urlencode(params) if params else "")
    request=urllib.request.Request(url,headers=headers)
    try:
        with urllib.request.build_opener(cursepack.NoRedirect()).open(request,timeout=25) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        if provider==CF and exc.code in (401,403):
            raise ValueError("CurseForge does not accept your key. It was copied incompletely or is no longer valid. Copy it again from console.curseforge.com.") from exc
        if exc.code==429:
            raise ValueError(f"{provider} receives too many requests at the moment. Wait a minute, then try again.") from exc
        raise ValueError(f"{provider} has a problem right now. Nothing is wrong on this PC. Try again later.") from exc


def local_projects(query, game, loader, directory):
    base=directory or cursepack.INSTANCES
    if not base.is_dir():
        raise ValueError("Choose the Instances folder in your CurseForge Minecraft installation.")
    result=[]
    for folder in sorted(base.iterdir()):
        info=folder/"minecraftinstance.json"
        if not info.is_file() or query.casefold() not in folder.name.casefold():
            continue
        try:
            data=json.loads(info.read_bytes())
            profile={"minecraft":{"version":data["gameVersion"],"modLoaders":[{"id":data["baseModLoader"]["name"]}]},
                     "name":folder.name,"files":[],"overrides":"overrides","manifestType":"minecraftModpack","manifestVersion":1}
            mc,kind,build,_=cursepack.read_manifest(profile)
            if (game and game!=mc) or (loader and loader!=kind):
                continue
            count=sum(1 for _ in (folder/"mods").glob("*.jar"))
            if not count:
                continue
            result.append(Project(LOCAL,str(folder),folder.name,f"{kind} {build}  /  {mc}",
                f"{count} enabled JARs on this PC. Includes server configs and scripts. Client packs may contain incompatible mods.",
                0,"","",profile))
        except (OSError,ValueError,TypeError,AttributeError,KeyError,IndexError):
            continue
    return result


def search(provider,query="",game="",loader="",sort="Popular",offset=0,key="",directory=None):
    """One page of packs, how many there are, and where the next page begins. Packs without a server part are left out of the page, but they count."""
    if provider==LOCAL:
        entries=local_projects(query,game,loader,directory)
        return entries[offset:offset+PAGE],len(entries),offset+PAGE
    if provider==MR:
        filters=[["project_type:modpack"],["server_side:required","server_side:optional"]]
        if game:
            filters.append(["versions:"+game])
        if loader:
            filters.append(["categories:"+loader.lower()])
        data=api(MR,"/search",dict(query=query,limit=PAGE,offset=offset,index=SORT[sort][0],facets=json.dumps(filters)))
        items=[Project(MR,i["project_id"],i["title"],i["author"],i.get("description",""),
                       i["downloads"],i.get("icon_url"),"https://modrinth.com/modpack/"+i["slug"])
               for i in data["hits"] if i.get("server_side")!="unsupported"]
        return items,data["total_hits"],offset+PAGE
    params=dict(gameId=432,classId=4471,searchFilter=query,sortField=SORT[sort][1],
                sortOrder="desc",index=offset,pageSize=PAGE)
    if game:
        params["gameVersion"]=game
    if loader:
        params["modLoaderType"]=LOADERS[loader]
    data=api(CF,"/mods/search",params,key)
    items=[Project(CF,str(i["id"]),i["name"],", ".join(a["name"] for a in i.get("authors",[])),
                   i["summary"],int(i["downloadCount"]),(i.get("logo") or {}).get("thumbnailUrl"),
                   "https://www.curseforge.com/minecraft/modpacks/"+i["slug"])
           for i in data["data"]]
    return items,min(data["pagination"]["totalCount"],10000),offset+PAGE


def versions(project,game="",loader="",key=""):
    if project.provider==LOCAL:
        return [Version("Installed profile  ·  "+project.author,project.extra)]
    params={}
    items=[]
    if project.provider==MR:
        if game:
            params["game_versions"]=json.dumps([game])
        if loader:
            params["loaders"]=json.dumps([loader.lower()])
        records=api(MR,f"/project/{project.id}/version",params)
        for record in records:
            file=mrpack(record)
            kinds=[name for name in LOADERS if name.lower() in record["loaders"]]
            if not file or not kinds:
                continue
            label=f"{record['version_number'][:48]}  ·  {', '.join(record['game_versions'][-2:])}  ·  {', '.join(kinds)}"
            items.append(Version(label,file,facts=about(MR,record)))
    else:
        if game:
            params["gameVersion"]=game
        if loader:
            params["modLoaderType"]=LOADERS[loader]
        params["pageSize"]=50
        for offset in range(0,10000,50):
            params["index"]=offset
            data=api(CF,f"/mods/{project.id}/files",params,key)
            for record in data["data"]:
                if record.get("isServerPack") or not record["fileName"].lower().endswith(".zip"):
                    continue
                games=record["gameVersions"]
                mc=game or next((v for v in games if re.fullmatch(r"\d+(\.\d+){1,3}",v)),"")
                kind=loader or next((v for v in games if v in LOADERS),"")
                label=f"{record['displayName'][:48]}  ·  {mc}  {kind}"
                items.append(Version(label,record,mc,kind,about(CF,record,project.title)))
            if not data["data"] or offset+50>=data["pagination"]["totalCount"]:
                break
    if not items:
        raise ValueError("This pack has no version for your filters. Choose another Minecraft version or loader.")
    return items


def details(project,key=""):
    """Description, whether it is HTML, and pictures for the launcher's own page."""
    if project.provider==MR:
        data=api(MR,f"/project/{urllib.parse.quote(str(project.id),safe='')}",{})
        shots=sorted(data.get("gallery") or [],key=lambda g:(not g.get("featured"),g.get("ordering") or 0))
        return data.get("body") or data.get("description") or "",False,[g["url"] for g in shots if g.get("url")][:6]
    if project.provider==CF:
        info=api(CF,f"/mods/{int(project.id)}",{},key)["data"]
        body=api(CF,f"/mods/{int(project.id)}/description",{},key)["data"]
        return body or project.description,True,[g.get("thumbnailUrl") or g["url"] for g in info.get("screenshots") or [] if g.get("url")][:6]
    return project.description,False,[]


def image(url,size=(160,160)):
    with mr.open_file(url) as stream:
        raw=stream.read(8*1024**2+1)
    if len(raw)>8*1024**2:
        return None
    with Image.open(io.BytesIO(raw)) as im:
        if im.width*im.height>16000000:
            return None
        im=im.convert("RGBA")
        return ImageOps.contain(im,size) if size==(160,160) or im.width>size[0] or im.height>size[1] else im


def local_archive(project,output,status):
    folder=Path(project.id)
    status("Preparing the installed CurseForge profile…")
    with zipfile.ZipFile(output,"w",zipfile.ZIP_STORED) as z:
        z.writestr("manifest.json",json.dumps(project.extra))
        for sub in cursepack.FOLDERS:
            base=folder/sub
            if not base.is_dir():
                continue
            for file in base.rglob("*"):
                if not file.is_file():
                    continue
                rel=file.relative_to(folder)
                if not cursepack.allowed(rel.parts):
                    continue
                if folder.resolve() not in file.resolve().parents:
                    raise ValueError("Linked files outside the profile are unsupported.")
                z.write(file,"overrides/"+rel.as_posix())
    return cursepack.inspect(output)


def curse_download(entry,path,status):
    if not entry.get("downloadUrl") or not entry.get("isAvailable",True):
        raise ValueError("This file is unavailable to third-party launchers. Install it in the CurseForge app and choose On this PC.")
    digest=next((h["value"] for h in entry.get("hashes",[]) if h["algo"]==1),"")
    mr.download([cursepack.clean_url(entry["downloadUrl"])],path,{"sha1":digest},entry["fileLength"],status)


def obtain(project,version,folder,key,status):
    """Download a version. The pack remembers where it comes from."""
    pack=collect(project,version,folder,key,status)
    if version.facts:
        pack.origin=dict(version.facts,provider=project.provider,project=str(project.id),title=project.title,link=project.link)
    return pack


def collect(project,version,folder,key,status):
    record=version.entry
    if project.provider==MR:
        path=folder/(re.sub(r'[<>:"/\\|?*\x00-\x1f]+'," ",f"{project.title} {version.label}").strip(" .")[:80]+".mrpack")  # The name appears when a download fails.
        mr.download([record["url"]],path,record["hashes"],record["size"],status)
        return mr.inspect(path)
    path=folder/"profile.zip"
    if project.provider==LOCAL:
        return local_archive(project,path,status)
    curse_download(record,path,status)
    pack=cursepack.inspect(path)
    server_id=record.get("serverPackFileId")
    if server_id and pack.manifest:
        status("Checking the author's matching server files…")
        try:
            server=api(CF,f"/mods/{project.id}/files/{int(server_id)}",{},key)["data"]
            if server["modId"]==int(project.id) and server.get("downloadUrl"):
                server_zip=folder/"server.zip"
                curse_download(server,server_zip,status)
                try:
                    dedicated=cursepack.inspect(server_zip)
                except (ValueError,zipfile.BadZipFile):
                    # Some server files contain only launcher scripts. Use the normal manifest.
                    return pack
                if not dedicated.manifest:
                    dedicated.game, dedicated.loader, dedicated.build=pack.game,pack.loader,pack.build
                    dedicated.name=pack.name
                    dedicated.manifest=dict(pack.manifest,files=[])
                return dedicated
        except urllib.error.URLError:
            return pack
    return pack
