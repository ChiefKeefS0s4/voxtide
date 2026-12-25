"""Name, version and home of the program. Raising VERSION on the main branch makes GitHub publish a release."""
import os
import shutil
from pathlib import Path

NAME = "Voxtide"
VERSION = "1.0.0"
REPO = "ChiefKeefS0s4/voxtide"
PAGE = "https://github.com/" + REPO
AGENT = f"{NAME}/{VERSION} (Windows Minecraft server setup)"


def number(text):
    """1.2.3 as (1, 2, 3)."""
    parts = [int(part) for part in text.strip().lstrip("vV").split("-")[0].split(".")]
    return tuple((parts + [0, 0])[:3])


# Tells server consoles which copy is newer. The first digit keeps it above the dates of earlier builds.
BUILD = 3 * 10 ** 9 + sum(part * size for part, size in zip(number(VERSION), (10 ** 6, 10 ** 3, 1)))


def home():
    """Settings of this Windows user. The first start takes over what the program saved under its old name."""
    base = Path(os.environ.get("LOCALAPPDATA", "."))
    folder, old = base / NAME, base / "HomesteadLauncher"
    if not folder.exists() and old.is_dir():
        try:
            folder.mkdir()
            for name in ("servers.json", "look.json", "curseforge.key"):  # Java stays where it is. Servers point there.
                if (old / name).is_file():
                    shutil.copy2(old / name, folder / name)
        except OSError:
            pass  # The program starts with fresh settings.
    return folder


HOME = home()
