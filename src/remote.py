"""Control from a phone: the service between the paired phones and the windows of Voxtide.

It is the same program, started with --phone and without a window. Every window of Voxtide reports to it, and so it knows
all servers, can pass a wish from the phone on to the right console, and can open a console that is closed.

  Phone  ⇄  encrypted, only with the certificate from the QR code and the phone's own password  ⇄  service
  Window ⇄  only on this computer, with a password in this user's folder                         ⇄  service

Both sides send one line of JSON per message. A phone may do everything the console can. So nothing listens until the
host turns it on, a phone has to scan a code that works once and only for ten minutes, and every phone can be removed.
"""
import asyncio
import hashlib
import hmac
import json
import os
import queue
import re
import secrets
import socket
import ssl
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote

import hosting
import players
import seal
import system
import version

FOLDER = version.HOME / "phone"
PORT = 25580
FRESH = 600  # Seconds a code can be scanned.
LONGEST = 64 * 1024  # No honest message from a phone is longer.
GUESTS = 40
OPTIONS = ("options", "option", "rules", "rule", "backups", "restore", "drop", "mods", "mod", "pages", "page", "act")
WISHES = ("stop", "restart", "kill", "command", "backup", "player") + OPTIONS  # What only an open console can do.


class Refused(Exception):
    """The wish cannot be granted. The phone has its own words for the code, the text is for older ones."""

    def __init__(self, code, text=""):
        super().__init__(text or code)
        self.code, self.text = code, text


# Files of this user

def read(name):
    try:
        data = json.loads((FOLDER / name).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write(name, data):
    FOLDER.mkdir(parents=True, exist_ok=True)
    fresh = FOLDER / f"{name}.{os.getpid()}.new"
    with open(os.open(str(fresh), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as file:
        file.write(data if isinstance(data, str) else json.dumps(data, indent=1))
    for wait in (.05, .1, .3, 1, None):
        try:
            fresh.replace(FOLDER / name)
            return
        except PermissionError:  # Another window reads it at this moment.
            if wait is None:
                raise
            time.sleep(wait)


def settings():
    found = read("settings.json")
    port = found.get("port")
    return dict(on=found.get("on") is True, port=port if isinstance(port, int) and 1024 <= port <= 65535 else PORT, outside=str(found.get("outside") or ""))


def change(**values):
    write("settings.json", dict(settings(), **values))


def certificate():
    """Key and certificate of this computer. They stay, because the phones know them."""
    key, sheet = FOLDER / "key.pem", FOLDER / "seal.pem"
    if not (key.is_file() and sheet.is_file()):
        for name, text in zip(("key.pem", "seal.pem"), seal.make()):
            write(name, text)
    return key, sheet


# Where to find this computer

def names():
    """Its name in the home network. That one still works when the router gives out new numbers."""
    name = system.ask("/usr/sbin/scutil", "--get", "LocalHostName") if system.MAC else socket.gethostname()
    return [name + ".local"] if re.fullmatch(r"[A-Za-z0-9-]{1,63}", name) else []


def places(wanted):
    """Every address a phone can try, the ones at home first."""
    found = [f"{host}:{wanted['port']}" for host in hosting.lan_addresses() + names()]
    outside = wanted["outside"]
    return found + ([outside if re.search(r":\d+$", outside) else f"{outside}:{wanted['port']}"] if outside else [])


def computer():
    name = system.ask("/usr/sbin/scutil", "--get", "ComputerName") if system.MAC else socket.gethostname()
    return dict(name=name or "Voxtide", system="Mac" if system.MAC else "Windows", version=version.VERSION)


def number_of(folder):
    """A server's number for the phone. The phone never learns where a folder lies."""
    return hashlib.sha256(os.path.normcase(str(Path(folder).resolve())).encode("utf-8")).hexdigest()[:16]


def obstacle(folder):
    """Why this server cannot start without someone at the computer. Empty if nothing is in the way."""
    try:
        agreed = re.search(r"(?mi)^eula\s*=\s*true\s*$", (folder / "eula.txt").read_text(errors="replace"))
    except OSError:
        agreed = None
    if not agreed:
        return "eula"  # Minecraft's license is for the host to accept, on the computer.
    try:
        port = re.search(r"(?m)^server-port\s*=\s*(\d+)", (folder / "server.properties").read_text(errors="replace"))
    except OSError:
        port = None
    return "" if hosting.free_port(int(port[1]) if port else 25565) else "port"


def one_line(text, limit):
    """What a phone typed, without anything that would make a second command out of it."""
    return re.sub(r"[\x00-\x1f\x7f\u2028\u2029]+", " ", text if isinstance(text, str) else "").strip()[:limit]


def proof(secret, side, first, second):
    return hmac.new(secret.encode(), f"{side} {first} {second}".encode(), "sha256").hexdigest()


def pack(message):
    return json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8", "replace") + b"\n"


async def take(reader, seconds):
    line = await asyncio.wait_for(reader.readline(), seconds)
    if not line.endswith(b"\n"):
        raise ConnectionError("The other side is gone.")
    message = json.loads(line.decode("utf-8"))
    if not isinstance(message, dict):
        raise ValueError("Not a message.")
    return message


class Peer:
    """Someone on the other end of a line, a phone or a window."""

    def __init__(self, writer):
        self.writer, self.device, self.server, self.folder = writer, None, None, None

    def send(self, **message):
        if self.writer.transport.is_closing():
            return
        if self.writer.transport.get_write_buffer_size() > 4 * 1024 * 1024:  # It stopped listening long ago.
            self.writer.transport.abort()
            return
        self.writer.write(pack(message))


class Service:
    def __init__(self):
        self.guests, self.visitors, self.windows, self.consoles = set(), 0, set(), {}
        self.states, self.opening = {}, {}
        self.offer = None  # The code that is on the screen: (password, until when)
        self.asked, self.count = {}, 0
        self.secret = secrets.token_hex(24)
        self.devices = {key: value for key, value in read("devices.json").items() if isinstance(value, dict) and value.get("mark")}
        self.over = asyncio.Event()

    async def run(self):
        wanted = settings()
        door, port = await self.listen(wanted["port"])
        if port != wanted["port"]:
            change(port=port)
        safe = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        safe.minimum_version = ssl.TLSVersion.TLSv1_2
        key, sheet = certificate()
        safe.load_cert_chain(str(sheet), str(key))
        self.mark = seal.fingerprint(sheet.read_text())
        outer = await asyncio.start_server(self.welcome, sock=door, ssl=safe, ssl_handshake_timeout=10, limit=LONGEST, backlog=32)
        inner = await asyncio.start_server(self.window, "127.0.0.1", 0, limit=4 * 1024 * 1024)
        write("link.json", dict(port=inner.sockets[0].getsockname()[1], secret=self.secret, build=version.BUILD, process=os.getpid()))
        try:
            await self.over.wait()
            await asyncio.sleep(.2)  # Last words may still be on their way.
        finally:
            outer.close()
            inner.close()
            for peer in self.guests | self.windows:
                peer.writer.transport.abort()

    async def listen(self, port):
        """The usual port, because the paired phones know it. Only another program that keeps it makes the service move."""
        for tries in range(80):
            # macOS would open a port that another program already answers on, and that one would get the phones.
            door = None if system.MAC and await self.aside(self.taken, port) else self.door(port)
            if door:
                return door, port
            await asyncio.sleep(.25)  # After an update or a crash the old service may need a moment to let go.
            if tries > 24 and await self.aside(self.taken, port):
                break
        port = hosting.suggest_port(port + 1)
        door = self.door(port)
        if not door:
            raise OSError("No free port for the phones.")
        return door, port

    @staticmethod
    def taken(port):
        """Somebody answers there."""
        try:
            socket.create_connection(("127.0.0.1", port), 1).close()
            return True
        except socket.timeout:
            return system.MAC  # A free port refuses at once there. Windows takes its time even for that.
        except OSError:
            return False

    @staticmethod
    def door(port):
        for family, address in ((socket.AF_INET6, "::"), (socket.AF_INET, "0.0.0.0")):
            try:
                door = socket.socket(family, socket.SOCK_STREAM)
            except OSError:
                continue
            try:
                if family == socket.AF_INET6:
                    door.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
                door.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR if system.MAC else socket.SO_EXCLUSIVEADDRUSE, 1)
                door.bind((address, port))
                return door
            except OSError:
                door.close()
        return None

    # Phones

    async def welcome(self, reader, writer):
        """A phone knocks. It has to show at once that it belongs here."""
        guest = Peer(writer)
        self.visitors += 1
        try:
            if self.visitors > GUESTS:
                return
            first = await take(reader, 12)
            fresh = self.admit(guest, first)
            if fresh is None:
                await asyncio.sleep(1)
                guest.send(id=first.get("id"), ok=False, code="stranger")
                await writer.drain()
                return
            self.guests.add(guest)
            device = self.devices[guest.device]
            device["seen"] = int(time.time())
            self.save_devices()
            guest.send(id=first.get("id"), ok=True, computer=computer(), places=await self.aside(places, settings()), servers=await self.aside(self.all_servers), **fresh)
            while True:
                message = await take(reader, 90)  # Phones say something every 25 seconds.
                if guest.device not in self.devices:  # Removed a moment ago. What it still sent does not count.
                    return
                await self.answer(guest, message)
                await writer.drain()
        except (OSError, ValueError, EOFError, RecursionError, asyncio.TimeoutError, asyncio.LimitOverrunError):
            pass
        finally:
            self.visitors -= 1
            if guest in self.guests:
                self.guests.discard(guest)
                self.tell_devices()
                self.unwatched(guest.server)
            writer.close()

    def admit(self, guest, message):
        """What a new phone needs to know, nothing for a known one, and None for a stranger."""
        said = message.get("key")
        if not isinstance(said, str):
            return None
        if message.get("do") == "pair":
            if not self.offer or time.time() > self.offer[1] or not hmac.compare_digest(said.encode(), self.offer[0].encode()):
                return None
            self.offer = None  # It works only once.
            token, guest.device = secrets.token_urlsafe(32), secrets.token_hex(8)
            self.devices[guest.device] = dict(name=one_line(message.get("name"), 40) or "Phone", model=one_line(message.get("model"), 40), mark=hashlib.sha256(token.encode()).hexdigest(), added=int(time.time()))
            self.tell_devices()
            self.news(paired=self.devices[guest.device]["name"])
            return dict(device=guest.device, token=token)
        device = self.devices.get(message.get("device")) if message.get("do") == "hello" and isinstance(message.get("device"), str) else None
        if device is None or not hmac.compare_digest(hashlib.sha256(said.encode()).hexdigest(), device["mark"]):
            return None
        guest.device = message["device"]
        return {}

    async def answer(self, guest, message):
        number = message.get("id")
        try:
            result = await self.grant(guest, message.get("do"), message)
            guest.send(**dict(result or {}, id=number, ok=True))
        except Refused as no:
            guest.send(id=number, ok=False, code=no.code, text=no.text)
        except (OSError, ValueError, KeyError, TypeError) as error:
            log(error)
            guest.send(id=number, ok=False, code="failed")

    async def grant(self, guest, do, message):
        if do == "ping":
            return {}
        if do == "servers":
            return dict(servers=await self.aside(self.all_servers))
        if do == "leave":
            before, guest.server = guest.server, None
            self.unwatched(before)
            return {}
        folders = await self.aside(self.folders)
        folder = folders.get(message["server"]) if isinstance(message.get("server"), str) else None
        if folder is None:
            raise Refused("gone", "This server is no longer in the list.")
        number = message["server"]
        if do == "watch":
            before, guest.server = guest.server, number
            if before != number:
                self.unwatched(before)
            return dict(lines=(await self.pass_on(number, "history")).get("lines", []) if number in self.consoles else [], server=await self.aside(self.describe, number, folder))
        if do == "people":
            online = {name: True for name in self.states.get(number, {}).get("players", [])}
            return dict(people=[{key: person[key] for key in ("name", "online", "op", "allowed", "banned")} for person in await self.aside(players.everyone, folder, online)])
        if do in ("start", "open"):  # Opening means only the console. The server stays off.
            if number in self.consoles:
                return await self.pass_on(number, "start") if do == "start" else {}
            reason = await self.aside(obstacle, folder) if do == "start" else ""
            if reason:
                raise Refused(reason)
            if time.time() - self.opening.get(number, 0) > 45:
                self.opening[number] = time.time()
                await self.aside(hosting.open_console, folder, do == "start")
                self.show(number, folder)
                asyncio.get_running_loop().call_later(46, self.show, number, folder)  # If no window came, the phone sees that.
            return {}
        if do in WISHES:
            if number not in self.consoles:
                raise Refused("closed", "The console of this server is closed.")
            value = message.get("value")
            if do == "act" and isinstance(value, str):  # Some texts there may have several lines. The console knows which.
                value = "\n".join(one_line(line, 60000) for line in value[:60000].split("\n"))
            return await self.pass_on(number, do, text=one_line(message.get("text"), 1500), name=one_line(message.get("name"), 40), what=one_line(message.get("what"), 20),
                                      key=one_line(message.get("key"), 260), value=value if do == "act" and value else one_line(value, 60000), lang=one_line(message.get("lang"), 2).lower())
        raise Refused("unknown", "This version of Voxtide does not know that yet.")

    # Servers

    def folders(self):
        found = {number_of(folder): folder for folder in hosting.recent_servers() if (folder / "server-preset.json").is_file()}
        for number, window in list(self.consoles.items()):  # Another thread may open or close one meanwhile.
            found.setdefault(number, window.folder)
        return found

    def describe(self, number, folder, picture=False):
        try:
            profile = json.loads((folder / "server-preset.json").read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            profile = {}
        opening = number not in self.consoles and time.time() - self.opening.get(number, 0) < 45
        result = dict(id=number, name=folder.name, loader=str(profile.get("loader", "")), game=str(profile.get("minecraft_version", "")), open=number in self.consoles,
                      state="OPENING" if opening else "OFFLINE", players=[])
        result.update(self.states.get(number, {}))
        if picture:
            try:
                icon = (folder / "server-icon.png").read_bytes()
                if len(icon) < 60000:
                    import base64
                    result["icon"] = base64.b64encode(icon).decode()
            except OSError:
                pass
        return result

    def all_servers(self):
        return [self.describe(number, folder, True) for number, folder in self.folders().items()]

    def show(self, number, folder):
        """Every phone sees how this server is doing now."""
        if self.guests:
            state = self.describe(number, folder)
            for guest in self.guests:
                guest.send(event="state", server=state)

    def unwatched(self, number):
        """Tell a console when nobody reads along any more."""
        if number in self.consoles and not any(guest.server == number for guest in self.guests):
            self.consoles[number].send(watch=False)

    async def pass_on(self, number, do, **more):
        """Hand a wish to the window of this server and wait for its answer."""
        self.count += 1
        ask, answer = self.count, asyncio.get_running_loop().create_future()
        self.asked[ask] = answer
        try:
            self.consoles[number].send(ask=ask, do=do, **more)
            reply = await asyncio.wait_for(answer, 12)
        except asyncio.TimeoutError:
            raise Refused("silent", "The console does not answer.") from None
        finally:
            self.asked.pop(ask, None)
        if not reply.get("ok"):
            raise Refused(str(reply.get("code") or "failed"), str(reply.get("text") or ""))
        return {key: value for key, value in reply.items() if key not in ("reply", "ok", "code")}

    @staticmethod
    async def aside(work, *values):
        """Reading files must not hold up the others."""
        return await asyncio.get_running_loop().run_in_executor(None, work, *values)

    # Windows of Voxtide on this computer

    async def window(self, reader, writer):
        window, first = Peer(writer), secrets.token_hex(16)
        try:
            window.send(nonce=first)
            hello = await take(reader, 6)
            second = str(hello.get("nonce"))
            if not hmac.compare_digest(str(hello.get("proof")).encode(), proof(self.secret, "window", first, second).encode()):
                return
            window.send(proof=proof(self.secret, "service", first, second), build=version.BUILD)
            self.windows.add(window)
            self.tell_devices()
            while True:
                await self.hear(window, await take(reader, None))
        except (OSError, ValueError, EOFError, asyncio.TimeoutError, asyncio.LimitOverrunError):
            pass
        finally:
            self.windows.discard(window)
            if window.server and self.consoles.get(window.server) is window:
                del self.consoles[window.server]
                self.states.pop(window.server, None)
                self.show(window.server, window.folder)
            writer.close()

    async def hear(self, window, message):
        if "folder" in message:  # A console introduces itself.
            window.folder = Path(message["folder"])
            window.server = number_of(window.folder)
            self.consoles[window.server] = window
            self.opening.pop(window.server, None)
        if "state" in message and window.server:
            self.states[window.server] = message["state"]
            self.show(window.server, window.folder)
        if "folder" in message and any(guest.server == window.server for guest in self.guests):
            asyncio.ensure_future(self.catch_up(window.server))
        for kind in ("lines", "history"):
            if kind in message and "reply" not in message:
                for guest in self.guests:
                    if guest.server == window.server:
                        guest.send(event=kind, server=window.server, lines=message[kind])
        if "reply" in message:
            waiting = self.asked.get(message["reply"])
            if waiting and not waiting.done():
                waiting.set_result(message)
        do = message.get("do")
        if do == "offer":
            self.offer = secrets.token_urlsafe(18), time.time() + FRESH
            wanted = await self.aside(settings)
            window.send(offer=f"voxtide://pair?k={self.offer[0]}&f={self.mark}&a={quote(','.join(await self.aside(places, wanted)), safe=',:.-')}&n={quote(computer()['name'][:40], safe='')}", until=self.offer[1])
        elif do == "forget":
            if self.devices.pop(message.get("device"), None):
                self.save_devices()
                for guest in [guest for guest in self.guests if guest.device == message["device"]]:
                    guest.send(event="removed")
                    guest.writer.close()
        elif do == "quit":
            for guest in self.guests:
                guest.send(event="resting")
            self.over.set()

    async def catch_up(self, number):
        """The console of a server that a phone already looks at has just opened."""
        try:
            lines = (await self.pass_on(number, "history")).get("lines", [])
        except (Refused, KeyError):
            return
        for guest in self.guests:
            if guest.server == number:
                guest.send(event="history", server=number, lines=lines)

    def news(self, **message):
        for window in self.windows:
            window.send(**message)

    def save_devices(self):
        write("devices.json", self.devices)
        self.tell_devices()

    def tell_devices(self):
        here = {guest.device for guest in self.guests}
        self.news(devices=[dict(id=key, name=item["name"], model=item.get("model", ""), seen=item.get("seen", 0), here=key in here) for key, item in self.devices.items()])


def log(error):
    try:
        with (FOLDER / "problems.txt").open("a", encoding="utf-8") as file:
            file.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {type(error).__name__}: {error}\n")
    except OSError:
        pass


def main():
    """--phone"""
    FOLDER.mkdir(parents=True, exist_ok=True)
    with (FOLDER / "service.lock").open("a+b") as lock:
        for _ in range(20):  # The one from before an update may still be closing.
            if system.lock(lock):
                break
            time.sleep(.25)
        else:
            return  # One is enough.
        if not settings()["on"]:
            return

        async def work():
            await Service().run()
        try:
            asyncio.run(work())
        except (OSError, ValueError) as error:
            log(error)


# The side of the windows

def program():
    """The program to start as the service. The installed one if it is as new as this one, so Windows asks about the network only once."""
    if not system.FROZEN:
        return [sys.executable, str(Path(__file__).with_name("mc_server_launcher.py"))]
    if system.WINDOWS and not system.STORE:
        import installer
        own = installer.home() / installer.FILE
        if installer.registered() == version.VERSION and own.is_file():
            return [str(own)]
    return [str(system.PROGRAM)]


def begin():
    """Start the service on its own, so that it stays when this window closes."""
    way = dict(creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP) if system.WINDOWS else dict(start_new_session=True)
    subprocess.Popen(program() + ["--phone"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(FOLDER), env=dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1"), **way)


def dial():
    """Call the service that runs: socket, file, build. None if there is none, or if somebody else sits on its port."""
    info = read("link.json")
    if not info.get("secret"):
        return None
    try:
        line = socket.create_connection(("127.0.0.1", info["port"]), 3)
    except (OSError, KeyError):
        return None
    try:
        file = line.makefile("rb")
        first, second = json.loads(file.readline(9999).decode("utf-8"))["nonce"], secrets.token_hex(16)
        line.sendall(pack(dict(nonce=second, proof=proof(info["secret"], "window", first, second))))
        answer = json.loads(file.readline(9999).decode("utf-8"))
        if hmac.compare_digest(str(answer.get("proof")).encode(), proof(info["secret"], "service", first, second).encode()):
            line.settimeout(None)
            return line, file, answer.get("build", 0)
    except (OSError, ValueError, KeyError):
        pass
    line.close()
    return None


def rest(found=None):
    """Turn the service off, if one runs. The settings stay."""
    found = found or dial()
    if found:
        try:
            found[0].sendall(pack(dict(do="quit")))
            found[0].settimeout(6)
            while found[1].readline():
                pass
        except OSError:
            pass
        found[0].close()


class Line:
    """One window's line to the service. It starts the service, comes back after a break and rests while control from a phone is off.

    hear(message) is called for every message, from another thread. {"line": True} and {"line": False} tell whether the line stands.
    """

    def __init__(self, hear, hello=None):
        self.hear, self.hello, self.socket, self.stands, self.closed = hear, hello or {}, None, False, False
        self.outgoing, self.wake = queue.Queue(), threading.Event()
        threading.Thread(target=self.live, daemon=True).start()

    def send(self, **message):
        if self.stands:
            self.outgoing.put(message)

    def look(self):
        """The settings changed."""
        self.wake.set()

    def close(self):
        self.closed = True
        self.wake.set()
        self.hang_up()

    def hang_up(self):
        if self.socket is not None:
            try:
                self.socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def live(self):
        if "--self-test" in sys.argv:
            return  # Whoever builds Voxtide may have a phone connected. The test must not take its service away.
        tries = 0
        while not self.closed:
            if not settings()["on"]:
                self.wake.wait(4)
                self.wake.clear()
                continue
            try:
                self.talk()
                tries = 0
            except (OSError, ValueError, KeyError) as error:
                tries += 1
                if tries == 3 and not self.closed:
                    self.hear(dict(trouble=str(error)))
            if self.closed:
                break
            self.wake.wait(min(30, 1 + 2 * tries))
            self.wake.clear()

    def talk(self):
        found = dial()
        if found and found[2] < version.BUILD:  # Left over from before an update.
            rest(found)
            found = None
        if not found:
            begin()
            until = time.time() + 40
            while not found and time.time() < until and not self.closed:
                time.sleep(.3)
                found = dial()
            if not found:
                raise OSError("The service for phones did not start.")
        self.socket, file, _ = found
        while not self.outgoing.empty():
            self.outgoing.get_nowait()
        self.stands = True
        gone = threading.Event()

        def write_out():
            try:
                if self.hello:
                    self.socket.sendall(pack(self.hello))
                while not gone.is_set():
                    try:
                        self.socket.sendall(pack(self.outgoing.get(timeout=.5)))
                    except queue.Empty:
                        pass
            except OSError:
                self.hang_up()
        threading.Thread(target=write_out, daemon=True).start()
        self.hear(dict(line=True))
        try:
            for line in file:
                self.hear(json.loads(line.decode("utf-8")))
        finally:
            self.stands = False
            gone.set()
            self.socket.close()
            if not self.closed:
                self.hear(dict(line=False))
