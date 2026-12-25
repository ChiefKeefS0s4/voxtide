"""The entry in Minecraft's server list: texts with colours, several pictures, and the small relay that shows them.

Minecraft reads its description once at the start and knows 16 colours. The relay stands in front of it on the public
port, answers the server list itself and passes every player on. It runs as a process of its own, so a busy launcher
window never slows the game down.
"""
import asyncio
import base64
import json
import os
import random
import re
import socket
import struct
import sys
import time
from pathlib import Path

MC_COLORS = {
    "0": "#000000", "1": "#0000AA", "2": "#00AA00", "3": "#00AAAA", "4": "#AA0000", "5": "#AA00AA", "6": "#FFAA00", "7": "#AAAAAA",
    "8": "#555555", "9": "#5555FF", "a": "#55FF55", "b": "#55FFFF", "c": "#FF5555", "d": "#FF55FF", "e": "#FFFF55", "f": "#FFFFFF",
}
NAMES = dict(zip("0123456789abcdef", "black dark_blue dark_green dark_aqua dark_red dark_purple gold gray dark_gray blue green aqua red light_purple yellow white".split()))
STYLES = {"l": "bold", "o": "italic", "n": "underlined", "m": "strikethrough", "k": "obfuscated"}
PLAIN = "A Minecraft Server"
ORDERS = ("In order", "Random")


def parse(text):
    """Split at the colour codes into text, colour and styles. §#RRGGBB is the launcher's own code for exact colours."""
    segments, color, style = [], "", ""
    for part in re.split("(§#[0-9A-Fa-f]{6}|§.)", text, flags=re.S):
        code = part[1:].lower() if part.startswith("§") and len(part) in (2, 8) else None
        if code is None:
            if part:
                segments.append((part, color, style))
        elif code[0] == "#":
            color, style = code.upper(), ""
        elif code in MC_COLORS or code == "r":
            color, style = MC_COLORS.get(code, ""), ""
        elif code in STYLES and code not in style:
            style += code
    return segments


def closest(color):
    """The most similar of the 16 classic colours."""
    split = lambda value: [int(value[i:i + 2], 16) for i in (1, 3, 5)]
    red, green, blue = split(color)
    return min(MC_COLORS, key=lambda code: sum(weight * (a - b) ** 2 for weight, a, b in zip((3, 6, 1), split(MC_COLORS[code]), (red, green, blue))))


def classic(text):
    """Exact colours become classic ones, for server.properties."""
    result, last = "", None
    for part in re.split("(§#[0-9A-Fa-f]{6}(?:§[k-oK-O])*)", text):
        if part.startswith("§#"):
            code = "§" + closest(part[1:8]) + part[8:]
            result += code if code != last else ""
            last = code
        else:
            result += part
            last = last if "§" not in part and "\n" not in part else None
    return result


def component(text, protocol=9999):
    """The text as Minecraft's network format."""
    extra = []
    for part, color, style in parse(text):
        item = dict(text=part, **{STYLES[code]: True for code in style})
        if color:
            code = closest(color)
            item["color"] = NAMES[code] if MC_COLORS[code] == color or protocol < 735 else color
        extra.append(item)
    return dict(text="", extra=extra) if extra else dict(text="")


def load(folder):
    """The saved entry of a server."""
    data = dict(on=False, frames=[], order=ORDERS[0], pictures=[], hover="")
    try:
        saved = json.loads((Path(folder) / "list.json").read_text(encoding="utf-8"))
        data["on"] = saved.get("on") is True
        data["frames"] = [str(text) for text in saved["frames"]][:50]
        data["order"] = saved["order"] if saved["order"] in ORDERS else ORDERS[0]
        data["pictures"] = [name for name in saved["pictures"] if isinstance(name, str) and re.fullmatch(r"[\w-]+\.png", name)][:50]
        data["hover"] = str(saved["hover"])
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return data


def save(folder, data):
    temp = Path(folder) / "list.tmp"
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    temp.replace(Path(folder) / "list.json")


def pictures(folder, data):
    """All pictures that exist. The server's own comes first."""
    paths = [Path(folder).parent / "server-icon.png"] + [Path(folder) / "pictures" / name for name in data["pictures"]]
    return [path for path in paths if path.is_file()]


# The relay

def pack(number):
    result = b""
    number &= 0xFFFFFFFF
    while True:
        part, number = number & 0x7F, number >> 7
        result += bytes([part | (0x80 if number else 0)])
        if not number:
            return result


def unpack(data, at=0):
    """A number of variable length: value, next position. None if more bytes are needed."""
    value = 0
    for index in range(5):
        if at + index >= len(data):
            return None, at
        value |= (data[at + index] & 0x7F) << 7 * index
        if not data[at + index] & 0x80:
            return value, at + index + 1
    raise ValueError("bad number")


def text_packet(text, kind=0):
    raw = text.encode("utf-8")
    body = pack(kind) + pack(len(raw)) + raw
    return pack(len(body)) + body


class Relay:
    MAX_PENDING = 128

    def __init__(self, port, inner, folder):
        self.port, self.inner, self.folder = port, inner, Path(folder)
        self.turns, self.stamp, self.data, self.icons = {}, None, load(folder), []
        self.last, self.asked = None, 0.0
        self.pending = 0

    def refresh(self):
        """Changes in the launcher count at once."""
        try:
            stamp = (self.folder / "list.json").stat().st_mtime_ns, (self.folder.parent / "server-icon.png").stat().st_mtime_ns if (self.folder.parent / "server-icon.png").is_file() else 0
        except OSError:
            return
        if stamp != self.stamp:
            self.stamp, self.data = stamp, load(self.folder)
            self.icons = []
            for path in pictures(self.folder, self.data):
                raw = path.read_bytes()
                if len(raw) < 22000:  # The whole answer may only have 32767 characters.
                    self.icons.append("data:image/png;base64," + base64.b64encode(raw).decode())

    def entry(self, host, protocol):
        """Text and picture for this refresh."""
        self.refresh()
        frames = self.data["frames"] or [PLAIN]
        turn = self.turns.get(host, -1) + 1 if self.data["order"] == "In order" else random.randrange(10 ** 6)
        if len(self.turns) > 5000:
            self.turns.clear()
        self.turns[host] = turn
        return component(frames[turn % len(frames)], protocol), self.icons[(turn if self.data["order"] == "In order" else random.randrange(10 ** 6)) % len(self.icons)] if self.icons else None

    async def real(self, protocol):
        """What Minecraft itself would answer. None while it is starting."""
        if self.last and time.monotonic() - self.asked < 2:
            return self.last
        writer = None
        try:
            reader, writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", self.inner), 2)
            address = b"localhost"
            body = pack(0) + pack(protocol) + pack(len(address)) + address + struct.pack(">H", self.inner) + pack(1)
            writer.write(pack(len(body)) + body + b"\x01\x00")
            data = b""

            async def answer():
                nonlocal data
                while True:
                    size, at = unpack(data)
                    if size is not None:
                        if not 2 <= size <= 512 * 1024:
                            raise ValueError("Invalid status size")
                        if len(data) >= at + size:
                            end = at + size
                            kind, at = unpack(data, at)
                            length, at = unpack(data, at)
                            if kind != 0 or length is None or at + length != end:
                                raise ValueError("Incomplete status")
                            result = json.loads(data[at:end].decode("utf-8"))
                            return result if isinstance(result, dict) else None
                    more = await reader.read(65536)
                    if not more:
                        raise ValueError("closed")
                    data += more
            self.last = await asyncio.wait_for(answer(), 4)
            self.asked = time.monotonic()
            return self.last
        except (OSError, ValueError, asyncio.TimeoutError):
            self.last = None
            return None
        finally:
            if writer:
                writer.close()

    async def serve(self, reader, writer):
        try:
            # Only the initial exchange has a deadline. An active game can run all day.
            if self.pending >= self.MAX_PENDING:
                return
            self.pending += 1
            try:
                join = await asyncio.wait_for(self.talk(reader, writer), 30)
            finally:
                self.pending -= 1
            if join:
                await self.join(reader, writer, *join)
        except (OSError, ValueError, asyncio.TimeoutError, asyncio.IncompleteReadError, struct.error):
            pass
        finally:
            writer.close()

    async def talk(self, reader, writer):
        host = (writer.get_extra_info("peername") or ("?",))[0]
        data = b""

        async def packet():
            """The next whole packet, without taking anything that follows it."""
            nonlocal data
            while True:
                size, at = unpack(data)
                if size is not None:
                    if not 1 <= size <= 4096:
                        raise ValueError("too long")
                    if len(data) >= at + size:
                        whole, data = data[:at + size], data[at + size:]
                        return whole, at
                more = await asyncio.wait_for(reader.read(4096), 15)
                if not more:
                    raise ValueError("closed")
                data += more
        data = await asyncio.wait_for(reader.read(4096), 15)
        if not data:
            return
        if data[0] == 0xFE:  # Very old versions ask in another way. Minecraft answers them itself.
            return (data, 2)
        whole, at = await packet()
        kind, at = unpack(whole, at)
        protocol, at = unpack(whole, at)
        length, at = unpack(whole, at)
        if kind != 0 or protocol is None or length is None or at + length + 2 >= len(whole):
            return
        goal, _ = unpack(whole, at + length + 2)
        if goal is None:
            return
        if goal != 1:
            return (whole + data, goal)
        # A normal list refresh consists of one status request and an optional ping.
        for index in range(2):
            request, at = await packet()
            kind, at = unpack(request, at)
            if kind == 1:  # Measures the delay.
                writer.write(request)
                await writer.drain()
                return
            if kind != 0 or index:
                return
            answer = dict(await self.real(protocol) or dict(version=dict(name="Starting…", protocol=-1), players=dict(max=0, online=0)))
            answer["description"], icon = self.entry(host, protocol)
            if icon:
                answer["favicon"] = icon
            lines = [line for line in self.data["hover"].split("\n") if line.strip()][:12]
            if lines and "players" in answer:
                answer["players"] = dict(answer["players"], sample=[dict(name=line, id=f"00000000-0000-0000-0000-{index:012}") for index, line in enumerate(lines)])
            text = json.dumps(answer, separators=(",", ":"), ensure_ascii=False)
            if len(text) > 32000:
                answer.pop("favicon", None)
                text = json.dumps(answer, separators=(",", ":"), ensure_ascii=False)
            writer.write(text_packet(text))
            await writer.drain()

    async def join(self, reader, writer, first, goal=2):
        """Pass a player on to Minecraft."""
        try:
            inner_reader, inner_writer = await asyncio.wait_for(asyncio.open_connection("127.0.0.1", self.inner), 5)
        except (OSError, asyncio.TimeoutError):
            if goal in (2, 3):
                writer.write(text_packet(json.dumps(dict(text="The server is still starting. Try again in a minute."))))
                await writer.drain()
            return
        inner_writer.write(first)

        async def pour(source, target):
            try:
                while True:
                    data = await source.read(65536)
                    if not data:
                        break
                    target.write(data)
                    await target.drain()
            except OSError:
                pass
            finally:
                target.close()
        await asyncio.gather(pour(reader, inner_writer), pour(inner_reader, writer))

    def listener(self):
        """Prefer a dual-stack socket. Some computers have IPv6 turned off."""
        option = socket.SO_REUSEADDR if sys.platform == "darwin" else socket.SO_EXCLUSIVEADDRUSE
        for family, address in ((socket.AF_INET6, "::"), (socket.AF_INET, "0.0.0.0")):
            door = None
            try:
                door = socket.socket(family, socket.SOCK_STREAM)
                if family == socket.AF_INET6:
                    door.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
                door.setsockopt(socket.SOL_SOCKET, option, 1)
                door.bind((address, self.port))
                return door
            except OSError:
                if door is not None:
                    door.close()
                if family == socket.AF_INET:
                    raise

    async def wait_for_console(self):
        """On macOS the console owns the write end of the relay's stdin pipe."""
        loop = asyncio.get_running_loop()
        closed = asyncio.Event()

        def readable():
            try:
                if os.read(0, 4096):
                    return
            except BlockingIOError:
                return
            except OSError:
                pass
            closed.set()

        loop.add_reader(0, readable)
        try:
            await closed.wait()
        finally:
            loop.remove_reader(0)

    async def run(self):
        self.refresh()
        door = self.listener()
        try:
            server = await asyncio.start_server(self.serve, sock=door, backlog=128)
        except BaseException:
            door.close()
            raise
        async with server:
            if sys.platform == "darwin":
                # start_server is already accepting connections. Leaving this block closes it.
                try:
                    await self.wait_for_console()
                finally:
                    # Since Python 3.12 closing the server also waits for connected players.
                    server.close()
                    if hasattr(server, "abort_clients"):
                        server.abort_clients()
            else:
                await server.serve_forever()


def main(arguments):
    """--relay <public port> <Minecraft's port> <console folder>"""
    port, inner, folder = int(arguments[0]), int(arguments[1]), arguments[2]
    try:
        asyncio.run(Relay(port, inner, folder).run())
    except OSError:
        sys.exit(3)
