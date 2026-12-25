"""Descriptions from Modrinth and CurseForge, shown in the launcher's own look instead of a web page."""
import re
import tkinter as tk
import webbrowser
from html.parser import HTMLParser

import customtkinter as ctk
from PIL import Image

import catalog
import neon

LINK = re.compile(r"\[((?:[^\[\]]|\[[^\]]*\])*)\]\(\s*<?([^\s)>]+)>?[^)]*\)")
PICTURE = re.compile(r"!\[([^\]]*)\]\(\s*<?([^\s)>]+)>?[^)]*\)")


def to_html(text):
    """The parts of Markdown that descriptions use. HTML inside stays as it is."""
    result, code, open_line = [], False, False

    def inline(line):
        line = PICTURE.sub(r'<img src="\2">', line)
        line = LINK.sub(r'<a href="\2">\1</a>', line)
        line = re.sub(r"(?<![\"'=(>])\bhttps?://[^\s<)\"']+", lambda m: f'<a href="{m[0]}">{m[0]}</a>', line) if "<a " not in line and "<img" not in line else line
        line = re.sub(r"`([^`]+)`", r"<code>\1</code>", line)
        line = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"<b>\2</b>", line)
        return re.sub(r"(?<![\w*])([*_])(?=[^\s*_])([^*\n]+?)(?<=\S)\1(?![\w*])", r"<i>\2</i>", line)
    for line in text.replace("\r", "").split("\n"):
        bare = line.strip()
        if bare.startswith(("```", "~~~")):
            result.append("</pre>" if code else "<pre>")
            code, open_line = not code, False
        elif code:
            result.append(line.replace("&", "&amp;").replace("<", "&lt;") + "\n")
        elif not bare:
            result.append("<p>")
            open_line = False
        elif re.match(r"#{1,6}\s*\S", bare):
            result.append("<h2>" + inline(bare.strip("# ")) + "</h2>")
        elif re.fullmatch(r"([-*_] ?){3,}|=+", bare) or re.fullmatch(r"[|:\- ]+", bare):
            result.append("<p>")
        elif re.match(r"([-*+]|\d+[.)])\s", bare):
            result.append("<li>" + inline(re.sub(r"^([-*+]|\d+[.)])\s+", "", bare)) + "</li>")
            open_line = False
        else:
            bare = bare.lstrip("> ") if bare.startswith(">") else bare.strip("|").replace("|", " · ") if bare.startswith("|") else bare
            result.append((" " if open_line else "") + inline(bare) + ("<br>" if line.endswith(("  ", "\\")) or bare != line.strip() else ""))
            open_line = True
    return "".join(result)


class Reader(HTMLParser):
    """Turns HTML into (text, styles, link) parts, with ("", "image", address) for pictures."""
    BLOCKS = {"p", "div", "br", "tr", "table", "ul", "ol", "center", "details", "summary", "blockquote", "hr", "section"}

    def __init__(self, text):
        super().__init__()
        self.parts, self.styles, self.links, self.quiet, self.gap = [], [], [], 0, 2
        self.feed(text)
        self.close()

    def line(self, count=1):
        if self.gap < count:
            self.parts.append(("\n" * (count - self.gap), (), ""))
            self.gap = count

    def handle_starttag(self, tag, attributes):
        attributes = dict(attributes)
        if tag in ("script", "style", "iframe"):
            self.quiet += tag != "iframe"
        elif tag == "img":
            address = attributes.get("src") or ""
            if address.startswith("//"):
                address = "https:" + address
            if address.startswith("https://"):
                self.parts.append(("", "image", address))
        elif tag == "li":
            self.line()
            self.parts.append(("•  ", ("item",), ""))
            self.styles.append("item")
            self.gap = 3  # Swallow line breaks right behind the dot.
        elif re.fullmatch("h[1-6]", tag):
            self.line(2)
            self.styles.append("head")
        elif tag in ("b", "strong", "i", "em", "code", "pre"):
            self.styles.append({"strong": "b", "em": "i", "pre": "code"}.get(tag, tag))
            if tag == "pre":
                self.line()
        elif tag == "a":
            self.links.append(attributes.get("href") or "")
        elif tag in self.BLOCKS:
            self.line(1 if tag in ("br", "tr", "div") else 2)

    def handle_startendtag(self, tag, attributes):
        self.handle_starttag(tag, attributes)
        if tag not in ("img", "br", "hr"):
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        name = {"strong": "b", "em": "i", "pre": "code", "li": "item"}.get(tag, "head" if re.fullmatch("h[1-6]", tag) else tag)
        if tag in ("script", "style"):
            self.quiet = max(0, self.quiet - 1)
        elif tag == "a" and self.links:
            self.links.pop()
        elif name in self.styles:
            self.styles.reverse()
            self.styles.remove(name)
            self.styles.reverse()
            if name in ("head", "item") or tag == "pre":
                self.gap = 0 if self.gap == 3 else self.gap
                self.line()
        elif tag in self.BLOCKS and tag != "br":
            self.line()

    def handle_data(self, data):
        if self.quiet:
            return
        if "code" not in self.styles:
            data = re.sub(r"[\s\u200b]+", " ", data)
            if self.gap:
                data = data.lstrip()
        if data:
            self.parts.append((data, tuple(dict.fromkeys(self.styles)), self.links[-1] if self.links else ""))
            self.gap = 1 if data.endswith("\n") else 0


class Article(neon.Panel):
    """Scrolling text with pictures. Links open in the normal browser."""

    def __init__(self, master, post, load):
        super().__init__(master, neon.CARD)
        self.post, self.load, self.count, self.photos = post, load, 0, []
        s = self.s
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        size = round(14.5 * s)
        self.text = tk.Text(self, bg=self.fill, fg=neon.TEXT_SOFT, relief="flat", bd=0, highlightthickness=0, wrap="word", font=(neon.FONT, -size), padx=round(12 * s),
                            pady=4, spacing2=round(3 * s), spacing3=round(3 * s), state="disabled", cursor="arrow", selectbackground=neon.SELECT, width=10, height=4)
        self.text.grid(row=0, column=0, sticky="nsew", padx=(round(16 * s), 0), pady=round(18 * s))
        bar = ctk.CTkScrollbar(self, command=self.text.yview, fg_color=self.fill, width=12)
        bar.grid(row=0, column=1, sticky="ns", padx=(0, 10), pady=22)
        self.text.configure(yscrollcommand=bar.set)
        self.text.tag_configure("head", font=(neon.HEAD, -round(20 * s), "bold"), foreground=neon.TEXT, spacing1=round(10 * s), spacing3=round(6 * s))
        self.text.tag_configure("b", font=(neon.FONT, -size, "bold"), foreground=neon.TEXT)
        self.text.tag_configure("i", font=(neon.FONT, -size, "italic"))
        self.text.tag_configure("code", font=(neon.MONO, -round(13 * s)), foreground=neon.mix(neon.CYAN, "#FFFFFF", .4))
        self.text.tag_configure("item", lmargin1=round(14 * s), lmargin2=round(30 * s))
        self.text.tag_configure("link", foreground=neon.CYAN)
        self.text.tag_configure("small", foreground=neon.MUTED)

    def show(self, body, html=False, pictures=()):
        """pictures come first, side by side."""
        text = self.text
        text.configure(state="normal")
        text.delete("1.0", "end")
        for tag in text.tag_names():
            if tag.startswith("link-"):
                text.tag_delete(tag)
        self.photos, self.count = [], self.count + 1
        links = 0
        for address in pictures[:3]:
            self.fetch(address, 270, 152)
        if pictures:
            text.insert("end", "\n")
        parts = Reader(body[:80000] if html else to_html(body[:80000])).parts
        shown = 0
        for words, styles, link in parts:
            if styles == "image":
                shown += 1
                if shown <= 24:
                    self.fetch(link, 620, 420)
            elif link.startswith("https://"):
                tag, links = f"link-{links}", links + 1
                text.insert("end", words, (*styles, "link", tag))
                text.tag_bind(tag, "<Button-1>", lambda event, link=link: webbrowser.open(link))
                text.tag_bind(tag, "<Enter>", lambda event: text.configure(cursor="hand2"))
                text.tag_bind(tag, "<Leave>", lambda event: text.configure(cursor="arrow"))
            else:
                text.insert("end", words, styles)
        text.configure(state="disabled")
        text.yview_moveto(0)

    def note(self, words):
        """A single line, such as Loading."""
        self.count += 1
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("end", neon.t(words), ("small",))
        self.text.configure(state="disabled")

    def fetch(self, address, wide, high):
        """Keep the place now and fill it once the picture arrived."""
        number, mark = self.count, f"picture-{len(self.text.mark_names())}-{self.count}"
        self.text.mark_set(mark, "end-1c")
        self.text.mark_gravity(mark, "left")
        s = self.s

        def work():
            try:
                image = catalog.image(address, (round(wide * s * neon.K), round(high * s * neon.K)))
            except Exception:
                return  # An address the launcher does not load from, or no picture at all.
            if image is not None and image.width > 40:
                small = min(1, wide * s / image.width, high * s / image.height)  # Never larger than it was made.
                size = round(image.width * small) * neon.K, round(image.height * small) * neon.K
                sharp = image if neon.K == 1 else image.resize(size, Image.LANCZOS)
                self.post(lambda: self.place_picture(sharp, mark, number))
        self.load(work)

    def place_picture(self, image, mark, number):
        if not self.winfo_exists() or number != self.count:
            return
        corner = Image.new("L", (image.width * 2, image.height * 2))
        neon.ImageDraw.Draw(corner).rounded_rectangle([0, 0, corner.width - 1, corner.height - 1], radius=28 * self.s * neon.K, fill=255)
        image.putalpha(neon.ImageChops.multiply(image.getchannel("A"), corner.resize(image.size, Image.LANCZOS)))
        photo = neon.photo(image)
        self.photos.append(photo)
        self.text.configure(state="normal")
        self.text.image_create(mark, image=photo, padx=4, pady=4)
        self.text.configure(state="disabled")
