"""Build src/design/server/voxtide-commands.jar from helper/. Needs a JDK of version 9 to 25. Two runs give the same file.

python tools/helper.py            build it
python tools/helper.py check      only say whether the file in the repository matches the source
"""
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "src/design/server/voxtide-commands.jar"
MANIFEST = "Manifest-Version: 1.0\r\nPremain-Class: voxtide.Agent\r\n\r\n"


def javac():
    home = os.environ.get("JAVA_HOME")
    name = "javac.exe" if os.name == "nt" else "javac"
    return str(Path(home) / "bin" / name) if home and (Path(home) / "bin" / name).is_file() else shutil.which("javac") or sys.exit("No JDK found. Set JAVA_HOME.")


def build(target):
    with tempfile.TemporaryDirectory() as work:
        # Java 8 still runs servers of Minecraft 1.13 to 1.16.
        subprocess.run([javac(), "--release", "8", "-Xlint:-options", "-g:none", "-encoding", "UTF-8", "-d", work, *map(str, sorted((ROOT / "helper").rglob("*.java")))], check=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as jar:
            for name, data in [("META-INF/MANIFEST.MF", MANIFEST.encode())] + [(path.relative_to(work).as_posix(), path.read_bytes()) for path in sorted(Path(work).rglob("*.class"))]:
                jar.writestr(zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0)), data)


def contents(path):
    with zipfile.ZipFile(path) as jar:
        return {name: jar.read(name) for name in jar.namelist()}


if __name__ == "__main__":
    if "check" in sys.argv[1:]:
        with tempfile.TemporaryDirectory() as folder:
            build(Path(folder) / "new.jar")
            same = contents(Path(folder) / "new.jar") == contents(TARGET)
        print("The helper matches its source." if same else "The helper does not match its source. Run tools/helper.py.")
        sys.exit(not same)
    build(TARGET)
    print(f"{TARGET.relative_to(ROOT)}: {TARGET.stat().st_size} bytes")