"""Draws the app's icon (voxtide.icns) and the picture behind the disk image (disk.png, disk@2x.png).

They are part of the repository, so this only has to run after a change here: python mac/art.py
"""
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "src"), str(HERE.parent / "src/design/vendor")]
import neon

neon.use("Neon")
FONTS = HERE.parent / "src/design/fonts"


def glow(size, places, blur):
    """Soft coloured light on black. places: x, y, radius, colour, strength, all but the colour from 0 to 1."""
    w, h = size
    picture = Image.new("RGB", size, "#040409")
    for x, y, r, color, power in places:
        light = Image.new("L", size, 0)
        reach = r * w
        ImageDraw.Draw(light).ellipse([x * w - reach, y * h - reach, x * w + reach, y * h + reach], fill=round(255 * power))
        light = light.filter(ImageFilter.GaussianBlur(blur * w))
        picture = ImageChops.screen(picture, Image.composite(Image.new("RGB", size, color), Image.new("RGB", size), light))
    return picture


def icon(size=1024):
    """The form of every Mac app: a rounded plate with some air around it."""
    big = size * 2
    plate = round(big * .8047)
    edge, radius = (big - plate) // 2, round(plate * .2237)
    form = Image.new("L", (big, big), 0)
    ImageDraw.Draw(form).rounded_rectangle([edge, edge, big - edge, big - edge], radius, fill=255)
    body = glow((big // 4, big // 4), ((.30, .28, .20, neon.CYAN, .42), (.74, .74, .22, neon.MAGENTA, .46), (.70, .26, .13, neon.VIOLET, .30)), .11).resize((big, big), Image.BICUBIC)
    ring = ImageChops.subtract(form, form.filter(ImageFilter.MinFilter(9)).filter(ImageFilter.GaussianBlur(3)))
    body.paste(neon.gradient(big, big, neon.mix(neon.CYAN, "#FFFFFF", .35), neon.mix(neon.MAGENTA, "#FFFFFF", .25)), (0, 0), ring.point(lambda v: round(v * .75)))
    cube = neon.logo(round(plate * .84), halo=True)
    body.paste(cube, ((big - cube.width) // 2, (big - cube.height) // 2), cube)
    result = Image.new("RGBA", (big, big))
    shade = Image.new("L", (big, big), 0)
    shade.paste(form.point(lambda v: round(v * .34)), (0, round(big * .010)))
    result.paste((0, 0, 0, 255), (0, 0), shade.filter(ImageFilter.GaussianBlur(big * .010)))
    result.paste(body, (0, 0), form)
    return result.resize((size, size), Image.LANCZOS)


def disk(scale):
    """The window people see after opening the download: drag the app on the left into the folder on the right."""
    w, h = 660 * scale, 440 * scale
    picture = glow((w, h), ((.12, .10, .16, neon.CYAN, .34), (.92, .92, .20, neon.MAGENTA, .36), (.55, .45, .16, neon.VIOLET, .10)), .10)
    pen = ImageDraw.Draw(picture)
    bold = lambda size: ImageFont.truetype(str(FONTS / "ChakraPetch-Bold.ttf"), size * scale)
    normal = lambda size: ImageFont.truetype(str(FONTS / "ChakraPetch-Medium.ttf"), size * scale)

    def line(y, text, font, color):
        pen.text((w / 2, y * scale), text, font=font, fill=color, anchor="mm")
    line(48, "Drag Voxtide into Applications", bold(25), neon.TEXT)
    line(78, "Zieh Voxtide in den Ordner Programme", normal(14), neon.TEXT_SOFT)
    # An arrow of light between the two icons
    form = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(form)
    y, left, right, thick, head = 195 * scale, 277 * scale, 383 * scale, 5 * scale, 17 * scale
    draw.line([left, y, right - 3 * scale, y], fill=255, width=thick)
    draw.line([(right - head, y - head), (right, y), (right - head, y + head)], fill=255, width=thick, joint="curve")
    for x, down in ((left, y), (right - head, y - head), (right - head, y + head)):
        draw.ellipse([x - thick / 2, down - thick / 2, x + thick / 2, down + thick / 2], fill=255)
    colors = Image.new("RGB", (w, h))
    colors.paste(neon.gradient(right - left + 2 * head, h, neon.CYAN, neon.MAGENTA), (left - head, 0))
    for mask in (form.filter(ImageFilter.GaussianBlur(9 * scale)), form):
        picture = ImageChops.screen(picture, Image.composite(colors, Image.new("RGB", (w, h)), mask))
    # The Finder writes the names under the icons in black or in white, so they get a ground on which both can be read.
    ground = Image.new("L", (w, h), 0)
    for x, wide in ((165, 92), (495, 120)):
        ImageDraw.Draw(ground).rounded_rectangle([(x - wide / 2) * scale, 265 * scale, (x + wide / 2) * scale, 290 * scale], 12 * scale, fill=255)
    picture.paste(Image.new("RGB", (w, h), "#7F86A8"), (0, 0), ground)
    pen = ImageDraw.Draw(picture)
    line(327, "macOS stops the first start, because Voxtide has no paid Apple certificate.", normal(13), neon.TEXT_SOFT)
    line(347, "System Settings  ›  Privacy & Security  ›  Open Anyway", bold(14), neon.TEXT)
    line(379, "macOS hält den ersten Start an, weil Voxtide kein bezahltes Apple-Zertifikat hat.", normal(13), neon.TEXT_SOFT)
    line(399, "Systemeinstellungen  ›  Datenschutz & Sicherheit  ›  Dennoch öffnen", bold(14), neon.TEXT)
    return picture


if __name__ == "__main__":
    full = icon()
    full.save(HERE / "voxtide.icns", append_images=[full.resize((n, n), Image.LANCZOS) for n in (512, 256, 128, 64, 32, 16)])
    for scale, name in ((1, "disk.png"), (2, "disk@2x.png")):
        disk(scale).save(HERE / name, dpi=(72 * scale, 72 * scale), optimize=True)
    if "--look" in sys.argv:
        full.save(Path(sys.argv[-1]) / "icon.png")
