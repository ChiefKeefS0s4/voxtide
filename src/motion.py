"""Everything that has to do with time: one clock per window, and the old view that lies on top while a new one is drawn.

Windows' normal timers fire about every 16 ms, and never evenly. Movement driven by them stutters on any screen.
Here a thread waits for the screen itself and strikes once per picture. Whatever moves is worked out and drawn within
that one strike, so all parts of a window change together. On a Mac, mac.py brings the clock and the layer.
"""
import ctypes
import gc
import math
import sys
import threading
import time
import tkinter as tk
from collections import deque
from concurrent import futures
from ctypes import wintypes
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw

from system import MAC, WINDOWS
if MAC:
    import mac

QUICKEST = 1 / 150  # Screens that are faster than this get every second or third picture.
AMBIENT = 1 / 66  # For things that drift slowly. On a slow PC the pause gets longer, so they never take much of it.
KEPT = []  # Tcl has to be let go by the thread that made it, so the clocks never hold the last reference.


# The clock

def refresh_time():
    """Seconds between two pictures of the screen."""
    info = (ctypes.c_uint32 * 80)()
    info[0] = 292  # Bytes Windows expects.
    try:
        ticks, rate = ctypes.c_uint64(), ctypes.c_uint64()
        ctypes.windll.kernel32.QueryPerformanceFrequency(ctypes.byref(rate))
        if ctypes.windll.dwmapi.DwmGetCompositionTimingInfo(None, info):
            return None
        ctypes.memmove(ctypes.byref(ticks), ctypes.byref(info, 12), 8)
        seconds = ticks.value / rate.value
    except (AttributeError, OSError, ZeroDivisionError):
        return None
    return seconds if .001 < seconds < .05 else None


# Work in the background gives way to the window ten times faster than Python's usual 5 ms.
sys.setswitchinterval(.0005)


HELPERS = futures.ThreadPoolExecutor(2, "Drawing")


def aside(work, *words):
    """Let a helper draw while the window's own thread goes on. Pillow lets both work at once. Returns the function that hands out the result.

    The work must not touch Tk, wait for other helpers or change anything it did not make itself. Should a helper get stuck
    all the same, the window waits for a moment only and then does the work itself.
    """
    job = HELPERS.submit(work, *words)

    def collect():
        try:
            return job.result(.2)
        except futures.TimeoutError:
            return work(*words)
    return collect


def sweep(root, pause=250):
    """From now on, old objects are only cleared away here, in the window's own thread.

    Python does this in whichever thread happens to make something new. If an old picture of Tk is among it, that thread has to
    wait for the window. When the window was waiting for the same thread, if only for its start, neither ever moved again.
    """
    root = root.winfo_toplevel()._root()  # Once is enough, however many windows belong together.
    if hasattr(root, "swept"):
        return
    root.swept = True
    young, more, full = 2000, 10, [0.0]  # The last is when everything may be looked through again.

    def look():
        fresh, once, twice = gc.get_count()
        begin = time.perf_counter()
        if twice > more and begin > full[0]:
            gc.collect()
            now = time.perf_counter()
            full[0] = now + 200 * (now - begin)  # It takes longer the more there is, so it happens less often then.
        elif once > more:
            gc.collect(1)
        elif fresh > young:
            gc.collect(0)
        root.after(pause, look)
    gc.disable()  # It stays like this when the window closes. A helper that clears away pictures then would wait for the window forever, and keep the program from ending.
    root.after(pause, look)


class Beat:
    """The clock of a window. Widgets join with Ticker.wake() and leave when they stand still."""

    def __init__(self, root):
        self.root, self.tk, self.name = root, root.tk, f"beat{id(self)}"
        self.movers, self.todo = {}, {}  # Mover: when it is due. Widget to draw: nothing, but in order.
        self.striking, self.alive, self.round, self.light = False, True, 0, False
        self.again, self.time, self.screen, self.step = threading.Event(), 0.0, 1 / 60, 1 / 60
        self.costs, self.calm = deque(maxlen=12), AMBIENT
        KEPT.append(self.tk)
        self.tk.createcommand(self.name, self.strike)
        root.bind("<Destroy>", lambda event: event.widget is root and self.stop(), add="+")
        sweep(root)
        self.asked, self.called = 0.0, threading.Event()  # Since when the window has been asked for a picture.
        if WINDOWS:
            threading.Thread(target=self.rouse, args=(root.winfo_id(),), daemon=True, name="Rouse").start()
        self.start()

    def start(self):
        self.round += 1
        threading.Thread(target=self.run, args=(self.round,), daemon=True, name="Beat").start()

    def stop(self):
        self.alive = False
        self.again.set()
        self.called.set()

    def join(self, mover):
        if mover not in self.movers:
            mover._last = None
        self.movers[mover] = 0.0
        self.hurry()

    def paint(self, widget):
        """Draw this widget once at the end of the current strike, however many reasons there are."""
        self.todo[widget] = None
        self.hurry()

    def hurry(self):
        if not self.striking:
            self.again.set()

    def nested(self):
        """A question is about to be asked. Should that happen in the middle of a strike, another thread goes on."""
        if self.striking:
            self.striking = False
            self.start()

    # In the thread

    def flush(self):
        """Wait until the system has put a picture on the screen."""
        if MAC:
            self.screen = mac.beat() or self.screen
            return time.perf_counter()
        before = time.perf_counter()
        try:
            failed = ctypes.windll.dwmapi.DwmFlush()
        except (AttributeError, OSError):
            failed = True
        now = time.perf_counter()
        if failed or now - before < .0002:  # The screen is off or far away.
            time.sleep(.008)
            now = time.perf_counter()
        return now

    def run(self, number):
        last, rest, check = time.perf_counter(), 0.0, 0.0
        while self.alive and number == self.round:
            if rest > .05:
                if MAC and rest > .2:
                    mac.rest()
                self.again.wait(rest)
            now = self.flush()
            step = self.screen if self.light else self.step  # After a strike that drew nothing the next one may follow at once.
            while now - last < (step if self.again.is_set() else max(step, rest)) - self.screen * .5:
                now = self.flush()
            if now > check and WINDOWS:
                check, self.screen = now + 3, refresh_time() or self.screen
            self.time += max(1, round((now - last) / self.screen)) * self.screen
            last = now
            self.again.clear()
            if not self.alive:
                return
            self.asked = time.perf_counter()
            self.called.set()
            try:
                self.tk.willdispatch()
                rest = float(self.tk.call(self.name, self.time))
            except RuntimeError:
                rest = .1
            except (tk.TclError, ValueError):
                return  # The window is gone.
            finally:
                self.asked = 0.0

    def rouse(self, window):
        """Wake a window that sleeps although it has been asked for a picture.

        When another program takes its picture, as some do that share the screen, Windows can swallow the call that should wake
        it. Everything then stands still until the mouse moves. An empty message is enough to go on.
        """
        while self.alive:
            self.called.wait()
            self.called.clear()
            time.sleep(.25)
            while self.alive and self.asked and time.perf_counter() - self.asked > .2:
                user.PostMessageW(HANDLE(window), 0, 0, 0)
                time.sleep(.25)

    # In the window

    def strike(self, now):
        """Work out and draw one picture. Returns the seconds until the next one is needed."""
        if not self.alive:
            return 1.0
        now, begin, number = float(now), time.perf_counter(), self.round
        self.striking = True
        try:
            for mover, due in sorted(self.movers.items(), key=lambda pair: not pair[0].ahead):
                if due <= now + self.screen * .6:
                    self.move(mover, now)
            self.draw()
            self.tk.call("update", "idletasks")
        except tk.TclError:
            pass
        except Exception:
            self.report()
        if number != self.round:
            return 1.0
        self.striking = False
        self.pace(time.perf_counter() - begin)
        if self.todo:
            return 0.0
        return max(0.0, min(self.movers.values(), default=now + 3600) - now)

    def move(self, mover, now):
        pause = None
        try:
            if mover.winfo_exists():
                dt = min(.05, self.step if mover._last is None else now - mover._last)  # Springs would fly apart with longer steps.
                mover._last, self.movers[mover] = now, now
                pause = mover.frame(dt)
        except tk.TclError:
            pass  # It closed in the middle of a movement.
        except Exception:
            self.report()
        if pause is None or pause is False:
            self.movers.pop(mover, None)
        elif pause is not True:
            self.movers[mover] = now + (self.calm if pause is AMBIENT else pause)

    def draw(self):
        while self.todo:
            widget = next(iter(self.todo))
            del self.todo[widget]
            try:
                widget.paint()
            except tk.TclError:
                pass
            except Exception:
                self.report()

    def report(self):
        details = sys.exc_info()
        self.root.after(1, lambda: self.root.report_callback_exception(*details))

    def pace(self, cost):
        """An even rhythm that this PC can keep up looks smoother than a fast one that trips."""
        self.light = cost < .0008
        if self.light:
            return
        self.costs.append(cost)
        usual = sorted(self.costs)[len(self.costs) * 2 // 3] * 1.3
        self.calm = min(.05, max(AMBIENT, usual * 1.9))
        wanted = lambda ease: max(1, math.ceil(max(QUICKEST, usual * ease) / self.screen - .15)) * self.screen
        if wanted(1) > self.step + .0004 or wanted(1.25) < self.step - .0004:
            self.step = wanted(1)


def beat_of(widget):
    root = widget.winfo_toplevel()
    if not hasattr(root, "beat"):
        root.beat = Beat(root)
    return root.beat


class Ticker:
    """Mixin: once awake, frame(dt) is called with every picture. It returns True to go on, seconds to pause, or False when it is done."""
    _last = None
    ahead = False  # True for those who hand their drawing to aside(). They go first, so it is done by the time the others are.

    def wake(self):
        beat_of(self).join(self)


# Pictures of the window

class Head(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("width", wintypes.LONG), ("height", wintypes.LONG), ("planes", wintypes.WORD), ("bits", wintypes.WORD), ("rest", wintypes.DWORD * 6)]


class Blend(ctypes.Structure):
    _fields_ = [("op", ctypes.c_byte), ("flags", ctypes.c_byte), ("alpha", ctypes.c_ubyte), ("format", ctypes.c_byte)]


HANDLE, COPY, OR, BLACK = ctypes.c_void_p, 0x00CC0020, 0x00EE0086, 0x00000042
if WINDOWS:
    user, gdi, blending = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), ctypes.WinDLL("msimg32")
    INT, UINT, DWORD = ctypes.c_int, ctypes.c_uint, wintypes.DWORD
    for call, result, wants in (
            (user.GetParent, HANDLE, [HANDLE]), (user.GetDC, HANDLE, [HANDLE]), (user.ReleaseDC, INT, [HANDLE, HANDLE]), (user.GetWindow, HANDLE, [HANDLE, UINT]),
            (gdi.CreateCompatibleDC, HANDLE, [HANDLE]), (gdi.SelectObject, HANDLE, [HANDLE, HANDLE]), (gdi.DeleteObject, INT, [HANDLE]), (gdi.DeleteDC, INT, [HANDLE]),
            (gdi.CreateDIBSection, HANDLE, [HANDLE, HANDLE, UINT, HANDLE, HANDLE, DWORD]), (gdi.PatBlt, INT, [HANDLE, INT, INT, INT, INT, DWORD]),
            (gdi.BitBlt, INT, [HANDLE, INT, INT, INT, INT, HANDLE, INT, INT, DWORD]), (gdi.GdiFlush, INT, []),
            (gdi.GetStockObject, HANDLE, [INT]), (gdi.Polygon, INT, [HANDLE, HANDLE, INT]), (blending.AlphaBlend, INT, [HANDLE, INT, INT, INT, INT, HANDLE, INT, INT, INT, INT, Blend]),
            (user.CreateWindowExW, HANDLE, [DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, DWORD, INT, INT, INT, INT, HANDLE, HANDLE, HANDLE, HANDLE]), (user.DestroyWindow, INT, [HANDLE]),
            (user.SetWindowPos, INT, [HANDLE, HANDLE, INT, INT, INT, INT, UINT]), (user.UpdateLayeredWindow, INT, [HANDLE] * 6 + [DWORD, HANDLE, DWORD])):
        call.restype, call.argtypes = result, wants


class Sheet:
    """A picture in Windows' own memory. Copying from one to another costs next to nothing."""

    def __init__(self, width, height):
        self.width, self.height = width, height
        self.canvas, self.pixels = HANDLE(gdi.CreateCompatibleDC(None)), HANDLE()
        self.bitmap = HANDLE(gdi.CreateDIBSection(self.canvas, ctypes.byref(Head(40, width, -height, 1, 32)), 0, ctypes.byref(self.pixels), None, 0))
        if not self.bitmap or not self.pixels:
            gdi.DeleteDC(self.canvas)
            raise OSError("No memory for a picture")
        self.before = HANDLE(gdi.SelectObject(self.canvas, self.bitmap))

    def close(self):
        if self.canvas:
            gdi.SelectObject(self.canvas, self.before)
            gdi.DeleteObject(self.bitmap)
            gdi.DeleteDC(self.canvas)
            self.canvas = None

    def image(self):
        gdi.GdiFlush()
        return Image.frombuffer("RGB", (self.width, self.height), ctypes.string_at(self.pixels, self.width * self.height * 4), "raw", "BGRX", 0, 1)

    def fill(self, data):
        gdi.GdiFlush()
        ctypes.memmove(self.pixels, data, len(data))


STEPS, BENDS = 16, 5


@lru_cache(maxsize=3)
def light(wide, s, colors):
    """One line of the wave's light, ready for every sixteenth of a pixel and for five slopes: violet and wide, pink inside it, cyan in the core."""
    fine, middle = 16, wide * 8
    cyan, pink, violet = colors
    picture, alpha = Image.new("RGB", (wide * fine, 1)), Image.new("L", (wide * fine, 1))
    for color, thick, blur, power in ((violet, 24, 6.5, .62), (pink, 12, 3.6, .75), (pink, 6, 0, 1), (cyan, 3, 0, 1)):
        mask = Image.new("L", (wide * fine, 1))
        ImageDraw.Draw(mask).rectangle([middle - thick * s * fine / 2, 0, middle + thick * s * fine / 2, 0], fill=255)
        if blur:
            soft = [.5 * (math.erf((d + thick * s / 2) / (blur * s * 2 ** .5)) - math.erf((d - thick * s / 2) / (blur * s * 2 ** .5))) for d in ((i + .5 - middle / 4) / 4 for i in range(wide * 4))]
            mask = Image.new("L", (wide * 4, 1))
            mask.putdata([round(255 * power * value) for value in soft])
            mask = mask.resize((wide * fine, 1), Image.BICUBIC)
        picture.paste(color, (0, 0, wide * fine, 1), mask)
        alpha = ImageChops.screen(alpha, mask)

    def cut(box):
        part = alpha.resize((wide, 1), Image.BOX, box)  # No colour may be brighter than the light is strong.
        return Image.merge("RGBA", [ImageChops.darker(band, part) for band in picture.resize((wide, 1), Image.BOX, box).split()] + [part]).tobytes("raw", "BGRA")
    table = []
    for bend in range(BENDS):  # On a slope the line is cut at an angle and looks wider.
        half = wide * fine / 2 / (1 + bend * .045)
        table.append([cut((max(0, middle - half - at), 0, min(wide * fine, middle + half - at), 1)) for at in (step * fine / STEPS / (1 + bend * .045) for step in range(STEPS))])
    return table


def grab(widget):
    """The widget as it looks right now, even when another window covers it."""
    top = widget.winfo_toplevel()
    width, height = widget.winfo_width(), widget.winfo_height()
    if width < 2 or height < 2:
        raise OSError("Nothing to see")
    sheet, handle = Sheet(width, height), HANDLE(top.winfo_id())
    source = HANDLE(user.GetDC(handle))
    good = gdi.BitBlt(sheet.canvas, 0, 0, width, height, source, widget.winfo_rootx() - top.winfo_rootx(), widget.winfo_rooty() - top.winfo_rooty(), COPY)
    user.ReleaseDC(handle, source)
    if not good:
        sheet.close()
        raise OSError("Windows did not hand out the picture")
    return sheet


class Layer:
    """The old view of a widget on a see-through window of its own, right above the launcher's. Clicks go straight through to the new view."""
    k = 1  # Dots of the picture for one of Tk's.

    def __init__(self, widget):
        self.widget, self.window, self.view, self.band = widget, None, None, None
        self.old = grab(widget)
        self.size = self.width, self.height = self.old.width, self.old.height
        try:
            solid = Sheet(self.width, 64)  # Windows leaves its pictures see-through. This makes them solid.
            solid.fill(b"\0\0\0\xff" * self.width * 64)
            for y in range(0, self.height, 64):
                gdi.BitBlt(self.old.canvas, 0, y, self.width, 64, solid.canvas, 0, 0, OR)
            solid.close()
            top = HANDLE(user.GetParent(widget.winfo_toplevel().winfo_id()))
            # Layered, lets clicks through, never becomes active, stays out of the taskbar.
            self.window = HANDLE(user.CreateWindowExW(0x80000 | 0x20 | 0x8000000 | 0x80, "STATIC", None, 0x80000000, 0, 0, 1, 1, top, None, None, None))
            if not self.window:
                raise OSError("Windows did not make the layer")
            self.show(self.old)
            above = user.GetWindow(top, 3)  # What lies above the launcher stays above this too.
            user.SetWindowPos(self.window, HANDLE(above or 0), 0, 0, 0, 0, 0x1 | 0x2 | 0x10 | 0x40 | 0x200)
        except OSError:
            self.close()
            raise

    def show(self, sheet=None, alpha=255):
        blend = ctypes.byref(Blend(0, 0, alpha, 1))
        if sheet is None:
            user.UpdateLayeredWindow(self.window, None, None, None, None, None, 0, blend, 2)
            return
        at, size, start = wintypes.POINT(self.widget.winfo_rootx(), self.widget.winfo_rooty()), wintypes.SIZE(self.width, self.height), wintypes.POINT(0, 0)
        gdi.GdiFlush()
        user.UpdateLayeredWindow(self.window, None, ctypes.byref(at), ctypes.byref(size), sheet.canvas, ctypes.byref(start), 0, blend, 2)

    def alpha(self, value):
        self.show(alpha=round(255 * value))

    def follow(self, width, height):
        """The picture is good up to this width and height, and never larger than the widget."""
        self.width, self.height = min(width, self.old.width, self.widget.winfo_width()), min(height, self.old.height, self.widget.winfo_height())
        self.show(self.old)

    def ready(self, reach):
        """Get the sheets for a wave whose light reaches this far."""
        self.view, self.band = Sheet(self.width, self.height), Sheet(2 * reach, self.height)
        gdi.SelectObject(self.view.canvas, HANDLE(gdi.GetStockObject(4)))  # Black inside,
        gdi.SelectObject(self.view.canvas, HANDLE(gdi.GetStockObject(8)))  # no line around it.

    def wave(self, light, reach, left, shift, places, forward):
        """The old view up to the wave, nothing behind it, and the light on top. places are sixteenths of a pixel from the left end of the light."""
        width, height, right, view, old = self.width, self.height, left + 2 * reach, self.view.canvas, self.old.canvas
        self.band.fill(light)
        a, b = (0, min(width, right)) if forward else (max(0, left), width)
        gdi.BitBlt(view, a, 0, b - a, height, old, a - shift, 0, COPY)
        if forward:
            gdi.PatBlt(view, max(0, right), 0, width, height, BLACK)
        else:
            gdi.PatBlt(view, 0, 0, max(0, left), height, BLACK)
        side = right + 1 if forward else left - 1
        outline = [side, -1] + [value for y in range(0, height, 3) for value in (left + (places[y] >> 4), y)] + [left + (places[-1] >> 4), height + 1, side, height + 1]
        gdi.Polygon(view, (ctypes.c_long * len(outline))(*outline), len(outline) // 2)
        blending.AlphaBlend(view, left, 0, 2 * reach, height, self.band.canvas, 0, 0, 2 * reach, height, Blend(0, 0, 255, 1))
        self.show(self.view)

    def close(self):
        for sheet in (self.old, self.view, self.band):
            if sheet is not None:
                sheet.close()
        self.old = self.view = self.band = None
        if self.window is not None:
            user.DestroyWindow(self.window)
            self.window = None


class Veil(Ticker):
    """The old view on top of the new one.

    The new view is drawn completely underneath before anything moves, so nothing half-drawn ever shows. The old one then
    pours away behind a glowing wave, or fades.
    """
    HOLD = 3  # Pictures to wait, so that everything underneath has arrived.
    hold = 0

    def __init__(self, widget, s, colors):
        self.widget, self.colors, self.done = widget, colors, None
        self.layer = (mac.Layer if MAC else Layer)(widget)
        self.s = s * self.layer.k

    def winfo_toplevel(self):
        return self.widget.winfo_toplevel()

    def winfo_exists(self):
        if self.layer is not None and not self.widget.winfo_exists():
            self.close()
        return self.layer is not None

    def pour(self, way=1, seconds=.52, done=None):
        """Flow away to the left (1) or to the right (-1)."""
        s, (self.width, self.height) = self.s, self.layer.size
        self.way, self.seconds, self.done, self.draw = way, seconds, done, self.wave
        self.swing = 21.8 * s
        self.reach = round(self.swing + 30 * s)  # From the middle of the wave to where its light ends.
        self.layer.ready(self.reach)
        self.lines = light(4 * self.reach, s, self.colors)
        # Two waves run through each other. Time only moves the place where they are read.
        a, b, height = 52 * s, 23 * s, self.height
        self.slow = [(.62 * math.sin(y / a), .62 / a * math.cos(y / a)) for y in range(height + math.ceil(9.5 * a))]
        self.fast = [(.38 * math.sin((y - 13.5 * b) / b), .38 / b * math.cos((y - 13.5 * b) / b)) for y in range(height + math.ceil(13.5 * b) + 1)]
        self.begin()

    def fade(self, seconds=.16, done=None):
        self.seconds, self.done, self.draw = seconds, done, lambda: self.layer.alpha((1 - self.t) ** 1.5)
        self.begin()

    def follow(self, width, height):
        """Stay on a widget whose size changes."""
        self.layer.follow(width, height)

    def begin(self):
        self.t, self.hold, self.seat = 0.0, self.HOLD, (self.widget.winfo_width(), self.widget.winfo_height())
        self.wake()

    def close(self):
        if self.layer is not None:
            self.layer.close()
            self.layer = None

    def finish(self):
        """End now, wherever the movement is."""
        done, self.done = self.done, None
        self.close()
        if done:
            done()

    def frame(self, dt):
        if self.layer is None:
            return False
        if self.hold:
            self.hold -= 1
            return True
        self.t += min(dt, .034) / self.seconds
        widget = self.widget
        if self.t >= 1 or (widget.winfo_width(), widget.winfo_height()) != self.seat or not widget.winfo_viewable():
            self.finish()
            return False
        self.draw()
        return True

    def wave(self):
        width, height, reach, s, t = self.width, self.height, self.reach, self.s, self.t
        done = t * t * (3 - 2 * t)
        forward, way = self.way > 0, (width + 2 * reach) * done
        middle = width + reach - way if forward else way - reach  # It starts and ends outside.
        shift = round(width * .12 * done) * (-1 if forward else 1)  # The old view is dragged along a little.
        # Where the wave is in every line, in sixteenths of a pixel, and how steep it is there.
        swing = self.swing * math.sin(math.pi * min(1, .25 + t))
        slow, fast = round(t * 9 * 52 * s), round((13.5 - 13 * t) * 23 * s)
        pairs = list(zip(self.slow[slow:slow + height], self.fast[fast:fast + height]))
        base, slope = (reach + middle - round(middle)) * STEPS, swing * swing * 11
        places = [int(base + swing * STEPS * (a[0] + b[0])) for a, b in pairs]
        bends = [min(BENDS - 1, int(slope * (a[1] + b[1]) ** 2 + .5)) for a, b in pairs]
        lines, size, start = self.lines, 8 * reach, 2 * reach
        light = b"".join([lines[bend][place & 15][(start - (place >> 4)) * 4:(start - (place >> 4)) * 4 + size] for place, bend in zip(places, bends)])
        self.layer.wave(light, reach, round(middle) - reach, shift, places, forward)

def cover(widget, s, colors):
    """The present view of a widget as a layer on top of it. None where that is not possible, then the view just changes."""
    try:
        if (WINDOWS or MAC) and widget.winfo_viewable() and widget.winfo_width() > 50:
            return Veil(widget, s, colors)
    except (OSError, ValueError, tk.TclError):
        pass
    return None
