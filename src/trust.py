"""HTTPS certificate trust for every download. Importing this module applies it.

Python only sees root certificates already present in the Windows store, and Windows
adds many of them on first use. A fresh PC can therefore fail with "unable to get local
issuer certificate". Trust the bundled Mozilla roots as well. Verification stays on.
"""
import errno
import functools
import http.client
import json
import re
import socket
import ssl
import urllib.error
import urllib.parse
import zipfile

import certifi


@functools.lru_cache(maxsize=None)
def context():
    try:
        # Windows roots also cover company proxies and antivirus HTTPS scanning.
        result = ssl.create_default_context()
        result.load_verify_locations(cafile=certifi.where())
    except ssl.SSLError:
        # One malformed entry in the Windows store makes Python reject the whole store.
        result = ssl.create_default_context(cafile=certifi.where())
    return result


# urllib asks this hook for a context on each new HTTPS connection.
ssl._create_default_https_context = context


PACK = "This pack cannot be used. A file in it is damaged, missing or in a form the launcher does not know. Try another version of the pack."
# Reasons to refuse a pack that only its author could understand.
ODD = re.compile(r"^(Unsafe path in modpack|Too many files in this manifest|Invalid project or file ID|This modpack has too many ZIP|File does not match the CurseForge|Non-JAR entry|"
                 r"Invalid or duplicate mod|Linked or encrypted ZIP|Manifest too large|Choose a ZIP containing just|Modpack contents exceed|CurseForge supplied no SHA|"
                 r"Invalid CurseForge manifest|Duplicate (path|Modrinth|override)|File (too large|larger)|Conflicting copies|Unsupported (game or|download host|Modrinth|loader|file size)|"
                 r"(Missing or i|I)nvalid (checksum|file size|loader build)|No download available|Pack index|This pack (needs|does not specify)|Encrypted or linked|"
                 r"Checksum or size|The ZIP changed|Linked files outside|This pack is damaged)")
BLOCKED = (4551, 4550, 1260, 577, 4556)  # Smart App Control and other rules about which programs may run.


def keep(_error):
    """Writes the details down. The window puts its own function here."""


def chain(exc):
    """The error and what caused it, innermost last."""
    found = []
    while exc is not None and exc not in found:
        found.append(exc)
        exc = exc.reason if isinstance(getattr(exc, "reason", None), BaseException) else exc.__cause__ or exc.__context__
    return found


def network(exc):
    """What went wrong on the way to a website, or nothing."""
    host = next((urllib.parse.urlsplit(str(part.filename)).hostname for part in chain(exc) if isinstance(part, urllib.error.HTTPError)), "") or "The website"
    for part in reversed(chain(exc)):
        text = str(part)
        if "CERTIFICATE_VERIFY_FAILED" in text:
            return ("The download server could not be verified. Usually the clock of this PC is wrong, or an antivirus reads the connection. "
                    "Check the date and time of Windows, then try again.")
        if isinstance(part, urllib.error.HTTPError):
            if part.code in (404, 410):
                return f"{host} no longer has this file. The author removed or moved it. Choose another version."
            if part.code in (403, 429):
                return f"{host} refused the download. It received too many requests or does not allow this one. Wait a few minutes, then try again."
            return f"{host} has a problem right now. Nothing is wrong on this PC. Try again later."
        if isinstance(part, socket.gaierror):
            return "There is no connection to the internet. The PC is offline, or a firewall blocks the launcher. Check the connection, then try again."
        if isinstance(part, (socket.timeout, TimeoutError)) or "timed out" in text:
            return f"{host} takes too long to answer. It is overloaded, or your internet is slow. Try again in a few minutes."
        if isinstance(part, (http.client.HTTPException, ConnectionError, ssl.SSLError)):
            return "The connection broke off during the download. Try again. If it keeps happening, check your Wi-Fi or your antivirus."
    return ""


def files(exc, name=""):
    """What Windows did not allow, or nothing."""
    code, number = getattr(exc, "winerror", None), exc.errno
    name = name or (str(exc.filename) if exc.filename else "")
    short = name.replace("/", "\\").rstrip("\\").rpartition("\\")[2] or "a file"
    if code in BLOCKED:
        return (f"Windows does not let {short} run. Smart App Control or another rule on this PC blocks programs it does not know. "
                "Open Windows Security, App and browser control, to see which protection it was.")
    if code in (225, 226):
        return (f"Windows Security stopped {short}, because it looks like harmful software to it. With little-known programs this can be a false alarm. "
                "Open Windows Security, Protection history, to read the reason.")
    if code in (32, 33):
        return f"{short} is open in another program. Close it there, for example a second server window or a virus scan, then try again."
    if code == 112 or number == errno.ENOSPC:
        return "The drive is full, so nothing can be saved. Free up some space, then try again."
    if code in (206, 3) and len(name) > 240:
        return "The path of the folder is too long for Windows. Move the server to a short path, such as C:\\Servers."
    if isinstance(exc, PermissionError) or code in (5, 19):
        return f"Windows does not allow access to {short}. The folder is protected, or another program is using it. Close other programs, or move the server to a folder of your own."
    if isinstance(exc, FileNotFoundError):
        return f"{short} is missing. It was moved, renamed or deleted, sometimes by an antivirus."
    if isinstance(exc, FileExistsError) and name:
        return f"{short} already exists there. Choose another name, or move the old one away."
    if code in (21, 1117, 1167, 23):
        return "The drive does not answer. It was unplugged, or it is damaged. Connect it again, then try again."
    return ""


def explain(exc, name=""):
    """Any error in plain words: what is wrong, why, and what helps. name is the file it is about."""
    message = str(exc).strip()
    plain = isinstance(exc, (ValueError, RuntimeError)) and not isinstance(exc, (json.JSONDecodeError, UnicodeError))
    if plain and message and not ODD.search(message) and not re.search(r"CERTIFICATE_VERIFY|urlopen error|WinError|Errno|HTTP Error", message):
        return message  # Written for people already.
    known = network(exc)
    if known:
        return known
    for part in chain(exc):
        if isinstance(part, OSError):
            known = files(part, name)
            if known:
                return known
        if isinstance(part, zipfile.BadZipFile) or isinstance(part, EOFError):
            return "The file is damaged or not a ZIP. The download probably stopped too early. Download it again."
        if isinstance(part, MemoryError):
            return "This PC has no free memory left. Close other programs, then try again."
        if isinstance(part, urllib.error.URLError):
            return "There is no connection to the internet. The PC is offline, or a firewall blocks the launcher. Check the connection, then try again."
    if ODD.search(message):
        return PACK
    if isinstance(exc, (json.JSONDecodeError, UnicodeError, KeyError, TypeError)):
        return "The data could not be read. It is incomplete, or the website answered with something unexpected. Try again in a moment."
    keep(exc)
    return f"Something went wrong that the launcher does not know yet: {message or type(exc).__name__}. Try again. The details are saved in the launcher's folder."
