"""Voxtide's look: deep black, clear glass that catches the pointer's light, and living scenes behind it.

Animations run only while something moves or the window is in use, and they respect the system's
own setting for less movement. Minecraft keeps the CPU the rest of the time.

Widgets count in Tk's pixels, scaled by `s`. Their pictures count in dots, scaled by `d`. Both are
the same on Windows. On a Mac with a fine screen, Tk counts every second dot, and K is 2.
"""
import ctypes
import json
import math
import os
import random
import re
import sys
import time
import tkinter as tk
import tkinter.font as tkfont
import traceback
from functools import lru_cache
from pathlib import Path

import customtkinter as ctk
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageTk

import lang
import motion
import version
import trust
from lang import t
from motion import MAC, WINDOWS, Ticker

if MAC:
    import mac
K = mac.fine() if MAC else 1  # Dots of a picture for one of Tk's pixels.

# Primary, secondary, accent.
COLORWAYS = {
    "Neon": ("#00F0FF", "#FF2BD6", "#8B5CFF"),
    "Toxic": ("#B8FF1F", "#00FFA8", "#00B7FF"),
    "Inferno": ("#FF8A1F", "#FF2255", "#FFD21F"),
    "Ultraviolet": ("#C05CFF", "#FF4FD0", "#5F74FF"),
    "Deep sea": ("#3FD8FF", "#2F7BFF", "#5CFFDB"),
    "Sakura": ("#FF9BD2", "#FF4F93", "#C9A9FF"),
    "Gold": ("#FFD447", "#FF9A1F", "#FFF3B0"),
    "Ghost": ("#F2F5FF", "#98A2CC", "#6D7DFF"),
}
# What moves behind the glass, how its corners look, how strong the light is and how much colour the black has.
STYLES = {
    "Neon": dict(motif="Liquid", corner="Cut", glow=60, tint=15),
    "Toxic": dict(motif="Bubbles", corner="Cut", glow=70, tint=22),
    "Inferno": dict(motif="Embers", corner="Cut", glow=78, tint=30),
    "Ultraviolet": dict(motif="Aurora", corner="Soft", glow=72, tint=32),
    "Deep sea": dict(motif="Waves", corner="Soft", glow=60, tint=38),
    "Sakura": dict(motif="Petals", corner="Round", glow=58, tint=30),
    "Gold": dict(motif="Facets", corner="Cut", glow=50, tint=26),
    "Ghost": dict(motif="Mist", corner="Soft", glow=42, tint=20),
}
CORNERS = ("Cut", "Soft", "Round")
SAVED = version.HOME / "look.json"
LIME = "#39FF9C"  # Ready
AMBER = "#FFC22E"  # Busy
RED = "#FF3860"  # Stopped by a problem
MONO = "Menlo" if MAC else "Consolas"


def rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, amount):
    amount = min(1, max(0, amount))
    return "#%02X%02X%02X" % tuple(round(x + (y - x) * amount) for x, y in zip(rgb(a), rgb(b)))


def motion_allowed():
    if MAC:
        return not mac.calm()
    enabled = ctypes.c_int(1)
    if WINDOWS:
        ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0)
    return bool(enabled.value)


MOTION = motion_allowed()


def gradient(width, height, *colors):
    """Smooth horizontal gradient. Not to be drawn on, small ones are shared."""
    return (ramp if width * height < 400000 else ramp.__wrapped__)(width, height, colors)


@lru_cache(maxsize=200)
def ramp(width, height, colors):
    strip = Image.new("RGB", (len(colors), 1))
    strip.putdata([rgb(c) for c in colors])
    step = width / max(1, len(colors) - 1)
    wide = strip.resize((max(1, round(width + step)), 1), Image.BILINEAR)
    left = (wide.width - width) // 2
    return wide.crop((left, 0, left + width, 1)).resize((width, height), Image.NEAREST)


@lru_cache(maxsize=12)
def glare(width, height, first, second):
    """The colours of a scene, from top to bottom."""
    return gradient(height, 1, first, second, first).rotate(-90, expand=True).resize((width, height), Image.NEAREST)


@lru_cache(maxsize=64)
def dimmed(power):
    """Table that makes a mask weaker or stronger."""
    return [min(255, v * power) for v in range(256)]


def scale_of(widget):
    try:
        return ctk.ScalingTracker.get_widget_scaling(widget)
    except (KeyError, AttributeError):
        return max(1.0, widget.winfo_fpixels("1i") / 96)


def use(name="Neon", colors=None, style=None):
    """Switch every colour and the character of the shapes. Windows built afterwards show it."""
    global CYAN, MAGENTA, VIOLET, BG, PANEL, CARD, SOFT, FIELD, BORDER, BORDER_BRIGHT, TEXT, TEXT_SOFT, MUTED, INK, SELECT, BUTTONS, LOOK, MOTIF, CORNER, GLOW
    CYAN, MAGENTA, VIOLET = colors or COLORWAYS.get(name) or COLORWAYS["Neon"]
    style = {**STYLES["Neon"], **STYLES.get(name, {}), **(style or {})}
    MOTIF, CORNER, GLOW = style["motif"], style["corner"], style["glow"] / 60
    LOOK = (name, (CYAN, MAGENTA, VIOLET), style)
    tint = lambda base, amount: mix(base, VIOLET, amount)
    deep = lambda base: mix(base, mix(CYAN, MAGENTA, .55), style["tint"] / 100 * .13)
    BG, PANEL, CARD, SOFT, FIELD = deep("#020205"), deep("#040408"), deep("#07070C"), tint(deep("#101018"), .065), deep("#030307")
    BORDER, BORDER_BRIGHT = tint("#1C1C28", .18), tint("#343446", .32)
    TEXT, TEXT_SOFT, MUTED = "#F6F8FF", tint("#CDD1E6", .05), tint("#9298B4", .06)
    INK = "#040408" if sum(a * b for a, b in zip(rgb(CYAN), (.3, .59, .11))) > 95 else "#FFFFFF"
    SELECT = mix(CARD, CYAN, .3)
    tone = lambda color: (color, .15, mix(color, "#FFFFFF", .72), "#FFFFFF")
    # Liquid, how much of it shows at rest, text, text on liquid
    BUTTONS = {"primary": (CYAN, .27, "#FFFFFF", INK), "secondary": (mix(CYAN, VIOLET, .5), .09, TEXT, "#FFFFFF"), "pink": (MAGENTA, .13, TEXT, "#FFFFFF"),
               "accent": tone(MAGENTA), "success": tone(LIME), "warn": tone(AMBER), "danger": tone(RED), "quiet": (VIOLET, 0, TEXT_SOFT, "#FFFFFF")}


def load_look():
    """Colours are shared by setup and every console of this Windows user."""
    try:
        saved = json.loads(SAVED.read_text(encoding="utf-8"))
        own = saved["name"] not in COLORWAYS
        colors = tuple(saved["colors"]) if own else None
        if colors and (len(colors) != 3 or not all(rgb(c) and len(c) == 7 for c in colors)):
            raise ValueError
        style = saved.get("style") if own else None
        if style:
            style = dict(motif=style["motif"] if style["motif"] in MOTIFS else "Liquid", corner=style["corner"] if style["corner"] in CORNERS else "Cut",
                         glow=min(100, max(0, int(style["glow"]))), tint=min(100, max(0, int(style["tint"]))))
        use(saved["name"], colors, style)
        speak(saved.get("language"))
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        use()
        speak()


def fonts_folder():
    return Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / "design/fonts"


def load_fonts():
    """Chakra Petch comes with the launcher and is only visible to it."""
    if MAC:  # There, all weights belong to one family. With just these two, normal text gets the medium one.
        for weight in ("Medium", "Bold"):
            mac.add_font(fonts_folder() / f"ChakraPetch-{weight}.ttf")
    if WINDOWS:
        for file in fonts_folder().glob("*.ttf"):
            ctypes.windll.gdi32.AddFontResourceExW(str(file), 0x10, 0)


def speak(language=None):
    """Switch the language. Chinese and Russian need fonts that have their letters."""
    global HEAD, FONT
    lang.use(language)
    if MAC:
        HEAD, FONT = {"zh": ("PingFang SC",) * 2, "ru": ("Helvetica Neue",) * 2}.get(lang.NOW, ("Chakra Petch",) * 2)
    else:
        HEAD, FONT = {"zh": ("Microsoft YaHei UI",) * 2, "ru": ("Bahnschrift", "Segoe UI")}.get(lang.NOW, ("Chakra Petch", "Chakra Petch Medium"))


def save_look():
    try:
        SAVED.parent.mkdir(parents=True, exist_ok=True)
        SAVED.write_text(json.dumps(dict(name=LOOK[0], colors=LOOK[1], style=LOOK[2], language=lang.NOW)), encoding="utf-8")
    except OSError:
        pass  # The choice still counts for this session.


# What moves behind the glass. Every function draws bright shapes on a small picture, `u` is the width of the side bar on it.

BLOBS = ((.30, .10, .62, .31, .23, 0.0), (.72, .26, .50, .23, .37, 1.7), (.25, .47, .56, .29, .19, 3.1), (.78, .62, .60, .21, .27, 4.4),
         (.32, .80, .66, .25, .33, 5.2), (.68, .95, .58, .33, .21, 2.3))


def scatter(w, h, u, count):
    """The same loose spots every time: column offset, three numbers from 0 to 1."""
    for index in range(round(count * max(1, w / u))):
        a, b, c = (index * .754877 + .13) % 1, (index * .569840 + .37) % 1, (index * .381966 + .71) % 1
        yield a, b, c


def liquid(d, w, h, t, u):
    for column in range(max(1, math.ceil(w / u))):
        for x, y, size, fx, fy, phase in BLOBS:
            phase += column * 2.4
            cx, cy = (column + x + .16 * math.sin(t * fx + phase)) * u, (y + .07 * math.sin(t * fy + phase * 1.6)) * h
            r = size * u * .52 * (1 + .14 * math.sin(t * .7 + phase))
            d.ellipse([cx - r, cy - r * 1.25, cx + r, cy + r * 1.25], fill=255)


def bubbles(d, w, h, t, u):
    for a, b, c in scatter(w, h, u, 15):
        r = u * (.03 + .15 * c * c)
        x, y = a * w + u * .06 * math.sin(t * .6 + b * 9), h + r - (h + 2 * r) * ((b + t * (.012 + .02 * (1 - c))) % 1)
        d.ellipse([x - r, y - r, x + r, y + r], fill=255)


def embers(d, w, h, t, u):
    for x in range(0, int(w + u), max(3, int(u / 3))):
        tall = u * (.35 + .22 * math.sin(x * 1.7 + t * 1.1) + .12 * math.sin(x * .6 - t * 1.9))
        d.polygon([(x - u * .24, h + 2), (x + u * .05 * math.sin(t + x), h - tall), (x + u * .24, h + 2)], fill=255)
    for a, b, c in scatter(w, h, u, 22):
        rise = (b + t * (.03 + .05 * c)) % 1
        r = u * (.012 + .028 * c) * (1.25 - rise)
        x, y = a * w + u * .12 * math.sin(t * .8 + b * 12 + rise * 5), h * (1 - rise)
        d.ellipse([x - r, y - r * 2.4, x + r, y + r * 2.4], fill=255)


def aurora(d, w, h, t, u):
    for column in range(max(1, math.ceil(w / u)) + 1):
        for lane, (x, wide) in enumerate(((.15, .13), (.52, .09), (.86, .16))):
            for y in range(0, h, 3):
                sway = .17 * math.sin(y / h * 5 + t * .32 + column * 1.9 + lane * 2.1) + .06 * math.sin(y / h * 13 - t * .5 + lane)
                left = (column + x + sway) * u
                d.rectangle([left, y, left + wide * u * (.7 + .5 * math.sin(y / h * 4 + lane + t * .2)), y + 3], fill=255)


def waves(d, w, h, t, u):
    for row in range(9):
        y = h * (.10 + .105 * row)
        points = [(x, y + u * .10 * math.sin(x / u * 2.6 + t * (.5 + .04 * row) + row * 1.3) + u * .045 * math.sin(x / u * 6 - t * .8 + row)) for x in range(-4, int(w) + 8, 4)]
        d.line(points, fill=255, width=max(2, round(u * (.03 + .012 * row))))


def petals(d, w, h, t, u):
    for a, b, c in scatter(w, h, u, 13):
        fall, size = (b + t * (.012 + .016 * c)) % 1, u * (.055 + .06 * c)
        x, y, turn = a * w + u * .22 * math.sin(t * .45 + b * 8), -size + (h + 2 * size) * fall, t * (.3 + c * .5) + a * 6
        form = [(0, -1), (.52, -.45), (.5, .3), (.12, .95), (0, .78), (-.12, .95), (-.5, .3), (-.52, -.45)]
        lean = .45 + .55 * abs(math.cos(turn * .8))
        d.polygon([(x + size * (px * lean * math.cos(turn) - py * math.sin(turn)), y + size * (px * lean * math.sin(turn) + py * math.cos(turn))) for px, py in form], fill=255)


def facets(d, w, h, t, u):
    for a, b, c in scatter(w, h, u, 9 * min(1, .3 + h / u / 4)):  # Fewer on small cards.
        size = u * (.12 + .17 * c) * (1 + .06 * math.sin(t * .5 + a * 7))
        x, y, side = a * w, (b + .02 * math.sin(t * .23 + c * 9)) * h, size * .82
        top, waist, tip = y - size * .7, y - size * .22, (x, y + size)
        d.polygon([(x - side * .5, top), (x + side * .5, top), (x + side, waist), tip, (x - side, waist)], fill=255)
        for line in ([(x - side, waist), (x + side, waist)], [(x - side * .36, waist), tip, (x + side * .36, waist), (x, top), (x - side * .36, waist)]):
            d.line(line, fill=40, width=max(1, round(u * .012)))


def mist(d, w, h, t, u):
    for a, b, c in scatter(w, h, u, 6):
        r = u * (.35 + .35 * c)
        x, y = ((a + t * .006 * (1 + c)) % 1.2 - .1) * w, (b + .03 * math.sin(t * .2 + a * 9)) * h
        d.ellipse([x - r * 1.5, y - r * .5, x + r * 1.5, y + r * .5], fill=96)
    for a, b, c in scatter(w, h, u, 20):
        if math.sin(t * .8 + c * 30) > -.5:
            x, y = b * w, c * h
            d.ellipse([x - 1, y - 1, x + 1, y + 1], fill=255)


# Function, blur
MOTIFS = {"Liquid": (liquid, 3.4), "Bubbles": (bubbles, 1.5), "Embers": (embers, 1.5), "Aurora": (aurora, 2.6), "Waves": (waves, 1.5), "Petals": (petals, 1.2),
          "Facets": (facets, .8), "Mist": (mist, 1.6)}
# Soft glow outside a shape, a bright line at its edge, a dim body.
LIGHT = [round(60 * (i / 112) ** 2.2) if i < 112 else 210 if i < 122 else round(max(46, 210 - (i - 122) * 9)) for i in range(256)]


def pushed(low, x, y, power, reach):
    """Shapes make room for the pointer, as if it were a finger in the liquid."""
    box = [max(0, round(x - reach)), max(0, round(y - reach)), min(low.width, round(x + reach)), min(low.height, round(y + reach))]
    if box[2] - box[0] < 4 or box[3] - box[1] < 4 or power < .02:
        return

    def source(px, py):
        far = math.hypot(px - x, py - y) / reach
        near = 1 - .62 * power * max(0, 1 - far) ** 1.5
        return x + (px - x) * near, y + (py - y) * near
    steps, wide, tall, quads = 7, box[2] - box[0], box[3] - box[1], []
    xs, ys = [wide * i // steps for i in range(steps + 1)], [tall * i // steps for i in range(steps + 1)]
    for a, b in zip(xs, xs[1:]):
        for c, d in zip(ys, ys[1:]):
            if b > a and d > c:
                corners = [source(box[0] + px, box[1] + py) for px, py in ((a, c), (a, d), (b, d), (b, c))]
                quads.append(((a, c, b, d), [value for point in corners for value in point]))
    low.paste(low.transform((wide, tall), Image.MESH, quads, Image.BILINEAR), box[:2])


def scene(width, height, clock, first, second, s, power=.62, veil=None, touch=None):
    """The living background of a colorway, in dots. touch is where the pointer is and how strongly it counts."""
    cell = (2 if MOTIF == "Facets" else 4) * K  # Gems need sharp edges, everything else is soft anyway.
    low = Image.new("L", (width // cell + 1, height // cell + 1))
    paint, blur = MOTIFS[MOTIF]
    unit = 212 / cell * s
    paint(ImageDraw.Draw(low), low.width, low.height, clock, unit)
    if touch and touch[2] > .02:
        x, y = touch[0] / cell, touch[1] / cell
        pushed(low, x, y, touch[2], unit * .62)
        if MOTIF in ("Liquid", "Bubbles"):  # A drop of its own that melts into the others.
            r = unit * .13 * touch[2]
            ImageDraw.Draw(low).ellipse([x - r, y - r, x + r, y + r], fill=255)
    low, colors, weaker = low.filter(ImageFilter.GaussianBlur(blur * s / K)), glare(width, height, first, second), dimmed(power * (.45 + .55 * GLOW))
    result = Image.new("RGB", (width, height), BG)

    def part(top, bottom):
        """The colours and the mask for these lines."""
        whole, box = (top, bottom) == (0, height), (0, top, width, bottom)
        field = low.resize((width, bottom - top), Image.BICUBIC, (0, top * low.height / height, low.width, bottom * low.height / height)).point(LIGHT)
        if veil is not None:
            field = ImageChops.multiply(field, veil if whole else veil.crop(box))
        return colors if whole else colors.crop(box), box, field.point(weaker)
    if width * height < 200000:
        result.paste(*part(0, height))
    else:  # Two halves at the same time.
        rest = motion.aside(part, height // 2, height)
        result.paste(*part(0, height // 2))
        result.paste(*rest())
    return result


def sky(widget, width, height, room=0):
    """What lies behind the glass at this place, with some room around it, in dots. All panes of a window look onto the same scene."""
    root = widget.winfo_toplevel()
    size = max(width, root.winfo_width() * K, 300), max(height, root.winfo_height() * K, 200)
    if getattr(root, "sky_key", None) != (size, LOOK):
        root.sky_key, root.sky = (size, LOOK), scene(*size, 31.0, CYAN, MAGENTA, scale_of(root) * K * 1.25, .34)
    x, y = (widget.winfo_rootx() - root.winfo_rootx()) * K, (widget.winfo_rooty() - root.winfo_rooty()) * K
    x, y = min(size[0] - width, max(0, x)), min(size[1] - height, max(0, y))
    return root.sky.crop((x - room, y - room, x + width + room, y + height + room))


load_fonts()
load_look()


def log(error):
    """Keep details of unexpected errors, newest last."""
    try:
        file = SAVED.parent / "problems.txt"
        file.parent.mkdir(parents=True, exist_ok=True)
        old = file.read_text(encoding="utf-8")[-60000:] if file.exists() else ""
        details = "".join(traceback.format_exception(type(error), error, error.__traceback__))
        file.write_text(f"{old}\n{time.strftime('%Y-%m-%d %H:%M:%S')}\n{details}", encoding="utf-8")
    except (OSError, ValueError):
        pass


trust.keep = lambda error: log(error)


def in_use(widget):
    """True while this app has the keyboard focus and the widget is on screen."""
    return bool(widget.tk.call("focus")) and bool(widget.winfo_viewable())


def logo(size, colors=None, tilt=0, halo=False):
    """Voxtide's sign: a block of glass, half full of glowing liquid."""
    first, second, third = colors or (CYAN, MAGENTA, VIOLET)
    k = 4 if size < 200 else 2
    n = size * k
    small = size < 30
    room = (.90 if size < 100 else .80) if halo and not small else 1.0  # Leaves space for the light around it.
    at = lambda x, y: ((.5 + (x - .5) * room) * n, (.5 + (y - .5) * room) * n)
    side, wide = .465, .43
    top, left, right, front = (.5, .5 - side), (.5 - wide, .5 - side / 2), (.5 + wide, .5 - side / 2), (.5, .5)
    low_left, low_right, bottom = (left[0], left[1] + side), (right[0], right[1] + side), (.5, .5 + side)

    def mask(points, soft=0):
        result = Image.new("L", (n, n))
        ImageDraw.Draw(result).polygon([at(x, y) for x, y in points], fill=255)
        if soft:  # Round corners.
            result = result.filter(ImageFilter.GaussianBlur(n * soft)).point([min(255, max(0, (v - 128) * 14 + 128)) for v in range(256)])
        return result

    body = mask([top, right, low_right, bottom, low_left, left], .022)
    light = gradient(n, n, first, first, third, second, second).rotate(-28, Image.BILINEAR, fillcolor=rgb(third))
    result = Image.new("RGBA", (n, n), (0, 0, 0, 0))

    def lay(color, shape, amount=1.0, inside=True):
        nonlocal result
        layer = color.convert("RGBA") if isinstance(color, Image.Image) else Image.new("RGBA", (n, n), color)
        shape = ImageChops.multiply(shape, body) if inside else shape
        layer.putalpha(shape if amount == 1 else shape.point(lambda v: v * amount))
        result = Image.alpha_composite(result, layer)

    def line(points, width):
        shape = Image.new("L", (n, n))
        ImageDraw.Draw(shape).line([at(x, y) for x, y in points], fill=255, width=max(1, round(n * width)), joint="curve")
        return shape

    if halo and not small:
        lay(light, body.filter(ImageFilter.GaussianBlur(n * .055)), .75, inside=False)
    glass = Image.blend(Image.new("RGB", (n, n), "#0A0A18"), light, .42 if small else .20)
    lay(glass, body)
    lay("#FFFFFF", mask([top, right, front, left]), .16 if small else .07)
    if not small:  # The far edges shine through.
        for end in (top, low_left, low_right):
            lay(light, line([front, end], .010), .55)
    # The liquid: its surface from above, then the two sides in front.
    down = .43 * side
    lean = lambda x: -tilt * .13 * (x - .5) / wide
    wave = [(x, .5 - abs(x - .5) / wide * side / 2 + down + lean(x) + (.020 * math.sin((x - .5) * 13 + 1.1 + tilt * 1.6))) for x in [left[0] + (right[0] - left[0]) * i / 40 for i in range(41)]]
    surface = [(top[0], top[1] + down)] + [(right[0], right[1] + down + lean(right[0]))] + wave[::-1] + [(left[0], left[1] + down + lean(left[0]))]
    lay(light, mask(wave + [low_right, bottom, low_left]))
    middle = min(range(41), key=lambda i: abs(wave[i][0] - .5))
    lay("#05050F", mask(wave[middle:] + [low_right, bottom]), .26)
    lay("#FFFFFF", mask(wave[:middle + 1] + [bottom, low_left]), .07)
    lay(gradient(n, n, mix(first, "#FFFFFF", .30), mix(third, "#FFFFFF", .22), mix(second, "#FFFFFF", .16)), mask(surface), .95 if small else .82)
    if not small:
        lay("#FFFFFF", line(wave, .014), .85)
        for x, y, r in ((.30, .70, .030), (.41, .78, .017), (.66, .73, .022)):  # Bubbles
            ring = Image.new("L", (n, n))
            ImageDraw.Draw(ring).ellipse([*at(x - r, y - r), *at(x + r, y + r)], outline=230, width=max(1, round(n * .008)))
            lay("#FFFFFF", ring, .6)
        shine = mask([(left[0] + .055, left[1] + .085), (left[0] + .20, left[1] + .165), (left[0] + .20, left[1] + .33), (left[0] + .055, left[1] + .25)], .012)
        lay("#FFFFFF", ImageChops.multiply(shine, Image.linear_gradient("L").rotate(180).resize((n, n))), .30)
    edge = .020 if small else .017
    near = ImageChops.lighter(line([left, front, right], edge), line([front, bottom], edge))
    rim = ImageChops.subtract(body, body.filter(ImageFilter.GaussianBlur(n * .012)).point(lambda v: max(0, min(255, (v - 232) * 14))))
    if not small:
        lay(mix(first, "#FFFFFF", .5), near.filter(ImageFilter.GaussianBlur(n * .014)), .7)
    lay(gradient(n, n, mix(first, "#FFFFFF", .75), mix(second, "#FFFFFF", .60)), ImageChops.lighter(near, rim), .75 if small else .95)
    return result.resize((size, size), Image.LANCZOS)


def dress_window(window):
    """No title bar. The taskbar keeps the name and the logo."""
    if MAC:
        mac.dress(window, rgb(BG))
        frame.settle(window)
        return
    frame.undress(window)
    try:
        handle = frame.handle_of(window)
        for attribute, color in ((35, BG), (34, mix(BG, VIOLET, .22)), (36, BG)):
            r, g, b = rgb(color)
            value = ctypes.c_int(r | g << 8 | b << 16)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(handle), attribute, ctypes.byref(value), 4)
        dark = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(ctypes.c_void_p(handle), 20, ctypes.byref(dark), 4)
    except (AttributeError, OSError, tk.TclError):
        pass


def setup(root):
    both = lambda **colors: {key: [value, value] for key, value in colors.items()}
    ctk.ThemeManager.theme["CTkScrollbar"].update(both(button_color=mix(SOFT, "#FFFFFF", .10), button_hover_color=CYAN))
    root._iconbitmap_method_called = True  # Otherwise CustomTkinter puts its own blue icon here.
    if MAC:
        frame.menu(root)
    else:  # On a Mac, the app itself brings the icon.
        root.signs = [ImageTk.PhotoImage(logo(size, halo=True)) for size in (256, 64, 48, 32, 24, 16)]
        root.iconphoto(True, *root.signs)

    def mapped(event):
        if event.widget is root:
            dress_window(root)
    if not getattr(root, "dressed", False):
        root.dressed = True
        root.bind("<Map>", mapped, add="+")
    dress_window(root)


def words(parent, text="", size=13, color=None, bold=False, wrap=0, var=None, fit=False, bg=None, raw=False):
    """Text label in the chosen language. `fit` wraps it to the width it is given, `raw` keeps names as they are. Large bold texts become a Title."""
    if bold and size >= 16:
        return Title(parent, text, size, color, wrap, var, fit, bg, raw)
    s = scale_of(parent)
    label = tk.Label(parent, text=text if raw else t(text), bg=bg or ground(parent), fg=color or TEXT, justify="left", anchor="w", wraplength=round(wrap * s),
                     font=(HEAD if bold else FONT, -round(size * s), "bold" if bold else "normal"))
    if var is not None:
        def show(*_):
            if label.winfo_exists():
                label.configure(text=var.get() if raw else t(var.get()))
        trace = var.trace_add("write", show)
        label.bind("<Destroy>", lambda event: var.trace_remove("write", trace))
        show()
    if wrap:
        label.configure(justify="center", anchor="center")
    if fit:
        label.bind("<Configure>", lambda event: label.configure(wraplength=max(60, event.width - 4)))
    return label


FACES = {}


def face(text, size):
    """The heading font as Pillow needs it, with letters for this text."""
    if MAC:  # File, number of the font in it.
        chinese, other = ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2), ("/System/Library/Fonts/HelveticaNeue.ttc", 1)
    else:
        windows = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
        chinese, other = (windows / "msyhbd.ttc", 0), (windows / "segoeuib.ttf", 0)
    high = max(map(ord, text), default=0)
    file, number = chinese if any(0x2E80 <= ord(c) < 0xFB00 or 0xFF00 <= ord(c) < 0xFFF0 for c in text) else other if 0x370 <= high < 0x1E00 or high > 0x2300 \
        else (fonts_folder() / "ChakraPetch-Bold.ttf", 0)
    if (file, size) not in FACES:
        for name, index in ((file, number), other, (fonts_folder() / "ChakraPetch-Bold.ttf", 0)):
            try:
                FACES[file, size] = ImageFont.truetype(str(name), size, index)
                break
            except OSError:
                pass
    return FACES[file, size]


def slash(picture, x, y, wide, tall, s):
    """Slanted mark of light in front of a small heading."""
    k, lean = 3, tall * .28
    form = Image.new("L", (round((wide + lean + 2) * k), round((tall + 2) * k)))
    ImageDraw.Draw(form).polygon([(lean * k, 0), ((lean + wide) * k, 0), (wide * k, tall * k), (0, tall * k)], fill=255)
    form = form.resize((form.width // k, form.height // k), Image.LANCZOS)
    picture.paste(gradient(form.height, form.width, CYAN, MAGENTA).rotate(-90, expand=True).resize(form.size), (round(x), round(y)), form)


def photo(picture):
    """A picture for Tk. It is drawn in dots."""
    return mac.Picture(picture, tk._default_root.tk, K) if MAC and mac.TK else ImageTk.PhotoImage(picture)


def push(parent, text, command, kind="secondary", width=110, height=38):
    return NeonButton(parent, kind, text, command, width, height)


def field(parent, var=None, hint="", size=14, height=40):
    return GlassField(parent, var, hint, size, height)


def rolled(event, notch):
    """How far a turn of the wheel goes down, and whether it is smooth already. `notch` is the way for one click of a wheel."""
    if MAC:
        return mac.rolled(event.delta, notch)
    return -event.delta / 120 * notch, False


class Roll(ctk.CTkScrollableFrame, Ticker):
    """A page that may be longer than the window. It rolls softly, and its bar is only there when it is needed."""

    def __init__(self, parent):
        super().__init__(parent, fg_color=BG)
        self.at, self.goal, self.part, self.direct = 0.0, None, (0.0, 1.0), False
        self._parent_canvas.configure(yscrollcommand=self.moved, yscrollincrement=1)
        self._scrollbar._canvas.update_idletasks = lambda: None  # It would lay out the whole window again with every stroke.

    def moved(self, first, last):
        part, bar = (float(first), float(last)), self._scrollbar
        full = part[0] <= 0 and part[1] >= 1
        if full == bool(bar.winfo_manager()):
            bar.grid_remove() if full else bar.grid()
        if part != self.part:
            self.part = part
            motion.beat_of(self).paint(self)

    def paint(self):
        self._scrollbar.set(*self.part)

    def _mouse_wheel_all(self, event):
        if self.part == (0.0, 1.0) or not self.check_if_master_is_canvas(event.widget):
            return
        canvas = self._parent_canvas
        if self.goal is None:
            self.at = self.goal = canvas.canvasy(0)
        way, self.direct = rolled(event, 96 * scale_of(self))
        self.goal = min(canvas.bbox("all")[3] - canvas.winfo_height(), max(0, self.goal + way))
        self.wake()

    def frame(self, dt):
        canvas = self._parent_canvas
        if self.goal is None or abs(canvas.canvasy(0) - self.at) > 3:  # Somebody took the bar meanwhile.
            self.goal = None
            return False
        self.at += (self.goal - self.at) * (1 - math.exp(-dt * (14 if MOTION and not self.direct else 1000)))
        done = abs(self.goal - self.at) < .6
        if done:
            self.at = self.goal
        canvas.yview_moveto(self.at / max(1, canvas.bbox("all")[3]))
        if done:
            self.goal = None
        return not done


def scroller(parent):
    page = Roll(parent)
    page.pack(fill="both", expand=True)
    return page


class Flow(tk.Frame):
    """Lays its children side by side and starts a new line when the room ends."""

    def __init__(self, master, gap=7, line=6):
        super().__init__(master, bg=ground(master), height=1)
        self.gap, self.line, self.wide = round(gap * scale_of(master)), round(line * scale_of(master)), 0
        self.bind("<Configure>", lambda event: event.width != self.wide and self.lay(event.width))

    def lay(self, wide=None):
        self.wide = wide or self.wide
        if self.wide < 2:
            return
        x = y = tall = 0
        for child in self.winfo_children():
            width, height = child.winfo_reqwidth(), child.winfo_reqheight()
            if x and x + width > self.wide:
                x, y = 0, y + tall + self.line
            child.place(x=x, y=y)
            x, tall = x + width + self.gap, max(tall, height)
        self.configure(height=max(1, y + tall))


# Glass

def ground(widget):
    """Colour behind a widget's children."""
    try:
        return BG if isinstance(widget, tk.Tk) else str(widget["bg"])
    except tk.TclError:
        return BG


def spot(reach):
    """Round soft light, brightest in the middle."""
    if reach not in SPOTS:
        SPOTS[reach] = Image.radial_gradient("L").point([round(255 * (max(0, 180 - v) / 180) ** 1.7) for v in range(256)]).resize((reach * 2, reach * 2), Image.BILINEAR)
    return SPOTS[reach]


SPOTS = {}


def corner(height, s):
    """How much of a corner the current look takes away."""
    return {"Cut": min(14 * s, height * .29), "Soft": min(10 * s, height * .24), "Round": min(22 * s, height * .5)}[CORNER]


def stretched(width, height, room, draw):
    """A shape that is only interesting at its corners. They are drawn, everything between them is pulled apart."""
    room = math.ceil(room)
    wide, tall = min(width, 2 * room + 1), min(height, 2 * room + 1)
    picture = draw(wide, tall)
    if wide < width:
        result = Image.new("L", (width, tall))
        result.paste(picture.crop((0, 0, room, tall)), (0, 0))
        result.paste(picture.crop((room, 0, room + 1, tall)).resize((width - 2 * room, tall), Image.NEAREST), (room, 0))
        result.paste(picture.crop((room + 1, 0, wide, tall)), (width - room, 0))
        picture = result
    if tall < height:
        result = Image.new("L", (width, height))
        result.paste(picture.crop((0, 0, width, room)), (0, 0))
        result.paste(picture.crop((0, room, width, room + 1)).resize((width, height - 2 * room), Image.NEAREST), (0, room))
        result.paste(picture.crop((0, room + 1, width, tall)), (0, height - room))
        picture = result
    return picture


def outline(width, height, inset, size):
    """Mask of the launcher's shape. In the cut look two corners are missing. Shared, so not to be drawn on."""
    return edges(width, height, inset, size, CORNER)


@lru_cache(maxsize=90)
def edges(width, height, inset, size, kind):
    def draw(width, height):
        k, big = 3, Image.new("L", (width * 3, height * 3))
        left, top, right, low, cut = inset * k, inset * k, (width - inset) * k - 1, (height - inset) * k - 1, size * k
        if kind == "Cut":
            ImageDraw.Draw(big).polygon([(left, top), (right - cut, top), (right, top + cut), (right, low), (left + cut, low), (left, low - cut)], fill=255)
        else:
            ImageDraw.Draw(big).rounded_rectangle([left, top, right, low], radius=max(1, cut), fill=255)
        return big.resize((width, height), Image.LANCZOS)
    return stretched(width, height, inset + size + 8, draw)


def glint(width, height, inset, size, s):
    """The light that always sits on two corners of the glass. Shared as well."""
    return corners(width, height, inset, size, s, CORNER)


@lru_cache(maxsize=90)
def corners(width, height, inset, size, s, kind):
    def draw(width, height):
        k, big = 3, Image.new("L", (width * 3, height * 3))
        pen, line = ImageDraw.Draw(big), max(3, round(1.5 * s * k))
        left, top, right, low, cut = (inset + .5) * k, (inset + .5) * k, (width - inset - .5) * k - 1, (height - inset - .5) * k - 1, size * k
        if kind == "Cut":
            pen.line([(right - cut, top), (right, top + cut)], fill=255, width=line)
            pen.line([(left, low - cut), (left + cut, low)], fill=255, width=line)
        else:
            pen.arc([right - 2 * cut, top, right, top + 2 * cut], 290, 340, fill=255, width=line)
            pen.arc([left, low - 2 * cut, left + 2 * cut, low], 110, 160, fill=255, width=line)
        return big.resize((width, height), Image.LANCZOS)
    return stretched(width, height, inset + size + 8 + 2 * s, draw)


class Pane:
    """One sheet of clear glass. What lies behind it shows through, two corners carry a glint, and the edge only lights up where the lamp is."""

    def __init__(self, width, height, behind, fill, inset=0, body=.17, rim=.85, s=1.0, veil=1.0, fade=False, shine=.6, view=None):
        self.size = width, height = max(8, round(width)), max(8, round(height))
        self.body, self.edge, self.reach = body, rim, round(190 * s)
        size = corner(height - 2 * inset, s)
        self.shape = outline(width, height, inset, size)
        self.rim = ImageChops.subtract(self.shape, outline(width, height, inset + 1.4 * s, size - .5 * s))
        self.still = behind.copy() if isinstance(behind, Image.Image) else Image.new("RGB", (width, height), behind)
        self.view, self.depth = view, (view.width - width) // 2 if view is not None else 0
        mask = self.shape if veil >= 1 else self.shape.point(dimmed(veil))
        if fade:
            strip = Image.new("L", (3, 1))
            strip.putdata([255, 120, 40])
            mask = ImageChops.multiply(mask, strip.resize((width, height), Image.BILINEAR))
        light = glint(width, height, inset, size, s).point(dimmed(shine)) if shine else None

        def lay(picture):
            picture.paste(fill, (0, 0, width, height), mask)
            if light:
                picture.paste(gradient(width, height, MAGENTA, VIOLET, CYAN), (0, 0), light)
            return picture
        self.moved = None
        if view is None:
            self.still = lay(self.still)
            return
        through = ImageChops.multiply(self.shape, ImageChops.invert(mask))
        if light:
            through = ImageChops.multiply(through, ImageChops.invert(light))
        self.through = Image.merge("RGB", (through,) * 3)  # How much of the view reaches the eye, and what lies on top of it.
        self.still.paste((0, 0, 0), (0, 0, width, height), self.shape)
        self.above = lay(self.still)
        self.still = self.seen(0, 0)

    def seen(self, x, y):
        """The sheet when it is looked at from the side. x and y run from -1 to 1 and move what lies behind it."""
        if self.view is None:
            return self.still
        x, y = round(x * self.depth), round(y * self.depth)
        if self.moved is None or self.moved[0] != (x, y):
            left, top = self.depth + x, self.depth + y
            behind = self.view.crop((left, top, left + self.size[0], top + self.size[1]))
            self.moved = (x, y), ImageChops.add(ImageChops.multiply(behind, self.through), self.above)
        return self.moved[1]

    def look_at(self, view):
        """Something else lies behind the glass."""
        self.view, self.moved = view, None
        self.still = self.seen(0, 0)

    def lit(self, lamps, power=1.0, picture=None):
        """The sheet with the lamps shining on it."""
        picture = picture or self.still
        if power < .02 or not lamps:
            return picture
        picture = picture.copy()
        self.shine(picture, lamps, power)
        return picture

    def reached(self, lamps):
        """The parts the lamps can change."""
        (width, height), reach = self.size, self.reach
        boxes = [(max(0, round(x) - reach), max(0, round(y) - reach), min(width, round(x) + reach), min(height, round(y) + reach)) for x, y, _ in lamps]
        return [box for box in boxes if box[0] < box[2] and box[1] < box[3]]

    def shine(self, picture, lamps, power, left=0, top=0):
        """Let the lamps shine on a picture that begins at this place of the sheet."""
        reach, light = self.reach, spot(self.reach)
        for x, y, color in lamps:
            x, y = round(x), round(y)
            for box in self.reached([(x, y, color)]):
                part = light.crop((box[0] - x + reach, box[1] - y + reach, box[2] - x + reach, box[3] - y + reach))
                place = (box[0] - left, box[1] - top, box[2] - left, box[3] - top)
                if self.body:
                    picture.paste(color, place, ImageChops.multiply(part, self.shape.crop(box)).point(dimmed(round(self.body * power, 3))))
                picture.paste(mix(color, "#FFFFFF", .3), place, ImageChops.multiply(part, self.rim.crop(box)).point(dimmed(round(self.edge * power, 3))))


class Shown:
    """A picture on a canvas. Tk only hears about the part that changed."""

    def __init__(self, canvas, item):
        self.canvas, self.item, self.photo, self.last = canvas, item, None, None

    def show(self, picture, whole=False):
        if self.last is None or self.last.size != picture.size:
            self.photo = photo(picture)
            self.canvas.itemconfigure(self.item, image=self.photo)
        elif picture is not self.last:
            box = (0, 0, *picture.size) if whole else ImageChops.difference(self.last, picture).getbbox()
            if box and (box[2] - box[0]) * (box[3] - box[1]) > picture.width * picture.height * .6:
                self.photo.paste(picture)
            elif box:
                self.patch(picture.crop(box), box)
        self.last = picture

    def patch(self, part, box):
        """Replace one part of the picture."""
        if hasattr(self.photo, "patch"):
            self.photo.patch(part, box)
            return
        root, (wide, tall) = self.canvas.winfo_toplevel(), part.size
        patch = getattr(root, "patch", None)
        if patch is None or patch.width() < wide or patch.height() < tall:
            patch = root.patch = ImageTk.PhotoImage("RGB", (max(wide, patch.width() if patch else 400), max(tall, patch.height() if patch else 200)))
        patch.paste(part)
        self.canvas.tk.call(self.photo, "copy", patch, "-from", 0, 0, wide, tall, "-to", box[0], box[1], "-compositingrule", "set")


class Steady:
    """Mixin for canvases that move their parts with every picture. Tk only hears about what is different."""

    def turn(self, item, *place, **look):
        known = self.__dict__.setdefault("known", {})
        if place and known.get(item) != place:
            known[item] = place
            self.coords(item, *place)
        for key, value in look.items():
            if known.get((item, key)) != value:
                known[item, key] = value
                self.itemconfigure(item, **{key: value})


class Lamp(Ticker):
    """The pointer as a soft light. A second drop of colour flows after it. One per window."""

    def __init__(self, root):
        self.root, self.sheets, self.state = root, set(), None
        self.a, self.b, self.power, self.moved = [0.0, 0.0], [0.0, 0.0], 0.0, 0.0
        self.winfo_toplevel, self.winfo_exists = root.winfo_toplevel, root.winfo_exists
        for event in ("<Motion>", "<Enter>", "<FocusIn>", "<ButtonRelease>"):
            root.bind(event, lambda event: self.wake(), add="+")
        self.wake()

    def frame(self, dt):
        root = self.root
        busy = in_use(root)
        x, y = root.winfo_pointerxy()
        left, top = root.winfo_rootx(), root.winfo_rooty()
        inside = busy and left <= x < left + root.winfo_width() and top <= y < top + root.winfo_height()
        if inside and self.power < .02:
            self.a, self.b = [x, y], [x, y]
        goal = 1.0 if inside else 0.0
        fast, slow = (1 - math.exp(-dt * 24), 1 - math.exp(-dt * 6)) if MOTION else (1, 1)
        for spot_at, rate in ((self.a, fast), (self.b, slow)):
            for axis, to in enumerate((x, y)) if inside else ():
                spot_at[axis] += (to - spot_at[axis]) * rate
        self.power += (goal - self.power) * (1 - math.exp(-dt * 9) if MOTION else 1)
        if abs(goal - self.power) < .02:
            self.power = goal
        state = (*(round(v) for v in self.a + self.b), round(self.power, 2), CYAN)
        moving, self.state = state != self.state, state
        if moving:
            self.moved = time.perf_counter()
            self.shine()
        return True if moving else .05 if busy else .3

    def shine(self):
        now, clock = time.perf_counter(), motion.beat_of(self.root)
        for sheet in list(self.sheets):
            try:
                if now > getattr(sheet, "measured", 0):
                    sheet.measured = now + .2 + random.random() * .15  # Not all of them at the same moment.
                    sheet.spot_at = (sheet.winfo_rootx(), sheet.winfo_rooty(), sheet.winfo_width(), sheet.winfo_height()) if sheet.winfo_viewable() else None
                place = sheet.spot_at
                near = False
                if place and self.power:
                    reach = 200 * getattr(sheet, "s", 1)
                    near = any(place[0] - reach < p[0] < place[0] + place[2] + reach and place[1] - reach < p[1] < place[1] + place[3] + reach for p in (self.a, self.b))
                if near:
                    sheet.lamps, sheet.power = [((spot_at[0] - place[0]) * K, (spot_at[1] - place[1]) * K, color) for spot_at, color in ((self.b, MAGENTA), (self.a, CYAN))], self.power
                    clock.paint(sheet)
                elif sheet.power:
                    sheet.lamps, sheet.power = (), 0.0
                    if place:
                        clock.paint(sheet)
            except tk.TclError:
                self.sheets.discard(sheet)


class Glass(tk.Canvas):
    """A canvas the lamp shines on. Subclasses draw themselves in paint()."""
    lamps, power, shown, room = (), 0.0, None, None  # room: the size it was given. Like the lamps' places, it is in dots.

    def __init__(self, master, **options):
        super().__init__(master, highlightthickness=0, bd=0, **options)
        root = self.winfo_toplevel()
        if not hasattr(root, "lamp"):
            root.lamp = Lamp(root)
        root.lamp.sheets.add(self)
        self._lamp = root.lamp

    def destroy(self):
        self._lamp.sheets.discard(self)
        super().destroy()

    def paint(self):
        pass

    def later(self):
        """Paint with the next picture, together with everything else that changes."""
        motion.beat_of(self).paint(self)

    def pull(self, reach=120):
        """How far the pointer draws this widget to itself, each way from -1 to 1. It lets go with distance."""
        if not self.power or not self.lamps or not MOTION:
            return 0.0, 0.0
        x, y, _ = self.lamps[-1]
        wide, tall = max(1, self.winfo_width() * K / 2), max(1, self.winfo_height() * K / 2)
        x, y = x - wide, y - tall
        away = math.hypot(max(0, abs(x) - wide), max(0, abs(y) - tall))
        force = self.power * max(0, 1 - away / (reach * getattr(self, "s", 1) * K))
        return max(-1, min(1, x / wide)) * force, max(-1, min(1, y / tall)) * force

    def put(self, item, picture, whole=False):
        if self.shown is None:
            self.shown = Shown(self, item)
        self.shown.show(picture, whole)


@lru_cache(maxsize=200)
def underline(long, tall, foot, s, first, second, ground):
    stroke = gradient(long, tall, first, second, ground)
    glow = Image.new("RGB", (long, foot), ground)
    glow.paste(stroke, (0, (foot - tall) // 2))
    glow = Image.blend(glow.filter(ImageFilter.GaussianBlur(2.5 * s)), glow, .45)
    glow.paste(stroke, (0, (foot - tall) // 2))
    return glow


class Title(Glass):
    """Heading in glowing letters. Big ones stand on a stroke of light, small ones follow a slanted mark. Light runs through the letters under the pointer."""

    def __init__(self, master, text="", size=24, color=None, wrap=0, var=None, fit=False, bg=None, raw=False, limit=0):
        self.s = scale_of(master)
        super().__init__(master, bg=bg or ground(master), width=10, height=10)
        self.size, self.color, self.wrap, self.fit, self.raw, self.limit = size, color, wrap, fit, raw, limit
        self.text, self.drawn = text, None
        self.picture = self.create_image(0, 0, anchor="nw")
        if var is not None:
            self.text = var.get()
            trace = var.trace_add("write", lambda *_: self.winfo_exists() and self.say(var.get()))
            self.bind("<Destroy>", lambda event: var.trace_remove("write", trace))
        if fit:
            self.bind("<Configure>", lambda event: self.render(event.width))
        self.render()

    def say(self, text):
        self.text = text
        self.render(self.winfo_width() if self.fit else 0)

    def configure(self, **options):
        if "text" in options:
            self.say(options.pop("text"))
        if options:
            return super().configure(**options)

    def render(self, given=0):
        text, s, given = self.text if self.raw else t(self.text), self.s * K, given * K
        font = face(text, round(self.size * s))
        plain = self.color or self.wrap
        side = 0 if plain or self.size >= 20 else round(14 * s)
        room = (given if given > 40 * K else 10 ** 6) if self.fit else round((self.wrap or self.limit) * s) or 10 ** 6
        pad = round(3 * s)
        lines = []
        for part in text.split("\n"):
            line = ""
            for word in re.findall(r"\S+\s*", part) if " " in part else [part]:
                if line and font.getlength((line + word).rstrip()) > room - side - 2 * pad:
                    lines.append(line.rstrip())
                    line = ""
                line += word
            lines.append(line.rstrip())
        wide = max(1, round(max(font.getlength(line) for line in lines))) + side + 2 * pad
        up, down = font.getmetrics()
        step = up + down
        foot = round(9 * s) if self.size >= 20 and not plain else 0
        width, height = max(wide, given if self.fit and given > 40 * K else 0), step * len(lines) + foot
        state = (text, width, LOOK)
        if state == self.drawn:
            return
        self.drawn = state
        mask = Image.new("L", (width, height))
        draw = ImageDraw.Draw(mask)
        for index, line in enumerate(lines):
            draw.text(((width - font.getlength(line)) / 2 if self.wrap else side + pad, step * index), line, font=font, fill=255)
        first, last = (self.color, mix(self.color, VIOLET, .5)) if self.color else ("#FFFFFF", mix(CYAN, "#FFFFFF", .38))
        colors = Image.new("RGB", (width, height), last)
        colors.paste(gradient(wide, height, first, first, last), ((width - wide) // 2 if self.wrap else 0, 0))
        picture = Image.new("RGB", (width, height), self["bg"])
        picture.paste(self.color or CYAN, mask=mask.filter(ImageFilter.GaussianBlur(4 * s)).point([v * .38 * min(1.4, GLOW) for v in range(256)]))
        picture.paste(colors, mask=mask)
        if side:
            slash(picture, pad, step * .5 - self.size * .30 * s, 4 * s, self.size * .62 * s, s)
        self.still, self.letters, self.line = picture, mask, (foot, pad, wide)
        self.paint()
        super().configure(height=math.ceil(height / K), **({} if self.fit else dict(width=math.ceil(width / K))))

    still = None

    def paint(self):
        if self.still is None:
            return
        s, picture, (foot, pad, wide) = self.s * K, self.still.copy(), self.line
        width, height = picture.size
        long = min(wide, 74 * s)
        if self.power > .02:
            reach = round(105 * s)
            for x, y, color in self.lamps:
                x, y = round(x), round(y)
                box = (max(0, x - reach), max(0, y - reach), min(width, x + reach), min(height, y + reach))
                if box[0] < box[2] and box[1] < box[3]:
                    part = spot(reach).crop((box[0] - x + reach, box[1] - y + reach, box[2] - x + reach, box[3] - y + reach))
                    picture.paste(mix(color, "#FFFFFF", .12), box, ImageChops.multiply(part, self.letters.crop(box)).point([v * .85 * self.power for v in range(256)]))
            if foot:  # The stroke of light reaches for the pointer.
                away = max(0, abs(self.lamps[-1][1] - height / 2) - height / 2) / (110 * s)
                long += (min(wide, max(long, self.lamps[-1][0] - pad + 26 * s)) - long) * self.power * max(0, 1 - away)
        if foot:
            long, tall = max(4, round(long)), max(2, round(2.4 * s))
            picture.paste(underline(long, tall, foot, s, CYAN, MAGENTA, self["bg"]), (pad, height - foot))
        self.put(self.picture, picture)


class Panel(Glass):
    """Area that holds other widgets. Its colour is what their background has to be."""

    def __init__(self, master, fill=None):
        self.s, self.fill, self.behind, self.pane = scale_of(master), fill or CARD, ground(master), None
        super().__init__(master, bg=self.fill, width=10, height=10)
        self.picture = self.create_image(0, 0, anchor="nw")
        self.bind("<Configure>", self.resized)

    def resized(self, event):
        if event.width > 20 and event.height > 12:
            self.room = event.width * K, event.height * K
            self.later()

    def paint(self):
        if self.room is None:
            return
        if self.pane is None or self.pane.size != self.room:
            self.pane = Pane(*self.room, self.behind, self.fill, body=0, s=self.s * K)
        pane, lamps = self.pane, self.lamps if self.power > .02 else ()
        if self.shown is None or self.lay is not pane:
            self.lay, self.lights = pane, pane.reached(lamps)
            self.put(self.picture, pane.lit(lamps, self.power))
            return
        # A large area. Only the places are drawn that the light touches now or has just left.
        before, self.lights = self.lights, pane.reached(lamps)
        boxes = before + self.lights
        if boxes:
            box = tuple(pick(side) for pick, side in zip((min, min, max, max), zip(*boxes)))
            part = pane.still.crop(box)
            pane.shine(part, lamps, self.power, *box[:2])
            self.shown.patch(part, box)
            self.shown.last = None

    lay, lights = None, ()


def capsule(s, level):
    """Switch filled with liquid. level runs from 0 (off) to 1 (on)."""
    return switch(s, round(level, 3), LOOK[1], CORNER, GLOW)


@lru_cache(maxsize=80)
def switch(s, level, _colors, _corner, _glow):
    k, wide, high = 3, round(66 * s), round(42 * s)
    left, right, top, low = 9 * s * k, 57 * s * k, 10 * s * k, 32 * s * k
    size, half = (wide * k, high * k), (low - top) / 2
    radius = {"Cut": 0, "Soft": 6 * s * k, "Round": half}[CORNER]
    clip = 6.5 * s * k

    def form(draw, a, b, c, d, cut):
        if CORNER == "Cut":
            draw.polygon([(a, b), (c - cut, b), (c, b + cut), (c, d), (a + cut, d), (a, d - cut)], fill=255)
        else:
            draw.rounded_rectangle([a, b, c, d], radius=min(radius, (d - b) / 2), fill=255)
    track, liquid_, knob = (Image.new("L", size) for _ in range(3))
    form(ImageDraw.Draw(track), left, top, right, low, clip)
    x, y = left + half + (right - left - 2 * half) * level, (top + low) / 2
    stretch = 1 + 1.5 * level * (1 - level)
    r = 7.6 * s * k
    if level > .02:
        ImageDraw.Draw(liquid_).rectangle([left, top, max(left + 2 * half, x + half * stretch), low], fill=255)
        liquid_ = ImageChops.multiply(liquid_, track)
    form(ImageDraw.Draw(knob), x - r * stretch, y - r / stretch, x + r * stretch, y + r / stretch, 4 * s * k)
    track, liquid_, knob = (mask.resize((wide, high), Image.LANCZOS) for mask in (track, liquid_, knob))
    strength = min(1, level * 1.6)
    colors = gradient(wide, high, CYAN, mix(CYAN, MAGENTA, .55), MAGENTA)
    halo = liquid_.filter(ImageFilter.GaussianBlur(5 * s)).point(lambda v: min(255, v * .5 * strength * GLOW))
    result = colors.convert("RGBA")
    result.putalpha(halo)
    for fill, mask in ((Image.new("RGB", (wide, high), mix(VIOLET, "#FFFFFF", .2)), track.point(lambda v: v * .16)), (colors, liquid_.point(lambda v: v * strength * .85)),
                       (Image.new("RGB", (wide, high), mix(MUTED, "#FFFFFF", level)), knob)):
        layer = fill.convert("RGBA")
        layer.putalpha(mask)
        result = Image.alpha_composite(result, layer)
    return result


def surge(width, height, level, clock):
    """Mask of liquid rising in a shape."""
    mask, amp = Image.new("L", (width, height)), height * .13
    y = height + amp - (height + 2.4 * amp) * level
    points = [(x, y + amp * math.sin(x / height * 1.7 + clock * 7) + amp * .5 * math.sin(x / height * 3.1 - clock * 9)) for x in range(-4, width + 9, 6)]
    ImageDraw.Draw(mask).polygon(points + [(width + 9, height + 9), (-4, height + 9)], fill=255)
    return mask


def chip(width, height, kind, s, off=False, level=0.0, clock=0.0):
    """A button of clear glass on a line of light. Liquid rises in it up to `level`, above 1 it flashes."""
    color, veil, _, _ = BUTTONS[kind]
    width, height, main = round(width), round(height), kind == "primary"
    size = corner(height - 2, s)
    form, result = outline(width, height, 1, size), Image.new("RGBA", (width, height), (0, 0, 0, 0))

    def lay(paint, mask, amount):
        nonlocal result
        layer = Image.new("RGBA", (width, height), paint) if isinstance(paint, str) else paint.convert("RGBA")
        layer.putalpha(mask.point([min(255, v * amount) for v in range(256)]))
        result = Image.alpha_composite(result, layer)
    body = gradient(width, height, color, mix(color, VIOLET if main else MAGENTA, .55 if main else .25))
    if veil:
        lay(body, form, veil * (.35 if off else 1))
    foot = Image.new("L", (width, height))
    foot.paste(form, (0, -max(1, round(1.8 * s))))
    foot = ImageChops.subtract(form, foot)
    lay(gradient(width, height, color, MAGENTA if main else color, mix(color, VIOLET, .5)), foot, (.12 if off else .95 if main else .42) if kind != "quiet" else level * .5)
    if kind != "quiet" and not off:
        lay(mix(color, "#FFFFFF", .3), glint(width, height, 1, size, s), .85 if main else .5)
    if level > .01 and not off:
        lay(body, ImageChops.multiply(surge(width, height, min(1, level), clock), form), .95 if main else .45)
        if level > 1:
            lay("#FFFFFF", form, (level - 1) * .6)
    return result


class NeonButton(Glass, Ticker):
    """Clear glass on a line of light. Liquid rises in it on hover and flashes on click."""

    def __init__(self, master, kind="secondary", text="", command=None, width=110, height=38, state="normal", font=None, **_):
        self.s = s = scale_of(master)
        super().__init__(master, bg=ground(master), width=10, height=round(height * s), takefocus=1, cursor="hand2")
        self._level = self._goal = self._clock = 0.0
        self._kind, self._command, self._state, self.text, self.least, self.pane = kind, command, state, text, width * s, None
        self.font = tkfont.Font(self, (HEAD, -round((abs(font[1]) if font else 13) * s), "bold"))
        self.picture = self.create_image(0, 0, anchor="nw")
        self.label = self.create_text(0, 0, font=self.font)
        self.fit()
        for event, function in (("<Configure>", self.resized), ("<Enter>", self._on_enter), ("<Leave>", self._on_leave), ("<Button-1>", self._clicked),
                                ("<Return>", self._clicked), ("<space>", self._clicked), ("<FocusIn>", self._on_enter), ("<FocusOut>", self._on_leave)):
            tk.Canvas.bind(self, event, function)

    def fit(self):
        words = t(self.text)
        self.itemconfigure(self.label, text=words)
        tk.Canvas.configure(self, width=round(max(self.least, self.font.measure(words) + 34 * self.s)))

    def configure(self, **options):
        if "state" in options:
            self._state = options.pop("state")
            tk.Canvas.configure(self, cursor="hand2" if self._state != "disabled" else "arrow")
            self.pane = None
        if "text" in options:
            self.text = options.pop("text")
            self.fit()
        if "command" in options:
            self._command = options.pop("command")
        if "width" in options:
            self.least = options.pop("width") * self.s
            self.fit()
        if options:
            return tk.Canvas.configure(self, **options)
        self.paint()

    def cget(self, name):
        return {"state": self._state, "text": self.text}[name] if name in ("state", "text") else super().cget(name)

    def restyle(self, kind):
        self._kind, self.pane = kind, None
        self.paint()

    def resized(self, event):
        self.pane = None
        self.coords(self.label, event.width / 2, event.height / 2)
        self.later()

    def _on_enter(self, _event=None):
        self._goal = 1.0 if self._state != "disabled" else 0.0
        self.wake()

    def _on_leave(self, _event=None):
        self._goal = 0.0
        self.wake()

    def _clicked(self, _event=None):
        if self._state != "disabled":
            self._level = 1.8
            self.wake()
            if self._command is not None:
                self._command()

    def frame(self, dt):
        self._clock += dt
        self._level += (self._goal - self._level) * (1 - math.exp(-dt * (9 if MOTION else 1000)))
        moving = abs(self._goal - self._level) > .01
        if not moving:
            self._level = self._goal
        self.later()
        return moving

    def paint(self):
        width, height, s, d = self.winfo_width(), self.winfo_height(), self.s, self.s * K
        if width < 20 or height < 10:
            return
        _, _, text, hot = BUTTONS[self._kind]
        off, size = self._state == "disabled", (width * K, height * K)
        if self.pane is None:
            self.pane = Pane(*size, self["bg"], self["bg"], inset=1, s=d, body=0 if off else .2, shine=0)
            self.rest = chip(*size, self._kind, d, off)
            self.pane.still.paste(self.rest, (0, 0), self.rest)
        level, picture = min(1, self._level), None
        if self._level > .01 and not off:
            picture = Image.new("RGB", size, self["bg"])
            full = chip(*size, self._kind, d, level=self._level, clock=self._clock)
            picture.paste(full, (0, 0), full)
        self.put(self.picture, self.pane.lit(self.lamps, 0 if off else self.power, picture))
        self.itemconfigure(self.label, fill=mix(MUTED, BG, .45) if off else mix(text, hot, level))
        x, y = (0, 0) if off else self.pull(70)
        self.coords(self.label, width / 2 + x * min(6 * s, width * .05), height / 2 + y * 3.5 * s)


class GlassField(Glass, Ticker):
    """Text field on a line of light that brightens while you type."""

    def __init__(self, master, var=None, hint="", size=14, height=40, secret=False):
        self.s = s = scale_of(master)
        super().__init__(master, bg=ground(master), width=10, height=round(height * s))
        self.fill = mix(self["bg"], SOFT, .42)
        self.var = var or tk.StringVar(self)
        self.level = self.goal = 0.0
        self.pane = None
        self.picture = self.create_image(0, 0, anchor="nw")
        self.entry = tk.Entry(self, textvariable=self.var, bg=self.fill, fg=TEXT, insertbackground=CYAN, insertwidth=max(2, round(2 * s)), relief="flat", bd=0,
                              highlightthickness=0, font=(FONT, -round(size * s)), selectbackground=SELECT, selectforeground="#FFFFFF", show="•" if secret else "")
        self.window = self.create_window(18 * s, height * s / 2, window=self.entry, anchor="w")
        self.hint = tk.Label(self.entry, text=t(hint), bg=self.fill, fg=MUTED, font=(FONT, -round(size * s)), bd=0, padx=0, pady=0, cursor="xterm")
        self.hint.bind("<Button-1>", lambda event: self.entry.focus_set())
        self.trace = self.var.trace_add("write", lambda *_: self.show_hint())
        tk.Canvas.bind(self, "<Configure>", self.resized)
        tk.Canvas.bind(self, "<Button-1>", lambda event: self.entry.focus_set())
        self.entry.bind("<FocusIn>", lambda event: self.glow(1.0), add="+")
        self.entry.bind("<FocusOut>", lambda event: self.glow(0.0), add="+")
        self.show_hint()

    def destroy(self):
        try:
            self.var.trace_remove("write", self.trace)
        except tk.TclError:
            pass
        super().destroy()

    def show_hint(self):
        if not self.entry.winfo_exists():
            return
        if self.entry.get() or not self.hint["text"]:
            self.hint.place_forget()
        else:
            self.hint.place(x=round(3 * self.s), rely=.5, anchor="w")

    def glow(self, goal):
        self.goal = goal
        self.wake()

    def resized(self, event):
        if event.width < 40:
            return
        self.pane = Pane(event.width * K, event.height * K, self["bg"], self.fill, inset=1, body=0, s=self.s * K)
        self.colors = gradient(event.width * K, event.height * K, CYAN, VIOLET, MAGENTA)
        foot = Image.new("L", self.pane.size)
        foot.paste(self.pane.shape, (0, -max(1, round(1.8 * self.s * K))))
        self.foot = ImageChops.subtract(self.pane.shape, foot)
        self.pane.still.paste(self.colors, mask=self.foot.point([v * .5 for v in range(256)]))
        self.itemconfigure(self.window, width=round(event.width - 36 * self.s))
        self.coords(self.window, 18 * self.s, event.height / 2)
        self.paint()

    def frame(self, dt):
        self.level += (self.goal - self.level) * (1 - math.exp(-dt * (11 if MOTION else 1000)))
        moving = abs(self.goal - self.level) > .02
        if not moving:
            self.level = self.goal
        self.later()
        return moving

    def paint(self):
        if self.pane is None:
            return
        picture = None
        if self.level > .02:
            picture = self.pane.still.copy()
            picture.paste(self.colors, mask=ImageChops.lighter(self.foot, self.pane.rim.point([v * .45 for v in range(256)])).point([v * self.level for v in range(256)]))
        self.put(self.picture, self.pane.lit(self.lamps, self.power, picture))

    # The calls a Tk entry has.

    def get(self):
        return self.entry.get()

    def insert(self, index, text):
        self.entry.insert(index, text)

    def delete(self, first, last=None):
        self.entry.delete(first, last)

    def bind(self, sequence=None, function=None, add=None):
        return self.entry.bind(sequence, function, add or "+")

    def focus_set(self):
        self.entry.focus_set()


class Picker(Glass, Ticker):
    """One choice out of many. Opens a list in the window."""

    def __init__(self, master, values, command=None, start=None, width=140, height=44):
        self.s = s = scale_of(master)
        super().__init__(master, bg=ground(master), width=round(width * s), height=round(height * s), cursor="hand2", takefocus=1)
        self.values, self.command, self.value = list(values), command, start if start in values else values[0]
        self.level = self.goal = 0.0
        self.pane = self.menu = None
        self.picture = self.create_image(0, 0, anchor="nw")
        self.label = self.create_text(18 * s, height * s / 2, anchor="w", fill=TEXT, font=(FONT, -round(14 * s)), text=t(self.value))
        self.arrow = self.create_line(0, 0, 0, 0, 0, 0, fill=CYAN, width=max(2, round(2 * s)), capstyle="round", joinstyle="round")
        self.configure(width=max(round(width * s), self.bbox(self.label)[2] + round(38 * s)))  # Some languages need more room.
        for event, function in (("<Configure>", self.resized), ("<Enter>", lambda event: self.warm(1)), ("<Leave>", lambda event: self.warm(0)),
                                ("<Button-1>", lambda event: self.toggle()), ("<Return>", lambda event: self.toggle()), ("<space>", lambda event: self.toggle())):
            self.bind(event, function)

    def get(self):
        return self.value

    def set(self, value):
        self.value = value
        self.itemconfigure(self.label, text=t(value))

    def warm(self, goal):
        self.goal = goal
        self.wake()

    def resized(self, event):
        self.pane = Pane(event.width * K, event.height * K, self["bg"], mix(CYAN, VIOLET, .5), inset=1, s=self.s * K, veil=.09)
        self.paint()

    def frame(self, dt):
        goal = 1.0 if self.menu else self.goal
        self.level += (goal - self.level) * (1 - math.exp(-dt * (11 if MOTION else 1000)))
        self.later()
        return abs(goal - self.level) > .02

    def paint(self):
        if self.pane is None:
            return
        s, (width, height) = self.s, (side / K for side in self.pane.size)
        self.put(self.picture, self.pane.lit(self.lamps, self.power))
        lean, dip = self.pull(80)
        self.coords(self.label, 18 * s + lean * 4 * s, height / 2 + dip * 2 * s)
        x, y, drop = width - 22 * s + lean * 5 * s, height / 2 + dip * 3 * s, (3 + 2 * self.level) * s
        self.coords(self.arrow, x - 5 * s, y - drop / 2, x, y + drop / 2, x + 5 * s, y - drop / 2)

    def toggle(self):
        self.focus_set()
        if self.menu:
            self.close()
            return
        root, s = self.winfo_toplevel(), self.s
        step = round(38 * s)
        shown = min(len(self.values), 9)
        wide = self.winfo_width()
        y = self.winfo_rooty() - root.winfo_rooty() + self.winfo_height() + round(6 * s)
        self.menu = menu = Choices(root, self.values, self.value, self.chosen, wide, step, shown)
        menu.place(x=self.winfo_rootx() - root.winfo_rootx(), y=min(y, root.winfo_height() - menu.high - 4))
        menu.tk.call("raise", menu._w)
        menu.focus_set()
        menu.bind("<FocusOut>", lambda event: self.after(120, self.close))
        menu.bind("<Escape>", lambda event: self.close())
        self.wake()

    def chosen(self, value):
        self.close()
        if value != self.value:
            self.set(value)
            if self.command:
                self.command(value)

    def close(self):
        if self.menu is not None and self.menu.winfo_exists():
            self.menu.destroy()
        self.menu = None
        if self.winfo_exists():
            self.wake()

    def destroy(self):
        self.close()
        super().destroy()


class Choices(Glass):
    """The open list of a Picker."""

    def __init__(self, root, values, value, done, wide, step, shown):
        self.s, self.values, self.value, self.done, self.step = scale_of(root), values, value, done, step
        self.high = step * shown + round(16 * self.s)
        super().__init__(root, bg=BG, width=wide, height=self.high, cursor="hand2", takefocus=1)
        self.pane, self.turned = Pane(wide * K, self.high * K, BG, mix(BG, SOFT, .8), inset=1, s=self.s * K), 0.0
        self.first, self.fits, self.over = max(0, min(values.index(value) - 2, len(values) - shown)) if value in values else 0, shown, None
        self.picture = self.create_image(0, 0, anchor="nw")
        self.bind("<Motion>", self.move)
        self.bind("<Button-1>", self.press)
        self.bind("<MouseWheel>", self.roll)
        self.bind("<Up>", lambda event: self.step_to(-1))
        self.bind("<Down>", lambda event: self.step_to(1))
        self.bind("<Return>", lambda event: self.over is not None and self.done(self.values[self.over]))
        self.over = values.index(value) if value in values else 0
        self.draw()

    def at(self, y):
        index = self.first + int((y - 8 * self.s) // self.step)
        return min(len(self.values) - 1, max(0, index))

    def move(self, event):
        if self.at(event.y) != self.over:
            self.over = self.at(event.y)
            self.draw()

    def press(self, event):
        self.done(self.values[self.at(event.y)])

    def roll(self, event):
        self.turned += rolled(event, self.step)[0]
        rows = int(self.turned / self.step)
        if rows:
            self.turned -= rows * self.step
            self.scroll(rows)

    def scroll(self, way):
        self.first = min(len(self.values) - self.fits, max(0, self.first + way))
        self.draw()

    def step_to(self, way):
        self.over = min(len(self.values) - 1, max(0, self.over + way))
        self.first = min(self.over, max(self.first, self.over - self.fits + 1))
        self.draw()

    def draw(self):
        self.delete("word")
        for row, value in enumerate(self.values[self.first:self.first + self.fits]):
            index = self.first + row
            self.create_text(20 * self.s, 8 * self.s + (row + .5) * self.step, anchor="w", text=t(value), tags="word", font=(FONT, -round(14 * self.s), "bold" if value == self.value else "normal"),
                             fill=CYAN if index == self.over else TEXT if value == self.value else TEXT_SOFT)
        self.paint()

    def paint(self):
        self.put(self.picture, self.pane.lit(self.lamps, self.power))


def try_menus(root):
    """Open and close every menu there is, for the self-test. Returns how many worked."""
    waiting, good = [root], 0
    while waiting:
        widget = waiting.pop()
        waiting += widget.winfo_children()
        if isinstance(widget, Picker):
            widget.toggle()
            root.update()
            good += bool(widget.menu and widget.menu.find_withtag("word"))
            widget.close()
    return good


# Blurring shapes and then cutting at one brightness makes nearby shapes merge like liquid.
GOO = [min(255, max(0, (i - 118) * 9)) for i in range(256)]


class LiquidNav(Glass, Ticker):
    """Glass tab bar with a droplet that stretches and flows to the chosen tab."""

    def __init__(self, master, values, command=None, variable=None, bg=None, height=46, size=14, start=None, gap=36):
        bg = bg or ground(master)
        self.s = s = scale_of(master)
        self.values, self.command, self.enabled = list(values), command, True
        self.variable = variable or tk.StringVar(value=start or self.values[0])
        self.height = round(height * s)
        self.pad = round(9 * s)  # Room for the glow.
        super().__init__(master, bg=bg, height=self.height, cursor="hand2", takefocus=1)
        font = (HEAD, -round(size * s), "bold")
        self.labels, self.spans, x = [], [], self.pad + round(4 * s)
        self.picture = self.create_image(0, 0, anchor="nw")
        for value in self.values:
            item = self.create_text(0, self.height // 2, text=t(value), font=font, fill=TEXT_SOFT)
            box = self.bbox(item)
            wide = box[2] - box[0] + round(gap * s)
            self.coords(item, x + wide // 2, self.height // 2)
            self.labels.append(item)
            self.spans.append((x, x + wide))
            x += wide
        self.width = x + self.pad + round(4 * s)
        tk.Canvas.configure(self, width=self.width)
        self.pane = Pane(self.width * K, self.height * K, bg, mix(CYAN, VIOLET, .6), inset=round(5 * s * K), s=s * K, veil=.07, shine=.5)
        self.colors = gradient(self.width * K, self.height * K, CYAN, VIOLET, MAGENTA)
        a, b = self.spans[self.index()]
        self.left, self.right, self.drop = [a, 0.0], [b, 0.0], [(a + b) / 2, 0.0]  # Position, speed.
        self.trace = self.variable.trace_add("write", lambda *_: self.wake())
        self.bind("<Button-1>", lambda event: (self.focus_set(), self.pick(self.values[self.at(event.x)])))
        self.bind("<Left>", lambda event: self.pick(self.values[max(0, self.index() - 1)]))
        self.bind("<Right>", lambda event: self.pick(self.values[min(len(self.values) - 1, self.index() + 1)]))
        self.bind("<Destroy>", self.closed)
        self.paint()

    def closed(self, _event):
        try:
            self.variable.trace_remove("write", self.trace)
        except tk.TclError:
            pass

    def index(self):
        value = self.variable.get()
        return self.values.index(value) if value in self.values else 0

    def at(self, x):
        return min(range(len(self.spans)), key=lambda i: abs(sum(self.spans[i]) / 2 - x))

    def pick(self, value):
        if self.enabled and value != self.variable.get():
            self.variable.set(value)
            if self.command:
                self.command(value)

    def configure(self, **kwargs):
        if "state" in kwargs:
            self.enabled = kwargs.pop("state") != "disabled"
            tk.Canvas.configure(self, cursor="hand2" if self.enabled else "arrow")
            self.wake()
        if kwargs:
            return tk.Canvas.configure(self, **kwargs)

    def frame(self, dt):
        a, b = self.spans[self.index()]
        if not MOTION:
            self.left, self.right, self.drop = [a, 0], [b, 0], [(a + b) / 2, 0]
            self.later()
            return False
        rightward = a + b > self.left[0] + self.right[0]
        fast, slow = (430, 31), (150, 19)  # Stiffness, damping. The leading edge pulls the rest along.
        jobs = ((self.left, a, slow if rightward else fast), (self.right, b, fast if rightward else slow),
                (self.drop, (a + b) / 2, (75, 14)))
        for _ in range(4):
            for state, goal, (stiff, damp) in jobs:
                state[1] += ((goal - state[0]) * stiff - state[1] * damp) * dt / 4
                state[0] += state[1] * dt / 4
        moving = any(abs(goal - state[0]) > .3 or abs(state[1]) > 4 for state, goal, _ in jobs)
        self.later()
        return moving

    def paint(self):
        s, h, spans = self.s * K, self.height * K, [(a * K, b * K) for a, b in self.spans]
        left, right = sorted((self.left[0] * K, self.right[0] * K))
        (a, b), drop = spans[self.index()], self.drop[0] * K
        squeeze = min(1, max(.5, ((b - a) / max(1, right - left)) ** .6))
        half = (h / 2 - 8 * s) * squeeze
        mask = Image.new("L", (self.width * K, h))
        draw = ImageDraw.Draw(mask)
        draw.rounded_rectangle([left, h / 2 - half, right, h / 2 + half], radius={"Cut": 3 * s, "Soft": 8 * s, "Round": half}[CORNER], fill=255)
        away = max(0, max(left - drop, drop - right) + 12 * s)
        size = min(9 * s, away * .35)
        if size > 2:
            draw.ellipse([drop - size, h / 2 - size, drop + size, h / 2 + size], fill=255)
        lean, dip = self.pull(40) if self.enabled else (0, 0)
        near = max(abs(lean), abs(dip)) and min(1, self.power * (1 - max(0, abs(self.lamps[-1][1] - h / 2) - h / 2) / (40 * s)))
        if near > .05:  # A drop under the pointer that melts into the big one.
            x, r = min((self.width - self.pad) * K - 9 * s, max(self.pad * K + 9 * s, self.lamps[-1][0])), 8.5 * s * near
            draw.ellipse([x - r * 1.35, h / 2 - r + dip * 4 * s, x + r * 1.35, h / 2 + r + dip * 4 * s], fill=round(150 + 105 * near))
        mask = mask.filter(ImageFilter.GaussianBlur((2.2 if CORNER == "Cut" else 3.2) * s)).point(GOO)
        strength = 1 if self.enabled else .35
        picture = self.pane.lit(self.lamps, self.power).copy()
        picture.paste(self.colors, mask=mask.filter(ImageFilter.GaussianBlur(6 * s)).point(lambda v: v * .6 * strength))
        picture.paste(self.colors, mask=mask if self.enabled else mask.point(lambda v: v * strength))
        shine = ImageChops.subtract(mask, ImageChops.offset(mask, 0, max(1, round(2 * s))))
        picture.paste((255, 255, 255), mask=shine.point(lambda v: v * .6 * strength))
        self.put(self.picture, picture)
        for item, (x1, x2) in zip(self.labels, spans):
            covered = max(0, min(right, x2) - max(left, x1)) / (x2 - x1)
            self.itemconfigure(item, fill=mix(TEXT_SOFT, INK, (covered - .3) * 2.5) if self.enabled else MUTED)
            close = near and near * max(0, 1 - abs(self.lamps[-1][0] - (x1 + x2) / 2) / (x2 - x1))
            x = (x1 + x2) / 2 + (self.lamps[-1][0] - (x1 + x2) / 2) * .09 * close if close else (x1 + x2) / 2
            self.coords(item, x / K, self.height // 2 - 1.6 * self.s * close)


def snapshot(widget):
    """Picture of a widget as the screen shows it, in dots, even when another window covers it. None if unavailable."""
    if MAC:
        return mac.look(widget, K)
    if not WINDOWS:
        return None
    sheet = motion.grab(widget)
    try:
        return sheet.image()
    finally:
        sheet.close()


def veil(widget):
    """The present view of a widget as a layer on top, to pour or fade away. None without animations."""
    return motion.cover(widget, scale_of(widget), (CYAN, MAGENTA, VIOLET)) if MOTION else None


class Stage(tk.Frame):
    """Holds pages and pours one into the next. In quiet moments it lays out the pages that are not open yet, so they are there at once.

    make(name) is called before a page is laid out like that. It can put the widgets on it.
    """

    def __init__(self, master, bg=None, make=None):
        super().__init__(master, bg=bg or BG)
        self.pages, self.current, self.old, self.make = {}, None, None, make
        self.sizes, self.job, self.waited, self.aside, self.inner, self.outer = {}, None, 0, None, [], master
        while self.outer is not None and not isinstance(self.outer, Stage):
            self.outer = self.outer.master
        if self.outer is not None:
            self.outer.inner.append(self)
        self.size, self.kept, self.rest = None, None, None
        self.bind("<Configure>", self.sized)
        self.bind("<Map>", self.sized)

    def add(self, name):
        page = tk.Frame(self, bg=self["bg"])
        self.pages[name] = page
        return page

    def sized(self, event):
        before, self.size = self.size, (self.winfo_width(), self.winfo_height())
        self.soon(30 if self.outer is not None and self.outer.aside else 400)
        if MOTION and before and before != self.size and self.outer is None and self.current and frame.in_hand(self.winfo_toplevel()):
            # Someone drags the edge of the window. A picture takes the place of the page until the hand rests. That follows without delay.
            if self.kept is None:
                if self.old is not None:
                    self.old.finish()
                self.kept = veil(self)
                if self.kept is None:
                    return
                self.pages[self.current].place_forget()
                self.good = before
            self.kept.follow(*self.good)
            if self.rest is not None:
                self.after_cancel(self.rest)
            self.rest = self.after(130, self.fit)

    def fit(self):
        """Lay out the page for the new size, then let the picture fade."""
        self.rest = None
        if self.kept is not None:
            cloud, self.kept = self.kept, None
            self.pages[self.current].place(x=0, y=0, relwidth=1, relheight=1)
            self.sizes[self.current] = self.size
            cloud.fade(.2)

    def soon(self, wait):
        if self.job is not None:
            self.after_cancel(self.job)
        self.job = self.after(wait, self.prepare)

    def prepare(self):
        """Lay out and draw one page beside the window, where nobody sees it. A page that keeps its size needs no work when it is opened."""
        self.job = None
        if self.aside is not None and any(stage.open_page() for stage in self.inner):
            self.soon(60)  # The stage on that page has pages of its own.
            return
        self.put_away()
        size, name = (self.winfo_width(), self.winfo_height()), self.open_page()
        if name is None:
            return
        lamp = getattr(self.winfo_toplevel(), "lamp", None)
        self.waited += 1
        if self.waited < 25 and (self.pouring() or self.grab_current() or (lamp and time.perf_counter() - lamp.moved < .3)):
            self.soon(120)
            return
        self.waited, self.sizes[name], page = 0, size, self.pages[name]
        if self.make:
            self.make(name)
        if page.winfo_children():
            page.place(x=-3 * size[0], y=0, relwidth=1, relheight=1)
            self.aside = name  # It stays there until the next turn, so that it is drawn once.
        self.soon(90)

    def open_page(self):
        """The next page to prepare."""
        size = self.winfo_width(), self.winfo_height()
        return next((name for name in self.pages if name != self.current and self.sizes.get(name) != size), None) if self.winfo_viewable() else None

    def then(self, work):
        """Do this now, or as soon as no page is flowing any more. For results that arrive in the background."""
        if self.winfo_exists():
            if self.pouring():
                self.after(30, lambda: self.then(work))
            else:
                work()

    def pouring(self):
        return self.old is not None or self.outer is not None and self.outer.pouring()

    def put_away(self):
        if self.aside is not None and self.aside != self.current:
            self.pages[self.aside].place_forget()
        self.aside = None

    def show(self, name):
        if name == self.current:
            return
        if self.old is not None:
            self.old.finish()
            self.update_idletasks()
        if self.kept is not None:
            self.fit()
        before, self.current = self.current, name
        self.put_away()
        self.old = veil(self) if before else None
        self.pages[name].place(x=0, y=0, relwidth=1, relheight=1)
        self.sizes[name] = self.winfo_width(), self.winfo_height()
        if before:
            self.pages[before].place_forget()
        if self.old is not None:
            names = list(self.pages)
            self.old.pour(1 if names.index(name) > names.index(before) else -1, done=self.settled)

    def settled(self):
        self.old = None

    def destroy(self):
        for layer in (self.old, self.kept):
            if layer is not None:
                layer.finish()
        if self.outer is not None:
            self.outer.inner.remove(self)
        super().destroy()


def safe_snapshot(widget):
    try:
        return snapshot(widget)
    except (OSError, ValueError, tk.TclError):
        return None  # Switch without the effect.


def repaint(root, build):
    """Rebuild a whole window, with the old version pouring away from the new one."""
    old = veil(root)
    try:
        build()
    except Exception:
        if old is not None:
            old.finish()
        raise
    if old is not None:
        old.pour(1)


ICONS = {}


def icon(name, color, size):
    """Tinted Lucide icon as a Tk picture. `size` is in Tk's pixels."""
    key = (name, color, round(size))
    if key not in ICONS:
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
        with Image.open(base / "design/rendered/icons/light" / f"{name}.png") as source:
            ICONS[key] = photo(tinted(source.convert("RGBA"), color).resize((round(size) * K,) * 2, Image.LANCZOS))
    return ICONS[key]


class LiquidRail(tk.Canvas, Steady, Ticker):
    """Side navigation. Liquid drifts behind it, and a droplet flows to the chosen page."""

    def __init__(self, master, title, subtitle, items, command, width=212, top=150, doors=None):
        self.s = s = scale_of(master)
        self.wide = round(width * s)
        super().__init__(master, bg=BG, highlightthickness=0, bd=0, width=self.wide, cursor="hand2", takefocus=1)
        self.doors = doors or {}  # Names that lead somewhere else and never stay chosen, with what they do.
        self.items, self.command, self.choice = list(items), command, next(name for name, _ in items if name not in self.doors)
        self.head = round(24 * s) if MAC else 0  # The window's three buttons sit above the sign.
        self.step, self.top = round(46 * s), round(top * s) + self.head
        self.clock, self.speed, self.fade, self.due = 0.0, 1.0, 1.0, 0.0
        self.old = self.now = self.goal = (CYAN, MAGENTA)
        self.shown = self.lava = self.drawn = None
        self.picture = self.create_image(0, 0, anchor="nw")
        self.signs = {0: photo(logo(round(46 * s * K)))}
        self.sign = self.create_image(20 * s, self.head + 40 * s, image=self.signs[0], anchor="w")
        self.look = [0.0, 0.0, 0.0, 0.0]  # The sign's way toward the pointer and its speed.
        self.create_text(22 * s, self.head + 88 * s, text=title if len(title) < 30 else title[:28] + "…", anchor="w", fill=TEXT,
                         font=(HEAD, -round((21 if len(title) < 15 else 16) * s), "bold"), width=self.wide - 34 * s)
        self.create_text(22 * s, self.head + 114 * s, text=t(subtitle), anchor="w", fill=TEXT_SOFT, font=(FONT, -round(13 * s)))
        self.labels = []
        for index, (name, symbol) in enumerate(self.items):
            y = self.top + index * self.step + self.step / 2
            image = self.create_image(38 * s, y, image=icon(symbol, TEXT_SOFT, 19 * s))
            text = self.create_text(62 * s, y, text=t(name), anchor="w", fill=TEXT_SOFT, font=(HEAD, -round(15 * s), "bold"))
            self.labels.append((image, text, symbol))
        self.dot = self.create_oval(0, 0, 0, 0, outline="", state="hidden")
        self.halo = self.create_oval(0, 0, 0, 0, state="hidden", width=max(1, round(1.5 * s)))
        self.state_text = self.create_text(0, 0, anchor="w", fill=TEXT, font=(HEAD, -round(14 * s), "bold"))
        self.rest()
        self.lamp = [self.top + self.step / 2, 0.0, 0.0]  # Position, brightness, goal.
        self.lamp_to, self.awake = self.lamp[0], False
        self.bind("<Configure>", self.resized)
        self.bind("<Motion>", self.hover)
        self.bind("<Leave>", lambda event: self.hover(None))
        self.tag_back = self.create_image(74 * s, self.head + 40 * s, anchor="w")
        self.tag_text = self.create_text(86 * s, self.head + 40 * s, anchor="w", font=(HEAD, -round(13 * s), "bold"))
        self.tag, self.tag_hot, self.tag_command, self.tag_photo = [74 * s, 74 * s], False, None, None  # Where it begins and ends.
        self.bind("<Button-1>", self.clicked)
        self.bind("<Double-Button-1>", lambda event: event.y < self.top - 10 * s and frame.ask(self.winfo_toplevel(), frame.ZOOM))
        self.bind("<Up>", lambda event: self.pick_near(-1))
        self.bind("<Down>", lambda event: self.pick_near(1))

    def index(self):
        return next(i for i, item in enumerate(self.items) if item[0] == self.choice)

    def pick_near(self, way):
        names = [name for name, _ in self.items if name not in self.doors]
        self.pick(names[max(0, min(len(names) - 1, names.index(self.choice) + way))])

    def rest(self):
        """The droplet lies still behind the chosen page."""
        y = float(self.top + self.index() * self.step)
        self.a, self.b, self.drop = [y, 0.0], [y + self.step, 0.0], [y + self.step / 2, 0.0]

    def mark(self, text, command, hot=False):
        """A few words beside the sign: the version, or a glowing button when there is a new one."""
        s = self.s
        self.tag_command, self.tag_hot = command, hot
        self.itemconfigure(self.tag_text, text=text, fill="#FFFFFF" if hot else MUTED)
        left, _, right, _ = self.bbox(self.tag_text)
        self.tag[1] = left + (right - left) + 12 * s
        self.tag_photo = photo(chip((right - left + 24 * s) * K, 30 * s * K, "primary", s * K, level=.9)) if hot else None
        self.itemconfigure(self.tag_back, image=self.tag_photo or "")

    def on_tag(self, event):
        return self.tag_command is not None and self.tag[0] <= event.x <= self.tag[1] and abs(event.y - self.head - 40 * self.s) < 18 * self.s

    def clicked(self, event):
        if self.on_tag(event):
            self.tag_command()
        elif event.y > self.top - 10 * self.s:
            self.focus_set()
            self.press(event.y)
        else:
            frame.grab(event)

    def press(self, y):
        row = int((y - self.top) // self.step)
        if 0 <= row < len(self.items):
            if self.items[row][0] in self.doors:
                if self.enabled:
                    self.doors[self.items[row][0]]()
                return
            if self.enabled and self.items[row][0] == self.choice:
                self.command(self.choice)  # Back from a page that is not listed here.
            self.pick(self.items[row][0])

    enabled = True

    def pick(self, name):
        if self.enabled and name != self.choice:
            self.choice = name
            self.awake = True
            self.wake()
            self.command(name)

    def hover(self, event):
        inside = event is not None and self.top <= event.y < self.top + self.step * len(self.items)
        if not self.tag_hot:
            self.itemconfigure(self.tag_text, fill=TEXT if event is not None and self.on_tag(event) else MUTED)
        self.lamp[2] = 1.0 if inside else 0.0
        if inside:
            self.lamp_to = event.y
        self.awake = True
        self.wake()

    def set_state(self, text, colors, speed=1.0):
        text = t(text)
        if text == self.itemcget(self.state_text, "text") and tuple(colors) == self.goal:
            return
        self.itemconfigure(self.state_text, text=text)
        for item in (self.dot, self.halo):
            self.itemconfigure(item, state="normal")
        self.speed = speed
        if tuple(colors) != self.goal:
            self.old, self.goal, self.fade = self.now, tuple(colors), 0.0
        self.wake()

    def resized(self, event):
        if event.height < 50:
            return
        self.high = event.height
        step = round(min(46 * self.s, (self.high - self.top - 50 * self.s) / len(self.items)))  # In a low window the names move closer together.
        if step != self.step:
            self.step = step
            self.rest()
        self.shown = Shown(self, self.picture)
        veil = Image.new("L", (5, 1))
        veil.putdata([255, 235, 190, 120, 0])
        self.veil = veil.resize((self.wide * K, self.high * K), Image.BILINEAR)
        self.coords(self.state_text, 46 * self.s, self.high - 30 * self.s)
        self.flow()
        self.render()
        self.wake()

    def frame(self, dt):
        if self.shown is None:
            return False
        step = self.step
        goal = self.top + self.index() * step
        moving = False
        if not MOTION:
            self.a, self.b, self.drop, self.fade = [goal, 0], [goal + step, 0], [goal + step / 2, 0], 1.0
            self.lamp[0], self.lamp[1] = self.lamp_to, self.lamp[2]
            self.touch = None
            self.flow()
            self.render()
            return False
        down = goal * 2 > self.a[0] + self.b[0] - step
        fast, slow = (400, 30), (140, 18)  # The leading edge pulls the rest along.
        jobs = ((self.a, goal, slow if down else fast), (self.b, goal + step, fast if down else slow), (self.drop, goal + step / 2, (70, 13)))
        for _ in range(4):
            for state, target, (stiff, damp) in jobs:
                state[1] += ((target - state[0]) * stiff - state[1] * damp) * dt / 4
                state[0] += state[1] * dt / 4
        self.lamp[0] += (self.lamp_to - self.lamp[0]) * min(1, dt * 14)
        self.lamp[1] += (self.lamp[2] - self.lamp[1]) * min(1, dt * 12)
        moving = any(abs(target - state[0]) > .3 or abs(state[1]) > 4 for state, target, _ in jobs)
        moving = moving or abs(self.lamp[2] - self.lamp[1]) > .02 or (self.lamp[1] > .02 and abs(self.lamp_to - self.lamp[0]) > .5)
        busy = in_use(self)
        self.touch = self.finger()
        self.follow(dt)
        self.clock += dt * self.speed
        self.due -= dt
        changing = self.fade < 1
        if changing:
            self.fade = min(1, self.fade + dt * 1.8) if busy else 1.0
            self.due = 0
        fresh = self.due <= 0 and (busy or changing or self.lava is None or not self.rested)
        if fresh:
            self.flow()
            self.due = .012
        self.rested = not busy
        moving = moving or bool(self.touch and self.touch[2] > .1 and self.touch[:2] != self.before)
        self.before = self.touch and self.touch[:2]
        self.render(fresh)
        return True if moving else motion.AMBIENT if busy else .35

    rested, touch, before = False, None, None

    def finger(self):
        """The pointer over the liquid: place in dots, and strength. It fades out beside the bar."""
        lamp = getattr(self.winfo_toplevel(), "lamp", None)
        if lamp is None or not lamp.power:
            return None
        x, y = lamp.a[0] - self.winfo_rootx(), lamp.a[1] - self.winfo_rooty()
        return round(x * K), round(y * K), lamp.power * max(0, 1 - max(0, x - self.wide * .8) / (110 * self.s))

    def follow(self, dt):
        """The sign turns to the pointer, wherever it is in the window, and its liquid swings along."""
        lamp, s, look = getattr(self.winfo_toplevel(), "lamp", None), self.s, self.look
        goal = 0.0, 0.0
        if lamp is not None and lamp.power:
            x, y = lamp.a[0] - self.winfo_rootx() - 43 * s, lamp.a[1] - self.winfo_rooty() - self.head - 40 * s
            far = math.hypot(x, y) + 90 * s
            goal = x / far * lamp.power, y / far * lamp.power
        for _ in range(3):
            for axis in (0, 1):
                look[axis + 2] += ((goal[axis] - look[axis]) * 90 - look[axis + 2] * 9) * dt / 3
                look[axis] += look[axis + 2] * dt / 3
        tilt = max(-5, min(5, round(look[0] * 4 + look[2] * .35)))
        if tilt not in self.signs:
            self.signs[tilt] = photo(logo(round(46 * s * K), tilt=tilt / 5))
        self.turn(self.sign, round(20 * s + look[0] * 4 * s, 1), round(self.head + 40 * s + look[1] * 4 * s, 1), image=self.signs[tilt])

    def flow(self):
        """Draw the liquid in the background."""
        self.now = tuple(mix(a, b, self.fade) for a, b in zip(self.old, self.goal))
        self.lava = scene(self.wide * K, self.high * K, self.clock, *self.now, self.s * K, veil=self.veil, touch=self.touch)

    def droplet(self, top, bottom, first, second):
        """The drop behind the chosen page: where it begins, and the layers it is made of, in dots. Drawn anew only when it moves."""
        drop = self.drop[0] * K
        key = round(top, 1), round(bottom, 1), round(drop, 1), first, second
        if self.drawn is None or self.drawn[0] != key:
            s, w = self.s * K, self.wide * K
            squeeze = min(1, max(.62, (self.step * K / max(1, bottom - top)) ** .5))
            left, right = 12 * s, w - 12 * s
            half = (right - left) / 2 * squeeze
            middle, r = left + half, min(11 * s, max(0, max(top - drop, drop - bottom) + 14 * s) * .35)
            y0, y1 = self.span
            y0, y1 = max(y0, round(min(top, drop - r) - 42 * s)), min(y1, round(max(bottom, drop + r) + 42 * s))
            area = (w, max(1, y1 - y0))
            mask = Image.new("L", area)
            draw = ImageDraw.Draw(mask)
            draw.rounded_rectangle([middle - half, top - y0 + 3 * s, middle + half, bottom - y0 - 3 * s], radius={"Cut": 4 * s, "Soft": 10 * s, "Round": 17 * s}[CORNER], fill=255)
            if r > 2:
                draw.ellipse([middle - r, drop - y0 - r, middle + r, drop - y0 + r], fill=255)
            mask = mask.filter(ImageFilter.GaussianBlur((2.4 if CORNER == "Cut" else 3.4) * s)).point(GOO)
            shine = ImageChops.subtract(mask, ImageChops.offset(mask, 0, max(1, round(2 * s)))).point(dimmed(.55))
            colors = gradient(w, self.span[1] - self.span[0], first, mix(first, second, .75)).crop((0, 0, *area))
            self.drawn = key, y0, ((colors, mask.filter(ImageFilter.GaussianBlur(8 * s)).point(dimmed(.55))), (colors, mask), ((255, 255, 255), shine))
        return self.drawn[1:]

    def render(self, fresh=True):
        s, d, w = self.s, self.s * K, self.wide * K
        first, second = self.now
        picture = self.lava.copy()
        top, bottom = sorted((self.a[0], self.b[0]))
        self.span = round(self.top * K - 14 * d), round((self.top + self.step * len(self.items)) * K + 14 * d)
        if self.lamp[1] > .02:
            at = self.lamp[0] * K
            y0, y1 = max(self.span[0], round(at - 52 * d)), min(self.span[1], round(at + 52 * d))
            if y1 > y0:
                glow = Image.new("L", (w, y1 - y0))
                ImageDraw.Draw(glow).ellipse([18 * d, at - y0 - 17 * d, w - 42 * d, at - y0 + 17 * d], fill=round(120 * self.lamp[1]))
                picture.paste(gradient(w, y1 - y0, second, VIOLET), (0, y0), glow.filter(ImageFilter.GaussianBlur(10 * d)))
        y0, layers = self.droplet(top * K, bottom * K, first, second)
        for color, mask in layers:
            picture.paste(color, (0, y0, w, y0 + mask.height), mask)
        self.shown.show(picture, whole=fresh)
        for index, (image, text, symbol) in enumerate(self.labels):
            y = self.top + index * self.step
            covered = max(0, min(bottom, y + self.step) - max(top, y)) / self.step
            # The closer a name is to the pointer, the further it comes out.
            near = round(self.lamp[1] * math.exp(-((self.lamp[0] - y - self.step / 2) / self.step) ** 2 * 1.1), 3) if MOTION else 0
            self.turn(text, (62 + 9 * near) * s, y + self.step / 2, fill=mix(mix(TEXT_SOFT, "#FFFFFF", near), INK, (covered - .3) * 2.5))
            self.turn(image, (38 + 3 * near) * s, y + self.step / 2, image=icon(symbol, INK if covered > .55 else mix(TEXT_SOFT, second, round(near * 4) / 5), (19 + round(near * 5)) * s))
        beat = .5 + .5 * math.sin(self.clock * 3.2)
        r, x, y = 5 * s, 28 * s, self.high - 30 * s
        self.turn(self.dot, x - r, y - r, x + r, y + r, fill=mix(first, "#FFFFFF", .35 * beat))
        r += (2 + 4 * beat) * s
        self.turn(self.halo, x - r, y - r, x + r, y + r, outline=mix(first, BG, .3 + .6 * beat))


class LiquidOrb(tk.Canvas, Steady, Ticker):
    """Glass ball with moving liquid. With a command it is a button."""
    ahead = True

    def __init__(self, master, size=170, bg=None, command=None):
        self.s = scale_of(master)
        self.size = round(size * self.s)
        self.fine = self.size * K  # The same in dots.
        self.ground = bg or BG
        super().__init__(master, width=self.size, height=self.size, bg=self.ground, highlightthickness=0, bd=0)
        self.command, self.clock, self.spin = command, 0.0, 0.0
        self.colors, self.goal = (CYAN, MAGENTA), (CYAN, MAGENTA)
        self.level = self.level_goal = .5
        self.heat = self.heat_goal = 0.0
        self.busy, self.symbol, self.enabled = command is None, "", True
        self.k = (2 if size < 200 else 1.5) if K == 1 else 1.25  # It is drawn larger than it is shown, for soft edges.
        self.big = round(self.fine * self.k)
        inset = round(self.big * .115)
        self.box = [inset, inset, self.big - inset, self.big - inset]
        ball = Image.new("L", (self.big, self.big))
        ImageDraw.Draw(ball).ellipse(self.box, fill=255)
        self.ball = ball.resize((self.fine, self.fine), Image.BILINEAR)
        self.halo = self.ball.filter(ImageFilter.GaussianBlur(self.fine * .05))
        self.view = self.create_image(0, 0, anchor="nw")
        self.shown, self.tones = Shown(self, self.view), {}
        # Only the part of the large picture is drawn that the ball needs.
        ratio, edge = self.big / self.fine, math.floor(inset / (self.big / self.fine)) - 3
        self.from_, self.side = math.floor(edge * ratio) - 3, self.big - 2 * (math.floor(edge * ratio) - 3)
        self.cut = (edge * ratio - self.from_, edge * ratio - self.from_, (self.fine - edge) * ratio - self.from_, (self.fine - edge) * ratio - self.from_)
        self.edge, self.inner = edge, self.ball.crop((edge, edge, self.fine - edge, self.fine - edge))
        self.hoop = Image.new("L", (self.big, self.big))
        ImageDraw.Draw(self.hoop).ellipse(self.box, outline=255, width=round(3.4 * self.k * self.s * K))
        self.lean = [0.0, 0.0, 0.0, 0.0]  # Way toward the pointer and speed.
        self.shape = [0] * 6
        self.sign = self.create_polygon(0, 0, 0, 0, 0, 0, fill="#FFFFFF", outline="#FFFFFF", joinstyle="round", width=round(6 * self.s), state="hidden")
        self.caption = self.create_text(self.size / 2, self.size * .70, text="", fill="#FFFFFF", font=(HEAD, -round(self.size * .068), "bold"))
        if command:
            self.bind("<Enter>", lambda event: self.warm(1.0))
            self.bind("<Leave>", lambda event: self.warm(0.0))
            self.bind("<Button-1>", self.press)
        self.render()
        self.wake()

    def warm(self, heat):
        self.heat_goal = heat if self.enabled else 0.0
        self.configure(cursor="hand2" if self.enabled else "arrow")

    def press(self, event):
        r = self.size * .4
        if self.enabled and (event.x - self.size / 2) ** 2 + (event.y - self.size / 2) ** 2 < r * r:
            self.heat = 2.2
            self.command()

    def show(self, symbol, caption, colors, level, busy=False, enabled=True):
        """symbol: play, stop or nothing."""
        self.goal, self.level_goal, self.busy, self.enabled = tuple(colors), level, busy, enabled
        self.itemconfigure(self.caption, text=t(caption).upper())
        if symbol != self.symbol:
            self.symbol = symbol
            c, r = self.size / 2, self.size * .105
            points = [c - r * .75, c - r * 1.1, c - r * .75, c + r * 1.1, c + r * 1.15, c] if symbol == "play" else \
                [c - r * .85, c - r * .85, c + r * .85, c - r * .85, c + r * .85, c + r * .85, c - r * .85, c + r * .85]
            self.shape = [p - (self.size * .03 if i % 2 else 0) for i, p in enumerate(points)]
            self.place_parts()
            self.itemconfigure(self.sign, state="normal" if symbol else "hidden")

    def frame(self, dt):
        active = in_use(self) or self.command is None
        settled = self.colors == self.goal and abs(self.level - self.level_goal) < .004
        if not MOTION or (not active and settled):
            if self.colors != self.goal or self.level != self.level_goal:
                self.colors, self.level = self.goal, self.level_goal
                self.render()
            return .35
        self.clock += dt
        ease = min(1, dt * 4)
        self.colors = tuple(b if mix(a, b, ease) == a else mix(a, b, ease) for a, b in zip(self.colors, self.goal))
        self.level += (self.level_goal - self.level) * min(1, dt * 1.8)
        self.heat += (self.heat_goal - self.heat) * min(1, dt * 7)
        self.spin += dt * (190 if self.busy else 22)
        self.reach(dt)
        self.begin()
        motion.beat_of(self).paint(self)
        return motion.AMBIENT

    def reach(self, dt):
        """The ball comes toward the pointer. Its liquid swings like in a glass that is moved."""
        lamp, size, lean, goal = getattr(self.winfo_toplevel(), "lamp", None), self.size, self.lean, (0.0, 0.0)
        if lamp is not None and lamp.power:
            x, y = lamp.a[0] - self.winfo_rootx() - size / 2, lamp.a[1] - self.winfo_rooty() - size / 2
            away = math.hypot(x, y)
            force = lamp.power * max(0, 1 - max(0, away - size * .5) / (size * 1.6)) / max(size * .5, away)
            goal = x * force, y * force
        for _ in range(4):
            for axis in (0, 1):
                lean[axis + 2] += ((goal[axis] - lean[axis]) * 70 - lean[axis + 2] * 6.5) * dt / 4
                lean[axis] += lean[axis + 2] * dt / 4
        self.place_parts()

    def place_parts(self):
        """The symbol floats above the ball, so it moves further."""
        x, y = self.lean[0] * self.size * .028, self.lean[1] * self.size * .028
        x, y = round(x, 1), round(y, 1)
        self.turn(self.view, x, y)
        self.turn(self.sign, *[p + (y if i % 2 else x) * 2.3 for i, p in enumerate(self.shape)])
        self.turn(self.caption, self.size / 2 + x * 1.7, self.size * .70 + y * 1.7)

    def tone(self, first, second):
        """The colours of the liquid: large, small, and small but brighter."""
        if (first, second) not in self.tones:
            big, side = self.big, self.from_
            colors = gradient(64, 64, first, mix(first, second, .5), second).rotate(-50, Image.BILINEAR, fillcolor=rgb(mix(first, second, .5))).resize((big, big), Image.BILINEAR)
            small = colors.resize((self.fine, self.fine))
            if len(self.tones) > 8:
                self.tones.clear()
            self.tones[first, second] = colors.crop((side, side, big - side, big - side)), small, small.point([min(255, v + 40) for v in range(256)] * 3)
        return self.tones[first, second]

    def render(self):
        self.begin()
        self.paint()

    def begin(self):
        """Let the helpers draw. Nothing the ball knows about itself may change until paint() has collected it."""
        tones, lights = self.tone(*self.colors), self.lights()
        self.parts = motion.aside(self.liquid, tones[0], lights), motion.aside(self.surroundings, tones[1]), tones[2]

    def paint(self):
        """Put the parts together and show them."""
        if self.parts is None:
            return
        (inside, around, bright), self.parts = self.parts, None
        (result, ring), inside = around(), inside()
        result.paste(inside, (self.edge, self.edge), self.inner)
        result.paste(bright, mask=ring)
        self.shown.show(result, whole=True)

    parts = None

    def liquid(self, colors, lights):
        """What is inside the glass."""
        big, t, k, side, off = self.big, self.clock, self.k * self.s * K, self.side, self.from_
        slope = -(self.lean[0] * .13 + self.lean[2] * .035)
        first, second = self.colors
        picture = Image.new("RGB", (side, side), mix(FIELD, first, .05 + .05 * min(1, self.heat)))
        low, high = self.box[1], self.box[3]
        level = high - (high - low) * min(.93, max(.07, self.level + .02 * math.sin(t * .9)))
        stir = 1 + min(1.4, self.heat) * .8 + (.8 if self.busy else 0)
        for lag, dim in ((1.9, .42), (0, 1)):
            tall = big * (.030 + .010 * math.sin(t * 1.3)) * stir
            points = [(x - off, level - off + slope * (x - big / 2) * (1 if dim == 1 else .6) - (1 - dim) * 13 * k + tall * math.sin(x / big * 7 + t * 2.4 + lag) + tall * .4 * math.sin(x / big * 15 - t * 3.3))
                      for x in range(0, big + 14, 14)]
            liquid = Image.new("L", (side, side))
            ImageDraw.Draw(liquid).polygon(points + [(big - off, big - off), (-off, big - off)], fill=round(255 * dim * (.72 if self.command else 1)))
            picture.paste(colors, mask=liquid)
        draw = ImageDraw.Draw(picture)
        for i in range(6):  # Bubbles
            rise = (t * (.13 + i * .03) * stir + i * .23) % 1
            x, y, r = big * (.27 + .09 * i + .02 * math.sin(t * 3 + i) + .10 * rise * self.lean[0]) - off, high - rise * (high - level) - off, (2 + i % 3 * 1.6) * k
            tone = mix(second, "#FFFFFF", .7)
            if MOTIF in ("Embers", "Mist"):
                draw.ellipse([x - r * .5, y - r, x + r * .5, y + r], fill=mix(first, "#FFFFFF", .6))
            elif MOTIF == "Facets":
                draw.polygon([(x, y - r * 1.4), (x + r * 1.1, y), (x, y + r * 1.4), (x - r * 1.1, y)], outline=tone)
            elif MOTIF == "Petals":
                draw.ellipse([x - r * 1.5, y - r * .8, x + r * 1.5, y + r * .8], fill=tone)
            else:
                draw.ellipse([x - r, y - r, x + r, y + r], outline=tone, width=max(1, round(k)))
        inside = picture.resize(self.inner.size, Image.BILINEAR, self.cut)
        for x, y, r, strong in lights:
            inside.paste((255, 255, 255), (x - r, y - r), spot(r).point(dimmed(strong)))
        return inside

    def surroundings(self, small):
        """The light around the ball, and the mask of its rings."""
        k, size, ring = self.k * self.s * K, self.fine, self.hoop.copy()
        draw = ImageDraw.Draw(ring)
        gap = 13 * k
        outer = [self.box[0] - gap, self.box[1] - gap, self.box[2] + gap, self.box[3] + gap]
        for start, length in ((0, 70), (120, 34), (190, 96), (310, 26)):
            draw.arc(outer, self.spin + start, self.spin + start + length, fill=230 if self.busy else 120, width=round(2.6 * k))
        result = Image.new("RGB", (size, size), self.ground)
        strength = .34 + .18 * min(1.6, self.heat) + .06 * math.sin(self.clock * 2)
        result.paste(small, mask=self.halo.point([v * strength for v in range(256)]))
        return result, ring.resize((size, size), Image.BILINEAR)

    def lights(self):
        """Light on the glass, on the side the pointer is on: places, sizes and strengths."""
        size, lamp = self.fine, getattr(self.winfo_toplevel(), "lamp", None)
        dx, dy = -.32, -.55
        if lamp is not None and lamp.power:
            x, y = (lamp.a[0] - self.winfo_rootx()) * K - size / 2, (lamp.a[1] - self.winfo_rooty()) * K - size / 2
            far = max(size * .75, math.hypot(x, y))
            dx, dy = dx + (x / far - dx) * lamp.power, dy + (y / far - dy) * lamp.power
        return [(round(size / 2 + dx * size * .385 * push_out * 1.3) - self.edge, round(size / 2 + dy * size * .385 * push_out * 1.3) - self.edge, round(size * reach), strong)
                for reach, push_out, strong in ((.13, .66, .42), (.30, .50, .20))]


class LitTile(Glass, Ticker):
    """A setting with a switch that liquid flows into."""

    def __init__(self, master, title, note, variable, command=None, height=76, bg=None):
        self.s = s = scale_of(master)
        super().__init__(master, bg=bg or ground(master), height=round(height * s), width=10, cursor="hand2", takefocus=1)
        self.variable, self.command = variable, command
        self.level = float(bool(variable.get()))
        self.peek = self.peek_goal = 0.0  # Under the pointer the switch already leans the other way.
        self.pane, self.least = None, round(height * s)
        self.picture = self.create_image(0, 0, anchor="nw")
        self.title = self.create_text(22 * s, 28 * s, text=t(title), anchor="w", font=(HEAD, -round(16 * s), "bold"), fill=TEXT)
        self.note = self.create_text(22 * s, 40 * s, text=t(note), anchor="nw", font=(FONT, -round(12.5 * s)), fill=MUTED, width=100)
        self.bind("<Configure>", self.resized)
        self.bind("<Button-1>", lambda event: self.flip())
        self.bind("<space>", lambda event: self.flip())
        self.bind("<Enter>", lambda event: self.tempt(1.0))
        self.bind("<Leave>", lambda event: self.tempt(0.0))
        self.trace = variable.trace_add("write", lambda *_: self.wake())
        self.bind("<Destroy>", lambda event: variable.trace_remove("write", self.trace))

    def tempt(self, goal):
        self.peek_goal = goal if MOTION else 0.0
        self.wake()

    def flip(self):
        self.variable.set(not self.variable.get())
        if self.command:
            self.command()

    def resized(self, event):
        if event.width < 40:
            return
        s = self.s
        self.itemconfigure(self.note, width=event.width - 112 * s)
        need = max(self.least, round(self.bbox(self.note)[3] + 14 * s))  # Longer languages need another line.
        if need != int(self["height"]):
            self.configure(height=need)
        self.room = event.width * K, event.height * K
        self.later()

    def frame(self, dt):
        goal = float(bool(self.variable.get()))
        self.level += (goal - self.level) * (1 - math.exp(-dt * (10 if MOTION else 1000)))
        self.peek += (self.peek_goal - self.peek) * (1 - math.exp(-dt * 11))
        moving = abs(goal - self.level) > .01
        if not moving:
            self.level = goal
        self.later()
        return moving or abs(self.peek_goal - self.peek) > .02

    def paint(self):
        if self.room is None:
            return
        (width, height), s, d, (x, y) = self.room, self.s, self.s * K, self.pull(90)
        if self.pane is None or self.pane.size != self.room:
            self.pane = Pane(width, height, self["bg"], mix(CYAN, VIOLET, .6), inset=round(3 * d), s=d, veil=.07, fade=True, view=sky(self, width, height, round(11 * d)))
        behind = self.pane.seen(-x, -y)
        picture = self.pane.lit(self.lamps, self.power, behind)
        if picture is behind:
            picture = picture.copy()
        moved, self.behind = behind is not self.behind, behind
        self.coords(self.title, 22 * s + x * 5 * s, 28 * s + y * 2.5 * s)
        self.coords(self.note, 22 * s + x * 3 * s, 40 * s + y * 1.5 * s)
        if self.level > .02:  # Light from the liquid falls on the glass.
            reach = round(130 * d)
            left, top = round(width - 50 * d) - reach, height // 2 - reach
            box = (max(0, left), max(0, top), min(width, left + 2 * reach), min(height, top + 2 * reach))
            pool = ImageChops.multiply(spot(reach).crop((box[0] - left, box[1] - top, box[2] - left, box[3] - top)), self.pane.shape.crop(box))
            picture.paste(MAGENTA, box, pool.point(dimmed(round(.17 * min(1, self.level), 3))))
        switch = capsule(d, min(1, max(0, self.level + (.5 - self.level) * .42 * self.peek)))
        picture.paste(switch, (round(width - 84 * d + x * 4 * d), round((height - switch.height) / 2 + y * 3 * d)), switch)
        self.put(self.picture, picture, moved)

    behind = None


class LiquidSlider(tk.Canvas, Ticker):
    """Number setting. Drag the drop, use the wheel, or click the number to type one."""
    wide = ready = 0

    def __init__(self, master, title, note, variable, low, high, command=None, limits=None, unit="", bg=None):
        self.s = s = scale_of(master)
        super().__init__(master, bg=bg or ground(master), height=round(92 * s), width=10, highlightthickness=0, bd=0, cursor="hand2", takefocus=1)
        self.variable, self.low, self.top, self.command, self.unit = variable, low, high, command, unit
        self.limits, self.heading = limits or (low, high), title
        self.spot = [self.share(), 0.0]
        self.held = False
        self.near = [0.0, 0.0, 0.0, 0.0]  # A small drop under the pointer: place, goal, size, goal.
        self.shown = None
        self.create_text(10 * s, 16 * s, text=t(title), anchor="w", font=(HEAD, -round(16 * s), "bold"), fill=TEXT)
        self.create_text(10 * s, 38 * s, text=t(note), anchor="w", font=(FONT, -round(12 * s)), fill=MUTED)
        self.number = self.create_text(0, 22 * s, anchor="e", font=(HEAD, -round(27 * s), "bold"), fill=CYAN)
        self.picture = self.create_image(0, 48 * s, anchor="nw")
        self.bind("<Configure>", self.resized)
        self.bind("<Button-1>", self.press)
        self.bind("<B1-Motion>", self.drag)
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<Motion>", self.hover)
        self.bind("<Leave>", lambda event: self.hover(None))
        for key, step in (("<Left>", -1), ("<Right>", 1)):
            self.bind(key, lambda event, step=step: (self.set(self.value() + step), self.done()))
        self.trace = variable.trace_add("write", lambda *_: self.wake())
        self.bind("<Destroy>", lambda event: variable.trace_remove("write", self.trace))

    def value(self):
        try:
            return int(self.variable.get())
        except ValueError:
            return self.low

    def share(self):
        return min(1.0, max(0.0, (self.value() - self.low) / (self.top - self.low)))

    def set(self, value):
        self.variable.set(str(min(self.limits[1], max(self.limits[0], round(value)))))

    def done(self):
        if self.command:
            self.command()

    def press(self, event):
        self.focus_set()
        if event.y < 44 * self.s:
            if event.x > self.wide - 120 * self.s:
                answer = ask(self, self.heading, f"Type a number from {self.limits[0]} to {self.limits[1]}.", ("Set", "Cancel"), entry=self.variable.get())
                if answer and answer[0] == 0 and answer[1].strip().isdigit():
                    self.set(int(answer[1]))
                    self.done()
            return
        self.held = True
        self.drag(event)

    def drag(self, event):
        if self.held:
            left, right = 18 * self.s, self.wide - 18 * self.s
            self.set(self.low + (self.top - self.low) * min(1, max(0, (event.x - left) / (right - left))))

    def hover(self, event):
        if event is not None:
            if self.near[2] < .05:
                self.near[0] = event.x
            self.near[1] = event.x
        self.near[3] = 1.0 if event is not None and MOTION else 0.0
        self.wake()

    def release(self, _event):
        if self.held:
            self.held = False
            self.wake()
            self.done()

    def resized(self, event):
        if event.width < 60:
            return
        self.wide = event.width
        motion.beat_of(self).paint(self)

    def track(self):
        """The parts that only depend on the size."""
        s, wide, self.ready = self.s * K, self.wide * K, self.wide
        self.tall = round(40 * self.s) * K
        self.shown = Shown(self, self.picture)
        self.colors = gradient(wide, self.tall, CYAN, VIOLET, MAGENTA)
        track = Image.new("L", (wide * 3, self.tall * 3))
        ImageDraw.Draw(track).rounded_rectangle([12 * s * 3, 17 * s * 3, (wide - 12 * s) * 3, 23 * s * 3], radius=9 * s, fill=255)
        self.base = Image.new("RGB", (wide, self.tall), self["bg"])
        self.base.paste(rgb(mix(SOFT, "#FFFFFF", .05)), mask=track.resize((wide, self.tall), Image.LANCZOS))
        self.coords(self.number, self.wide - 10 * self.s, 22 * self.s)

    def frame(self, dt):
        goal = self.share()
        if not MOTION:
            self.spot = [goal, 0.0]
        else:
            for _ in range(4):
                self.spot[1] += ((goal - self.spot[0]) * 420 - self.spot[1] * 27) * dt / 4
                self.spot[0] += self.spot[1] * dt / 4
        near = self.near
        near[0] += (near[1] - near[0]) * min(1, dt * 16)
        near[2] += (near[3] - near[2]) * min(1, dt * 11)
        moving = self.held or abs(goal - self.spot[0]) > .001 or abs(self.spot[1]) > .02 or abs(near[3] - near[2]) > .02 or (near[2] > .05 and abs(near[1] - near[0]) > .5)
        if self.shown is not None:
            self.paint()
        return moving

    def paint(self):
        if self.wide < 60:
            return
        if self.ready != self.wide:
            self.track()
        s, h = self.s * K, self.tall / 2
        left, right = 18 * s, self.wide * K - 18 * s
        x = left + (right - left) * min(1.02, max(-.02, self.spot[0]))
        mask = Image.new("L", (self.wide * K, self.tall))
        draw = ImageDraw.Draw(mask)
        draw.rounded_rectangle([left - 6 * s, h - 4.4 * s, max(left, x), h + 4.4 * s], radius=4 * s, fill=255)
        if self.near[2] > .04:
            size, at = 6.5 * s * self.near[2], min(right, max(left, self.near[0] * K))
            draw.ellipse([at - size, h - size, at + size, h + size], fill=255)
            x += max(-7 * s, min(7 * s, (at - x) * .10)) * self.near[2]  # The big drop reaches for it.
        speed = max(-1, min(1, self.spot[1] * .5))
        r = (12 if self.held else 10) * s
        wide = r * (1 + abs(speed) * .7)
        tall = r * (1 - abs(speed) * .3)
        draw.ellipse([x - wide, h - tall, x + wide, h + tall], fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(2.4 * s)).point(GOO)
        picture = self.base.copy()
        picture.paste(self.colors, mask=mask.filter(ImageFilter.GaussianBlur(5 * s)).point(lambda v: v * .6))
        picture.paste(self.colors, mask=mask)
        shine = ImageChops.subtract(mask, ImageChops.offset(mask, 0, max(1, round(2 * s))))
        picture.paste((255, 255, 255), mask=shine.point(lambda v: v * .55))
        self.shown.show(picture)
        self.itemconfigure(self.number, text=f"{self.variable.get()}{self.unit}", fill=mix(CYAN, MAGENTA, self.spot[0]))


class Row:
    """One line in Rows. Change its fields, then call rows.redraw()."""

    def __init__(self, title, note="", art=None, symbol="", button="", kind="primary", toggle=None, extra="", color="", badge="", data=None, number=None, bin=False):
        self.title, self.note, self.art, self.symbol, self.button, self.kind = title, note, art, symbol, button, kind
        self.toggle, self.extra, self.color, self.badge, self.data, self.number, self.bin = toggle, extra, color, badge, data, number, bin
        self.photo = self.level = None


class Rows(tk.Canvas, Ticker):
    """Fast list for hundreds of entries. Only visible rows exist. A slab of glass slides to the row under the pointer.

    raw=True keeps titles and notes as they are, for names of mods, players and folders.
    on_end() is called while the end of the list is in sight.
    """

    def __init__(self, master, on_button=None, on_toggle=None, on_extra=None, on_open=None, height=70, bg=None, empty="", raw=False, on_step=None, on_value=None, lines=1, on_end=None, on_bin=None):
        self.s = s = scale_of(master)
        self.ground, self.raw = bg or ground(master), raw
        super().__init__(master, bg=self.ground, highlightthickness=0, bd=0, width=10, height=10, takefocus=1)
        self.calls = dict(button=on_button, toggle=on_toggle, extra=on_extra, open=on_open, value=on_value, bin=on_bin, less=on_step and (lambda row: on_step(row, -1)), more=on_step and (lambda row: on_step(row, 1)))
        self.lines, self.on_end = lines, on_end
        self.step, self.rows, self.empty = round(height * s), [], empty
        self.offset, self.to, self.point = 0.0, 0.0, None
        self.light = [0.0, 0.0, 0.0]  # Position, speed, brightness.
        self.cache, self.wide, self.high, self.bar = {}, 0, 0, None
        self.parts, self.used, self.hand = [], 0, ""
        self.bold, self.widths = tkfont.Font(self, (HEAD, -round(13 * s), "bold")), {}
        self.bind("<Configure>", self.resized)
        self.bind("<MouseWheel>", self.roll)
        self.bind("<Motion>", self.move)
        self.bind("<Leave>", lambda event: self.move(None))
        self.bind("<Button-1>", self.press)
        self.bind("<B1-Motion>", self.pull)
        self.bind("<ButtonRelease-1>", lambda event: setattr(self, "bar", None))
        for key, amount in (("<Up>", -1), ("<Down>", 1), ("<Prior>", -6), ("<Next>", 6)):
            self.bind(key, lambda event, amount=amount: self.scroll(amount * self.step))

    def set(self, rows, keep=False):
        self.rows = list(rows)
        if not keep:
            self.offset = self.to = 0.0
        self.to = min(self.to, self.limit())
        self.redraw()

    gap = (0, 0.0)  # From this row on, the rows are still this far from their place.

    def part_with(self, row):
        """Take one row out. The ones below it glide up."""
        self.gap = self.rows.index(row), float(self.step)
        self.rows.remove(row)
        self.to = min(self.to, self.limit())
        self.redraw()

    def make_room(self, at, row):
        """Put a row back in. The ones below it glide down."""
        self.rows.insert(at, row)
        self.gap = at + 1, -float(self.step)
        self.redraw()

    def top_of(self, index):
        """Where a row begins, seen from the top of the list."""
        return index * self.step - self.offset + (self.gap[1] if index >= self.gap[0] else 0)

    def limit(self):
        return max(0, len(self.rows) * self.step - self.high)

    def roll(self, event):
        amount, self.direct = rolled(event, self.step * 1.5)
        return self.scroll(amount, self.direct)

    direct = False  # The hand on the touchpad already moves softly.

    def scroll(self, amount, direct=False):
        self.to, self.direct = min(self.limit(), max(0, self.to + amount)), direct
        self.wake()
        return "break" if self.limit() else None  # Otherwise the page around it rolls.

    def resized(self, event):
        if event.width < 60:
            return
        if event.width != self.wide:
            self.cache.clear()
        self.wide, self.high = event.width, event.height
        self.to = min(self.to, self.limit())
        self.redraw()

    def move(self, event):
        self.point = (event.x, event.y) if event else None
        self.wake()

    def redraw(self):
        self.stale = True
        self.wake()

    stale = False

    def under(self):
        if self.point is None or not 0 <= self.point[1] + self.offset < len(self.rows) * self.step or self.point[0] > self.wide - 14 * self.s:
            return None
        return int((self.point[1] + self.offset) // self.step)

    def frame(self, dt):
        if not self.wide:
            return False
        rate = 1 - math.exp(-dt * (15 if MOTION else 1000))
        shift = (self.to - self.offset) * (1 if self.direct else rate)
        self.offset = self.to if abs(self.to - self.offset) < .5 else self.offset + shift
        over = self.under()
        shown, beam = self.light[2], self.beam
        if self.point is not None:
            ease = rate * .8 if shown > .05 and MOTION else 1
            self.beam = tuple(a + (b - a) * ease for a, b in zip(beam, self.point))
        self.light[2] += ((1.0 if over is not None else 0.0) - self.light[2]) * rate
        if over is not None:
            goal = over * self.step
            if shown < .05:
                self.light[0] = goal
            for _ in range(4):
                self.light[1] += ((goal - self.light[0]) * 330 - self.light[1] * 27) * dt / 4
                self.light[0] += self.light[1] * dt / 4
            if not MOTION:
                self.light[0] = goal
        swinging = False
        for row in self.rows if len(self.rows) < 400 else ():
            if row.toggle is not None:
                goal = float(row.toggle)
                row.level = goal if row.level is None or not MOTION else row.level + (goal - row.level) * rate * .7
                if abs(goal - row.level) < .03:
                    row.level = goal
                swinging = swinging or row.level != goal
        if self.gap[1]:
            left = self.gap[1] * (1 - rate * .75) if MOTION else 0
            self.gap = self.gap[0], left if abs(left) > .5 else 0.0
        self.draw()
        moving = swinging or bool(self.gap[1]) or (self.point is not None and math.hypot(self.beam[0] - self.point[0], self.beam[1] - self.point[1]) > 1) or self.offset != self.to or (over is not None and (abs(over * self.step - self.light[0]) > .5 or self.light[2] < .98)) or (over is None and self.light[2] > .02)
        return moving

    def picture(self, *key):
        if key not in self.cache:
            d = self.s * K
            if key[0] == "rest":
                image = self.sheet()
            elif key[0] == "button":
                image = chip(key[2] * K, 34 * d, key[1], d, level=1.0 if key[3] else 0)
            else:
                image = capsule(d, key[1] / 8)
            self.cache[key] = photo(image)
        return self.cache[key]

    def sheet(self):
        """A row at rest: hardly there, on a line that fades out."""
        wide, tall, s = round(self.wide - 12 * self.s) * K, self.step * K, self.s * K
        picture = Pane(wide, tall, self.ground, mix(CYAN, VIOLET, .6), inset=round(3 * s), s=s, veil=.06, fade=True, shine=.28).still
        line = gradient(wide - round(40 * s), max(1, round(s)), mix(self.ground, CYAN, .5), mix(self.ground, MAGENTA, .28), self.ground)
        picture.paste(line, (round(18 * s), tall - round(3 * s) - line.height))
        return picture

    def slab(self):
        """The glass under the pointer, lit where the pointer is."""
        s = self.s * K
        size = (round(self.wide - 12 * self.s) * K, self.step * K)
        if self.glass is None or self.glass.size != size:
            self.glass = Pane(*size, self.ground, mix(CYAN, VIOLET, .6), inset=round(3 * s), s=s, veil=.13, view=sky(self, *size, round(12 * s)), shine=.9)
            self.still = self.sheet()
        x, y = self.beam[0] * K, (self.beam[1] + self.offset - self.light[0]) * K
        side = (1 - 2 * x / size[0], max(-1, min(1, 1 - 2 * y / size[1]))) if MOTION else (0, 0)
        picture = Image.blend(self.still, self.glass.lit([(x, y, CYAN)], 1.0, self.glass.seen(*side)), min(1, self.light[2]))
        if self.slab_photo is None or (self.slab_photo.width(), self.slab_photo.height()) != size:
            self.slab_photo = photo(picture)
        else:
            self.slab_photo.paste(picture)
        return self.slab_photo

    glass = slab_photo = None
    beam = (0.0, 0.0)

    def measure(self, text):
        if text not in self.widths:
            self.widths[text] = self.bold.measure(text)
        return self.widths[text]

    @staticmethod
    def clip(text, size, room):
        """Shorten a text to the room it has. Chinese letters are twice as wide."""
        used = 0
        for index, letter in enumerate(text):
            used += size * (1.0 if ord(letter) > 0x2E80 else .56)
            if used > room:
                return text[:max(3, index - 1)].rstrip() + "…"
        return text

    def spots(self, row):
        """Clickable parts from right to left: name, left, right."""
        s, x, result = self.s, self.wide - 30 * self.s, []
        if row.bin:
            result.append(("bin", x - 34 * s, x))
            x -= 38 * s
        if row.extra:
            result.append(("extra", x - 34 * s, x))
            x -= 42 * s
        if row.toggle is not None:
            result.append(("toggle", x - 52 * s, x))
            x -= 60 * s
        if row.number is not None:
            wide = max(50 * s, 18 * s + self.measure(row.number) * 1.2)
            result += [("more", x - 34 * s, x), ("value", x - 34 * s - wide, x - 34 * s), ("less", x - 68 * s - wide, x - 34 * s - wide)]
            x -= wide + 76 * s
        if row.button:
            wide = max(96 * s, 36 * s + self.measure(t(row.button)))
            result.append(("button", x - wide, x))
            x -= wide + 8 * s
        return result, x

    def part(self, kind, *place, **look):
        """The next part of the picture. Whatever stood here in the last one is taken over, and Tk only hears what is different."""
        at, self.used = self.used, self.used + 1
        if at < len(self.parts):
            item, before, old_place, old_look = self.parts[at]
            if before == kind and old_look.keys() == look.keys():
                if place != old_place:
                    self.coords(item, *place)
                other = {key: value for key, value in look.items() if old_look[key] != value}
                if other:
                    self.itemconfigure(item, **other)
                self.parts[at] = item, kind, place, look
                return item
            self.clear(at)
        item = getattr(self, "create_" + kind)(*place, **look)
        self.parts.append((item, kind, place, look))
        return item

    def clear(self, keep=None):
        """Remove everything that the picture no longer has."""
        keep = self.used if keep is None else keep
        if len(self.parts) > keep:
            self.delete(*[part[0] for part in self.parts[keep:]])
            del self.parts[keep:]

    def draw(self):
        s = self.s
        self.used = 0
        if not self.rows:
            if self.empty:
                self.part("text", self.wide / 2, min(self.high / 2, 110 * s), text=t(self.empty), fill=MUTED, font=(FONT, -round(15 * s)), width=self.wide * .7, justify="center")
            self.clear()
            return
        first = int(self.offset // self.step)
        last = min(len(self.rows), first + self.high // self.step + 2)
        for index in range(first, last):
            self.part("image", 0, self.top_of(index), image=self.picture("rest"), anchor="nw")
        if self.light[2] > .02:
            self.part("image", 0, self.light[0] - self.offset, image=self.slab(), anchor="nw")
        for index in range(first, last):
            row, y = self.rows[index], self.top_of(index)
            middle, x = y + self.step / 2, 22 * s
            # The text follows the glass that slides under it and leans toward the pointer.
            near = min(1, self.light[2]) * max(0, 1 - abs(index * self.step - self.light[0]) / self.step) if MOTION else 0
            rest, dip = middle, max(-1, min(1, (self.beam[1] - middle) / self.step * 2)) * 2.6 * s * near
            x, middle = x + near * (5 + 5 * self.beam[0] / max(1, self.wide)) * s, middle + dip
            if row.art is not None:
                if row.photo is None:
                    side = round(self.step - 26 * s) * K
                    art = row.art.convert("RGBA").resize((side, side), Image.LANCZOS)
                    corner = Image.new("L", (side * 3, side * 3))
                    ImageDraw.Draw(corner).rounded_rectangle([0, 0, side * 3 - 1, side * 3 - 1], radius=27 * s * K, fill=255)
                    art.putalpha(ImageChops.multiply(art.getchannel("A"), corner.resize((side, side), Image.LANCZOS)))
                    row.photo = photo(art)
                self.part("image", x, middle, image=row.photo, anchor="w")
                x += self.step - 10 * s
            elif row.symbol:
                self.part("image", x + 14 * s, middle, image=icon(row.symbol, row.color or CYAN, 22 * s))
                x += 42 * s
            spots, end = self.spots(row)
            dim = row.toggle is False
            clip = lambda text, size: self.clip(text, size, end - x)
            say = (lambda text: text) if self.raw else t
            note = say(row.note)
            double = self.lines > 1 and len(note) * 12.4 * s * (1.0 if lang.NOW == "zh" else .52) > end - x
            up = 19 * s if double else 10 * s if row.note else 0
            title = self.part("text", x, middle - up, text=clip(say(row.title), 16 * s), anchor="w", fill=MUTED if dim else TEXT, font=(HEAD, -round(16 * s), "bold"))
            if row.badge:
                edge = self.bbox(title)[2] + 12 * s
                self.part("text", edge, middle - up, text=t(row.badge), anchor="w", fill=row.color or CYAN, font=(HEAD, -round(12 * s), "bold"))
            if double:
                self.part("text", x, middle - 6 * s, text=clip(note, 12.4 * s * .54), anchor="nw", width=end - x, fill=MUTED, font=(FONT, -round(12.5 * s)))
            elif row.note:
                self.part("text", x, middle + 12 * s, text=clip(note, 12.4 * s), anchor="w", fill=MUTED, font=(FONT, -round(12.5 * s)))
            middle = rest
            for name, left, right in spots:
                hot = self.point is not None and left <= self.point[0] <= right and y <= self.point[1] < y + self.step
                if name == "button":
                    self.part("image", (left + right) / 2, middle, image=self.picture("button", row.kind, round(right - left), hot))
                    to = (self.beam[0] - (left + right) / 2) * .07 if hot and MOTION else 0
                    self.part("text", (left + right) / 2 + to, middle + (dip * .8 if hot else 0), text=t(row.button), fill=BUTTONS[row.kind][3 if hot else 2], font=self.bold)
                elif name in ("less", "more"):
                    self.part("image", (left + right) / 2, middle, image=self.picture("button", "secondary", round(right - left), hot))
                    self.part("line", (left + right) / 2 - 5 * s, middle, (left + right) / 2 + 5 * s, middle, fill=TEXT, width=round(2 * s))
                    if name == "more":
                        self.part("line", (left + right) / 2, middle - 5 * s, (left + right) / 2, middle + 5 * s, fill=TEXT, width=round(2 * s))
                elif name == "value":
                    self.part("text", (left + right) / 2, middle, text=row.number, fill="#FFFFFF" if hot else CYAN, font=(HEAD, -round(16 * s), "bold"))
                elif name == "toggle":
                    self.part("image", (left + right) / 2, middle, image=self.picture("switch", round((float(row.toggle) if row.level is None else row.level) * 8)))
                else:
                    sign = "trash-2" if name == "bin" else row.extra
                    self.part("image", (left + right) / 2, middle, image=icon(sign, MUTED if not hot else RED if sign == "trash-2" else CYAN, 18 * s))
        if self.limit():
            share = self.high / (len(self.rows) * self.step)
            tall = max(36 * s, self.high * share)
            y = (self.high - tall) * self.offset / self.limit()
            self.part("line", self.wide - 5 * s, y + 4 * s, self.wide - 5 * s, y + tall - 4 * s, width=round(5 * s), capstyle="round", fill=CYAN if self.bar is not None else mix(SOFT, "#FFFFFF", .10))
        over = self.under()
        hand = "hand2" if over is not None and (self.calls["open"] or any(a <= self.point[0] <= b for _, a, b in self.spots(self.rows[over])[0])) else ""
        if hand != self.hand:
            self.hand = hand
            tk.Canvas.configure(self, cursor=hand)
        self.clear()
        if self.on_end and last >= len(self.rows):
            self.on_end()

    def press(self, event):
        self.focus_set()
        self.point = (event.x, event.y)
        if event.x > self.wide - 14 * self.s and self.limit():
            self.bar = (event.y, self.to)
            return
        index = self.under()
        if index is None:
            return
        row = self.rows[index]
        for name, left, right in self.spots(row)[0]:
            if left <= event.x <= right:
                if self.calls[name]:
                    self.calls[name](row)
                return
        if self.calls["open"]:
            self.calls["open"](row)

    def pull(self, event):
        if self.bar is not None:
            y, start = self.bar
            self.to = min(self.limit(), max(0, start + (event.y - y) * len(self.rows) * self.step / self.high))
            self.offset = self.to
            self.wake()


class Toast(Panel, Ticker):
    """Short message on a drop of glass that rises from the bottom edge, with an optional action."""

    def __init__(self, master):
        super().__init__(master, mix(SOFT, "#FFFFFF", .04))
        s = self.s
        self.dot = tk.Canvas(self, bg=self.fill, highlightthickness=0, bd=0, width=round(16 * s), height=round(16 * s))
        self.dot.pack(side="left", padx=(20, 0))
        self.label = tk.Label(self, bg=self.fill, fg=TEXT, font=(FONT, -round(14.5 * s)), justify="left", wraplength=round(560 * s))
        self.label.pack(side="left", padx=(10, 24), pady=14)
        self.button = None
        self.lift = lambda: 0  # How far above the bottom edge it rests.
        self.y, self.goal, self.timer = 0.0, 0.0, None

    def say(self, text, color=None, action=None, command=None, seconds=5):
        if not text:
            self.hide()
            return
        s, color = self.s, color or CYAN
        self.label.configure(text=t(text))
        self.dot.delete("all")
        for r, shade in ((7.5, mix(self.fill, color, .3)), (5.5, mix(self.fill, color, .6)), (4, color)):
            self.dot.create_oval((8 - r) * s, (8 - r) * s, (8 + r) * s, (8 + r) * s, fill=shade, outline="")
        if self.button is not None:
            self.button.destroy()
            self.button = None
        if action:
            self.button = NeonButton(self, "primary", action, lambda: (self.hide(), command()), 90, 34)
            self.button.pack(side="left", padx=(0, 14))
        if self.timer:
            self.after_cancel(self.timer)
        self.timer = self.after(round((seconds + len(text) / 18) * 1000), self.hide)
        self.goal = 1.0
        self.tk.call("raise", self._w)
        self.wake()

    def hide(self):
        self.goal = 0.0
        self.wake()

    def frame(self, dt):
        self.y += (self.goal - self.y) * (1 - math.exp(-dt * (13 if MOTION else 1000)))
        if abs(self.goal - self.y) < .01:
            self.y = self.goal
            if not self.y:
                self.place_forget()
                return False
        self.place(relx=.5, rely=1.0, y=round(-(22 + self.lift()) * self.y + (1 - self.y) * 80), anchor="s")
        return self.y != self.goal


class Cover(Glass, Ticker):
    """Frosted view of the window with a sheet of glass on it, for questions."""

    def __init__(self, root, color):
        super().__init__(root, bg=BG)
        self.s, self.color, self.pane, self.t = scale_of(root), color, None, 0.0
        self.old = veil(root)
        size = max(2, root.winfo_width()) * K, max(2, root.winfo_height()) * K
        picture = safe_snapshot(root)
        if picture is None:
            self.ice = Image.new("RGB", size, BG)
        else:
            soft = picture.resize((picture.width // (4 * K) + 1, picture.height // (4 * K) + 1), Image.BILINEAR).filter(ImageFilter.GaussianBlur(4))
            self.ice = Image.blend(soft.resize(picture.size, Image.BICUBIC), Image.new("RGB", picture.size, BG), .55)
        self.back = photo(self.ice)
        self.create_image(0, 0, anchor="nw", image=self.back)
        self.sheet = self.create_image(0, 0, anchor="center")

    def show(self, card):
        s, d, pad = self.s, self.s * K, round(26 * self.s)
        self.card = self.create_window(0, 0, window=card, anchor="center")
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.tk.call("raise", self._w)
        if not MAC:
            frame.Buttons(self).place(relx=1, y=0, anchor="ne")
        self.bind("<Button-1>", lambda event: event.y < 40 * s and frame.grab(event))
        card.update_idletasks()
        wide, high = (card.winfo_reqwidth() + 2 * pad) * K, (card.winfo_reqheight() + 2 * pad) * K
        x, y = self.ice.width / 2, self.ice.height * .47
        left, top = round(x - wide / 2), round(max(4 * K, y - high / 2))
        y = top + high / 2
        behind = self.ice.crop((left, top, left + wide, top + high))
        glow = Image.new("L", (wide, high))
        ImageDraw.Draw(glow).rounded_rectangle([12 * d, 12 * d, wide - 12 * d, high - 12 * d], radius=30 * d, fill=255)
        behind.paste(gradient(wide, high, self.color, MAGENTA if self.color == CYAN else self.color), mask=glow.filter(ImageFilter.GaussianBlur(8 * d)).point(lambda v: v * .45))
        self.pane = Pane(wide, high, behind, CARD, inset=round(11 * d), body=0, s=d, shine=.9)
        self.measured, self.spot_at = time.perf_counter() + 1e9, (self.winfo_toplevel().winfo_rootx() + left / K, self.winfo_toplevel().winfo_rooty() + top / K, wide / K, high / K)
        self.paint()
        self.goal = x / K, y / K
        self.t = 0.0 if MOTION else 1.0
        self.pose()
        self.update_idletasks()
        if self.old is not None:
            self.old.HOLD = 2
            self.old.fade(.13)
        self.wake()

    def pose(self):
        x, y = self.goal
        for item in (self.sheet, self.card):
            self.coords(item, x, y + 60 * self.s * (1 - self.t) ** 3)

    def frame(self, dt):
        if self.old is not None and self.old.layer is not None and self.old.hold:
            return True  # Not visible yet.
        self.t = min(1.0, self.t + dt / .26)
        self.pose()
        return self.t < 1

    def leave(self):
        """Close, and let the question fade away."""
        old = veil(self.winfo_toplevel()) if self.winfo_viewable() else None
        self.destroy()
        if old is not None:
            old.fade(.14)

    def paint(self):
        if self.pane:
            self.put(self.sheet, self.pane.lit(self.lamps, self.power))


class DropSheet(Cover):
    """Says what will happen while files are held over the window."""

    def __init__(self, root, title, note, symbol, good=True):
        color = CYAN if good else AMBER
        super().__init__(root, color)
        card = tk.Frame(self, bg=CARD)
        side = 54 * self.s
        picture = tk.Canvas(card, bg=CARD, width=round(side * 1.5), height=round(side * 1.5), highlightthickness=0, bd=0)
        picture.create_image(side * .75, side * .75, image=icon(symbol, color, side))
        picture.pack(pady=(10, 4))
        Title(card, title, 25, limit=600).pack(padx=20)
        tk.Label(card, text=t(note), bg=CARD, fg=TEXT_SOFT, font=(FONT, -round(15 * self.s)), justify="center", wraplength=round(460 * self.s)).pack(padx=26, pady=(8, 14))
        self.show(card)


FAR = False  # While a wish from a phone is granted. Nobody may be there to answer a question on this screen.


def ask(widget, title, text, choices=("OK",), entry=None, kind="primary", secret=False, body=None):
    """In-window question. Returns the choice's number, or (number, text) with an entry. None if dismissed.

    body(card) can add its own widgets.
    """
    if FAR:
        return None
    root = widget.winfo_toplevel()
    if not root.winfo_viewable():
        root.deiconify()
        root.update()
    s, result = scale_of(root), tk.IntVar(root, value=-2)
    cover = Cover(root, RED if kind == "danger" else CYAN)
    card = tk.Frame(cover, bg=CARD)
    Title(card, title, 23, limit=440).pack(anchor="w", padx=9, pady=(8, 0))
    if text:
        tk.Label(card, text=t(text), bg=CARD, fg=TEXT_SOFT, font=(FONT, -round(14.5 * s)), justify="left", anchor="w", wraplength=round(440 * s)).pack(fill="x", padx=12, pady=(10, 4))
    value = tk.StringVar(root, value=entry or "")
    field = None
    if body:
        body(card)
    if entry is not None:
        field = GlassField(card, value, size=15, height=44, secret=secret)
        field.pack(fill="x", padx=8, pady=(10, 2))
        field.bind("<Return>", lambda event: result.set(0))
    row = tk.Frame(card, bg=CARD)
    row.pack(fill="x", padx=8, pady=(20, 6))
    for number in range(len(choices) - 1, -1, -1):
        NeonButton(row, kind if number == 0 else "quiet" if number == len(choices) - 1 else "secondary", choices[number], lambda number=number: result.set(number),
                   92).pack(side="right", padx=(8, 0))
    cover.show(card)
    before = root.focus_get()
    (field or cover).focus_set()
    cover.bind("<Escape>", lambda event: result.set(-1))
    card.bind("<Escape>", lambda event: result.set(-1))
    if field:
        field.bind("<Escape>", lambda event: result.set(-1))
    else:
        cover.bind("<Return>", lambda event: result.set(0) if kind != "danger" else None)
    cover.bind("<Destroy>", lambda event: result.set(-1) if event.widget is cover and result.get() == -2 else None)
    cover.grab_set()
    motion.beat_of(root).nested()
    root.wait_variable(result)
    answer, typed = result.get(), value.get()
    try:
        cover.grab_release()
        cover.leave()
        if before:
            before.focus_set()
    except (tk.TclError, KeyError):
        pass
    if answer < 0:
        return None
    return (answer, typed) if entry is not None else answer


def choose(widget, title, choices, start):
    """Pick one of a few words. None if cancelled."""
    state = [start]
    body = lambda card: LiquidNav(card, choices, lambda value: state.__setitem__(0, value), start=start).pack(padx=6, pady=(14, 0))
    return state[0] if ask(widget, title, "", ("Save", "Cancel"), body=body) == 0 else None


def notice(title, text, kind="primary", choices=("OK",)):
    """A small window of its own, for when no launcher window is open yet."""
    root = tk._default_root
    if root is None:
        ctk.set_appearance_mode("dark")
        root = ctk.CTk(fg_color=BG)
    for child in root.winfo_children():
        child.destroy()
    root.title("Voxtide")
    root.minsize(1, 1)
    root.geometry(f"560x330+{(root.winfo_screenwidth() - 560) // 2}+{(root.winfo_screenheight() - 330) // 3}")
    root.configure(fg_color=BG)
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    root.deiconify()
    setup(root)
    root.update()
    try:
        return ask(root, title, text, choices, kind=kind)
    except tk.TclError:
        return None  # Closed with the window's X.


def guard(root):
    """Unexpected errors show up in the launcher's own look instead of vanishing or opening a Windows box."""
    told = set()

    def failed(_kind, error, _trace):
        log(error)
        text = trust.explain(error)
        if isinstance(error, tk.TclError) or text in told:
            return  # A widget that closed mid-animation, or already shown.
        told.add(text)
        if ask(root, "That did not work", text, ("OK", "Copy details"), kind="danger") == 1:
            root.clipboard_clear()
            root.clipboard_append("".join(traceback.format_exception(type(error), error, error.__traceback__)))
    root.report_callback_exception = failed


class Messages:
    """Same calls as tkinter.messagebox, shown inside the window."""

    def __init__(self, root):
        self.root = root

    def showinfo(self, title, text, **_):
        ask(self.root, title, text)

    def showerror(self, title, text, **_):
        ask(self.root, title, text, kind="danger")

    showwarning = showerror

    def askyesno(self, title, text, yes="Yes", no="No", danger=False, **_):
        return ask(self.root, title, text, (yes, no), kind="danger" if danger else "primary") == 0


def tinted(image, color):
    """Recolour an icon and keep its shape."""
    result = Image.new("RGBA", image.size, color)
    result.putalpha(image.getchannel("A"))
    return result


class LanguageCard(tk.Frame):
    """Pick the language of the whole launcher."""

    def __init__(self, master, changed):
        super().__init__(master, bg=ground(master))
        self.changed = changed
        names = list(lang.NAMES.values())
        words(self, "Language", 22, bold=True).pack(side="left", padx=8)
        Picker(self, names, self.choose, lang.NAMES[lang.NOW], 190).pack(side="right", padx=4)

    def choose(self, name):
        speak(next(code for code, own in lang.NAMES.items() if own == name))
        save_look()
        self.after(1, self.changed)


import frame  # Needs the names above.
