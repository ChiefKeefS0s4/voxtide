"""Colorways to pick, and the editor for an own look with a live preview."""
import colorsys
import contextlib
import math
import random
import tkinter as tk
from functools import lru_cache

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import neon
from lang import t


@contextlib.contextmanager
def wearing(name, colors=None, style=None):
    """Draw something in another look."""
    before = neon.LOOK
    neon.use(name, colors, style)
    try:
        yield
    finally:
        neon.use(*before)


@lru_cache(maxsize=4)
def shade(width, height):
    """Makes a picture darker at the bottom, where the name stands."""
    strip = Image.new("L", (1, 4))
    strip.putdata([0, 0, 150, 235])
    return strip.resize((width, height), Image.BILINEAR)


class LookCard(neon.Glass, neon.Ticker):
    """A colorway with its own scene, which comes alive under the pointer."""

    def __init__(self, master, name, look, chosen, command):
        self.s = s = neon.scale_of(master)
        super().__init__(master, bg=neon.BG, width=10, height=round(118 * s), cursor="hand2", takefocus=1)
        self.name, self.look, self.chosen, self.clock, self.alive = name, look, chosen, 12.0, False
        self.pane = self.seen = None
        self.picture = self.create_image(0, 0, anchor="nw")
        self.bind("<Configure>", lambda event: self.paint())
        self.bind("<Enter>", lambda event: self.live(True))
        self.bind("<Leave>", lambda event: self.live(False))
        for event in ("<Button-1>", "<Return>", "<space>"):
            self.bind(event, lambda event: command(name))

    def live(self, on):
        self.alive = on and neon.MOTION
        self.wake()

    def frame(self, dt):
        self.clock += dt * 2.2
        self.later()
        return self.alive

    def paint(self):
        width, height, s = self.winfo_width() * neon.K, self.winfo_height() * neon.K, self.s * neon.K
        if width < 60 * neon.K:
            return
        page, gap = self["bg"], round(5 * s)
        with wearing(*self.look):
            touch = (self.lamps[-1][0], self.lamps[-1][1], self.power) if self.lamps and self.alive else None
            if self.pane is None or self.pane.size != (width, height) or self.seen != (self.clock, touch):
                self.seen = self.clock, touch
                view = neon.scene(width, height, self.clock, neon.CYAN, neon.MAGENTA, s * .62, .95, touch=touch)
                view.paste(neon.BG, (0, 0), shade(width, height))
                if self.pane is None or self.pane.size != (width, height):
                    self.pane = neon.Pane(width, height, page, neon.CYAN, inset=gap, s=s, veil=.05, shine=1, view=view)
                    self.edge = neon.gradient(width, height, neon.CYAN, neon.VIOLET, neon.MAGENTA)
                    self.halo = self.pane.shape.filter(ImageFilter.GaussianBlur(3 * s)).point(neon.dimmed(.5))
                else:
                    self.pane.look_at(view)
            pane = self.pane
            lit = pane.lit(self.lamps, self.power)
            picture = lit.copy()
            if self.chosen:
                picture.paste(self.edge, mask=self.halo)
                picture.paste(lit, mask=pane.shape)
                picture.paste(self.edge, mask=pane.rim)
            draw, name = ImageDraw.Draw(picture), t(self.name)
            font = neon.face(name, round(17 * s))
            low, (lean, dip) = height - 34 * s, self.pull(60)
            draw.text((18 * s + lean * 6 * s, low + dip * 3 * s), name, font=font, fill="#FFFFFF", anchor="lm")
            for index, color in enumerate((neon.CYAN, neon.MAGENTA, neon.VIOLET)):
                x, y = 18 * s + index * 19 * s, height - 17 * s
                draw.polygon([(x + 4 * s, y - 3 * s), (x + 16 * s, y - 3 * s), (x + 12 * s, y + 2 * s), (x, y + 2 * s)], fill=color)
            if self.chosen:
                draw.text((width - 18 * s, low), t("On"), font=neon.face(t("On"), round(14 * s)), fill=neon.CYAN, anchor="rm")
        self.put(self.picture, picture)


class ColorCards(tk.Frame):
    """Pick a colorway or make your own."""

    def __init__(self, master, changed, columns=4):
        super().__init__(master, bg=neon.BG)
        self.changed = changed
        for column in range(columns):
            self.grid_columnconfigure(column, weight=1, uniform="looks")
        own = neon.LOOK if neon.LOOK[0] not in neon.COLORWAYS else ("Your own", ("#FFFFFF", "#7C86B8", "#4A4F78"), dict(motif="Mist", corner="Cut", glow=60, tint=20))
        for index, look in enumerate([(name, None, None) for name in neon.COLORWAYS] + [own]):
            name = look[0] if look[0] in neon.COLORWAYS else "Your own"
            LookCard(self, name, look, look[0] == neon.LOOK[0], self.choose).grid(row=index // columns, column=index % columns, sticky="ew", padx=1, pady=1)
        neon.push(self, "Customize this look", lambda: self.choose("Your own"), "pink", 180, 42).place(relx=1 / columns, x=14, rely=1, y=round(-59 * neon.scale_of(self)), anchor="w")

    def choose(self, name):
        if name == "Your own":
            look = design(self)
            if not look:
                return
            neon.use(name, *look)
        elif name == neon.LOOK[0]:
            return
        else:
            neon.use(name)
        neon.save_look()
        self.after(1, self.changed)


def code(hsv):
    return "#%02X%02X%02X" % tuple(round(v * 255) for v in colorsys.hsv_to_rgb(*hsv))


def matching():
    """Three colours that go well together."""
    start = random.random()
    steps = random.choice(((0, .5, .75), (0, .33, .66), (0, .42, .58), (0, .08, .92), (0, .16, .5), (0, .86, .72)))
    return [((start + step) % 1, random.uniform(.55, .95), random.uniform(.92, 1)) for step in steps]


def mock(width, height, clock, s):
    """A small launcher in the current look."""
    picture = Image.new("RGB", (width, height), neon.BG)
    side = round(width * .27)
    veil = Image.new("L", (5, 1))
    veil.putdata([255, 235, 190, 120, 0])
    picture.paste(neon.scene(side, height, clock, neon.CYAN, neon.MAGENTA, s * .55, veil=veil.resize((side, height), Image.BILINEAR)), (0, 0))
    sign = neon.logo(round(30 * s))
    picture.paste(sign, (round(12 * s), round(12 * s)), sign)
    draw = ImageDraw.Draw(picture)
    for row in range(5):
        y = round((64 + row * 27) * s)
        if row == 1:
            chosen = neon.Pane(side - 10 * s, 24 * s, neon.BG, neon.gradient(round(side - 10 * s), round(24 * s), neon.CYAN, neon.mix(neon.CYAN, neon.MAGENTA, .75)), s=s * .6, shine=0)
            picture.paste(chosen.still, (round(5 * s), y - round(8 * s)), chosen.shape)
        draw.rounded_rectangle([16 * s, y, 16 * s + (34 + row * 17 % 23) * s, y + 7 * s], radius=3 * s, fill=neon.INK if row == 1 else neon.TEXT_SOFT)
    left, words = side + round(14 * s), t("Your server is online")
    size = 19
    while neon.face(words, round(size * s)).getlength(words) > width - left - 12 * s and size > 11:
        size -= 1
    font = neon.face(words, round(size * s))
    mask = Image.new("L", (width, height))
    ImageDraw.Draw(mask).text((left, 20 * s), words, font=font, fill=255)
    picture.paste(neon.CYAN, mask=mask.filter(ImageFilter.GaussianBlur(4 * s)).point([min(255, v * .38 * neon.GLOW) for v in range(256)]))
    picture.paste(neon.gradient(width, height, "#FFFFFF", "#FFFFFF", neon.mix(neon.CYAN, "#FFFFFF", .38)), mask=mask)
    wide = width - left - round(8 * s)
    view = neon.scene(wide, height, 31, neon.CYAN, neon.MAGENTA, s * .7, .34)
    for row, on in enumerate((1.0, 0.0)):
        y, tall = round((58 + row * 54) * s), round(48 * s)
        pane = neon.Pane(wide, tall, neon.BG, neon.mix(neon.CYAN, neon.VIOLET, .6), inset=1, s=s * .8, veil=.08, fade=True, view=view.crop((0, y, wide, y + tall)))
        light = pane.lit([(wide * (.5 + .4 * math.sin(clock * .8)), tall / 2, neon.CYAN)], .8).copy()
        draw = ImageDraw.Draw(light)
        draw.rounded_rectangle([14 * s, 14 * s, 100 * s, 21 * s], radius=3 * s, fill=neon.TEXT)
        draw.rounded_rectangle([14 * s, 28 * s, 140 * s, 33 * s], radius=2 * s, fill=neon.MUTED)
        switch = neon.capsule(s * .8, on)
        light.paste(switch, (wide - switch.width - round(4 * s), (tall - switch.height) // 2), switch)
        picture.paste(light, (left, y))
    x = left
    for kind, word in (("primary", "Start"), ("secondary", "Open folder")):
        word = t(word)
        font = neon.face(word, round(13 * s))
        size = round(max(76 * s, font.getlength(word) + 26 * s)), round(32 * s)
        button = neon.chip(*size, kind, s * .9, level=.5 + .5 * math.sin(clock * 1.3) if kind == "primary" else 0, clock=clock)
        picture.paste(button, (x, round(176 * s)), button)
        ImageDraw.Draw(picture).text((x + size[0] / 2, 176 * s + size[1] / 2), word, font=font, fill="#FFFFFF", anchor="mm")
        x += size[0] + round(8 * s)
    return picture


class Mixer(tk.Frame):
    """One to three colours on a colour field. `colors` holds hue, saturation and value of each and is changed in place."""

    def __init__(self, master, colors, names, wide=388):
        super().__init__(master, bg=master["bg"])
        self.s = s = neon.scale_of(master)
        self.colors, self.names, self.at = colors, names, 0
        self.wide, self.tile, self.tall, self.low = round(wide * s), round(46 * s), round(110 * s), round(18 * s)
        canvas = lambda tall, cursor: tk.Canvas(self, width=self.wide, height=tall, bg=self["bg"], highlightthickness=0, bd=0, cursor=cursor)
        self.slots, self.field, self.hue = canvas(self.tile, "hand2"), canvas(self.tall, "crosshair"), canvas(self.low, "hand2")
        self.slots.pack()
        self.field.pack(pady=8)
        self.hue.pack()
        area, strip = (self.wide * neon.K, self.tall * neon.K), (self.wide * neon.K, self.low * neon.K)
        self.across = Image.linear_gradient("L").rotate(90).resize(area)
        self.down = ImageChops.invert(Image.linear_gradient("L")).resize(area)
        full = lambda value: Image.new("L", strip, value)
        self.rainbow = Image.merge("HSV", (self.across.resize(strip), full(190), full(255))).convert("RGB")
        self.slots.bind("<Button-1>", self.slot)
        for part, function in ((self.field, self.shade), (self.hue, self.turn)):
            part.bind("<Button-1>", function)
            part.bind("<B1-Motion>", function)
        self.paint()

    def framed(self, picture):
        result = Image.new("RGB", picture.size, self["bg"])
        result.paste(picture, mask=neon.outline(*picture.size, 0, neon.corner(picture.height, self.s * neon.K)))
        return neon.photo(result)

    def paint(self):
        s, wide, tall, field, hue = self.s, self.wide, self.tall, self.field, self.hue
        h, sat, value = self.colors[self.at]
        field.photo = self.framed(Image.merge("HSV", (Image.new("L", self.across.size, round(h * 255)), self.across, self.down)).convert("RGB"))
        field.delete("all")
        field.create_image(0, 0, anchor="nw", image=field.photo)
        r = 7 * s
        x, y = min(wide - r - 2, max(r + 1, sat * wide)), min(tall - r - 2, max(r + 1, (1 - value) * tall))
        field.create_oval(x - r, y - r, x + r, y + r, outline="#FFFFFF" if value < .6 or sat > .4 else "#000000", width=round(2.5 * s))
        hue.photo = self.framed(self.rainbow)
        hue.delete("all")
        hue.create_image(0, 0, anchor="nw", image=hue.photo)
        x = min(wide - 5 * s, max(4 * s, h * wide))
        hue.create_line(x, 1, x, self.low - 1, fill="#FFFFFF", width=round(4 * s))
        s, wide, tile = s * neon.K, wide * neon.K, self.tile * neon.K  # The rest is one picture, so it counts in dots.
        art = Image.new("RGB", (wide, tile), self["bg"])
        step = wide / len(self.colors)
        for index, name in enumerate(self.names):
            color, chosen = code(self.colors[index]), index == self.at
            pane = neon.Pane(step - 8 * s, tile, self["bg"], color, s=s, veil=1 if chosen else .45, shine=1)
            art.paste(pane.still, (round(index * step + 4 * s), 0))
            dark = sum(a * b for a, b in zip(neon.rgb(color), (.3, .59, .11))) < 130 or not chosen
            ImageDraw.Draw(art).text(((index + .5) * step, tile / 2), t(name) if name else color, font=neon.face(t(name) if name else color, round(15 * s)),
                                     fill="#FFFFFF" if dark else "#000000", anchor="mm")
        self.slots.photo = neon.photo(art)
        self.slots.create_image(0, 0, anchor="nw", image=self.slots.photo)

    def slot(self, event):
        self.at = min(len(self.colors) - 1, max(0, int(event.x * len(self.colors) // self.wide)))
        self.paint()

    def shade(self, event):
        self.colors[self.at] = self.colors[self.at][0], min(1, max(0, event.x / self.wide)), 1 - min(1, max(0, event.y / self.tall))
        self.paint()

    def turn(self, event):
        _, sat, value = self.colors[self.at]
        self.colors[self.at] = min(.999, max(0, event.x / self.wide)), max(sat, .25), max(value, .5)
        self.paint()


def parts(colors):
    return [colorsys.rgb_to_hsv(*(v / 255 for v in neon.rgb(color))) for color in colors]


def pick(widget, title, colors, names=("",)):
    """Colour dialog. Returns the colours, or None if cancelled."""
    mixed = parts(colors)
    if neon.ask(widget, title, "", ("Use it", "Cancel"), body=lambda card: Mixer(card, mixed, names, 420).pack(padx=8, pady=(14, 0))) != 0:
        return None
    return [code(color) for color in mixed]


def design(widget):
    """The editor. Returns colours and style, or None if cancelled."""
    _, colors, style = neon.LOOK
    state, mixed = dict(style, clock=20.0), parts(colors)
    glow, tint = tk.StringVar(widget, str(style["glow"])), tk.StringVar(widget, str(style["tint"]))

    def look():
        number = lambda variable: int(variable.get()) if variable.get().isdigit() else 0
        return [code(color) for color in mixed], dict(motif=state["motif"], corner=state["corner"], glow=number(glow), tint=number(tint))

    def body(card):
        s, base = neon.scale_of(widget), card["bg"]
        top = tk.Frame(card, bg=base)
        top.pack(padx=8, pady=(12, 0))
        d = s * neon.K
        wide, high = round(392 * d), round(238 * d)
        show = tk.Label(top, bg=base, bd=0)
        show.pack(side="left", padx=(2, 18))
        right = tk.Frame(top, bg=base)
        right.pack(side="left")
        mixer = Mixer(right, mixed, ("Main", "Second", "Accent"))
        mixer.pack()

        def surprise():
            mixed[:] = matching()
            mixer.paint()
        neon.push(right, "Surprise me", surprise, "pink", 130, 34).pack(anchor="e", pady=(8, 0))
        for title, key, choices in (("Background", "motif", list(neon.MOTIFS)), ("Corners", "corner", list(neon.CORNERS))):
            line = tk.Frame(card, bg=base)
            line.pack(fill="x", padx=8, pady=(8, 0))
            neon.words(line, title, 14, bold=True).pack(side="left", padx=(4, 12))
            neon.LiquidNav(line, choices, lambda value, key=key: state.__setitem__(key, value), start=state[key], height=42, size=13).pack(side="right")
        line = tk.Frame(card, bg=base)
        line.pack(fill="x", padx=2, pady=(8, 0))
        line.grid_columnconfigure((0, 1), weight=1, uniform="x")
        neon.LiquidSlider(line, "Light", "How strongly everything glows.", glow, 0, 100, unit=" %").grid(row=0, column=0, sticky="ew", padx=(0, 12))
        neon.LiquidSlider(line, "Tint", "How much color the black gets.", tint, 0, 100, unit=" %").grid(row=0, column=1, sticky="ew")

        def live():
            if not show.winfo_exists():
                return
            state["clock"] += .16 if neon.MOTION else 0
            with wearing("Your own", *look()):
                picture = mock(wide, high, state["clock"], d)
                shape = neon.outline(wide, high, 0, neon.corner(high, d))
            result = Image.new("RGB", (wide, high), base)
            result.paste(picture, mask=shape)
            if getattr(show, "photo", None) is None:
                show.photo = neon.photo(result)
                show.configure(image=show.photo)
            else:
                show.photo.paste(result)
            show.after(70, live)
        live()
    if neon.ask(widget, "Your own look", "", ("Use it", "Cancel"), body=body) != 0:
        return None
    return look()
