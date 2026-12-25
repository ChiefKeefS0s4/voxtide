"""Verify a freshly built Voxtide DMG on macOS, without opening the app.

Run from the checkout with python check_dmg.py dist/Voxtide-Mac-Intel.dmg
or supply --version 1.3.0 when the checkout is unavailable.
"""
import argparse
import ast
from contextlib import contextmanager
import os
from pathlib import Path
import plistlib
import re
import struct
import subprocess
import sys
import tempfile
import zipfile


CHIPS = {"Voxtide-Mac-Intel.dmg": "x86_64", "Voxtide-Mac-Apple-chip.dmg": "arm64"}
CPU = {"x86_64": 0x01000007, "arm64": 0x0100000C}
LICENSES = {
    "CERTIFI-LICENSE.txt", "CHAKRA-PETCH-OFL.txt", "CUSTOMTKINTER-LICENSE.txt",
    "DARKDETECT-LICENSE.txt", "LUCIDE-LICENSE.txt", "PACKAGING-LICENSE-APACHE.txt",
    "PACKAGING-LICENSE-BSD.txt", "PACKAGING-LICENSE.txt", "PILLOW-LICENSE.txt",
    "PYTHON-LICENSE.txt",
}
# Match user profiles, allowing standard shared folders and GitHub's build account.
PROFILE = re.compile(rb"(?i)(?:[A-Z]:[\\/]+Users[\\/]+|/Users/|/home/)"
                     rb"(?!(?:runner|Shared|Public|Default|root)[\\/])[a-z0-9._-]+[\\/]")
TEST = re.compile(r"(?i)(?:^|/)(?:tests?/.*|test_[^/]+)\.pyc$")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def python_paths():
    """Folders of the people who build Python. They are in every copy of it, so they give nothing away about this computer."""
    known = set()
    for path in Path(sys.base_prefix).rglob("*"):
        if path.is_file() and not path.is_symlink() and (path.suffix in (".so", ".dylib") or path.name == "Python"):
            known.update(PROFILE.findall(path.read_bytes()))
    return known - set(PROFILE.findall(f"{Path.home().as_posix()}/".encode()))


def version_from_source():
    source = Path("src/version.py")
    if not source.is_file():
        raise ValueError("Run from the checkout or supply --version")
    for node in ast.parse(source.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) == "VERSION":
            return ast.literal_eval(node.value)
    raise ValueError("VERSION missing from src/version.py")


def check_info(info, version):
    for field in ("CFBundleVersion", "CFBundleShortVersionString"):
        require(info.get(field) == version, f"{field} should be {version}, got {info.get(field)}")
    require(info.get("CFBundleExecutable") == "Voxtide", "Wrong app executable")
    require(info.get("LSMinimumSystemVersion") == "11.0", "Expected macOS 11.0")
    types = {t["UTTypeIdentifier"] for t in info.get("UTExportedTypeDeclarations", [])
             if "voxtide" in t.get("UTTypeTagSpecification", {}).get("public.filename-extension", [])}
    require(any(types.intersection(doc.get("LSItemContentTypes", []))
                for doc in info.get("CFBundleDocumentTypes", [])), "No handler for .voxtide")


def check_binary(data, chip):
    """Check every Mach-O slice emitted by the single-architecture build.

    Formats and constants come from Apple's mach-o/loader.h and mach/machine.h.
    """
    magic = data[:4]
    if magic != b"\xcf\xfa\xed\xfe":
        require(magic not in (b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe", b"\xfe\xed\xfa\xce",
                              b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca", b"\xca\xfe\xba\xbf",
                              b"\xbf\xba\xfe\xca"), "Expected a thin 64-bit Mach-O")
        return False
    require(len(data) >= 32, "Truncated Mach-O header")
    cpu, _, _, count, size = struct.unpack_from("<5I", data, 4)
    require(cpu == CPU[chip], f"Wrong architecture, expected {chip}")
    pos, end = 32, 32 + size
    require(end <= len(data), "Truncated Mach-O load commands")
    for _ in range(count):
        require(pos + 8 <= end, "Missing load command")
        cmd, length = struct.unpack_from("<II", data, pos)
        require(length >= 8 and pos + length <= end, "Invalid command length")
        if cmd in (0x32, 0x24):  # LC_BUILD_VERSION, LC_VERSION_MIN_MACOSX
            require(length >= (24 if cmd == 0x32 else 16), "Incomplete OS version")
            if cmd == 0x32:
                require(struct.unpack_from("<I", data, pos + 8)[0] == 1, "Expected macOS platform")
            v = struct.unpack_from("<I", data, pos + (12 if cmd == 0x32 else 8))[0]
            require(v <= (11 << 16), f"Requires macOS {v >> 16}.{(v >> 8) & 255}.{v & 255}")
        pos += length
    require(pos == end, "Incorrect command count")
    return True


def check_files(app, chip):
    contents = app / "Contents"
    main = contents / "MacOS/Voxtide"
    require(main.is_file() and os.access(main, os.X_OK), "Missing executable")
    for name in sorted(LICENSES):
        path = contents / "Resources/design/licenses" / name
        require(path.is_file() and path.stat().st_size, f"Missing or empty {name}")
    binaries, errors, known = set(), [], python_paths()
    for path in app.rglob("*"):
        name = path.relative_to(app).as_posix()
        try:
            if path.is_symlink():
                require(not os.path.isabs(os.readlink(path)), "Absolute app symlink")
                require(app in path.resolve(strict=True).parents, "Link outside app")
                continue
            if not path.is_file():
                continue
            require(not TEST.search(name), "Test bytecode")
            data = path.read_bytes()
            found = set(PROFILE.findall(data)) - known
            require(not found, f"Personal path {sorted(found)}")
            if path.suffix == ".zip":
                with zipfile.ZipFile(path) as archive:
                    for entry in archive.namelist():
                        require(not TEST.search(entry), "Bundled test bytecode")
                        require(not set(PROFILE.findall(archive.read(entry))) - known, "Personal path in archive")
            if check_binary(data, chip):
                binaries.add(path)
        except (ValueError, OSError, zipfile.BadZipFile) as error:
            errors.append(f"{name} - {error}")
    require(not errors, "\n".join(errors))
    require(main in binaries, "Voxtide is not a Mach-O executable")
    require(any(f.name == "libvoxtide.dylib" for f in binaries), "Missing native library")
    return len(binaries)


@contextmanager
def mounted(image):
    # Never recursively clean up a directory where an image might still be mounted.
    folder = Path(tempfile.mkdtemp(prefix="voxtide-verify-")).resolve()
    try:
        subprocess.run(["hdiutil", "attach", "-readonly", "-nobrowse", "-noautoopen",
                        "-mountpoint", str(folder), str(image)], check=True)
        try:
            yield folder
        finally:
            subprocess.run(["hdiutil", "detach", str(folder)], check=True)
    finally:
        if folder.is_dir() and not folder.is_mount():
            folder.rmdir()


def verify(image, version):
    require(image.is_file() and image.name in CHIPS, "Expected Voxtide-Mac-Intel.dmg or Voxtide-Mac-Apple-chip.dmg")
    chip = CHIPS[image.name]
    with mounted(image) as folder:
        app, link = folder / "Voxtide.app", folder / "Applications"
        require(app.is_dir() and not app.is_symlink(), "Missing top-level Voxtide.app")
        require(link.is_symlink() and os.readlink(link) == "/Applications", "Invalid Applications link")
        subprocess.run(["codesign", "--verify", "--deep", "--strict", str(app)], check=True)
        check_info(plistlib.loads((app / "Contents/Info.plist").read_bytes()), version)
        count = check_files(app, chip)
    print(f"Verified {image.name} version {version} with {count} {chip} Mach-O files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--version")
    args = parser.parse_args()
    if sys.platform != "darwin":
        sys.exit("Run this check on macOS.")
    verify(args.image.resolve(), args.version or version_from_source())
