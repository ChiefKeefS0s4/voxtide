"""Draws the pictures Windows shows for the package: Start menu, taskbar and the page in the store.

They are part of the repository, so this only has to run after a change here: python store/art.py
"""
import sys
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE.parent / "src"), str(HERE.parent / "src/design/vendor")]
import neon

neon.use("Neon")


def tile(width, height, share):
    """Voxtide's sign in the middle of an empty tile. share: how much of the height it takes."""
    picture = Image.new("RGBA", (width, height))
    sign = neon.logo(256, halo=share < .9)
    if share >= .9:
        sign = sign.crop(sign.getbbox())  # Small signs need every dot, so there is no room for the glow.
    size = round(height * share)
    sign = sign.resize((max(1, round(sign.width * size / sign.height)), size), Image.LANCZOS)
    picture.paste(sign, ((width - sign.width) // 2, (height - sign.height) // 2), sign)
    return picture


if __name__ == "__main__":
    folder = HERE / "Assets"
    folder.mkdir(exist_ok=True)
    for scale in (100, 200):
        k = scale // 100
        for name, width, height, share in (("Square44x44Logo", 44, 44, .92), ("Square150x150Logo", 150, 150, .62), ("Wide310x150Logo", 310, 150, .62), ("StoreLogo", 50, 50, .92)):
            tile(width * k, height * k, share).save(folder / f"{name}.scale-{scale}.png", optimize=True)
    for size in (16, 24, 32, 48, 256):
        for form in ("", "_altform-unplated", "_altform-lightunplated"):
            tile(size, size, 1).save(folder / f"Square44x44Logo.targetsize-{size}{form}.png", optimize=True)