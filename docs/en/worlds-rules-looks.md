# Worlds, commands, rules and looks

## Worlds and backups

![Backups of a world](../images/en-worlds.png)

**Bring a world** finds the worlds that are already on your PC: from single player, from CurseForge and Modrinth packs, and from your other servers. Press **Use** next to one, choose a ZIP or folder, or drop it onto the window. Voxtide works with a copy, so the original stays untouched. The world your server had until then goes to the backups, in case you want it back.

Minecraft converts older worlds the first time it opens them. The other direction doesn't work: a world from a newer version usually can't be opened by an older server. Voxtide warns you before you try.

**New world** starts over. Your current world moves to the backups, and Minecraft makes a new one at the next start, from a seed if you type one. You don't have to delete any folders yourself, and data packs stay with the server.

**Back up now** saves the current world as a ZIP, and every backup on the page can be restored with one press. If you turn on **Back up after every session**, you never have to think about it.

Data packs belong to a world too. You find them [under Mods](mods-and-modpacks.md#data-packs-and-texture-packs), or you drop one onto the window, and it goes into the current world. They need Minecraft 1.13 or newer.

## The console and its quick commands

![The console](../images/en-console.png)

**Console** shows everything Minecraft writes, and you can type any command below it. For the common ones there are buttons, in four groups:

- **World** has the time and the weather, keeping your items when you die, creepers that no longer destroy blocks, and clearing items from the ground.
- **Players** heals, feeds, hands out levels and items, or changes the game mode. The menu on the right decides whether that's for everyone or for one person.
- **Server** sends a message or a big title, checks for lag, and restarts the server after warning everybody for a minute.
- **Own** is for your commands. Save what you type a lot as a button. If you write `<player>` in it, Voxtide puts in the name you've picked on the right.

These buttons are for you. What your players can type in the game, such as `/home`, has [its own page](player-commands.md).

## Rules

![Game rules](../images/en-rules.png)

**Rules** collects what is normally spread over `server.properties` and dozens of `/gamerule` commands: game mode, difficulty, player limit, view distance, all game rules, and the settings most people never touch under *Everything*.

Game rules change immediately while the server is running. If it's off, Voxtide remembers your choice and applies it at the next start. Most other settings need a restart, because Minecraft only reads them when it starts.

## Your entry in the server list

![The editor for the server list](../images/en-list.png)

This is the line your friends see in Minecraft before they join. Type a text, select a word and give it a color or a blend. You can write several texts and add pictures or a GIF.

Normally Minecraft shows one text and one picture, in 16 colors. The **living entry** goes further: it shows the next text and picture every time the list is refreshed, in any color you like. To do that, Voxtide answers these requests itself and passes players on to Minecraft. This has one side effect. To Minecraft, everybody seems to come from the same address, so ban people by name and not by IP.

## Looks

![The eight looks](../images/en-looks.png)

Under **Launcher** you'll find eight looks and the language. They differ in more than color: Inferno has embers rising in the background, Deep sea has waves. With **Customize this look** you can change the colors, the background, the shape of the corners and the strength of the glow. Your look is used by Voxtide and by all of your server consoles.

If you'd rather have a quiet window without movement, turn off *Animation effects* in the Windows settings under Accessibility, Visual effects. Voxtide respects that.
