"""Finds texts of the app for iPhone and iPad that have no translation yet.

xcodebuild -exportLocalizations writes down every text the compiler came across. This reads the result:

python tools/app_texts.py <folder with the exported texts>
"""
import sys
import xml.etree.ElementTree as tree
from pathlib import Path

SPACE = {"x": "urn:oasis:names:tc:xliff:document:1.2"}
SAME = ("", "Voxtide", "%lld", "/ %lld")  # Reads the same in every language.


def main(folder):
    missing, count = [], 0
    for file in sorted(folder.rglob("*.xliff")):
        for text in tree.parse(file).getroot().iterfind(".//x:trans-unit", SPACE):
            source, target = text.find("x:source", SPACE).text or "", text.find("x:target", SPACE)
            count += 1
            if source not in SAME and (target is None or not target.text) and not text.get("id").startswith("CFBundle"):
                missing.append(f"{file.stem}: {source!r}")
    print("\n".join(missing) or f"All {count} texts are there.")
    return bool(missing) or not count


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
