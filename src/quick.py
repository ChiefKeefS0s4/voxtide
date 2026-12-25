"""Commands behind the buttons of the console page, in the wording each Minecraft version understands."""
from typing import NamedTuple

from worlds import number

GROUPS = ["World", "Players", "Server", "Own"]
EVERYONE = "Everyone"


class Quick(NamedTuple):
    """{player} stands for the chosen player, {text} for what the host types."""
    text: str
    command: str = ""
    ask: tuple = ()  # Title, explanation, suggestion
    sure: str = ""  # What to say before something that cannot be undone
    alone: bool = False  # Needs one player, not everyone
    rule: str = ""  # A game rule to switch
    job: str = ""  # Something the launcher does itself
    kind: str = "secondary"


def rule_name(game, new, old):
    """Game rules were renamed in 1.21.11."""
    return "minecraft:" + new if number(game) >= (1, 21, 11) else old


def commands(game, loader="", spark=False):
    """Buttons by group. Unknown versions count as new ones."""
    version = number(game) or (99,)
    new = version >= (1, 13)
    effect = lambda name, old, seconds, level: f"effect give {{player}} minecraft:{name} {seconds} {level}" if new else f"effect {{player}} {old} {seconds} {level}"
    world = [Quick("Make it day", "time set day"), Quick("Noon", "time set noon" if new else "time set 6000"), Quick("Make it night", "time set night"),
             Quick("Stop time", rule=rule_name(game, "advance_time", "doDaylightCycle")), Quick("Clear weather", "weather clear"), Quick("Rain", "weather rain"),
             Quick("Thunderstorm", "weather thunder"), Quick("Keep items on death", rule=rule_name(game, "keep_inventory", "keepInventory")),
             Quick("Protect from creepers", rule=rule_name(game, "mob_griefing", "mobGriefing"))]
    if version >= (1, 11):
        world.append(Quick("Clear lying items", "kill @e[type=item]", sure="Every item lying on the ground is deleted. This cannot be undone.", kind="warn"))
    people = [Quick("Heal", effect("instant_health", 6, 1, 10)), Quick("Feed", effect("saturation", 23, 1, 20)), Quick("Night vision", effect("night_vision", 16, 600, 0)),
              Quick("Remove effects", "effect clear {player}" if new else "effect {player} clear"),
              Quick("Creative", "gamemode creative {player}"), Quick("Survival", "gamemode survival {player}")]
    if version >= (1, 8):
        people.append(Quick("Spectator", "gamemode spectator {player}"))
    people += [Quick("10 levels", "experience add {player} 10 levels" if new else "xp 10L {player}"),
               Quick("Give an item", "give {player} {text}", ask=("Give an item", "Its English name, and how many. For example: diamond 5", "bread 16")),
               Quick("Bring everyone here", "tp @a {player}", alone=True)]
    server = [Quick("Who is online", "list"), Quick("Save world", "save-all"),
              Quick("Message to all", "say {text}", ask=("Message to all", "It appears in everyone's chat.", ""))]
    if version >= (1, 8):
        server.append(Quick("Big title", "title @a title {json}", ask=("Big title", "It appears in the middle of everyone's screen.", "")))
    if version >= (1, 20, 3):
        server.append(Quick("Check for lag", "tick query"))
    elif spark:
        server.append(Quick("Check for lag", "spark tps"))
    elif loader in ("forge", "neoforge"):
        server.append(Quick("Check for lag", "neoforge tps" if loader == "neoforge" and version >= (1, 20, 2) else "forge tps"))
    if new:
        server.append(Quick("Reload data packs", "reload"))
    server += [Quick("Show seed", "seed"), Quick("Restart in a minute", job="restart", kind="warn")]
    return {"World": world, "Players": people, "Server": server}
