# Commands for your players

Minecraft has plenty of commands, but almost all of them are for operators. Your friends can't even walk home without knowing the way. Voxtide adds the ones people miss on a server with friends. They work from Minecraft 1.13 on, with Fabric, Forge, NeoForge, Quilt or no mods at all, and your friends install nothing.

![The commands in the console](../images/en-commands.png)

## Switch them on

A new server has them from the first start. For a server you made earlier, open **Players**, then **Commands**, and flip the switch at the top. They're there from the next start.

In the game, `/menu` lists everything a player can do, and each line can be clicked.

## What players can type

| Command | What it does |
| --- | --- |
| `/sethome`, `/home`, `/delhome` | Save the place where you stand, go back to it, forget it. With a name, such as `/sethome mine`, you can have several. Three per player is the usual limit, and **Change** next to it sets another one |
| `/spawn` | To the start of the world |
| `/warp shop` | To a place that operators made for everyone. Without a name it lists them |
| `/tpa Alex` | Asks Alex whether you may come over. Alex gets two buttons in the chat, or types `/tpaccept` or `/tpdeny`. The question expires after a minute and a half |
| `/back` | To the place where you died, or where you were before you teleported |
| `/daily` | A gift once a day. Coming back day after day makes it better, up to a list you can change |
| `/vote sun` | Asks everyone. There is `day`, `night`, `sun`, `rain` and `storm`. More than half of the players decide, or whoever answered within 45 seconds |
| `/hug Alex`, `/dice`, `/firework`, `/here` | For fun, and to tell the others where you are |
| `/playtime` | How long someone has played, and the top three |

Going back to a place where you died needs Minecraft 1.19 or newer, because older versions don't write it down. `/back` after a teleport works everywhere.

## What operators can type

`/setspawn`, `/setwarp shop` and `/delwarp shop` manage the places for everyone. `/restart` warns all players and restarts the server after a minute, `/backup` does the same and backs up the world in between, and `/broadcast` puts a big title on every screen. Other players don't even see these commands.

You make someone an operator under **Players**.

## Your own commands

Press **Your own command**, type one word such as `discord` and then what it should do:

- A text is shown to the player who typed the command. Links can be clicked.
- If it starts with `/`, it runs on the server. `<player>` stands for whoever typed it, and `;` separates several commands. A `/kit` could be `/give <player> bread 8; /give <player> torch 16`.

These commands run with full rights, and every player can use them. So don't put anything in there that you wouldn't do for everybody.

## The greeting

Whoever joins sees their name on the screen. With **Change** next to **Welcome** you add a line below it. When somebody is there for the first time, the others get a hint to say hello.

## Good to know

- Every part has its own switch, so you can keep the homes and leave out the teleporting to others.
- If a mod already has a command with the same name, the mod's command stays, and the list tells you so.
- On the newest Minecraft versions, such as 26.4, a command you add or switch on while the server runs appears after the next start. Older versions show it at once.
- Homes, warps and playing times are in the `Console` folder of your server. They stay on your PC.
- Voxtide doesn't touch the server files for this. A small helper is loaded next to Minecraft at the start, and without Voxtide the server runs as before, just without these commands. If you're curious, [here's how it works](../building.md#how-home-gets-into-minecraft).