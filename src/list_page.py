"""The Server list page: an animated preview, texts with colours and movement, and pictures that change."""
import json
import random
import re
import tkinter as tk
import uuid
from tkinter import filedialog
from tkinter import font as tkfont

from PIL import Image, ImageOps, ImageSequence

import listing
import neon
import studio
import trust
from lang import t

NIGHT = "#0B0B0D"
BLENDS = [("#00F0FF", "#FF2BD6"), ("#FF512F", "#FFD21F"), ("#00C6FF", "#0050FF"), ("#B8FF1F", "#00FFA8"), ("#FFF3B0", "#FF9A1F"), ("#FF9BD2", "#8B5CFF"),
          ("#FF3B3B", "#FFB000", "#F6FF3B", "#3BFF6B", "#3BC8FF", "#A04BFF")]
SIGNS = "★ ✦ ⚔ ☠ ❤ ♦ ♫ ☀ ☾ ⚡ ► « » ● ➜ ✔".split()
STYLES = [("Bold", "l"), ("Italic", "o"), ("Underline", "n"), ("Strike", "m"), ("Flicker", "k")]
MAGIC = "abcdefhknopqrsuvxyz0123456789#$%&"


class Preview(tk.Canvas, neon.Ticker):
    """The entry as Minecraft shows it. It steps through the texts and pictures, and flickering letters flicker."""

    def __init__(self, master, name, limit, get):
        self.s = s = neon.scale_of(master)
        super().__init__(master, bg=neon.BG, height=round(134 * s), width=10, highlightthickness=0, bd=0)
        self.name, self.limit, self.get = name, limit, get
        self.turn, self.rest, self.beat, self.photo = 0, 0.0, 0.0, None
        self.fonts = {(bold, italic): tkfont.Font(self, (neon.FONT, -round(17 * s), " ".join(["bold"] * bold + ["italic"] * italic) or "normal")) for bold in (0, 1) for italic in (0, 1)}
        self.bind("<Configure>", lambda event: self.draw())
        self.wake()

    def frame(self, dt):
        if not self.winfo_viewable():
            return .4
        frames, pictures = self.get()
        self.rest += dt
        if self.rest > 2.4 and (len(frames) > 1 or len(pictures) > 1):
            self.rest, self.turn = 0.0, self.turn + 1
            self.draw()
        elif neon.MOTION and any("§k" in frame for frame in frames):
            self.draw()
        return .09

    def draw(self):
        width, height, s = self.winfo_width(), self.winfo_height(), self.s
        if width < 100:
            return
        frames, pictures = self.get()
        self.delete("all")
        key = (width, height, neon.LOOK)
        if self.photo is None or self.photo[0] != key:
            d = s * neon.K
            self.photo = key, neon.photo(neon.Pane(width * neon.K, height * neon.K, neon.BG, NIGHT, inset=round(3 * d), s=d, shine=1).still)
        self.create_image(0, 0, image=self.photo[1], anchor="nw")
        side = round(92 * s)
        picture = pictures[self.turn % len(pictures)] if pictures else None
        if picture is not None:
            self.create_image(20 * s, height / 2, image=picture, anchor="w")
        else:
            self.create_rectangle(20 * s, height / 2 - side / 2, 20 * s + side, height / 2 + side / 2, fill=neon.SOFT, outline="")
            for x, y in ((side * .2, 0), (0, side * .2)):
                self.create_line(20 * s + side / 2 - x, height / 2 - y, 20 * s + side / 2 + x, height / 2 + y, fill=neon.CYAN, width=round(5 * s))
        left, top = 34 * s + side, 33 * s
        self.create_text(left, top, text=self.name, anchor="w", fill="#FFFFFF", font=self.fonts[0, 0])
        for bar in range(5):
            x = width - 46 * s + bar * 5 * s
            self.create_rectangle(x, top + 6 * s - (bar + 1) * 3 * s, x + 3 * s, top + 6 * s, fill="#55FF55", outline="")
        self.create_text(width - 54 * s, top, text=f"0/{self.limit}", anchor="e", fill="#AAAAAA", font=self.fonts[0, 0])
        x, y = left, top + 27 * s
        for part, color, style in listing.parse(frames[self.turn % len(frames)] if frames else listing.PLAIN):
            font = self.fonts[int("l" in style), int("o" in style)]
            for index, piece in enumerate(part.split("\n")):
                if index:
                    x, y = left, y + 25 * s
                if not piece or y > height:
                    continue
                wide = font.measure(piece)
                shown = "".join(random.choice(MAGIC) if letter != " " else " " for letter in piece) if "k" in style else piece
                self.create_text(x, y, text=shown, anchor="w", fill=color or "#AAAAAA", font=font)
                for code, shift in (("n", 9), ("m", 0)):
                    if code in style:
                        self.create_line(x, y + shift * s, x + wide, y + shift * s, fill=color or "#AAAAAA", width=max(1, round(1.4 * s)))
                x += wide


class ListPage:
    def console_folder(self):
        return self.core.APP_DIR

    def load_list(self):
        """The saved entry. Older servers bring the description from server.properties and the texts of RandomMOTD."""
        data = listing.load(self.console_folder())
        if not data["frames"]:
            data["frames"] = [self.core.decode_motd_value(self.read_property_value("motd", listing.PLAIN))]
            try:
                groups = json.loads((self.folder / "config/random_motd.json").read_text(encoding="utf-8"))["motds"]
                data["frames"] += [str(frame) for frame in groups[0] if str(frame) not in data["frames"]]
            except (OSError, ValueError, KeyError, IndexError, TypeError):
                pass
        return data

    def _page_server_list(self, page):
        self.entry = self.load_list()
        self.frame_at, self.picture_at = 0, 0
        head = tk.Frame(page, bg=neon.BG)
        head.pack(fill="x", pady=(0, 10))
        neon.words(head, "This is how friends see your server", 24, bold=True).pack(side="left", padx=8)
        neon.push(head, "Save", self.save_list, "primary", 110, 42).pack(side="right", padx=4)
        page = neon.scroller(page)
        page.grid_columnconfigure(0, weight=1)
        s = neon.scale_of(self.root)
        self.thumbs = []
        self.preview = Preview(page, self.folder.name, self.rule("max-players", 20), self.shown_list)
        self.preview.grid(row=0, column=0, sticky="ew", padx=4)
        self.live_list = tk.BooleanVar(value=self.entry["on"])
        neon.LitTile(page, "Living entry", "Shows the next text and picture at every refresh, with exact colors. Changes count without a restart. "
                     "Off: only the first text and picture, in Minecraft's 16 colors.", self.live_list, self.switch_list, height=78).grid(row=1, column=0, sticky="ew", pady=(8, 0))

        line = tk.Frame(page, bg=neon.BG)
        line.grid(row=2, column=0, sticky="ew", padx=8, pady=(20, 6))
        neon.words(line, "Texts", 16, bold=True).pack(side="left")
        neon.push(line, "Add a text", self.add_frame, "secondary", 110, 36).pack(side="right")
        neon.LiquidNav(line, list(listing.ORDERS), lambda value: self.entry.update(order=value), start=self.entry["order"], height=42, size=13).pack(side="right", padx=10)
        self.frame_rows = neon.Rows(page, on_extra=self.drop_frame, on_open=self.open_frame, height=50, raw=True)
        self.frame_rows.grid(row=3, column=0, sticky="ew")

        shell = neon.Panel(page, NIGHT)
        shell.grid(row=4, column=0, sticky="ew", padx=4, pady=(10, 0))
        self.motd_text = tk.Text(shell, height=2, bg=NIGHT, fg="#AAAAAA", insertbackground="#FFFFFF", relief="flat", bd=0, highlightthickness=0, undo=True,
                                 font=(neon.FONT, -round(17 * s)), wrap="none", selectbackground=neon.SELECT, spacing1=round(3 * s), spacing3=round(3 * s))
        self.motd_text.pack(fill="x", padx=20, pady=14)
        self.motd_text.bind("<Return>", lambda event: "break" if int(self.motd_text.index("end-1c").split(".")[0]) > 1 else None)
        self.motd_text.bind("<<Modified>>", self.typed_motd)
        self.style_tags(self.motd_text, 17 * s)
        tools = tk.Frame(page, bg=neon.BG)
        tools.grid(row=5, column=0, sticky="w", padx=4, pady=(8, 0))
        for index, (code, color) in enumerate(listing.MC_COLORS.items()):
            self.swatch(tools, (color,), lambda color=color: self.paint_motd(color)).grid(row=0, column=index, padx=1)
        neon.push(tools, "Any color", self.any_color, "pink", 100, 34).grid(row=0, column=16, padx=(10, 0))
        blends = tk.Frame(page, bg=neon.BG)
        blends.grid(row=6, column=0, sticky="w", padx=4, pady=(6, 0))
        for blend in BLENDS:
            self.swatch(blends, blend, lambda blend=blend: self.blend_motd(blend), 72).pack(side="left", padx=1)
        neon.push(blends, "Own blend", self.own_blend, "pink", 100, 34).pack(side="left", padx=(10, 0))
        styles = tk.Frame(page, bg=neon.BG)
        styles.grid(row=7, column=0, sticky="w", padx=6, pady=(8, 0))
        for text, code in STYLES + [("Center", ""), ("Plain", "r")]:
            neon.push(styles, text, (lambda code=code: self.paint_motd(code)) if code else self.center_motd, "secondary", 80, 34).pack(side="left", padx=(0, 6))
        signs = tk.Frame(page, bg=neon.BG)
        signs.grid(row=8, column=0, sticky="w", padx=6, pady=(8, 0))
        for sign in SIGNS:
            label = tk.Label(signs, text=sign, bg=neon.BG, fg=neon.TEXT_SOFT, font=("Segoe UI Symbol", -round(18 * s)), width=2, cursor="hand2")
            label.bind("<Button-1>", lambda event, sign=sign: self.motd_text.insert("insert", sign, self.motd_text.tag_names("insert-1c") if self.motd_text.compare("insert", ">", "1.0") else ()))
            label.bind("<Enter>", lambda event: event.widget.configure(fg=neon.CYAN))
            label.bind("<Leave>", lambda event: event.widget.configure(fg=neon.TEXT_SOFT))
            label.pack(side="left")
        neon.words(page, "Mark words, then pick a color or style. Without a mark it counts for the whole text. Flickering letters never stand still.", 13, neon.MUTED, fit=True).grid(
            row=9, column=0, sticky="ew", padx=10, pady=(8, 0))

        line = tk.Frame(page, bg=neon.BG)
        line.grid(row=10, column=0, sticky="ew", padx=8, pady=(22, 6))
        neon.words(line, "Pictures", 16, bold=True).pack(side="left")
        for text, command, kind in (("Add pictures", self.choose_icon, "secondary"), ("Turn", self.turn_icon, "quiet"), ("Remove", self.drop_icon, "quiet")):
            neon.push(line, text, command, kind, 84, 36).pack(side="right", padx=(6, 0))
        self.strip = tk.Frame(page, bg=neon.BG)
        self.strip.grid(row=11, column=0, sticky="w", padx=6)
        neon.words(page, "Several pictures or a GIF take turns. You can also drop them here.", 13, neon.MUTED).grid(row=12, column=0, sticky="w", padx=10, pady=(6, 0))

        neon.words(page, "When friends point at the player count", 16, bold=True).grid(row=13, column=0, sticky="w", padx=8, pady=(22, 6))
        shell = neon.Panel(page, NIGHT)
        shell.grid(row=14, column=0, sticky="ew", padx=4, pady=(0, 10))
        self.hover_text = tk.Text(shell, height=3, bg=NIGHT, fg=neon.TEXT_SOFT, insertbackground="#FFFFFF", relief="flat", bd=0, highlightthickness=0, undo=True,
                                  font=(neon.FONT, -round(15 * s)), wrap="word", selectbackground=neon.SELECT)
        self.hover_text.pack(fill="x", padx=20, pady=12)
        self.hover_text.insert("1.0", self.entry["hover"])
        self.show_icons()
        self.load_motd(self.entry["frames"][0])
        self.show_frames()

    def swatch(self, master, colors, command, wide=32):
        """A slanted chip of colour."""
        s = neon.scale_of(master)
        width, height, lean = round(wide * s), round(30 * s), round(8 * s)
        canvas = tk.Canvas(master, width=width, height=height, bg=neon.BG, highlightthickness=0, bd=0, cursor="hand2")
        width, height, lean, s = width * neon.K, height * neon.K, lean * neon.K, s * neon.K  # From here on in dots.
        shape = Image.new("L", (width * 3, height * 3))
        neon.ImageDraw.Draw(shape).polygon([(lean * 3, 9), (width * 3 - 6, 9), ((width - lean) * 3 - 6, height * 3 - 9), (0, height * 3 - 9)], fill=255)
        shape = shape.resize((width, height), Image.LANCZOS)
        paint = neon.gradient(width, height, *colors) if len(colors) > 1 else Image.new("RGB", (width, height), neon.mix(colors[0], "#FFFFFF", .12) if colors[0] == "#000000" else colors[0])
        pictures = []
        for glow in (0, 1):
            picture = Image.new("RGB", (width, height), neon.BG)
            if glow:
                picture.paste(paint, mask=shape.filter(neon.ImageFilter.GaussianBlur(3 * s)))
            picture.paste(paint, mask=shape)
            pictures.append(neon.photo(picture))
        item = canvas.create_image(0, 0, anchor="nw", image=pictures[0])
        canvas.bind("<Enter>", lambda event: canvas.itemconfigure(item, image=pictures[1]))
        canvas.bind("<Leave>", lambda event: canvas.itemconfigure(item, image=pictures[0]))
        canvas.bind("<Button-1>", lambda event: command())
        return canvas

    # Text

    def style_tags(self, text, size):
        for bold in (0, 1):
            for italic in (0, 1):
                style = " ".join(["bold"] * bold + ["italic"] * italic) or "normal"
                text.tag_configure(f"font{bold}{italic}", font=(neon.FONT, -round(size), style))
        text.tag_configure("style-n", underline=True)
        text.tag_configure("style-m", overstrike=True)
        text.tag_configure("style-k", background="#2A1B3D")
        text.tag_raise("sel")

    def color_tag(self, color):
        name = "color" + color
        self.motd_text.tag_configure(name, foreground=color)
        self.motd_text.tag_raise("sel")
        return name

    def load_motd(self, value):
        text = self.motd_text
        text.delete("1.0", "end")
        for part, color, style in listing.parse(value):
            tags = [f"font{int('l' in style)}{int('o' in style)}"] + ([self.color_tag(color)] if color else []) + ["style-" + code for code in style if code in "nmk"]
            text.insert("end", part, tuple(tags))
        text.edit_reset()
        text.edit_modified(False)

    def marked(self):
        text = self.motd_text
        try:
            return text.index("sel.first"), text.index("sel.last")
        except tk.TclError:
            return "1.0", "end-1c"

    def letters(self, start, end):
        while self.motd_text.compare(start, "<", end):
            after = self.motd_text.index(start + "+1c")
            yield start, after
            start = after

    def retag(self, start, after, change):
        """Change the tags of one letter. change(set of tags) returns the new set."""
        text = self.motd_text
        before = set(text.tag_names(start)) - {"sel"}
        wanted = change(set(before))
        for tag in before - wanted:
            text.tag_remove(tag, start, after)
        for tag in wanted - before:
            text.tag_add(tag, start, after)

    def paint_motd(self, code):
        """Style the marked words, or everything when nothing is marked. A second press takes a style off."""
        start, end = self.marked()
        color = self.color_tag(code) if code.startswith("#") else ""
        spots = list(self.letters(start, end))
        font = lambda tags: next((tag for tag in tags if tag.startswith("font")), "font00")
        place = {"l": 4, "o": 5}.get(code)
        has = lambda spot: font(self.motd_text.tag_names(spot))[place] == "1" if place else "style-" + code in self.motd_text.tag_names(spot)
        add = not color and code != "r" and not all(has(spot) for spot, _ in spots)

        def change(tags):
            if color:
                return {tag for tag in tags if not tag.startswith("color")} | {color}
            if code == "r":
                return {"font00"}
            if place:
                old = font(tags)
                return (tags - {old}) | {old[:place] + str(int(add)) + old[place + 1:]}
            return tags | {"style-" + code} if add else tags - {"style-" + code}
        for spot, after in spots:
            self.retag(spot, after, change)
        self.typed_motd()
        self.motd_text.focus_set()

    def blend_motd(self, colors):
        """Every letter gets its own colour between the given ones."""
        spots = [(spot, after) for spot, after in self.letters(*self.marked()) if self.motd_text.get(spot) != "\n"]
        for index, (spot, after) in enumerate(spots):
            place = index / max(1, len(spots) - 1) * (len(colors) - 1)
            step = min(len(colors) - 2, int(place))
            tag = self.color_tag(neon.mix(colors[step], colors[step + 1], place - step).upper())
            self.retag(spot, after, lambda tags: {old for old in tags if not old.startswith("color")} | {tag})
        self.typed_motd()
        self.motd_text.focus_set()

    def any_color(self):
        picked = studio.pick(self.root, "Pick a color", [getattr(self, "own_color", neon.CYAN)])
        if picked:
            self.own_color = picked[0]
            self.paint_motd(picked[0])

    def own_blend(self):
        picked = studio.pick(self.root, "Make a blend", getattr(self, "own_colors", [neon.CYAN, neon.MAGENTA]), ("From", "To"))
        if picked:
            self.own_colors = picked
            self.blend_motd(picked)

    def center_motd(self):
        """Minecraft has no centering, so spaces do it. Its lines are about 45 letters wide."""
        text = self.motd_text
        for number in range(1, int(text.index("end-1c").split(".")[0]) + 1):
            line = text.get(f"{number}.0", f"{number}.end")
            bare = line.strip()
            text.delete(f"{number}.0", f"{number}.{len(line) - len(line.lstrip())}")
            text.delete(f"{number}.{len(bare)}", f"{number}.end")
            bold = sum("font1" in " ".join(text.tag_names(f"{number}.{index}")) for index in range(len(bare)))
            width = sum({" ": 4, "i": 2, "l": 3, "t": 4, "!": 2, ".": 2, ",": 2, "'": 2, "I": 4, "k": 5, "f": 5}.get(letter, 6) for letter in bare) + bold
            text.insert(f"{number}.0", " " * max(0, round((268 - width) / 2 / 4)))
        self.typed_motd()

    def motd_value(self):
        result, last = "", ("", "font00", "")
        for spot, _ in self.letters("1.0", "end-1c"):
            letter, tags = self.motd_text.get(spot), self.motd_text.tag_names(spot)
            now = (next((tag[5:] for tag in tags if tag.startswith("color")), ""), next((tag for tag in tags if tag.startswith("font")), "font00"),
                   "".join(code for code in "nmk" if "style-" + code in tags))
            if now != last and letter != "\n":
                code = next((code for code, color in listing.MC_COLORS.items() if color == now[0]), "")
                result += "§" + (code or now[0] or "r") + ("§l" if now[1][4] == "1" else "") + ("§o" if now[1][5] == "1" else "") + "".join("§" + style for style in now[2])
                last = now
            result += letter
        return result

    def typed_motd(self, event=None):
        """The preview and the list follow every letter."""
        if event is not None and not self.motd_text.edit_modified():
            return
        self.motd_text.edit_modified(False)
        self.entry["frames"][self.frame_at] = self.motd_value()
        self.preview.turn, self.preview.rest = self.frame_at + len(self.entry["frames"]) * self.picture_at, 0.0
        self.preview.draw()
        self.show_frames()

    def shown_list(self):
        frames = self.entry["frames"] if self.live_list.get() else [listing.classic(self.entry["frames"][0])]
        return frames, self.thumbs if self.live_list.get() else self.thumbs[:1]

    def show_frames(self):
        frames = self.entry["frames"]
        self.frame_rows.configure(height=round((50 * len(frames) + 4) * neon.scale_of(self.root)))
        bare = lambda text: "  /  ".join(filter(None, (" ".join(line.split()) for line in re.sub("§(#[0-9A-Fa-f]{6}|.)", "", text).split("\n"))))
        self.frame_rows.set([neon.Row(bare(frame) or t("Empty"), symbol="chevron-right" if index == self.frame_at else "file-text", extra="trash-2" if len(frames) > 1 else "",
                                      badge="You are editing this" if index == self.frame_at and len(frames) > 1 else "", data=index) for index, frame in enumerate(frames)], keep=True)

    def open_frame(self, row):
        self.frame_at = row.data
        self.load_motd(self.entry["frames"][row.data])
        self.preview.turn, self.preview.rest = row.data, 0.0
        self.preview.draw()
        self.show_frames()
        self.motd_text.focus_set()

    def add_frame(self):
        self.entry["frames"].append(self.motd_value())
        self.open_frame(neon.Row("", data=len(self.entry["frames"]) - 1))
        self.suggest_live()

    def drop_frame(self, row):
        if len(self.entry["frames"]) > 1:
            del self.entry["frames"][row.data]
            self.open_frame(neon.Row("", data=min(self.frame_at, len(self.entry["frames"]) - 1)))

    # Pictures

    def show_icons(self):
        for child in self.strip.winfo_children():
            child.destroy()
        s = neon.scale_of(self.root) * neon.K
        self.thumbs, self.icons = [], listing.pictures(self.console_folder(), self.entry)
        self.picture_at = min(self.picture_at, max(0, len(self.icons) - 1))
        for index, path in enumerate(self.icons):
            try:
                with Image.open(path) as source:
                    picture = source.convert("RGBA")
            except (OSError, ValueError):
                picture = Image.new("RGBA", (64, 64), neon.SOFT)
            for side, dark in ((round(92 * s), NIGHT), (round(58 * s), neon.BG)):
                back = Image.new("RGB", (side, side), dark)
                scaled = picture.resize((side, side), Image.LANCZOS)
                back.paste(scaled, mask=scaled)
                if side == round(92 * s):
                    self.thumbs.append(neon.photo(back))
            label = tk.Label(self.strip, bd=0, bg=neon.CYAN if index == self.picture_at else neon.BG, cursor="hand2", padx=2, pady=2)
            label.photo = neon.photo(back)
            label.configure(image=label.photo)
            label.grid(row=index // 12, column=index % 12, padx=3, pady=3)
            label.bind("<Button-1>", lambda event, index=index: (setattr(self, "picture_at", index), self.show_icons(), setattr(self.preview, "turn", index)))
        self.preview.draw()

    def add_icon(self, image):
        """The first picture becomes the server's own. More join the rotation."""
        small = ImageOps.fit(image.convert("RGBA"), (64, 64), method=Image.LANCZOS)
        own = self.server_icon_path()
        if own.is_file():
            path = self.console_folder() / "pictures" / f"{uuid.uuid4().hex[:12]}.png"
            path.parent.mkdir(exist_ok=True)
            self.entry["pictures"].append(path.name)
        else:
            path = own
        self.write_icon(small, path)

    @staticmethod
    def write_icon(small, path):
        small.save(path, format="PNG", optimize=True)
        if path.stat().st_size > 16000:
            small.convert("RGB").quantize(160).save(path, format="PNG", optimize=True)

    def choose_icon(self):
        paths = filedialog.askopenfilenames(parent=self.root, title=t("Choose pictures"), filetypes=[(t("Pictures"), "*.png *.jpg *.jpeg *.webp *.bmp *.gif")])
        if paths:
            self.add_pictures(paths)

    def add_pictures(self, paths):
        count = 0
        for path in paths:
            try:
                with Image.open(path) as image:
                    # Phones put a second picture for bright screens into their photos. That is no animation.
                    moves = getattr(image, "is_animated", False) and image.format != "MPO"
                    frames = [frame.convert("RGBA") for frame in ImageSequence.Iterator(image)] if moves else [ImageOps.exif_transpose(image)]
                    for frame in frames[::max(1, -(-len(frames) // 12))]:
                        self.add_icon(frame)
                        count += 1
            except (OSError, ValueError):
                self.say("That picture could not be opened. The file is damaged or of a kind the launcher does not know. Try a PNG or JPG.", neon.RED)
                return
        self.picture_at = len(self.entry["pictures"])
        self.keep_pictures()
        if len(self.icons) > 1:
            self.suggest_live()
        elif count:
            self.say("Picture saved." if self.process is None or self.relay else "Picture saved. Friends see it after a restart.", neon.LIME)

    def keep_pictures(self):
        """Pictures are saved at once, without the texts that are still being written."""
        saved = self.load_list()
        saved.update(pictures=self.entry["pictures"])
        self.store_list(saved)
        self.show_icons()

    def turn_icon(self):
        if not self.icons:
            self.choose_icon()
            return
        path = self.icons[self.picture_at]
        with Image.open(path) as image:
            turned = image.convert("RGBA").rotate(-90)
        self.write_icon(turned, path)
        self.keep_pictures()

    def drop_icon(self):
        if not self.icons:
            return
        path = self.icons[self.picture_at]
        if path == self.server_icon_path() and self.entry["pictures"]:  # The next one moves up.
            name = self.entry["pictures"].pop(0)
            (self.console_folder() / "pictures" / name).replace(path)
        else:
            self.entry["pictures"] = [name for name in self.entry["pictures"] if name != path.name]
            path.unlink()
        self.keep_pictures()

    # Saving

    def store_list(self, data):
        try:
            listing.save(self.console_folder(), data)
        except OSError as exc:
            self.say(trust.explain(exc, "server.properties"), neon.RED)
            return False
        return True

    def needs_live(self):
        return len(self.entry["frames"]) > 1 or len(self.entry["pictures"]) > 0 or bool(self.entry["hover"].strip()) or any("§#" in frame for frame in self.entry["frames"])

    def suggest_live(self):
        if not self.live_list.get():
            self.say("Turn on the living entry so friends see this.", None, "Turn on", lambda: (self.live_list.set(True), self.switch_list()))

    def save_list(self):
        self.entry["frames"][self.frame_at] = self.motd_value()
        self.entry["hover"] = self.hover_text.get("1.0", "end-1c").strip()
        self.entry["on"] = self.live_list.get()
        if not self.store_list(self.entry):
            return
        first = self.core.encode_motd_value(listing.classic(self.entry["frames"][0]) or listing.PLAIN)
        changed = first != self.read_property_value("motd")
        if changed:
            self.update_property_value("motd", first)
            self.keep_rule("motd", first)
        if self.relay:
            self.say("Saved. Friends see it at their next refresh.", neon.LIME)
        elif self.needs_live() and not self.entry["on"]:
            self.suggest_live()
        elif self.process is None or not changed:
            self.say("Saved", neon.LIME)
        else:
            self.say("Saved. The server uses it after a restart.", None, "Restart now", self.restart_server)

    def switch_list(self):
        """The relay starts and stops together with Minecraft."""
        if self.live_list.get():
            if self.read_property_value("prevent-proxy-connections") == "true":
                self.update_property_value("prevent-proxy-connections", "false")  # It would turn away everyone who comes through the relay.
                self.keep_rule("prevent-proxy-connections", "false")
        self.entry["on"] = self.live_list.get()
        self.save_list()
        self.preview.draw()
        if self.process is not None and bool(self.relay) != self.entry["on"]:
            self.say("Saved. The server uses it after a restart.", None, "Restart now", self.restart_server)
        elif self.entry["on"]:
            self.say("The living entry is on. Windows may ask once whether friends may connect. Allow it.", neon.LIME, seconds=9)