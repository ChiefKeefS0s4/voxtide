"""A window without a title bar. The page reaches the top edge, and moving, resizing and snapping still come from Windows.

Windows is only asked for things from inside its own message handler. Calling it from a Tk callback could run
other callbacks in the middle of that one, which Python's Tk cannot do.
"""
import ctypes
import sys
import tkinter as tk
from ctypes import wintypes

import neon

ASK = 0x8000 + 77  # Our own message: 1 to 18 grab that part of the frame, the rest see below.
REDRAW, MINIMIZE, ZOOM = 100, 101, 102
CAPTION, TOP, TOP_LEFT, TOP_RIGHT = 2, 12, 13, 14
WORD = ctypes.c_ssize_t
DROPS = {}  # Handle: paths that wait to be collected
HOVER = {}  # Handle: paths that are held over the window right now
TARGETS = {}  # Handle: everything Windows needs to stay in memory
OPEN = {}  # Handle: (function kept alive, Windows' own function)
HELD = set()  # Handles of windows that someone is moving or resizing right now


class Sizes(ctypes.Structure):
    _fields_ = [("area", wintypes.RECT * 3), ("place", ctypes.c_void_p)]


def handle_of(window):
    return ctypes.windll.user32.GetParent(window.winfo_id())


def undress(window):
    """Take the title bar away."""
    if sys.platform != "win32":
        return
    try:
        user, handle = ctypes.WinDLL("user32"), handle_of(window)
        if handle in OPEN:
            return
        user.GetWindowLongPtrW.restype, user.GetWindowLongPtrW.argtypes = WORD, [wintypes.HWND, ctypes.c_int]
        user.SetWindowLongPtrW.restype, user.SetWindowLongPtrW.argtypes = WORD, [wintypes.HWND, ctypes.c_int, WORD]
        user.CallWindowProcW.restype = WORD
        user.CallWindowProcW.argtypes = [WORD, wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
        usual = user.GetWindowLongPtrW(handle, -4)

        def receive(hwnd, message, first, second):
            if message == 0x83 and first:  # How much of the window belongs to the page?
                area = ctypes.cast(second, ctypes.POINTER(Sizes)).contents.area[0]
                left, top = area.left, area.top
                user.CallWindowProcW(usual, hwnd, message, first, second)
                area.top = top + (area.left - left if user.IsZoomed(hwnd) else 0)
                return 0
            if message == 0x231:
                HELD.add(hwnd)
            elif message == 0x232:
                HELD.discard(hwnd)
            if message == 0x233:  # Files were dropped.
                DROPS.setdefault(hwnd, []).extend(names_of(first))
                ctypes.WinDLL("shell32").DragFinish(ctypes.c_void_p(first))
                return 0
            if message == ASK:
                if first == REDRAW:
                    user.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x37)
                elif first == MINIMIZE:
                    user.ShowWindow(hwnd, 6)
                elif first == ZOOM:
                    user.ShowWindow(hwnd, 9 if user.IsZoomed(hwnd) else 3)
                else:
                    user.ReleaseCapture()
                    user.CallWindowProcW(usual, hwnd, 0xA1, first, second)
                return 0
            return user.CallWindowProcW(usual, hwnd, message, first, second)
        receiver = ctypes.WINFUNCTYPE(WORD, wintypes.HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM)(receive)
        OPEN[handle] = receiver, usual
        user.SetWindowLongPtrW(handle, -4, ctypes.cast(receiver, ctypes.c_void_p).value)
        ask(window, REDRAW)
    except (AttributeError, OSError, tk.TclError):
        pass  # The normal title bar stays.


def names_of(drop):
    """Paths of files that Windows hands over."""
    shell, result = ctypes.WinDLL("shell32"), []
    shell.DragQueryFileW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint]
    for index in range(shell.DragQueryFileW(drop, 0xFFFFFFFF, None, 0)):
        size = shell.DragQueryFileW(drop, index, None, 0) + 1
        text = ctypes.create_unicode_buffer(size)
        shell.DragQueryFileW(drop, index, text, size)
        result.append(text.value)
    return result


class Format(ctypes.Structure):
    _fields_ = [("kind", ctypes.c_ushort), ("device", ctypes.c_void_p), ("aspect", ctypes.c_uint32), ("index", ctypes.c_int32), ("medium", ctypes.c_uint32)]


class Medium(ctypes.Structure):
    _fields_ = [("kind", ctypes.c_uint32), ("handle", ctypes.c_void_p), ("owner", ctypes.c_void_p)]


def held(data):
    """Paths in what Windows drags. Empty for texts, links and the like."""
    table = ctypes.cast(data, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    get = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(Format), ctypes.POINTER(Medium))(table[3])
    medium = Medium()
    if get(data, ctypes.byref(Format(15, None, 1, -1, 1)), ctypes.byref(medium)):
        return []
    try:
        return names_of(medium.handle)
    finally:
        ctypes.WinDLL("ole32").ReleaseStgMedium(ctypes.byref(medium))


def become_target(handle):
    """Tell Windows to report files already while they are held over the window. That is COM's IDropTarget.

    These functions run inside Windows' message handling, so they only take notes. The window reads them later.
    """
    this, number, effect = ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32)
    kinds = [ctypes.WINFUNCTYPE(ctypes.c_long, this, this, ctypes.POINTER(this)), ctypes.WINFUNCTYPE(ctypes.c_ulong, this), ctypes.WINFUNCTYPE(ctypes.c_ulong, this),
             ctypes.WINFUNCTYPE(ctypes.c_long, this, this, number, ctypes.c_int64, effect), ctypes.WINFUNCTYPE(ctypes.c_long, this, number, ctypes.c_int64, effect),
             ctypes.WINFUNCTYPE(ctypes.c_long, this), ctypes.WINFUNCTYPE(ctypes.c_long, this, this, number, ctypes.c_int64, effect)]
    known = (bytes.fromhex("0000000000000000c000000000000046"), bytes.fromhex("2201000000000000c000000000000046"))  # IUnknown, IDropTarget

    def query(me, wanted, out):
        good = ctypes.string_at(wanted, 16) in known
        out[0] = me if good else None
        return 0 if good else -2147467262

    def enter(me, data, keys, point, result):
        try:
            paths = held(data)
        except (OSError, ValueError):
            paths = []
        if paths:
            HOVER[handle] = tuple(paths)
        result[0] = 1 if paths else 0  # Copy, or a stop sign.
        return 0

    def over(me, keys, point, result):
        result[0] = 1 if handle in HOVER else 0
        return 0

    def leave(me):
        HOVER.pop(handle, None)
        return 0

    def drop(me, data, keys, point, result):
        paths = HOVER.pop(handle, ())
        if paths:
            DROPS.setdefault(handle, []).extend(paths)
        result[0] = 1 if paths else 0
        return 0
    calls = [kind(call) for kind, call in zip(kinds, (query, lambda me: 1, lambda me: 1, enter, over, leave, drop))]
    table = (this * 7)(*(ctypes.cast(call, this).value for call in calls))
    thing = (this * 1)(ctypes.addressof(table))
    ole = ctypes.WinDLL("ole32")
    ole.OleInitialize(None)
    if ole.RegisterDragDrop(wintypes.HWND(handle), ctypes.byref(thing)):
        return False
    TARGETS[handle] = calls, table, thing
    return True


def accept_files(window):
    if sys.platform != "win32":
        return
    handle = handle_of(window)
    try:
        good = handle in TARGETS or become_target(handle)
    except (AttributeError, OSError):
        good = False
    if not good:  # Without a preview, dropping still works.
        ctypes.windll.shell32.DragAcceptFiles(wintypes.HWND(handle), True)


def hovering(window):
    """Files held over the window right now, or None."""
    return HOVER.get(handle_of(window)) if HOVER else None


def dropped(window):
    """Files dropped since the last call."""
    return DROPS.pop(handle_of(window), []) if DROPS else []


def ask(window, what):
    handle = handle_of(window)
    if handle in OPEN:
        point = wintypes.POINT()
        ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
        ctypes.windll.user32.PostMessageW(wintypes.HWND(handle), ASK, what, (point.y & 0xFFFF) << 16 | point.x & 0xFFFF)


def grab(event):
    """Move the window with the pointer, or resize it at the very top."""
    root = event.widget.winfo_toplevel()
    top = event.y_root - root.winfo_rooty() < 5 * neon.scale_of(root) and root.state() == "normal"
    ask(root, TOP if top else CAPTION)


def handle(widget):
    """Let a part of the page move the window."""
    widget.bind("<Button-1>", grab)
    widget.bind("<Double-Button-1>", lambda event: ask(widget.winfo_toplevel(), ZOOM))


class Buttons(tk.Canvas, neon.Ticker):
    """Minimise, maximise and close as thin light lines."""

    def __init__(self, master):
        self.s = s = neon.scale_of(master)
        self.step, self.tall = round(44 * s), round(34 * s)
        super().__init__(master, bg=neon.ground(master), width=self.step * 3, height=self.tall, highlightthickness=0, bd=0, cursor="hand2")
        self.over, self.level = None, [0.0, 0.0, 0.0]
        line = dict(fill=neon.TEXT_SOFT, width=max(1, round(1.4 * s)), capstyle="round")
        r, y = 5 * s, self.tall / 2
        middle = [(index + .5) * self.step for index in range(3)]
        cut = 3.5 * s
        self.signs = [[self.create_line(middle[0] - r, y, middle[0] + r, y, **line)],
                      [self.create_line(middle[1] - r, y - r, middle[1] + r - cut, y - r, middle[1] + r, y - r + cut, middle[1] + r, y + r, middle[1] - r + cut, y + r,
                                        middle[1] - r, y + r - cut, middle[1] - r, y - r, **line)],
                      [self.create_line(middle[2] - r, y - r, middle[2] + r, y + r, **line), self.create_line(middle[2] - r, y + r, middle[2] + r, y - r, **line)]]
        self.lights = [self.create_line(x, self.tall - 4 * s, x, self.tall - 4 * s, width=max(2, round(2 * s)), capstyle="round", state="hidden") for x in middle]
        self.middle = middle
        self.bind("<Motion>", lambda event: self.point(min(2, max(0, int(event.x // self.step)))))
        self.bind("<Leave>", lambda event: self.point(None))
        self.bind("<Button-1>", lambda event: "break")
        self.bind("<ButtonRelease-1>", self.release)

    def point(self, index):
        if index != self.over:
            self.over = index
            self.wake()

    def release(self, event):
        if not (0 <= event.x < self.step * 3 and 0 <= event.y < self.tall):
            return
        root, index = self.winfo_toplevel(), int(event.x // self.step)
        if index == 2:
            command = root.protocol("WM_DELETE_WINDOW")
            self.after(1, lambda: self.tk.call(command) if command else root.destroy())
        else:
            ask(root, (MINIMIZE, ZOOM)[index])

    def frame(self, dt):
        moving = False
        for index in range(3):
            goal = 1.0 if index == self.over else 0.0
            self.level[index] += (goal - self.level[index]) * min(1, dt * 14 if neon.MOTION else 1)
            moving = moving or abs(goal - self.level[index]) > .02
            level, color = self.level[index], (neon.VIOLET, neon.CYAN, neon.RED)[index]
            for sign in self.signs[index]:
                self.itemconfigure(sign, fill=neon.mix(neon.TEXT_SOFT, neon.mix(color, "#FFFFFF", .35), level))
            wide = 11 * self.s * level
            self.coords(self.lights[index], self.middle[index] - wide, self.tall - 4 * self.s, self.middle[index] + wide, self.tall - 4 * self.s)
            self.itemconfigure(self.lights[index], fill=color, state="normal" if level > .05 else "hidden")
        return moving


class Bar(tk.Frame):
    """The free space above a page. Drag it to move the window."""

    def __init__(self, master):
        super().__init__(master, bg=neon.BG, height=round(34 * neon.scale_of(master)))
        self.pack_propagate(False)
        Buttons(self).pack(side="right")
        handle(self)
