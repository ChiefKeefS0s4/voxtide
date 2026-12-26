<p align="center"><img src="docs/images/banner.png" width="100%" alt="Voxtide. Minecraft servers for you and your friends, on your own PC"></p>

<p align="center">
<a href="https://github.com/ChiefKeefS0s4/voxtide/releases/latest"><img src="https://img.shields.io/github/v/release/ChiefKeefS0s4/voxtide?style=flat-square&label=version&labelColor=0B0B16&color=00C2D6" alt="Newest version"></a>
<a href="https://github.com/ChiefKeefS0s4/voxtide/actions"><img src="https://img.shields.io/github/actions/workflow/status/ChiefKeefS0s4/voxtide/release.yml?style=flat-square&label=build&labelColor=0B0B16&color=8A5CFF" alt="Build status"></a>
<img src="https://img.shields.io/badge/Windows-10%20%7C%2011-FF2BD6?style=flat-square&labelColor=0B0B16" alt="For Windows 10 and 11">
<a href="docs/en/mac.md"><img src="https://img.shields.io/badge/macOS%2011%2B-test%20version-8A5CFF?style=flat-square&labelColor=0B0B16" alt="Test version for macOS 11 and newer"></a>
<a href="LICENSE"><img src="https://img.shields.io/github/license/ChiefKeefS0s4/voxtide?style=flat-square&labelColor=0B0B16&color=5A6BFF" alt="MIT license"></a>
</p>

<p align="center">
<b>Download</b> &nbsp; <a href="https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Setup.exe"><b>for Windows</b></a>
&nbsp;·&nbsp; <a href="https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Mac-Apple-chip.dmg"><b>for a Mac with an Apple chip</b></a>
&nbsp;·&nbsp; <a href="https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Mac-Intel.dmg"><b>for a Mac with an Intel processor</b></a>
</p>

<p align="center">
<a href="docs/en/phone.md">The iPhone app</a>
&nbsp;·&nbsp; <a href="docs/en/first-server.md">Set up your first server</a>
&nbsp;·&nbsp; <a href="CHANGELOG.md">What's new</a>
&nbsp;·&nbsp; <a href="README.de.md">Deutsch</a>
</p>

Hosting a Minecraft server for a few friends usually starts with a wiki page. Which Java do I need, what goes into the start script, why does it crash, and which of these 180 mods is to blame? Voxtide takes over that part. You pick a name and a Minecraft version, press one button and get a server that runs on your PC, with a proper window to manage it.

<p align="center"><img src="docs/images/demo.webp" width="900" alt="A tour through the console of a running server: mods, game rules, the console and a change of colors"></p>

## From download to playing

Say you want a modded server for tonight. In Voxtide you open **Modpacks**, search for the pack and press **Install**. While the progress bar moves, this happens behind it:

1. The pack and the matching Fabric, Forge, NeoForge or Quilt server are downloaded from their official sources.
2. Voxtide looks at what Minecraft version it is and finds the Java it needs. If your PC doesn't have it, it gets its own copy and leaves the Java you already have alone.
3. Mods that only do something on a player's screen, such as shader loaders or new menus, are set aside. On a server, many of them crash the start.
4. Memory is set to what your PC can spare, and a free port is picked.

Then the server's own console opens. Press the big round button, and the address for your friends shows up on the same page.

No modpack in mind? **New server** does the same for plain Minecraft or an empty modded server. If you already have a world, drop it onto the window and the server starts with a copy of it.

## What you can do with it

### Add mods without leaving the window

Search Modrinth and CurseForge with pictures and descriptions. The list only contains what runs on your server, so you can't pick a Fabric mod for a Forge server by accident. Installing a mod also installs the libraries it depends on. If the newest version turns out to be broken, open the mod's page and take an older one.

You can also hold files over the window. Voxtide tells you what it would do with them before you let go.

![Searching for mods that fit the server](docs/images/en-mods.png)

Data packs and texture packs have tabs of their own, also from both stores. Your texture pack is offered to everyone who joins, and you decide whether it's a must.

### Give your players /home

Minecraft has no command to go home, visit a friend or vote for sunshine. Your server does: `/home`, `/spawn`, `/warp`, `/tpa`, `/back`, a daily gift and a few more, on every version from 1.13, with or without mods. Nobody has to install anything for it. You can switch each part off and add commands of your own, such as `/discord`. [All of them are in the guide](docs/en/player-commands.md).

![The commands players can type](docs/images/en-commands.png)

### Keep the modpack up to date

Modpacks get new versions all the time. When yours does, Home says so, and one press brings your server along. Voxtide shows you what changes, backs up the world and leaves your own mods and settings alone. If the new version doesn't start, the old one comes back by itself. There's a switch, too, that does all of this by itself while nobody is playing. [How it works](docs/en/mods-and-modpacks.md#keep-a-modpack-up-to-date).

![What a new version of a modpack changes](docs/images/en-pack.png)

### Hand your friends the right mods

A modded server is only fun if everybody has the same mods. Voxtide turns yours into a modpack: one file with the mods, their settings and the address of your server, for the Modrinth app, Prism or CurseForge. Add shaders, a texture pack or a minimap if you like. The server doesn't need those, but your friends will thank you.

![Making a modpack for friends](docs/images/en-export.png)

### Run the server without knowing commands

More than 25 buttons below the console cover what you'd otherwise look up: make it day, stop creepers from blowing up the house, heal everyone, give Steve five diamonds, or restart in a minute with a warning in the chat. Commands of your own can be saved as buttons too. And if you do know the commands, just type them.

![The console with quick commands for one player](docs/images/en-console.png)

### Look after it from the sofa

With the app for iPhone and iPad you start and stop your servers, read along in the console and help your players, wherever you are. You can also install mods, change the settings and rules, go back to a backup and see what went wrong when a server doesn't start. Scan the code that Voxtide shows on your computer, and the two know each other. The connection is encrypted and goes straight to your computer, with no account and no server of ours in between.

![The app on an iPhone: a running server, its console and its players](docs/images/en-phone.png)

The App Store costs its makers money every year, so for now you put the app on your phone yourself, with a Mac and a cable. [The guide goes through it step by step](docs/en/phone.md).

### Change the rules while people play

Every game rule and every server setting is there as a switch, a slider or a field, including rules added by mods. Game rules take effect right away. Settings such as the player limit are used after the next restart, and Voxtide offers to do that for you.

![Game rules as switches](docs/images/en-rules.png)

### Give it a face

Write the text your friends see in their server list, color it, and add pictures or a GIF. With the living entry turned on, it shows something new each time the list is refreshed.

![The editor for the server list entry](docs/images/en-list.png)

There is more: [backups and your own worlds](docs/en/worlds-rules-looks.md), invitations, operators and bans, [an address for friends who live elsewhere](docs/en/friends.md), eight looks plus an editor for your own, and seven languages (English, German, Spanish, French, Portuguese, Russian and Chinese).

![Eight looks to choose from](docs/images/en-looks.png)

## When a server won't start

This is the part most of the work went into. A modded server that crashes prints a few hundred lines, and somewhere in there is the one that matters. Voxtide reads them for you.

```mermaid
flowchart TD
    A([Start]) --> B[Look through the mods]
    B --> C[Run Minecraft]
    C -->|running| D([Online])
    C -->|crashed| E[Read the reason]
    E -->|safe to fix| F[Repair it]
    F --> C
    E -->|your decision| G([Explain it on Home])
```

It can fetch a missing library, turn off a mod that doesn't belong on a server, turn off the older of two copies, renew a damaged settings file, switch to the right Java or change the memory. Then it tries again on its own. Nothing gets deleted along the way: a mod that was turned off stays in the list with the reason next to it, and you can turn it back on.

One thing it won't do is turn off a mod that worked before. Your world may contain blocks from it, and they'd be gone. In that case Voxtide tells you what happened and leaves the choice to you.

## Install

| Your computer | Download |
| --- | --- |
| Windows 10 or 11 (64 bit) | **[Voxtide-Setup.exe](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Setup.exe)** |
| Mac with an Apple chip (M1, M2, M3 and so on) | **[Voxtide-Mac-Apple-chip.dmg](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Mac-Apple-chip.dmg)** |
| Mac with an Intel processor | **[Voxtide-Mac-Intel.dmg](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Mac-Intel.dmg)** |

These are always the newest files. You need at least 8 GB of memory and a few GB of free space. Big modpacks want 16 GB if you play on the same computer.

### On Windows

Download **[Voxtide-Setup.exe](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Setup.exe)**, open it and press **Install**. Language, colors and folders can be changed on the same page. It needs no administrator rights and no account. If you'd rather not install anything, [Voxtide-Portable.exe](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Portable.exe) is the same program and runs from any folder.

From then on Voxtide keeps itself up to date. When there is a new version, a glowing button shows up next to the logo. Click it, and Voxtide installs the new version and opens again. You never have to download it from here a second time.

> [!NOTE]
> Windows may warn you about an unknown program. Voxtide isn't signed, because a signing certificate costs money every year. The guide explains [what each of these messages means and what you can do](docs/en/install-and-update.md#messages-from-windows).

### On a Mac

Open the disk image and drag Voxtide onto the Applications folder next to it. If you don't know which chip your Mac has, open the Apple menu and choose **About This Mac**. You need macOS 11 or newer.

Your Mac stops the first start, for the same reason Windows does. The [Mac guide](docs/en/mac.md#the-first-start) shows how to allow it, and what else is different.

The Mac version does everything described here and updates itself as well. We still call it a test version, because it hasn't had a long evening with real players yet. So start with a new world.

## Guides

| | English | Deutsch |
| --- | --- | --- |
| Setting up your first server | [Read](docs/en/first-server.md) | [Lesen](docs/de/first-server.md) |
| Mods, modpacks and CurseForge | [Read](docs/en/mods-and-modpacks.md) | [Lesen](docs/de/mods-and-modpacks.md) |
| Letting friends in | [Read](docs/en/friends.md) | [Lesen](docs/de/friends.md) |
| Commands for your players | [Read](docs/en/player-commands.md) | [Lesen](docs/de/player-commands.md) |
| Worlds, commands, rules and looks | [Read](docs/en/worlds-rules-looks.md) | [Lesen](docs/de/worlds-rules-looks.md) |
| Installing, updating and removing | [Read](docs/en/install-and-update.md) | [Lesen](docs/de/install-and-update.md) |
| Voxtide on a Mac | [Read](docs/en/mac.md) | [Lesen](docs/de/mac.md) |
| The app for iPhone and iPad | [Read](docs/en/phone.md) | [Lesen](docs/de/phone.md) |
| When something goes wrong | [Read](docs/en/troubleshooting.md) | [Lesen](docs/de/troubleshooting.md) |
| Building it from source, and how it works inside | [Read](docs/building.md) | |

## Questions

<details>
<summary><b>Does my PC have to stay on?</b></summary>
<br>

Yes. The server is a program on your PC, so your friends can only play while it runs. If you want a world that is online day and night, a rented server is the better choice.

</details>

<details>
<summary><b>Do my friends need Voxtide?</b></summary>
<br>

No, only you do. They need Minecraft: Java Edition in the same version, and for a modded server the same loader and mods. Voxtide can make [a modpack for them](docs/en/mods-and-modpacks.md#a-modpack-for-your-friends) that has it all.

</details>

<details>
<summary><b>What does it send over the internet?</b></summary>
<br>

There is no tracking, and there is no Voxtide server that could collect anything. The [privacy page](PRIVACY.md) has the details. The program talks to Modrinth, CurseForge, Mojang, the mod loaders and Eclipse Adoptium (on a Mac with an Apple chip also Azul, for old Minecraft versions) to find and download what you install, and to GitHub to look for updates. To find out which mod a file is, it sends the file's fingerprint (a hash) to Modrinth, or to CurseForge if you make a pack for its app, not the file.

A CurseForge key is encrypted for your Windows account and is only ever sent to CurseForge. On a Mac it lies in your keychain. Settings are in `%LOCALAPPDATA%\Voxtide` or, on a Mac, in `~/Library/Application Support/Voxtide`. Servers are in the folder you choose.

</details>

<details>
<summary><b>Can I still use the server without Voxtide?</b></summary>
<br>

Yes. It's an ordinary server folder with the usual `server.properties`, `mods` and `world` inside. You can copy it, edit it or start it by hand.

</details>

<details>
<summary><b>Can I control it from an Android phone?</b></summary>
<br>

Not yet, there is only an app for iPhone and iPad so far. How the phone and the computer talk to each other is [described for developers](docs/building.md#how-the-phone-reaches-the-computer), and nothing about it is tied to Apple.

</details>

<details>
<summary><b>Is there a version for Mac or Linux?</b></summary>
<br>

For the Mac, yes, as a [test version](docs/en/mac.md). For Linux there is none at the moment. Voxtide uses a lot of each system directly, from the window frame to the way it stores your key, so every system needs its own work.

</details>

## Built with

| Part | What it does here | License |
| --- | --- | --- |
| [Python](https://www.python.org) and Tk | Runs the program | PSF, Tcl/Tk |
| [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) 5.2.2 | The base for the windows | MIT |
| [darkdetect](https://github.com/albertosottile/darkdetect) 0.8.0 | Needed by CustomTkinter | BSD 3-Clause |
| [packaging](https://github.com/pypa/packaging) | Needed by CustomTkinter | Apache 2.0 or BSD |
| [Pillow](https://github.com/python-pillow/Pillow) 10.4.0 | Draws everything that glows, flows or looks like glass | HPND |
| [certifi](https://github.com/certifi/python-certifi) | Trusted certificates for downloads | MPL 2.0 |
| [PyInstaller](https://pyinstaller.org) 6.19.0 | Packs it all into one file | GPL with exception for built programs |
| [Lucide](https://lucide.dev) | Icons | ISC |
| [Chakra Petch](https://github.com/cadsondemak/Chakra-Petch) | Typeface | SIL OFL 1.1 |

The full license texts are in [src/design/licenses](src/design/licenses). Voxtide itself is released under the [MIT License](LICENSE), so you're free to use, change and share it.

## Something broken, or an idea?

[Open an issue](https://github.com/ChiefKeefS0s4/voxtide/issues) in English or German. For a bug, please add the version number from the top left corner and what the message said.

<sub>Voxtide is not an official Minecraft product and is not approved by or associated with Mojang or Microsoft, nor with CurseForge, Modrinth or Playit. To run a server you have to accept the <a href="https://www.minecraft.net/eula">Minecraft EULA</a> yourself. Voxtide asks you before the first start.</sub>
