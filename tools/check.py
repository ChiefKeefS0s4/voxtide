"""Quick check before a build: the code compiles, no name is used without being defined, the texts are complete and the version has patch notes.

python tools/check.py            check everything
python tools/check.py notes      print the patch notes of this version, for the release page
python tools/check.py version    print the version
"""
import ast
import builtins
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src"
BLANK = re.compile(r"\{\d*\}")
sys.path[:0] = [str(SOURCE), str(SOURCE / "design/vendor")]

import lang
import update
import version


def unknown_names(tree):
    """Names that are used, but defined nowhere in the file. Mostly a forgotten import."""
    known, used = set(dir(builtins)) | {"__file__", "SPECPATH"}, {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            known |= {(item.asname or item.name).split(".")[0] for item in node.names}
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            known.add(node.name)
        elif isinstance(node, ast.arg):
            known.add(node.arg)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            known.add(node.name)
        elif isinstance(node, ast.Name):
            if isinstance(node.ctx, ast.Load):
                used.setdefault(node.id, node.lineno)
            else:
                known.add(node.id)
    return {name: line for name, line in used.items() if name not in known}


def main():
    notes = next((item.notes for item in update.read_changelog((ROOT / "CHANGELOG.md").read_text(encoding="utf-8")) if item.version == version.VERSION), "")
    if "version" in sys.argv[1:]:
        print(version.VERSION)
        return 0
    if "notes" in sys.argv[1:]:
        print(notes)
        return 0
    faults = []
    for file in SOURCE.glob("*.py"):
        try:
            faults += [f"{file.name}, line {line}: {name} is not defined." for name, line in unknown_names(ast.parse(file.read_text(encoding="utf-8"), str(file))).items()]
        except SyntaxError as error:
            faults.append(f"{file.name}: {error}")
    if not notes:
        faults.append(f"CHANGELOG.md has no section for {version.VERSION}.")
    elif "### Deutsch" not in notes:
        faults.append(f"The notes for {version.VERSION} have no German part.")
    for code in lang.NAMES:
        lang.use(code)
        if code != "en":
            faults += [f"{code}: other number of blanks in {text!r}" for text, other in lang.WORDS.items() if len(BLANK.findall(text)) != len(BLANK.findall(other))]
    for file in (*ROOT.glob("README*.md"), *ROOT.glob("docs/*/mac.md")):
        old = set(re.findall(r"mac-v(\d+\.\d+\.\d+)", file.read_text(encoding="utf-8"))) - {version.VERSION}
        if old:
            faults.append(f"{file.relative_to(ROOT)} still links to the Mac version {', '.join(sorted(old))}.")
    print("\n".join(faults) or f"Voxtide {version.VERSION}: all good.")
    return bool(faults)


if __name__ == "__main__":
    sys.exit(main())
