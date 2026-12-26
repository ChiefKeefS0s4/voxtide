"""Quick check before a build: the code compiles, no name is used without being defined, no part of a window hides a method of another one,
nothing needs a newer Python than the one in the Windows file, the texts are complete and the version has patch notes.

python tools/check.py            check everything
python tools/check.py notes      print the text for the release page: the downloads, and what is new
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
OLDEST = (3, 8)  # Voxtide for Windows is built with it, the one for the Mac with a newer one. What only the Mac knows would fail on Windows, and only once somebody presses the button.
NEWER = {  # What came after it. The list holds what somebody is likely to use, not everything.
    "names": {"removeprefix", "removesuffix", "is_relative_to", "with_stem", "with_segments", "hardlink_to", "is_junction", "full_match", "randbytes", "to_thread", "bit_count", "pairwise", "batched",
              "file_digest", "nextafter", "lcm", "TaskGroup", "ExceptionGroup", "add_note", "get_annotations", "getencoding", "process_cpu_count"},
    "dotted": {"functools.cache", "datetime.UTC", "ast.unparse", "asyncio.timeout", "asyncio.Runner", "typing.Self", "typing.Annotated", "itertools.batched"},
    "options": {"shutdown(cancel_futures=)", "zip(strict=)", "dataclass(slots=)", "dataclass(kw_only=)", "field(kw_only=)", "TemporaryDirectory(ignore_cleanup_errors=)", "TemporaryDirectory(delete=)",
                "NamedTemporaryFile(delete_on_close=)", "rmtree(onexc=)", "glob(root_dir=)", "glob(include_hidden=)", "glob(case_sensitive=)", "rglob(case_sensitive=)", "exists(follow_symlinks=)",
                "write_text(newline=)", "read_text(newline=)", "run(process_group=)", "Popen(process_group=)", "basicConfig(encoding=)", "md5(usedforsecurity=)", "sha1(usedforsecurity=)"},
    "modules": {"zoneinfo", "graphlib", "tomllib"}}
sys.path[:0] = [str(SOURCE), str(SOURCE / "design/vendor")]

import lang
import update
import version

ENGLISH = """| Your computer | Download |
| --- | --- |
| **Windows** 10 or 11 | [Voxtide-Setup.exe]({files}/Voxtide-Setup.exe) |
| **Mac** with an Apple chip (M1, M2, M3 and so on) | [Voxtide-Mac-Apple-chip.dmg]({files}/Voxtide-Mac-Apple-chip.dmg) |
| **Mac** with an Intel processor | [Voxtide-Mac-Intel.dmg]({files}/Voxtide-Mac-Intel.dmg) |

If you already have Voxtide, you need none of these. Click the glowing button next to the logo, and it updates itself.

Voxtide has no paid certificate, so Windows or macOS may stop its first start. The guides show how to go on, [for Windows]({guides}/en/install-and-update.md#messages-from-windows) and [for the Mac]({guides}/en/mac.md#the-first-start). The Mac version is still a test version and needs macOS 11 or newer. `Voxtide-Portable.exe` is for Windows as well, if you'd rather not install anything."""

GERMAN = """| Dein Computer | Download |
| --- | --- |
| **Windows** 10 oder 11 | [Voxtide-Setup.exe]({files}/Voxtide-Setup.exe) |
| **Mac** mit Apple-Chip (M1, M2, M3 und so weiter) | [Voxtide-Mac-Apple-chip.dmg]({files}/Voxtide-Mac-Apple-chip.dmg) |
| **Mac** mit Intel-Prozessor | [Voxtide-Mac-Intel.dmg]({files}/Voxtide-Mac-Intel.dmg) |

Wenn du Voxtide schon hast, brauchst du nichts davon. Klick auf den leuchtenden Knopf neben dem Logo, dann aktualisiert es sich selbst.

Voxtide hat kein bezahltes Zertifikat, deshalb halten Windows oder macOS den ersten Start vielleicht an. In den Anleitungen steht, wie es weitergeht, [für Windows]({guides}/de/install-and-update.md#meldungen-von-windows) und [für den Mac]({guides}/de/mac.md#der-erste-start). Die Mac-Version ist noch eine Testversion und braucht macOS 11 oder neuer. Auch für Windows ist `Voxtide-Portable.exe`, falls du nichts installieren möchtest."""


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


def hidden_methods(trees):
    """The windows are put together from many classes. If two of them use the same name for a method, one silently replaces the other."""
    classes = {node.name: node for tree in trees for node in tree.body if isinstance(node, ast.ClassDef)}

    def family(name):
        """This class and everything it is made of."""
        bases = [getattr(base, "id", getattr(base, "attr", "")) for base in classes[name].bases] if name in classes else []
        return {name}.union(*(family(base) for base in bases if base in classes and base != name))
    found = set()
    for name in classes:
        owners = {}
        for part in family(name) - {name}:
            for node in classes[part].body:
                if isinstance(node, ast.FunctionDef):
                    owners.setdefault(node.name, []).append(part)
        found |= {(method, *sorted((one, other))) for method, parts in owners.items() for one in parts for other in parts if one not in family(other) and other not in family(one)}
    return sorted(found)


def too_new(tree):
    """What the Python in the Windows file does not know yet."""
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            whole = f"{getattr(node.value, 'id', '')}.{node.attr}"
            if node.attr in NEWER["names"] or whole in NEWER["dotted"]:
                found.append((node.lineno, node.attr))
        elif isinstance(node, ast.Call):
            called = getattr(node.func, "attr", getattr(node.func, "id", ""))
            found += [(node.lineno, name) for name in (f"{called}({option.arg}=)" for option in node.keywords) if name in NEWER["options"]]
        elif isinstance(node, ast.ImportFrom):
            found += [(node.lineno, item.name) for item in node.names if item.name in NEWER["names"] or f"{node.module}.{item.name}" in NEWER["dotted"]]
            found += [(node.lineno, node.module)] if node.module in NEWER["modules"] else []
        elif isinstance(node, ast.Import):
            found += [(node.lineno, item.name) for item in node.names if item.name in NEWER["modules"]]
    return sorted(set(found))


def release_page(notes):
    """The text for the page of this version. Voxtide itself shows only what comes after update.MARK."""
    english, german = (part.strip() for part in re.split(r"(?m)^### Deutsch\s*$", notes, maxsplit=1))
    places = dict(files=f"{version.PAGE}/releases/download/v{version.VERSION}", guides=f"{version.PAGE}/blob/main/docs")
    return "\n\n".join((ENGLISH.format(**places), "## What's new", update.MARK, english,
                        "### Deutsch", GERMAN.format(**places), "## Was neu ist", update.MARK, german))


def main():
    notes = next((item.notes for item in update.read_changelog((ROOT / "CHANGELOG.md").read_text(encoding="utf-8")) if item.version == version.VERSION), "")
    if "version" in sys.argv[1:]:
        print(version.VERSION)
        return 0
    if "notes" in sys.argv[1:]:
        print(release_page(notes))
        return 0
    faults, trees = [], []
    for file in SOURCE.glob("*.py"):
        try:
            trees.append(ast.parse(file.read_text(encoding="utf-8"), str(file), feature_version=OLDEST))
            faults += [f"{file.name}, line {line}: {name} is not defined." for name, line in unknown_names(trees[-1]).items()]
            faults += [f"{file.name}, line {line}: {name} needs a newer Python than {OLDEST[0]}.{OLDEST[1]}, which Voxtide for Windows is built with." for line, name in too_new(trees[-1])]
        except SyntaxError as error:
            faults.append(f"{file.name}: {error}")
    faults += [f"{one} and {other} both have a method {method}(), and only one of them is ever called." for method, one, other in hidden_methods(trees)]
    if not notes:
        faults.append(f"CHANGELOG.md has no section for {version.VERSION}.")
    elif "### Deutsch" not in notes:
        faults.append(f"The notes for {version.VERSION} have no German part.")
    for code in lang.NAMES:
        lang.use(code)
        if code != "en":
            faults += [f"{code}: other number of blanks in {text!r}" for text, other in lang.WORDS.items() if len(BLANK.findall(text)) != len(BLANK.findall(other))]
    print("\n".join(faults) or f"Voxtide {version.VERSION}: all good.")
    return bool(faults)


if __name__ == "__main__":
    sys.exit(main())
