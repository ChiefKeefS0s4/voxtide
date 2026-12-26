"""Modrinth server pack reading, verified downloads and server override handling."""
import concurrent.futures
import hashlib
import json
import re
import shutil
import stat
import urllib.error
import urllib.parse
import urllib.request
import zipfile

import cursepack
import sides
import trust
import version

AGENT = version.AGENT
HOSTS = {"cdn.modrinth.com", "cdn-raw.modrinth.com", "github.com", "raw.githubusercontent.com",
         "gitlab.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com"}
LOADERS = {"fabric-loader": "Fabric", "forge": "Forge", "neoforge": "NeoForge", "quilt-loader": "Quilt"}
MAX_BYTES = 12 * 1024**3


def check_url(url):
    parsed = urllib.parse.urlsplit(url)
    host = parsed.hostname or ""
    if (parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (443,None)
            or not (host in HOSTS or host.endswith((".forgecdn.net", ".curseforge.com")))):
        raise ValueError(f"Unsupported download host: {host[:80]}")


class VerifiedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        following = super().redirect_request(req, fp, code, msg, headers, newurl)
        if following:
            following.remove_header("X-api-key")  # Only CurseForge's own download host may see the key.
        return following


def saved_key():
    import hosting  # Late, because hosting itself loads the pack readers.
    return hosting.load_key()


def open_file(url):
    check_url(url)
    headers = {"User-Agent": AGENT}
    ours = urllib.parse.urlsplit(url).hostname == "edge.forgecdn.net"
    key = saved_key() if ours else ""
    if key:
        headers["x-api-key"] = key
    try:
        return urllib.request.build_opener(VerifiedRedirect()).open(urllib.request.Request(url, headers=headers), timeout=60)
    except urllib.error.HTTPError as exc:
        if ours and exc.code == 401:
            raise ValueError("CurseForge now wants a key for this download. Connect CurseForge under Launcher, or use Download on its website.") from exc
        raise


def download(urls, dest, hashes, size, progress=None):
    algorithm = "sha512" if hashes.get("sha512") else "sha1"
    expected = hashes.get(algorithm,"").lower()
    if not re.fullmatch(r"[a-f0-9]+",expected) or len(expected)!=hashlib.new(algorithm).digest_size*2:
        raise ValueError(f"Missing or invalid checksum for {dest.name}.")
    if type(size) is not int or not 0 < size <= 2*1024**3:
        raise ValueError(f"Invalid file size for {dest.name}.")
    if not urls:
        raise ValueError(f"No download available for {dest.name}.")
    dest.parent.mkdir(parents=True,exist_ok=True)
    for url in urls[:5]:
        try:
            digest = hashlib.new(algorithm)
            with open_file(url) as incoming, dest.open("wb") as out:
                for block in iter(lambda:incoming.read(512*1024),b""):
                    if out.tell()+len(block)>size:
                        raise ValueError("File larger than expected.")
                    digest.update(block)
                    out.write(block)
                    if progress:
                        progress(f"Downloading pack   ·   {out.tell()*100//size}%")
                if out.tell()!=size or digest.hexdigest()!=expected:
                    raise ValueError("Checksum or size mismatch.")
            return
        except (OSError,ValueError) as exc:
            last_error = trust.explain(exc) if not isinstance(exc, ValueError) else "It arrived damaged. Try again."
    if dest.exists():
        dest.unlink()
    raise ValueError(f"{dest.name} could not be downloaded. {last_error}")


class Pack(cursepack.Pack):
    """A pack from Modrinth. It behaves like one from CurseForge."""


def inspect(path):
    try:
        return read(path)
    except (AttributeError, TypeError, KeyError, IndexError, json.JSONDecodeError, UnicodeError) as exc:  # Its list of mods is not built the way it has to be.
        raise ValueError(trust.PACK) from exc


def read(path):
    stamp = cursepack.stamp(path)
    with zipfile.ZipFile(path) as archive:
        if len(archive.infolist())>100000 or archive.namelist().count("modrinth.index.json")!=1:
            raise ValueError("This file is not a Modrinth pack. Its list of mods is missing. Download the pack again as MRPACK.")
        if archive.getinfo("modrinth.index.json").file_size > cursepack.MAX_MANIFEST:
            raise ValueError("Pack index is too large.")
        index = json.loads(archive.read("modrinth.index.json").decode("utf-8-sig"))
        if index.get("game")!="minecraft" or index.get("formatVersion")!=1:
            raise ValueError("Unsupported Modrinth pack format.")
        deps = index.get("dependencies",{})
        game = deps.get("minecraft","")
        loaders = [(label,deps[k]) for k,label in LOADERS.items() if k in deps]
        if len(loaders)!=1 or not re.fullmatch(r"\d+(\.\d+){1,3}",game):
            raise ValueError("This pack needs a supported Minecraft release and one Fabric, Forge, NeoForge or Quilt loader.")
        loader,build = loaders[0]
        if not re.fullmatch(r"\d[\w.+-]{0,62}",build):
            raise ValueError("Unsupported loader build in this pack.")
        downloads, layers = {}, {"overrides":{}, "server-overrides":{}}
        total = 0
        if not isinstance(index.get("files",[]),list):
            raise ValueError(trust.PACK)
        for item in index.get("files",[]):
            parts = cursepack.safe_parts(item["path"])
            if not cursepack.allowed(parts) or (item.get("env") or {}).get("server","required")!="required":
                continue
            key = cursepack.path_key("/".join(parts))
            if key in downloads:
                raise ValueError(f"Duplicate Modrinth file: {key}")
            if type(item.get("fileSize")) is not int or not 0 < item["fileSize"] <= 1024**3:
                raise ValueError(f"Unsupported file size: {key}")
            if not isinstance(item.get("hashes"),dict) or not isinstance(item.get("downloads"),list) or not all(isinstance(url,str) for url in item["downloads"]):
                raise ValueError(trust.PACK)
            total += item["fileSize"]
            downloads[key] = dict(item,path="/".join(parts))
        for info in archive.infolist():
            if info.is_dir():
                continue
            parts = cursepack.safe_parts(info.filename)
            if info.flag_bits & 1 or stat.S_ISLNK(info.external_attr>>16):
                raise ValueError("Encrypted or linked entries are unsupported.")
            if parts[0] not in layers or not cursepack.allowed(parts[1:]):
                continue
            dest = "/".join(parts[1:])
            layer = layers[parts[0]]
            if cursepack.path_key(dest) in layer:
                raise ValueError("Duplicate override: "+dest)
            layer[cursepack.path_key(dest)] = (info.filename,dest)
            total += info.file_size
        entries = dict(layers["overrides"])
        entries.update(layers["server-overrides"])
        for key in entries:
            downloads.pop(key,None)
        if len(downloads)>5000 or total>MAX_BYTES:
            raise ValueError("Modpack contents exceed the size limit.")
        if not any(k.startswith("mods/") for k in (*downloads,*entries)):
            raise ValueError("Every mod of this pack only works in the player's game. A server needs none of them. Choose a different pack.")
        name = cursepack.BAD_COMPONENT.sub("-",str(index.get("name") or path.stem))[:80].strip(" .")
        return Pack(path,name or "My Server",game,loader,build,index,list(downloads.values()),list(entries.values()),stamp)


def left_out(pack):
    """The mods its author marked as useless on a server."""
    for item in pack.manifest.get("files",[]):
        parts = cursepack.safe_parts(item["path"])
        if (parts[0]=="mods" and parts[-1].lower().endswith(".jar") and cursepack.allowed(parts) and (item.get("env") or {}).get("server","required")!="required"
                and type(item.get("fileSize")) is int and isinstance(item.get("hashes"),dict) and isinstance(item.get("downloads"),list)):
            yield dict(item,path="/".join(parts))


def bring_needed(pack,target,status):
    """Authors mark libraries wrongly now and then. If a mod for the server cannot load without one, it comes along after all. Returns how many did."""
    plain = lambda text: re.sub(r"[^a-z0-9]","",text.lower())
    spare, count, mods = {item["path"]:item for item in left_out(pack)}, 0, {}
    def look(path):
        try:
            mods[path] = sides.read(path,pack.loader)
        except (OSError,zipfile.BadZipFile,RuntimeError,EOFError):
            mods[path] = sides.Mod()
    for path in (target/"mods").rglob("*.jar") if spare else ():
        look(path)
    while spare:  # What comes along can need something as well.
        lost = set().union(*(mod.needs for mod in mods.values()))-set().union(*(mod.ids for mod in mods.values()))
        wanted = [item for path,item in spare.items() if any(len(plain(need))>2 and plain(need) in plain(path.rsplit("/",1)[-1]) for need in lost)]
        if not wanted:
            break
        status("Adding libraries that other mods need…")
        for item in wanted:
            del spare[item["path"]]
            path = target/item["path"]
            if path.exists():
                continue
            download(item["downloads"],path,item["hashes"],item["fileSize"])
            look(path)
            if mods[path].client or not mods[path].ids & lost:
                del mods[path]
                path.unlink()
            else:
                count += 1
    return count


def prepare(pack,target,profile,token,status):
    def fetch(item):
        download(item["downloads"],target/item["path"],item["hashes"],item["fileSize"])
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        jobs = [pool.submit(fetch,item) for item in pack.required]
        try:
            for n,job in enumerate(concurrent.futures.as_completed(jobs),1):
                job.result()
                status(f"Downloading and verifying server files   ·   {n} of {len(jobs)}")
        finally:
            for job in jobs:
                job.cancel()
    status("Applying Modrinth server overrides…")
    with zipfile.ZipFile(pack.path) as z:
        for original,relative in pack.entries:
            path = target/relative
            path.parent.mkdir(parents=True,exist_ok=True)
            with z.open(original) as src,path.open("xb") as dest:
                shutil.copyfileobj(src,dest,1024**2)
    # Pack authors can state the side of each file. Respect that over a catalog listing.
    stated = {item["path"].rsplit("/",1)[-1] for item in pack.required if item.get("env")}
    count, skipped = sides.set_aside(target,pack.loader,status,stated)
    if not count:
        raise ValueError("Every mod of this pack only works in the player's game. A server needs none of them. Choose a different pack.")
    count += bring_needed(pack,target,status)
    report = dict(name=pack.name, version=pack.manifest.get("versionId"), loader_version=pack.build,
                  installed_mods=count, skipped_client_mods=skipped, verified_downloads=len(jobs))
    (target/"modrinth-import.json").write_text(json.dumps(report,indent=2),encoding="utf-8")


def write_export(pack,output):
    data = {k:pack.manifest[k] for k in ("name","game","formatVersion","versionId","dependencies") if k in pack.manifest}
    data["files"]=pack.required
    with zipfile.ZipFile(pack.path) as source,zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED,compresslevel=2) as z:
        z.writestr("modrinth.index.json",json.dumps(data))
        for original,dest in pack.entries:
            with source.open(original) as src,z.open("server-overrides/"+dest,"w") as out:
                shutil.copyfileobj(src,out,1024**2)
