"""Portable server setup. Only explicitly selected inputs go into an export."""
import dataclasses
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
import cursepack
import modrinth_pack
import system
import trust
import version


def pack_handler(pack):
    return modrinth_pack if isinstance(pack,modrinth_pack.Pack) else cursepack

LOADERS = ("Fabric", "Vanilla", "Forge", "NeoForge", "Quilt", "Custom")
MOJANG = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
FABRIC = "https://meta.fabricmc.net/v2/versions"
NEO = "https://maven.neoforged.net/releases/net/neoforged/neoforge"
NEO_FIRST = "https://maven.neoforged.net/releases/net/neoforged/forge"  # For Minecraft 1.20.1 only.
QUILT = "https://maven.quiltmc.org/repository/release/org/quiltmc/quilt-installer"
FORGE = "https://maven.minecraftforge.net/net/minecraftforge/forge"


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": version.AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def releases():
    return {entry["id"]: entry for entry in json.loads(fetch(MOJANG))["versions"]
            if entry["type"] == "release"}


def validate(name, game, loader, port, ram):
    if (not name or name in (".", "..") or name.endswith((".", " ")) or
            re.search(r'[<>:"/\\|?*\x00-\x1f]', name) or Path(name).is_reserved()):
        raise ValueError("This name cannot be a folder name. Leave out signs such as : / ? * and do not end it with a dot.")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._+-]{0,62}", game) or loader not in LOADERS:
        raise ValueError("Choose a Minecraft version and loader.")
    if not 1 <= int(port) <= 65535 or not 1 <= int(ram) <= 1024:
        raise ValueError("Use a port from 1 to 65535 and a RAM limit in whole GB.")
    return dict(server_name=name, minecraft_version=game, loader=loader,
                port=int(port), max_ram_gb=int(ram))


def inspect_jar(path, game, loader):
    if path.suffix.lower() != ".jar" or not zipfile.is_zipfile(path):
        raise ValueError("This is not a server file. Choose the JAR of a server or of a loader's installer.")
    with zipfile.ZipFile(path) as jar:
        names = set(jar.namelist())
        if "META-INF/MANIFEST.MF" not in names:
            raise ValueError("This is not a server file. Choose the JAR of a server or of a loader's installer.")
        manifest = jar.read("META-INF/MANIFEST.MF").decode("utf-8", "replace")
        entry = re.search(r"(?im)^Main-Class:\s*(\S+)", manifest)
        if not entry:
            raise ValueError("This is not a server file. Choose the JAR of a server or of a loader's installer.")
        main = entry[1].lower()
        kind, version, action = None, None, "jar"
        if "install_profile.json" in names:
            profile = json.loads(jar.read("install_profile.json"))
            # The first NeoForge still calls itself forge, only its libraries tell.
            kind = "NeoForge" if "neoforge" in json.dumps([profile.get(k) for k in ("version", "profile", "libraries")]).lower() else "Forge"
            version = profile.get("minecraft")
            action = "forge"
        elif "fabricmc" in main:
            kind = "Fabric"
            if "install.properties" in names:
                properties = dict(line.split("=", 1) for line in jar.read("install.properties").decode().splitlines() if "=" in line)
                version = properties.get("game-version")
            elif "installer" in main and "serverlauncher" not in main:
                action = "fabric"
        elif "quiltmc" in main:
            kind = "Quilt"
            if "installer" in main:
                action = "quilt"
        elif main.startswith("net.minecraft."):
            kind = "Vanilla"
            if "version.json" in names:
                version = json.loads(jar.read("version.json")).get("id")
        if kind and loader not in (kind, "Custom"):
            raise ValueError(f"This file is for {kind}. Choose that loader or a different JAR.")
        if version and version != game:
            raise ValueError(f"This JAR targets Minecraft {version}. You selected {game}.")
        return action


def official(game, loader, pinned=""):
    if pinned and not re.fullmatch(r"\d[\w.+-]{0,62}", pinned):
        raise ValueError("Invalid loader build in the selected pack.")
    if pinned.startswith(game + "-"):  # Some packs write 1.7.10-10.13.4.1614.
        pinned = pinned[len(game) + 1:]
    if loader == "Vanilla":
        meta = releases().get(game)
        if not meta:
            raise ValueError("This Minecraft version does not exist as a release. Check the number, for example 1.21.1.")
        info = json.loads(fetch(meta["url"]))["downloads"]["server"]
        return info["url"], info["sha1"]
    if loader == "Fabric":
        versions = json.loads(fetch(f"{FABRIC}/loader/{game}"))
        builds = [v["loader"]["version"] for v in versions if v["loader"]["stable"]]
        installers = [v["version"] for v in json.loads(fetch(FABRIC + "/installer")) if v["stable"]]
        if pinned and not any(v["loader"]["version"]==pinned for v in versions):
            raise ValueError(f"Fabric {pinned} is unavailable for Minecraft {game}.")
        if (pinned or builds) and installers:
            return f"{FABRIC}/loader/{game}/{pinned or builds[0]}/{installers[0]}/server/jar", None
    if loader == "Forge":
        build = pinned
        if not build:
            builds = json.loads(fetch("https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json"))["promos"]
            build = builds.get(game + "-recommended") or builds.get(game + "-latest")
        if build:
            version = game + "-" + build
            if game.startswith("1.") and int(game.split(".")[1]) < 13:
                # Some old releases repeat the game version, such as 1.7.10-10.13.4.1614-1.7.10.
                known = [v.text for v in ET.fromstring(fetch(FORGE + "/maven-metadata.xml")).findall(".//versions/version")]
                version = next((v for v in known if v == version or v.startswith(version + "-")), version)
            return f"{FORGE}/{version}/forge-{version}-installer.jar", None
    if loader == "NeoForge":
        if game == "1.20.1":
            build = pinned
            if not build:
                known = [v.text for v in ET.fromstring(fetch(NEO_FIRST + "/maven-metadata.xml")).findall(".//versions/version")]
                build = max((v[len(game) + 1:] for v in known if re.fullmatch(r"1\.20\.1-[\d.]+", v)), key=lambda v: [int(n) for n in v.split(".")])
            return f"{NEO_FIRST}/{game}-{build}/forge-{game}-{build}-installer.jar", None
        if pinned:
            return f"{NEO}/{pinned}/neoforge-{pinned}-installer.jar", None
        versions = ET.fromstring(fetch(NEO + "/maven-metadata.xml")).findall(".//versions/version")
        parts = game.split(".")
        if len(parts) in (2, 3) and all(p.isdigit() for p in parts):
            if parts[0] == "1":
                prefix = parts[1] + "." + (parts[2] if len(parts) == 3 else "0")
            else:
                prefix = game if len(parts) == 3 else game + ".0"
            builds = [v.text for v in versions if re.fullmatch(re.escape(prefix)+r"\.\d+(-beta)?",v.text)]
            if builds:
                build = max(builds, key=lambda x: ("-" not in x, int(x.split(".")[-1].split("-")[0])))
                return f"{NEO}/{build}/neoforge-{build}-installer.jar", None
    if loader == "Quilt":
        build = ET.fromstring(fetch(QUILT + "/maven-metadata.xml")).findtext("versioning/release")
        return f"{QUILT}/{build}/quilt-installer-{build}.jar", None
    raise ValueError(f"There is no {loader} for Minecraft {game} yet. Choose another Minecraft version or another loader.")


def install(folder, preset, source, java, status):
    game, loader = preset["minecraft_version"], preset["loader"]
    jar = folder / "launcher.jar"
    if source:
        shutil.copyfile(source, jar)
    else:
        status(f"Looking up {loader} for Minecraft {game}…")
        url, digest = official(game, loader, preset.get("loader_version",""))
        status(f"Downloading {loader}…")
        data = fetch(url)
        if digest and hashlib.sha1(data).hexdigest() != digest:
            raise ValueError("The download arrived damaged. Try again.")
        jar.write_bytes(data)
    action = inspect_jar(jar, game, loader)
    if action == "jar":
        # Fabric's executable JAR creates its own server.jar.
        return ["-jar", jar.name, "nogui"]
    status(f"Installing {loader} libraries with Java. This can take a few minutes…")
    args = {"forge": ["--installServer"],
            "fabric": ["server", "-mcversion", game, "-downloadMinecraft"],
            "quilt": ["install", "server", game, "--download-server"]}[action]
    if action=="quilt" and preset.get("loader_version"):
        args.insert(3,preset["loader_version"])
    with (folder / "installer.log").open("wb") as log:
        proc = subprocess.run([java, "-jar", jar.name] + args, cwd=folder, stdout=log,
                              stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **system.SILENT)
    if proc.returncode:
        raise RuntimeError(f"The installer of {loader} stopped with an error. Usually the internet dropped or an antivirus held a file back. Try again.\nDetails: {folder / 'installer.log'}")
    if action == "forge":
        files = list((folder / "libraries").rglob("win_args.txt" if system.WINDOWS else "unix_args.txt"))
        if len(files) == 1:
            return ["@" + files[0].relative_to(folder).as_posix(), "nogui"]
        files = [p for p in folder.glob("forge-*.jar") if "installer" not in p.name]
        if len(files) == 1:
            return ["-jar", files[0].name, "nogui"]
    else:
        name = action + "-server-launch.jar"
        if action == "quilt" and (folder / "server" / name).exists():
            for child in (folder / "server").iterdir():
                child.rename(folder / child.name)
            (folder / "server").rmdir()
        if (folder / name).is_file():
            return ["-jar", name, "nogui"]
    raise RuntimeError(f"The installer of {loader} finished, but the server file is missing. An antivirus may have removed it. Try again.\nDetails: {folder / 'installer.log'}")


def create(root, preset, source, java, address, agent, exe, status, pack=None, profile=None, token=""):
    if not root.is_dir():
        raise ValueError("The folder for new servers does not exist any more. Choose another one under Options.")
    folder = root / preset["server_name"]
    if folder.exists():
        raise ValueError(f"There is already a folder with this name. Choose another name for the server.\n{folder}")
    if not shutil.which(java):
        raise ValueError("Java is missing. Minecraft runs on it. Choose Automatic under Options, then try again.")
    if agent and (not Path(agent).is_file() or system.WINDOWS and Path(agent).suffix.lower() != ".exe"):
        raise ValueError("Select your playit executable or leave automatic startup off.")
    if address and not re.fullmatch(r"[\w.-]+(:\d{1,5})?", address):
        raise ValueError("Enter only the public hostname and optional port from Playit.")
    if pack:
        pack.check(preset)
        if pack.build and source:
            raise ValueError("Use the loader specified by the modpack.")
        if pack.build:
            preset = dict(preset,loader_version=pack.build)
        if not pack.loader:
            pack = dataclasses.replace(pack,loader=preset["loader"])
        with tempfile.TemporaryDirectory(dir=root,prefix=".pack-") as work:
            staging = Path(work)
            pack_handler(pack).prepare(pack,staging,profile,token,status)
            return finish_setup(folder,preset,source,java,address,agent,exe,status,staging,pack)
    return finish_setup(folder,preset,source,java,address,agent,exe,status)


def finish_setup(folder,preset,source,java,address,agent,exe,status,staging=None,pack=None):
    folder.mkdir()
    try:
        args = install(folder, preset, source, java, status)
        (folder / "mods").mkdir(exist_ok=True)
        if staging:
            for child in staging.iterdir():
                if child.is_dir():
                    shutil.copytree(child, folder / child.name, dirs_exist_ok=True)
                else:
                    child.rename(folder / child.name)
        (folder / "server.properties").write_text(f"server-port={preset['port']}\n", encoding="ascii")
        (folder / "server-preset.json").write_text(json.dumps(dict(preset, args=args), indent=2))
        console = folder / "Console"
        console.mkdir()
        config = dict(java=java, playit_address=address, playit_path=agent, auto_start_playit=bool(agent))
        (console / "host.json").write_text(json.dumps(config, indent=2))
        if staging:  # The import has sorted these mods already.
            (console / "care.json").write_text(json.dumps(dict(kept=sorted(path.name for path in (folder / "mods").glob("*.jar")))), encoding="utf-8")
            import follow  # Late, because it builds on this module.
            if pack.origin is None and isinstance(pack, modrinth_pack.Pack):
                try:
                    pack.origin = follow.identify(pack.path)
                except (OSError, ValueError, KeyError, TypeError):
                    pass  # Offline, or a pack that is not on Modrinth. A newer file can still be dropped onto the server.
            follow.begin(folder, staging, pack, preset)
        if not system.ONE_APP:
            shutil.copyfile(exe, console / "Server Console.exe")
            import hosting
            (console / "build.txt").write_text(str(hosting.BUILD))
        system.write_opener(folder)
        return folder
    except Exception as exc:
        # Keep installer diagnostics, but don't block retry with the same server name.
        failed = folder.with_name(folder.name + ".incomplete")
        counter=1
        while failed.exists():
            counter+=1
            failed=folder.with_name(folder.name+f".incomplete-{counter}")
        folder.rename(failed)
        raise RuntimeError(trust.explain(exc).replace(str(folder), str(failed)) + f"\n\nWhat was finished so far is kept in {failed}") from exc


def export(dest, preset, source, exe, docs, pack=None):
    if dest.exists():
        raise ValueError("There is already a ZIP with this name. Choose another name.")
    shared = {key: preset[key] for key in ("server_name", "minecraft_version", "loader",
              "max_ram_gb", "port", "auto_ram", "auto_port") if key in preset}
    if source:
        inspect_jar(source, preset["minecraft_version"], preset["loader"])
        shared["local_jar"] = True
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        archive = Path(temp) / "export.zip"
        if pack:
            pack.check(preset)
            provider = "modrinth" if isinstance(pack,modrinth_pack.Pack) else "curseforge"
            filename = "modrinth.mrpack" if provider=="modrinth" else "curseforge.zip"
            pack_handler(pack).write_export(pack, Path(temp)/filename)
            shared[provider] = True
            if pack.origin:
                shared["origin"] = pack.origin
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=2) as z:
            if not system.ONE_APP:  # Without the program inside, friends drop the ZIP onto their own Voxtide.
                z.write(exe, "Voxtide.exe")
            z.writestr("preset.json", json.dumps(shared, indent=2))
            if source:
                z.write(source, "loader.jar")
            if pack:
                z.write(Path(temp)/filename,filename,compress_type=zipfile.ZIP_STORED)
            z.write(docs / "Read me.txt", "Read me.txt")
            for item in (docs / "design/licenses").glob("*.txt"):
                z.write(item, "Licenses/" + item.name)
        archive.rename(dest)
