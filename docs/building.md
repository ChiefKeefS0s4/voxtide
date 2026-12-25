# Build Voxtide yourself

You need Windows x64 and Python 3.8 or newer. Releases are built with Python 3.8.10.

```
git clone https://github.com/ChiefKeefS0s4/voxtide
cd voxtide
python -m pip install -r requirements.txt
python src\mc_server_launcher.py      run it from source
build.bat                             build dist\Voxtide.exe and dist\Voxtide-Setup.exe
```

Both files are the same program. Its name decides what it does: a name that starts with `Voxtide-Setup` opens the installer. Copied into a server as `Console\Server Console.exe`, it is the server console.

## Where things are

| File in `src` | What it does |
| --- | --- |
| `mc_server_launcher.py` | Entry point, and the server console's work: start, stop, backups, mods |
| `setup_ui.py`, `console_ui.py` | The pages of the launcher and of the console |
| `neon.py`, `frame.py`, `studio.py` | The look: colors, glass, liquid, the window frame, the look editor |
| `hosting.py`, `provision.py` | Java, ports, memory, keys, creating servers |
| `market.py`, `catalog.py`, `mod_catalog.py`, `modrinth_pack.py`, `cursepack.py` | Modrinth, CurseForge and modpacks |
| `doctor.py`, `sides.py` | Checks before a start, reading crashes, repairs |
| `trust.py` | Certificates, and errors in plain words |
| `drops.py`, `quick.py` | Files dropped onto the window, and the quick commands |
| `worlds.py`, `gamerules.py`, `players.py`, `listing.py` | Worlds, game rules, the server list entry |
| `lang.py`, `texts.py` | Seven languages. The English text is the key |
| `update.py`, `update_page.py`, `installer.py`, `version.py` | Updates, patch notes, installer, version |

## Make a release

1. Raise `VERSION` in `src/version.py`.
2. Add a section at the top of `CHANGELOG.md`, English first, then `### Deutsch`.
3. Push to `main`.

GitHub then checks, builds and starts the program once, and publishes the release with these notes. Every Voxtide out there offers it as an update. `python tools/check.py` tells you beforehand whether anything is missing.

## The rules an update follows

- Only files from the release pages of this repository are downloaded.
- Size and SHA-256 must match what GitHub lists for the file.
- The old program is kept until the new one has started. If Windows refuses to open the new one, the old one comes back.
