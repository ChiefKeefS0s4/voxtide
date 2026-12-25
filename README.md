<p align="center"><img src="assets/logo.png" width="150" alt="Voxtide: a glass block, half full of glowing liquid"></p>

<h1 align="center">Voxtide</h1>

<p align="center">Your own Minecraft server on your own PC, ready in one press.<br>
<b><a href="https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Setup.exe">Download for Windows</a></b> &nbsp;·&nbsp; <a href="docs/en/first-server.md">First server</a> &nbsp;·&nbsp; <a href="CHANGELOG.md">Patch notes</a> &nbsp;·&nbsp; <a href="README.de.md">Deutsch</a></p>

![The console of a running server](docs/images/en-home.png)

Voxtide sets up a Minecraft Java Edition server, keeps it running and lets you manage it without typing a single command. It is free, needs no account and no administrator rights.

## What it can do

**Set up**
- Vanilla, Fabric, Forge, NeoForge and Quilt, for every version they support
- Finds or downloads the right Java, and picks memory and port for you
- Installs whole modpacks from Modrinth and CurseForge, or from a `.mrpack` or `.zip` file
- Starts a new server with your own world: just drop it onto the window

**Play**
- Search mods from Modrinth and CurseForge with pictures and descriptions. One press installs a mod and everything it needs
- The search is matched to your server. Look around in other versions and loaders, and pick any version of a mod
- Drop mods, worlds, data packs and pictures onto the window, and they go where they belong
- Over 25 quick commands as buttons, plus your own
- Players, operators, invitations and bans
- Every game rule and every server setting, including those that mods add
- Backups, and your own worlds from single player, CurseForge, Modrinth or a ZIP
- A server list entry with several texts, any color, and pictures that change
- Friends join over your Wi-Fi, or from anywhere with [Playit](docs/en/friends.md)

**Keep it running**
- Checks the mods before every start. Mods that only players need, damaged files and second copies are turned off, never deleted
- Reads why Minecraft crashed, repairs what it can and starts again
- Says in plain words what is wrong, why, and what helps

**Feel good**
- Eight looks and an editor for your own. Everything moves with the mouse
- English, German, Spanish, French, Portuguese, Russian and Chinese
- Updates itself: the version stands beside the sign, and all patch notes are inside

| New server | Looks |
| --- | --- |
| ![New server](docs/images/en-new.png) | ![Looks](docs/images/en-looks.png) |
| **Mods** | **Console and quick commands** |
| ![Mods](docs/images/en-mods.png) | ![Console](docs/images/en-console.png) |
| **Game rules** | **Server list** |
| ![Game rules](docs/images/en-rules.png) | ![Server list](docs/images/en-list.png) |

## Install

You need Windows 10 or 11 (64 bit), 8 GB of memory or more, and a few GB of free space.

1. Download **[Voxtide-Setup.exe](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Setup.exe)** and open it.
2. Press **Install**. Voxtide appears in the Start menu and, if you like, on the desktop.

Prefer no installation? [Voxtide-Portable.exe](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Portable.exe) is the same program and runs from any folder.

> [!NOTE]
> Voxtide has no paid signature, so Windows may warn you about an unknown program. [What the messages mean and what you can do](docs/en/install-and-update.md#messages-from-windows).

## Guides

| | English | Deutsch |
| --- | --- | --- |
| Your first server | [Open](docs/en/first-server.md) | [Öffnen](docs/de/first-server.md) |
| Mods and modpacks | [Open](docs/en/mods-and-modpacks.md) | [Öffnen](docs/de/mods-and-modpacks.md) |
| Playing with friends | [Open](docs/en/friends.md) | [Öffnen](docs/de/friends.md) |
| Worlds, rules and looks | [Open](docs/en/worlds-rules-looks.md) | [Öffnen](docs/de/worlds-rules-looks.md) |
| Install, update, remove | [Open](docs/en/install-and-update.md) | [Öffnen](docs/de/install-and-update.md) |
| When something fails | [Open](docs/en/troubleshooting.md) | [Öffnen](docs/de/troubleshooting.md) |
| Build it yourself | [Open](docs/building.md) | |

## What Voxtide sends and stores

There is no tracking and no Voxtide server. The program talks to Modrinth, CurseForge, Mojang, the mod loaders and Eclipse Adoptium to find and download what you install, and to GitHub to look for updates. To recognize a mod, it sends the file's fingerprint to Modrinth. A CurseForge key is encrypted for your Windows account and only goes to CurseForge. Settings are in `%LOCALAPPDATA%\Voxtide`, servers in the folder you choose.

## Built with

| Part | Used for | License |
| --- | --- | --- |
| [Python](https://www.python.org) and Tk | The program itself | PSF, Tcl/Tk |
| [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) 5.2.2 | Window toolkit | MIT |
| [darkdetect](https://github.com/albertosottile/darkdetect) 0.8.0 | Needed by CustomTkinter | BSD 3-Clause |
| [packaging](https://github.com/pypa/packaging) | Needed by CustomTkinter | Apache 2.0 or BSD |
| [Pillow](https://github.com/python-pillow/Pillow) 10.4.0 | Everything that glows and flows | HPND |
| [certifi](https://github.com/certifi/python-certifi) | Trusted certificates for downloads | MPL 2.0 |
| [PyInstaller](https://pyinstaller.org) 6.19.0 | Turns it into one program | GPL with exception for built programs |
| [Lucide](https://lucide.dev) | Icons | ISC |
| [Chakra Petch](https://github.com/cadsondemak/Chakra-Petch) | Font | SIL OFL 1.1 |

The full texts are in [src/design/licenses](src/design/licenses). Voxtide itself is under the [MIT License](LICENSE).

## Help and ideas

Something is broken or missing? [Open an issue](https://github.com/ChiefKeefS0s4/voxtide/issues). Voxtide shows the version beside its sign, please add it.

Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft, nor with CurseForge, Modrinth or Playit. To run a server you accept the [Minecraft EULA](https://www.minecraft.net/eula) yourself.
