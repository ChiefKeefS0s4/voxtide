"""The launcher's languages.

The English text is the key, so the code reads normally and anything without a translation simply stays English.
{} stands for a name or number. t() also recognises finished sentences, so messages from anywhere can be shown through it.
"""
import ctypes
import re

import system
import texts

NAMES = {"en": "English", "de": "Deutsch", "es": "Español", "fr": "Français", "pt": "Português", "ru": "Русский", "zh": "中文"}
ORDER = list(NAMES)
NOW = "en"
WORDS, SHAPES, SEEN, OTHERS = {}, [], {}, {}
# The texts are written for Windows. These words are different on a Mac, in every language.
MAC_WORDS = [(re.compile(old), new) for old, new in ((r"\bPCs?\b|ПК", "Mac"), (r"\bWindows\b", "macOS"), (r"\bjava\.exe\b", "Java"), (r"\bplayit\.exe\b", "Playit"), (r"Open Console\.bat", system.OPENER))]


def here(text):
    """A text the way it has to read on this computer."""
    for old, new in MAC_WORDS if system.MAC else ():
        text = old.sub(new, text)
    return text


def computer():
    """The language Windows or macOS is shown in."""
    if system.MAC:
        import mac
        return mac.language()[:2].lower()
    try:
        name = ctypes.create_unicode_buffer(85)
        ctypes.windll.kernel32.LCIDToLocaleName(ctypes.windll.kernel32.GetUserDefaultUILanguage(), name, 85, 0)
        return name.value[:2].lower()
    except (AttributeError, OSError):
        return "en"


def use(code=None):
    """None means the language of the computer."""
    global NOW
    code = code if code in NAMES else computer()
    NOW = code if code in NAMES else "en"
    WORDS.clear()
    SHAPES.clear()
    SEEN.clear()
    if NOW == "en" and not system.MAC:
        return
    column = ORDER.index(NOW)
    for block in texts.TEXTS.strip().split("\n\n"):
        lines = [line.replace("\\n", "\n") for line in block.split("\n")]
        words = here(lines[column])
        if words == lines[0]:  # English that is right as it is.
            continue
        WORDS[lines[0]] = words
        if "{}" in lines[0]:
            SHAPES.append((re.compile("(.+?)".join(re.escape(part) for part in lines[0].split("{}")), re.S), words, len(lines[0])))
    SHAPES.sort(key=lambda shape: -shape[2])  # The most specific sentence wins.


def t(text):
    """The text in the chosen language, with names and numbers kept."""
    if not WORDS or not text:
        return text
    key = str(text)
    if key in WORDS:
        return WORDS[key]
    if key not in SEEN:
        if len(SEEN) > 3000:
            SEEN.clear()
        SEEN[key] = shaped(key)
    return SEEN[key]


def into(code, text):
    """One of the launcher's texts in another language than its own, for a phone that speaks a different one."""
    code = code if code in NAMES else "en"
    if code == NOW:
        return t(text)
    if code not in OTHERS:
        column = ORDER.index(code)
        blocks = ([line.replace("\\n", "\n") for line in block.split("\n")] for block in texts.TEXTS.strip().split("\n\n"))
        OTHERS[code] = {lines[0]: here(lines[column]) for lines in blocks}
    return OTHERS[code].get(text, text)


def shaped(text):
    if len(text) > 900 or not re.search(r"[A-Za-z]", text):
        return text
    if "·" in text:  # Several facts in one line.
        return "".join(part if index % 2 else t(part) for index, part in enumerate(re.split(r"(\s*·\s*)", text)))
    for shape, words, size in SHAPES:
        found = shape.fullmatch(text)
        if found and (size > 9 or all(part[:1].isdigit() for part in found.groups())):  # "12 of 40", but not a name like "Lord of Mods".
            return words.format(*(WORDS.get(part) or (t(part) if part[-1] in ".)" else part) for part in found.groups()))
    return text


def day(when):
    """Date and time the way this language writes them."""
    if system.MAC:
        import mac
        return f"{mac.day(when.timestamp(), NOW)}, {when:%H:%M}"
    class Time(ctypes.Structure):
        _fields_ = [(name, ctypes.c_uint16) for name in ("year", "month", "weekday", "day", "hour", "minute", "second", "rest")]
    try:
        text, moment = ctypes.create_unicode_buffer(200), Time(when.year, when.month, 0, when.day, when.hour, when.minute, 0, 0)
        locale = dict(en="en-GB", pt="pt-BR", zh="zh-CN").get(NOW, f"{NOW}-{NOW.upper()}")
        if ctypes.windll.kernel32.GetDateFormatEx(locale, 2, ctypes.byref(moment), None, text, 200, None):
            return f"{text.value}, {when:%H:%M}"
    except (AttributeError, OSError):
        pass
    return f"{when:%Y-%m-%d, %H:%M}"
