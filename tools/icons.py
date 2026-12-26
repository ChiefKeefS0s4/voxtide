"""Draw icons of the Lucide set (https://lucide.dev, ISC license) into src/design/rendered/icons/light.

python tools/icons.py            draw every icon below
Copy the shapes from an icon's SVG file. Circles are written as "circle x y radius".
"""
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw

TARGET = Path(__file__).resolve().parent.parent / "src/design/rendered/icons/light"
SIZE, FINE = 48, 8
SMALL = {"smartphone"}  # With the same margin as the older icons of the menu on the left.
ICONS = {
    "house": ["M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8", "M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"],
    "compass": ["circle 12 12 10", "M16.24 7.76l-1.804 5.411a2 2 0 0 1-1.265 1.265L7.76 16.24l1.804-5.411a2 2 0 0 1 1.265-1.265z"],
    "map-pin": ["M20 10c0 4.993-5.539 10.193-7.399 11.799a1 1 0 0 1-1.202 0C9.539 20.193 4 14.993 4 10a8 8 0 0 1 16 0", "circle 12 10 3"],
    "undo-2": ["M9 14L4 9l5-5", "M4 9h10.5a5.5 5.5 0 0 1 0 11H11"],
    "gift": ["M4 8h16a1 1 0 0 1 1 1v2a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z", "M12 8v13", "M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7",
             "M7.5 8a2.5 2.5 0 0 1 0-5A4.8 8 0 0 1 12 8a4.8 8 0 0 1 4.5-5 2.5 2.5 0 0 1 0 5"],
    "vote": ["M9 12l2 2 4-4", "M5 7c0-1.1.9-2 2-2h10a2 2 0 0 1 2 2v12H5V7z", "M22 19H2"],
    "sparkles": ["M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .963 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.581a.5.5 0 0 1 0 .964L15.5 14.063a2 2 0 0 0-1.437 1.437l-1.582 6.135a.5.5 0 0 1-.963 0z",
                 "M20 3v4", "M22 5h-4", "M4 17v2", "M5 18H3"],
    "clock": ["circle 12 12 10", "M12 6v6l4 2"],
    "heart": ["M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7z"],
    "smartphone": ["M7 2h10a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z", "M12 18h.01"],
    "arrow-left": ["M12 19l-7-7 7-7", "M19 12H5"],
    "message": ["M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"],
}
TOKEN = re.compile(r"[A-Za-z]|-?(?:\d+\.\d+|\.\d+|\d+)")


def arc(x, y, rx, ry, turn, large, sweep, to_x, to_y):
    """Points on the part of an ellipse, as SVG describes it. None of these icons turns the ellipse."""
    if (x, y) == (to_x, to_y):
        return []
    dx, dy = (x - to_x) / 2, (y - to_y) / 2
    grow = max(1, math.sqrt((dx / rx) ** 2 + (dy / ry) ** 2))
    rx, ry = rx * grow, ry * grow
    rest = max(0, (rx * ry) ** 2 - (rx * dy) ** 2 - (ry * dx) ** 2) / ((rx * dy) ** 2 + (ry * dx) ** 2)
    factor = math.sqrt(rest) * (1 if large != sweep else -1)
    cx, cy = factor * rx * dy / ry + (x + to_x) / 2, -factor * ry * dx / rx + (y + to_y) / 2
    start, end = math.atan2((y - cy) / ry, (x - cx) / rx), math.atan2((to_y - cy) / ry, (to_x - cx) / rx)
    if sweep and end < start:
        end += 2 * math.pi
    if not sweep and end > start:
        end -= 2 * math.pi
    return [(cx + rx * math.cos(start + (end - start) * step / 40), cy + ry * math.sin(start + (end - start) * step / 40)) for step in range(1, 41)]


def lines(shape):
    """The shape as one row of points for every stroke."""
    if shape.startswith("circle"):
        x, y, r = map(float, shape.split()[1:])
        return [[(x + r * math.cos(step / 60 * math.pi), y + r * math.sin(step / 60 * math.pi)) for step in range(121)]]
    tokens, at, strokes, x, y, kind = TOKEN.findall(shape), 0, [], 0.0, 0.0, ""
    if "A" in shape.upper():  # The two flags of an arc may stand together without a space.
        shape = re.sub(r"([Aa][^A-Za-z]*)", lambda part: part[1], shape)

    def take():
        nonlocal at
        at += 1
        return float(tokens[at - 1])
    while at < len(tokens):
        if tokens[at].isalpha():
            kind, at = tokens[at], at + 1
        near, ox, oy = kind.islower(), x if kind.islower() else 0, y if kind.islower() else 0
        name = kind.upper()
        if name == "M":
            x, y = ox + take(), oy + take()
            strokes.append([(x, y)])
            kind = "l" if near else "L"
        elif name == "Z":
            strokes[-1].append(strokes[-1][0])
            x, y = strokes[-1][0]
        elif name == "L":
            x, y = ox + take(), oy + take()
            strokes[-1].append((x, y))
        elif name == "H":
            x = ox + take()
            strokes[-1].append((x, y))
        elif name == "V":
            y = oy + take()
            strokes[-1].append((x, y))
        elif name == "C":
            a, b, c = [(ox + take(), oy + take()) for _ in range(3)]
            for step in range(1, 31):
                p = step / 30
                strokes[-1].append(tuple((1 - p) ** 3 * s + 3 * (1 - p) ** 2 * p * f + 3 * (1 - p) * p * p * g + p ** 3 * e for s, f, g, e in zip((x, y), a, b, c)))
            x, y = c
        elif name == "A":
            rx, ry, turn, large, sweep = take(), take(), take(), take(), take()
            goal = ox + take(), oy + take()
            strokes[-1] += arc(x, y, rx, ry, turn, bool(large), bool(sweep), *goal)
            x, y = goal
            strokes[-1].append(goal)
        else:
            raise ValueError(f"The shape uses {kind}, which this tool does not know.")
    return strokes


def draw(shapes, small=False):
    scale, edge = SIZE * FINE / 24 * (.64 if small else 1), SIZE * FINE * .18 if small else 0
    mask = Image.new("L", (SIZE * FINE, SIZE * FINE))
    pen = ImageDraw.Draw(mask)
    for shape in shapes:
        for stroke in lines(shape):
            for (x1, y1), (x2, y2) in zip(stroke, stroke[1:]):
                pen.line([edge + x1 * scale, edge + y1 * scale, edge + x2 * scale, edge + y2 * scale], fill=255, width=round(2 * scale))
            for x, y in stroke:
                pen.ellipse([edge + (x - 1) * scale, edge + (y - 1) * scale, edge + (x + 1) * scale, edge + (y + 1) * scale], fill=255)
    icon = Image.new("RGBA", (SIZE, SIZE), "white")
    icon.putalpha(mask.resize((SIZE, SIZE), Image.LANCZOS))
    return icon


if __name__ == "__main__":
    for name, shapes in ICONS.items():
        draw(shapes, name in SMALL).save(TARGET / f"{name}.png", optimize=True)
    print(f"{len(ICONS)} icons drawn")