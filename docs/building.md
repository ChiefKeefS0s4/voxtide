# Building Voxtide, and how it works inside

For Windows you need the 64-bit version of it and Python 3.8 or newer. The published versions are built with Python 3.8.10. The Mac has [its own section](#building-on-a-mac) below.

```
git clone https://github.com/ChiefKeefS0s4/voxtide
cd voxtide
python -m pip install -r requirements.txt
```

To run it straight from the source:

```
python src\mc_server_launcher.py
```

To build the program into the `dist` folder:

```
build.bat
```

You get `Voxtide.exe` and `Voxtide-Setup.exe`, which are byte for byte the same file. The name decides what it does when it's opened: anything that starts with `Voxtide-Setup` shows the installer. The same file is also copied into every server as `Console\Server Console.exe`, where it becomes the console of that server. One program to build, one program to update.

## The package for the Microsoft Store

Smart App Control in Windows 11 only lets programs run that it knows or that carry a trusted signature. In the Microsoft Store, Microsoft checks a program and signs it. That's why there is a second form of Voxtide, a package that `store/build.ps1` makes. You need the Windows SDK for it. GitHub also builds it on every push and keeps it under **Artifacts** on the page of the run *Windows package*.

Inside a package a few things are different:

- Nobody may copy the program out of it. So, as on a Mac, the one app is the console of every server, and `Open Console.bat` starts it with the folder of the server.
- Windows installs, updates and removes it. The installer and the updater of Voxtide stay out of the way.
- Windows keeps the settings and the downloaded Java inside the package, and deletes them with it. Servers and worlds are in `Voxtide Servers` in the user folder, as always, and stay.

`system.py` finds out at the start whether it runs from a package. The two forms understand each other's servers.

Before the first submission, reserve a name in the Partner Center and copy the values from its page **Product identity** to `store/identity.json`. The texts for the page in the store are in `store/listing.md`. `store/art.py` draws the icons again if the logo changes.

## Building on a Mac

You need Apple's command line tools (`xcode-select --install`) and Python 3.11 or newer with Tk 8.6. The published versions use Python 3.13 from python.org.

```
git clone https://github.com/ChiefKeefS0s4/voxtide
cd voxtide
python3 -m venv .venv && source .venv/bin/activate
pip install -r mac/requirements.txt
sh mac/build.sh
python src/mc_server_launcher.py
```

`mac/build.sh` compiles the small native part, and the last line runs Voxtide from the source. For the finished app and its disk image, use `sh mac/package.sh`. It builds for the kind of Mac you're on, starts the app once, and then looks through the disk image: right processor, nothing that needs more than macOS 11, all licenses inside.

A console isn't a copy of the program here, as it is on Windows. The app itself is the console of every server and gets told which folder it belongs to. The file `Open Console.voxtide` in each server folder does exactly that when you double-click it.

## Finding your way around

| Files in `src` | What's in there |
| --- | --- |
| `mc_server_launcher.py` | Where everything starts, and the work behind the console: starting, stopping, backups, mods |
| `setup_ui.py`, `console_ui.py` | The pages of the launcher and of the console |
| `neon.py` | Colors and everything you can see: glass, liquid, buttons, lists, page changes |
| `motion.py` | The clock all animations run on, and the wave between two pages |
| `frame.py`, `studio.py` | The window frame, and the editor for your own look |
| `system.py` | Everything that Windows and macOS do differently, apart from the window: folders, memory, keys, starting and ending programs |
| `mac.py`, and `mac/native.m` outside of `src` | The window on a Mac: frame, sharp pictures, the wave, files held over it |
| `hosting.py`, `provision.py` | Java, ports, memory, keys, and creating a server |
| `market.py`, `catalog.py`, `mod_catalog.py`, `modrinth_pack.py`, `cursepack.py` | Modrinth, CurseForge and modpacks |
| `doctor.py`, `sides.py` | Checking mods, reading crashes, repairing |
| `trust.py` | Certificates, and turning error codes into sentences |
| `drops.py`, `quick.py` | Files dropped onto the window, and the quick commands |
| `worlds.py`, `gamerules.py`, `players.py`, `listing.py` | Worlds, game rules, players, the server list entry |
| `packs.py`, `packs_page.py` | Data packs and texture packs |
| `modpack.py`, `export_page.py` | The modpack for friends |
| `commander.py`, `commands_page.py`, and `helper` outside of `src` | What players can type in the game |
| `lang.py`, `texts.py` | The seven languages. The English text is the key |
| `update.py`, `update_page.py`, `installer.py`, `version.py` | Updates, patch notes, the installer, the version number |

## How the animations stay smooth

The windows are made with Tk, and every glow, wave and pane of glass is a picture that Pillow draws on the processor. The graphics card doesn't help with that. Doing that many times per second in Python takes some care, so here is what `motion.py` and `neon.py` do about it.

**One clock per window.** Normal timers in Windows fire about every 16 milliseconds, and not evenly. Movement that depends on them stutters, no matter how fast the PC is. Voxtide has a small thread that waits for the screen itself (`DwmFlush`) and then wakes the window once per picture. On a Mac, the display link of the system does the same job. Everything that moves is calculated and drawn in that one step. If a PC can't keep up, the clock slows down evenly.

**Pages are ready before you see them.** A new page is built out of sight, laid out and drawn. Only then does the wave start. During the wave two finished pictures slide past each other in a layer on top, so the real page underneath can't flicker into view. Pages you're likely to open next are prepared while nothing else is going on.

**Work waits its turn.** Search results, icons and lists that arrive during a page change are held back until the wave is through. Reading mod files happens in another thread.

**Resizing uses a snapshot.** Laying out a page takes longer than one picture. While you drag the edge of the window, a snapshot stands in for the page. As soon as the mouse rests, the page is laid out once and faded in.

If you add something that moves, let it use `Ticker` from `motion.py` instead of `after()`. It returns whether it still has something to do, and sleeps when it doesn't.

**Pictures in dots.** The screen of a newer Mac has two dots for every point that Tk counts. `neon.K` says how many there are. Widgets are laid out in points, and pictures are drawn in dots, so everything comes out sharp. On Windows `neon.K` is always 1.

## How a crash gets repaired

`doctor.py` has three parts, and they work without any window, which makes them easy to try out on their own:

1. `tidy()` runs before the start. It reads what each mod says about itself and turns off files that are damaged, there twice, or made for a different loader or only for players. It also fetches libraries that are missing.
2. `diagnose()` takes the text Minecraft left behind and returns the causes it recognizes, the most specific first. Each one is a full sentence plus a short code for what would help.
3. `treat()` acts on these codes where that's safe. It never tries the same thing twice.

A mod that has already run on this server is never turned off because of a crash, since the world may contain things from it.

## How /home gets into Minecraft

A vanilla server has no way to add a command, and a mod would have to exist for every loader and every version. Voxtide takes a third way, which works on all of them.

1. The server is started with `-javaagent:Console/voxtide-commands.jar`. Java loads this helper before Minecraft. Its source is in `helper`, about as long as a small mod.
2. Minecraft reads its commands with Brigadier, a library whose names aren't scrambled, so they're the same in every version. The helper waits for the moment the list of commands is complete and adds what's missing. A command that's already there, for example from a mod, is left alone.
3. When a player uses one, the helper prints a line that only the console understands, with a password that's new at every start. It decides nothing by itself.
4. `commander.py` does the rest with commands Minecraft has anyway: `data get entity` to find out where someone stands, `tp`, `tellraw`, `title`, `give`. The lines for that are kept out of the console window.

The newest Minecraft versions copy the list as soon as it's complete and refuse foreign parts in it. There the helper only uses Minecraft's own building blocks and tries them on a copy first. That's also why a new command waits for the next start on these versions.

If the server crashes and the report names the helper, the console switches the commands off and starts again without them.

The finished helper is in the repository, so you don't need a Java compiler to build Voxtide. After a change in `helper`, run `python tools/helper.py` with a JDK in `JAVA_HOME`. GitHub compiles it again on every push and stops if the result isn't the file in the repository.

## Publishing a version

1. Raise `VERSION` in `src/version.py`.
2. Describe the changes at the top of `CHANGELOG.md`, in English and below that under `### Deutsch`.
3. Run `python tools/check.py`. It tells you if something is missing.
4. Push to `main`.

GitHub builds the program, starts it once to see whether it works and publishes it together with the notes. From then on every Voxtide out there offers it as an update.

The Mac version is built from the same commit by a second workflow. For now it becomes a release of its own, marked as a pre-release, with a tag like `mac-v1.4.0`. Windows ignores those, and a Mac looks for them. The Mac guides and READMEs link to the disk images by version. `tools/check.py` reminds you when these links are out of date.

The updater is deliberately picky. It only downloads files from the release page of this repository, and their size and SHA-256 have to match what GitHub lists. The previous program is kept until the new one has opened. If Windows or macOS refuses to run the new one, the old one is put back.
