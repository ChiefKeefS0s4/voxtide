"""The Mac side of the launcher's looks: sharp pictures, the window, dropped files, the clock and the layer for flowing pages.

The work is done by a small library in Apple's own language, see mac/native.m. Without it the launcher still runs,
only softer: with Tk's pictures, a normal title bar and pages that change at once.
"""
import ctypes
import json
import sys
import time
import _tkinter
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
NUMBER, WHOLE, TEXT, PLACE = ctypes.c_double, ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p
CALLS = {  # Name: result, arguments
    "vt_knows": (WHOLE, [PLACE]), "vt_start": (None, [PLACE]), "vt_wheel": (WHOLE, [ctypes.POINTER(NUMBER)]), "vt_fine": (NUMBER, [PLACE]),
    "vt_beat": (NUMBER, []), "vt_rest": (None, []), "vt_files": (TEXT, [PLACE, WHOLE]), "vt_pretend": (None, [PLACE, TEXT, WHOLE]),
    "vt_font": (WHOLE, [TEXT]), "vt_calm": (WHOLE, []), "vt_language": (TEXT, []), "vt_day": (TEXT, [NUMBER, TEXT]), "vt_measure": (None, [PLACE, ctypes.POINTER(NUMBER)]),
    "vt_room": (WHOLE, [ctypes.POINTER(NUMBER)]),
}


def load():
    for folder in (Path(getattr(sys, "_MEIPASS", HERE)), HERE.parent / "mac"):
        try:
            library = ctypes.CDLL(str(folder / "libvoxtide.dylib"))
            for name, (result, wants) in CALLS.items():
                call = getattr(library, name)
                call.restype, call.argtypes = result, wants
            return library
        except (OSError, AttributeError):
            pass
    return None


LIB = load()
# Whether this Tk can be taught sharp pictures. That is known before the first window opens.
TK = LIB is not None and bool(LIB.vt_knows(ctypes.CDLL(_tkinter.__file__)._handle))


def do(tk, *words):
    """Work that changes a window or a picture. macOS may answer it at once by drawing or resizing, and then Tk runs
    Python in the middle of it. That only goes well if Tk itself was asked to do the work."""
    try:
        return int(tk.call("voxtide", *words))
    except _tkinter.TclError as problem:
        if "invalid command name" not in str(problem):
            raise
    LIB.vt_start(tk.interpaddr())  # The first call from this window.
    return int(tk.call("voxtide", *words))


def address(data):
    return ctypes.cast(data, PLACE).value


def fine():
    """Dots of the screen per point of Tk. Two on every newer Mac."""
    return 2 if TK and LIB.vt_fine(None) > 1 else 1


def dots(image):
    """The picture as the screen wants it, and whether it is solid."""
    if image.mode == "RGB":
        return image.tobytes("raw", "BGRX"), 1
    return image.convert("RGBA").convert("RGBa").tobytes("raw", "BGRa"), 0


class Picture:
    """A picture for Tk that uses every dot of the screen. Its size is given in dots, Tk sees points."""
    count = 0

    def __init__(self, image, tk, k):
        if not Picture.count:
            LIB.vt_start(tk.interpaddr())
        Picture.count += 1
        self.name, self.tk, self.k, self.size = f"voxtide{Picture.count}", tk, k, image.size
        tk.call("image", "create", "voxtide", self.name)
        self.paste(image)

    def __str__(self):
        return self.name

    def __del__(self):
        try:
            self.tk.call("image", "delete", self.name)
        except Exception:
            pass  # The window went first.

    def paste(self, image):
        data, solid = dots(image)
        self.size = image.size
        do(self.tk, "picture", self.name, address(data), *image.size, self.k, solid)

    def patch(self, image, box):
        """Replace the part at this place."""
        data = dots(image)[0]
        do(self.tk, "patch", self.name, address(data), box[0], box[1], *image.size)

    def width(self):
        return self.size[0]

    def height(self):
        return self.size[1]


# The window

def place_of(window):
    return window.winfo_toplevel().winfo_id()


def dress(window, color):
    """Let the page reach the top edge. macOS draws its three round buttons on it."""
    return TK and bool(do(window.tk, "dress", place_of(window), *(value / 255 for value in color)))


def room():
    """The part of the screen between the menu bar and the Dock: left, top, width and height, or None."""
    found = (NUMBER * 4)()
    return tuple(map(int, found)) if LIB is not None and LIB.vt_room(found) else None


def ask(window, what):
    if TK:
        do(window.tk, "window", place_of(window), what)


def accept_files(window):
    return TK and bool(do(window.tk, "accept", place_of(window)))


def files(window, what):
    """Paths held over the window (0) or dropped since the last call (1)."""
    found = LIB.vt_files(place_of(window), what) if LIB is not None else None
    return json.loads(found.decode("utf-8")) if found else None


def rolled(delta, notch):
    """How far a turn of the wheel goes down, and whether it is smooth already. Touchpads tell the exact way, wheels only count."""
    way = (NUMBER * 1)()
    if LIB is not None and LIB.vt_wheel(way):
        return -way[0], True
    return -delta * notch * .4, False


def front(window):
    if TK:
        do(window.tk, "front")


# Time

def beat():
    """Wait for the next picture of the screen. Returns the time between two of them, or None."""
    seconds = LIB.vt_beat() if LIB is not None else 0
    if not seconds:  # The screen sleeps, or there is no library.
        time.sleep(.008)
    return seconds if .001 < seconds < .05 else None


def rest():
    if LIB is not None:
        LIB.vt_rest()


# The old page on top of the new one

def corner(widget):
    top = widget.winfo_toplevel()
    return widget.winfo_rootx() - top.winfo_rootx(), widget.winfo_rooty() - top.winfo_rooty()


def look(widget, k):
    """The widget as it looks right now, even when another window covers it."""
    width, height = widget.winfo_width(), widget.winfo_height()
    size = round(width * k), round(height * k)
    if not TK or min(size) < 2:
        return None
    room = ctypes.create_string_buffer(size[0] * size[1] * 4)
    if not do(widget.tk, "look", place_of(widget), *corner(widget), width, height, k, address(room), len(room)):
        return None
    return Image.frombuffer("RGB", size, room.raw, "raw", "BGRX", 0, 1)


class Layer:
    """The old view of a widget as a layer inside the window. Clicks reach the new view underneath."""
    EVERY = 3  # So many lines share one corner of the outline.

    def __init__(self, widget):
        self.tk, self.width, self.height = widget.tk, widget.winfo_width(), widget.winfo_height()
        self.k = LIB.vt_fine(place_of(widget)) if TK else 1
        self.number = do(self.tk, "veil", place_of(widget), *corner(widget), self.width, self.height) if TK else 0
        if not self.number:
            raise OSError("macOS did not hand out the picture")
        self.size = round(self.width * self.k), round(self.height * self.k)

    def ready(self, reach):
        pass

    def alpha(self, value):
        do(self.tk, "alpha", self.number, value)

    def follow(self, width, height):
        do(self.tk, "size", self.number, min(width, self.width), min(height, self.height))

    def wave(self, light, reach, left, shift, places, forward):
        """places: where the wave is in every line, in sixteenths of a dot from the left end of its light."""
        places = places[::self.EVERY]
        edge = (NUMBER * len(places))(*(left + place / 16 for place in places))
        do(self.tk, "wave", self.number, address(light), 2 * reach, self.size[1], left, shift, address(edge), len(edge), self.EVERY, int(forward))

    def close(self):
        if self.number:
            number, self.number = self.number, 0
            do(self.tk, "end", number)


# This Mac

def add_font(file):
    return LIB is not None and bool(LIB.vt_font(str(file).encode("utf-8")))


def calm():
    """Whether the person asked macOS for less movement."""
    return LIB is not None and bool(LIB.vt_calm())


def language():
    return json.loads(LIB.vt_language().decode("utf-8"))[0] if LIB is not None else "en"


def day(seconds, code):
    """Date and time the way people write them who speak this language."""
    if LIB is None:
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(seconds))
    return json.loads(LIB.vt_day(seconds, code.encode()).decode("utf-8"))[0]


def measured(window):
    """For tests: how often the window was drawn since the last call, the seconds that took, the longest time, and how many points."""
    out = (NUMBER * 4)()
    LIB.vt_measure(place_of(window), out)
    return list(out)
