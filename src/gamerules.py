"""Names, groups and normal values of Minecraft's game rules. The names come from Minecraft's own translations."""
import json
import re
import zipfile

import hosting
import lang
import provision
import worlds

CODES = dict(en="en_gb", de="de_de", es="es_es", fr="fr_fr", pt="pt_br", ru="ru_ru", zh="zh_cn")
# Rules were renamed in 1.21.11, so both names lead to the same entry.
GROUPS = {
    "Player": "keepinventory naturalregeneration naturalhealthregeneration doimmediaterespawn immediaterespawn spawnradius respawnradius falldamage firedamage drowningdamage "
              "freezedamage playerssleepingpercentage dolimitedcrafting limitedcrafting pvp locatorbar enderpearlsvanishondeath spectatorsgeneratechunks playersnetherportaldefaultdelay "
              "playersnetherportalcreativedelay allowenteringnetherusingportals disableelytramovementcheck elytramovementcheck disableplayermovementcheck playermovementcheck",
    "Creatures": "mobgriefing domobspawning spawnmobs spawnmonsters doinsomnia spawnphantoms dopatrolspawning spawnpatrols dotraderspawning spawnwanderingtraders dowardenspawning "
                 "spawnwardens disableraids raids forgivedeadplayers universalanger maxentitycramming spawnerblockswork entitieswithpassengerscanuseportals",
    "Nature": "dodaylightcycle advancetime doweathercycle advanceweather dofiretick firespreadradiusaroundplayer allowfiretickawayfromplayer allowfireticksawayfromplayer tntexplodes "
              "randomtickspeed snowaccumulationheight maxsnowaccumulationheight dovinesspread spreadvines watersourceconversion lavasourceconversion projectilescanbreakblocks "
              "spawnchunkradius minecartmaxspeed",
    "Drops": "dotiledrops blockdrops doentitydrops entitydrops domobloot mobdrops blockexplosiondropdecay mobexplosiondropdecay tntexplosiondropdecay",
    "Chat": "showdeathmessages announceadvancements showadvancementmessages sendcommandfeedback commandblockoutput commandblocksenabled commandblockswork logadmincommands "
            "reducedebuginfo reduceddebuginfo globalsoundevents maxcommandchainlength maxcommandsequencelength maxcommandforkcount maxcommandforks commandmodificationblocklimit "
            "maxblockmodifications",
}
OFF = set("disableelytramovementcheck disableplayermovementcheck disableraids doimmediaterespawn immediaterespawn dolimitedcrafting limitedcrafting keepinventory "
          "lavasourceconversion reduceddebuginfo tntexplosiondropdecay universalanger".split())
VALUES = dict(randomtickspeed="3", spawnradius="10", respawnradius="10", maxentitycramming="24", maxcommandchainlength="65536", maxcommandsequencelength="65536", spawnchunkradius="2",
              playerssleepingpercentage="100", snowaccumulationheight="1", maxsnowaccumulationheight="1", commandmodificationblocklimit="32768", maxblockmodifications="32768",
              maxcommandforkcount="65536", maxcommandforks="65536", playersnetherportaldefaultdelay="80", playersnetherportalcreativedelay=None, firespreadradiusaroundplayer="128",
              minecartmaxspeed="8")
KNOWN = {name: group for group, names in GROUPS.items() for name in names.split()}
TABS = [*GROUPS, "From mods"]
# New name, and the one whose texts Minecraft still uses.
OLDER = dict(advancetime="doDaylightCycle", advanceweather="doWeatherCycle", blockdrops="doTileDrops", commandblockswork="commandBlocksEnabled", entitydrops="doEntityDrops",
             immediaterespawn="doImmediateRespawn", limitedcrafting="doLimitedCrafting", maxblockmodifications="commandModificationBlockLimit", maxcommandforks="maxCommandForkCount",
             maxcommandsequencelength="maxCommandChainLength", maxsnowaccumulationheight="snowAccumulationHeight", mobdrops="doMobLoot", naturalhealthregeneration="naturalRegeneration",
             respawnradius="spawnRadius", showadvancementmessages="announceAdvancements", spawnmobs="doMobSpawning", spawnpatrols="doPatrolSpawning", spawnphantoms="doInsomnia",
             spawnwanderingtraders="doTraderSpawning", spawnwardens="doWardenSpawning", spawnerblockswork="spawnerBlocksEnabled", spreadvines="doVinesSpread")
SINCE = [((1, 13), "keepInventory doDaylightCycle doWeatherCycle doMobSpawning mobGriefing doFireTick naturalRegeneration doTileDrops doEntityDrops doMobLoot randomTickSpeed spawnRadius "
                   "maxEntityCramming doLimitedCrafting disableElytraMovementCheck spectatorsGenerateChunks showDeathMessages announceAdvancements sendCommandFeedback commandBlockOutput "
                   "logAdminCommands reducedDebugInfo maxCommandChainLength"),
         ((1, 14, 3), "disableRaids"), ((1, 15), "doInsomnia doImmediateRespawn drowningDamage fallDamage fireDamage"), ((1, 15, 2), "doPatrolSpawning doTraderSpawning"),
         ((1, 16), "forgiveDeadPlayers universalAnger"), ((1, 17), "freezeDamage playersSleepingPercentage"), ((1, 19), "doWardenSpawning"),
         ((1, 19, 3), "blockExplosionDropDecay mobExplosionDropDecay tntExplosionDropDecay snowAccumulationHeight waterSourceConversion lavaSourceConversion globalSoundEvents"),
         ((1, 19, 4), "doVinesSpread commandModificationBlockLimit"), ((1, 20, 3), "enderPearlsVanishOnDeath projectilesCanBreakBlocks maxCommandForkCount playersNetherPortalDefaultDelay"),
         ((1, 20, 5), "spawnChunkRadius")]
NEW = ("keep_inventory pvp natural_health_regeneration immediate_respawn respawn_radius fall_damage fire_damage drowning_damage freeze_damage players_sleeping_percentage limited_crafting "
       "locator_bar spawn_mobs spawn_monsters mob_griefing spawn_phantoms spawn_patrols spawn_wandering_traders spawn_wardens raids forgive_dead_players universal_anger "
       "max_entity_cramming advance_time advance_weather fire_spread_radius_around_player tnt_explodes random_tick_speed max_snow_accumulation_height spread_vines "
       "water_source_conversion lava_source_conversion block_drops entity_drops mob_drops block_explosion_drop_decay mob_explosion_drop_decay tnt_explosion_drop_decay "
       "show_death_messages show_advancement_messages send_command_feedback command_block_output log_admin_commands reduced_debug_info global_sound_events")


def plain(name):
    """keepInventory and minecraft:keep_inventory are the same rule."""
    return re.sub(r"[^a-z0-9]", "", name.lower().rpartition(":")[2])


def group(name):
    space = name.rpartition(":")[0]
    return KNOWN.get(plain(name), "From mods") if space in ("", "minecraft") else "From mods"


def normal(name):
    """Minecraft's own value, or None if it is not known."""
    key = plain(name)
    return None if group(name) == "From mods" else VALUES[key] if key in VALUES else str(key not in OFF).lower()


def readable(name):
    """keepInventory -> Keep inventory"""
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name.rpartition(":")[2].rpartition(".")[2]).replace("_", " ").replace("-", " ").strip()
    return words[:1].upper() + words[1:].lower()


def official(game, language=None):
    """Minecraft's texts for the rules of one version, in the launcher's language or another one. They are fetched once and kept."""
    code = CODES.get(language or lang.NOW, CODES["en"])
    kept = hosting.HOME / "rules" / f"{game}-{code}.json"
    try:
        return json.loads(kept.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    fetch = lambda url: json.loads(provision.fetch(url))
    details = fetch(provision.releases()[game]["url"])
    texts, objects = {}, fetch(details["assetIndex"]["url"])["objects"]
    entry = objects.get(f"minecraft/lang/{code}.json")
    if entry:
        texts = fetch(f"https://resources.download.minecraft.net/{entry['hash'][:2]}/{entry['hash']}")
    texts = {key: text for key, text in texts.items() if key.startswith("gamerule.") and isinstance(text, str)}
    if texts:
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps(texts, ensure_ascii=False), encoding="utf-8")
    return texts


def of_mods(folder, language=None):
    """Texts that mods bring for their own rules."""
    texts = {}
    language = language or lang.NOW
    codes = ["en_us"] + [CODES[language]] * (language in CODES and language != "en")
    for jar in folder.glob("*.jar"):
        try:
            with zipfile.ZipFile(jar) as z:
                names = [name for name in z.namelist() if re.fullmatch(r"assets/[^/]+/lang/\w+\.json", name) and name.rpartition("/")[2][:-5] in codes]
                for name in sorted(names, key=lambda name: codes.index(name.rpartition("/")[2][:-5])):
                    data = z.read(name)
                    if b"gamerule." in data:
                        texts.update({key: text for key, text in json.loads(data.decode("utf-8-sig")).items() if key.startswith("gamerule.") and isinstance(text, str)})
        except (OSError, ValueError, zipfile.BadZipFile, KeyError, RuntimeError, AttributeError):
            continue
    return texts


def index(texts):
    """Title and explanation by plain rule name."""
    result = {}
    for key, text in texts.items():
        name = key[len("gamerule."):]
        if not name.startswith("category."):
            name, _, kind = name.partition(".desc")
            result.setdefault(plain(name.rpartition(".")[2]), ["", ""])[bool(kind) or key.endswith(".desc")] = text.replace("\u2010", "-")
    return result


def describe(name, texts):
    """Title and explanation of a rule. `texts` comes from index()."""
    key = plain(name).rpartition(".")[2]
    for each in (key, plain(OLDER.get(key, ""))):
        if texts.get(each, [""])[0]:
            return tuple(texts[each])
    return readable(name), ""


def expected(game):
    """The rules of a version that has no world yet, with their normal values."""
    version = worlds.number(game)
    if version >= (1, 21, 11):
        names = ["minecraft:" + name for name in NEW.split()]
    else:
        names = [name for since, group_ in SINCE for name in group_.split() if version >= since]
    return {name: normal(name) for name in names if normal(name) is not None}
