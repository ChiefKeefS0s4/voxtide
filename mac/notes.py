"""Prints the text for the release page of a Mac version: which file, how to open it, what changed. argv: the disk images"""
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = re.search(r'(?m)^VERSION = "([\d.]+)"', (ROOT / "src/version.py").read_text(encoding="utf-8"))[1]
PAGE = "https://github.com/ChiefKeefS0s4/voxtide"

ENGLISH = """**This is the test version for the Mac.** It needs macOS 11 or newer.

- Your Mac has an Apple chip (M1, M2, M3 and so on): **Voxtide-Mac-Apple-chip.dmg**
- Your Mac has an Intel processor: **Voxtide-Mac-Intel.dmg**

Open the file and drag Voxtide into Applications. macOS stops the first start, because Voxtide has no paid Apple certificate. Click Done, then open System Settings, Privacy & Security, and choose Open Anyway. The [Mac guide]({page}/blob/main/docs/en/mac.md) explains it step by step."""

GERMAN = """**Das ist die Testversion für den Mac.** Sie braucht macOS 11 oder neuer.

- Dein Mac hat einen Apple-Chip (M1, M2, M3 und so weiter): **Voxtide-Mac-Apple-chip.dmg**
- Dein Mac hat einen Intel-Prozessor: **Voxtide-Mac-Intel.dmg**

Öffne die Datei und zieh Voxtide in den Ordner Programme. macOS hält den ersten Start an, weil Voxtide kein bezahltes Apple-Zertifikat hat. Klick auf Fertig, öffne dann die Systemeinstellungen, Datenschutz & Sicherheit, und wähl Dennoch öffnen. Die [Anleitung für den Mac]({page}/blob/main/docs/de/mac.md) erklärt es Schritt für Schritt."""


def main():
    parts = re.split(r"(?m)^##\s+v?(\d+\.\d+\.\d+)[^\n]*$", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").replace("\r", ""))
    changes = dict(zip(parts[1::2], parts[2::2]))[VERSION]
    english, german = (part.strip() for part in re.split(r"(?m)^### Deutsch\s*$", changes, maxsplit=1))
    prints = "\n".join(f"- `{hashlib.sha256(file.read_bytes()).hexdigest()}` {file.name}" for file in sorted(map(Path, sys.argv[1:])))
    print("\n\n".join((ENGLISH.format(page=PAGE), "**What's new**", english, "**Fingerprints (SHA-256)**", prints,
                       "### Deutsch", GERMAN.format(page=PAGE), "**Was neu ist**", german)))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
