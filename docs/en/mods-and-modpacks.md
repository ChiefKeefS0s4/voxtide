# Mods, modpacks and CurseForge

A mod is a program that runs on your PC, so only use mods and packs you trust. Stick to Modrinth and CurseForge, prefer the ones many people use, and leave the ZIP a stranger sends you on Discord alone.

## Install a modpack

Open **Modpacks**, search for one and press **Install**. If you want to know more first, click the pack: there's a description, pictures and a list of all versions. Voxtide builds a complete server from it, with the right Minecraft version, the right loader and the right Java.

If the pack is already on your PC, there are two shortcuts. **Import a file** takes a Modrinth `.mrpack` or a CurseForge `.zip`, and you can also simply drop the file onto the window. **On this PC** lists the packs you've installed with the CurseForge app.

### Why some mods are left out

Many mods in a pack only change what a player sees: menus, shaders, nicer clouds. A server has no screen, and a good part of these mods crash as soon as they notice that. Voxtide recognizes them by what the mod says about itself and by what Modrinth knows about the file. It moves them to the `skipped-client-mods` folder and tells you which ones they were. Your friends keep them in their own game, where they belong.

## Keep a modpack up to date

![What a new version of a modpack changes](../images/en-pack.png)

Voxtide remembers which modpack your server was made from. The line with its name on **Home** shows the version, and when a newer one comes out, an **Update** button appears there. Click the line itself to see what the new version changes and what its author writes about it.

Press **Update** and this happens:

1. The new version is downloaded and compared with your server. Your friends can keep playing meanwhile.
2. If mods would disappear, Voxtide names them and asks you. Their blocks and items vanish from the world, so it's worth a look.
3. The server saves and stops, and your world is backed up.
4. The files are swapped, and the server starts again.

Mods you added yourself stay, and mods you turned off stay off. Settings you changed stay too, unless the new version changed the same file. In that case the pack's file is used, and yours is kept in `backups`.

If Minecraft doesn't start with the new version, Voxtide goes back by itself: mods, settings, loader and world are as they were before. You can also do that later with **Go back to**. The world goes back as well then, but the current one is kept in the backups.

**Your friends need the same version.** **Copy link** gives you the page where they find exactly the one your server runs.

### Let it happen by itself

On the modpack's page there's a switch, **Update this modpack by itself**. Voxtide then updates as soon as nobody has been playing for a few minutes. It's off at first, because your friends have to update as well before they can join again. If mods would disappear, Voxtide waits for you even with the switch on.

### When no new version is found

- **Packs from CurseForge** need [a connection to CurseForge](#connect-curseforge). Without one, download the new ZIP yourself and drop it onto the window of your server.
- **Packs from a file** that isn't on Modrinth work the same way: drop the newer file onto the window.
- **Another Minecraft version** is only mentioned, never installed. Worlds don't always survive that step. Make a new server from the pack and [bring a copy of your world](worlds-rules-looks.md) if you want to try it.

## Add single mods

![Get mods in the console](../images/en-mods.png)

In the server's console, open **Mods** and then **Get mods**. Search, press **Install**, done. If the mod needs others to work, they're installed along with it. Minecraft only loads mods when it starts, so if your server is running, Voxtide asks whether it may restart it.

Under **Installed** you see everything that's on the server. The switch turns a mod off without removing it, which is handy for finding out which one causes trouble. The bin removes it, and even then a copy stays in the `backups` folder.

Mods you've downloaded yourself go in with **Add a file** or by dropping them onto the window, a whole folder at once if you like. While you hold them over the window, you can read what's going to happen:

![A mod held over the window](../images/en-drop.png)

### Another version of a mod

**Get mods** only shows mods that exist for your Minecraft version and your loader. To see what's out there for others, change the two menus next to the search. **Back to my server** takes you back.

Click a mod and open **Versions** to choose one yourself. The button next to each version tells you whether it fits:

- **Install** means it was made for your server. This is also how you go back to an older version when the newest one misbehaves. It replaces the one you have, and the old file is kept in `backups`.
- **Try it** means it was made for a different Minecraft version. Sometimes that works, usually it doesn't, so Voxtide asks first.
- **Other loader** can't work. A Fabric mod means nothing to Forge.

## Data packs and texture packs

Under **Mods** both have a tab of their own, with the same two stores and the same search.

A **data pack** changes the game without a mod: new structures, other recipes, a different world. It goes into the current world and counts right away. If a pack changes how the world is made, only places nobody has seen yet will look different.

A **texture pack** is offered to everyone who joins. Minecraft downloads it from the store by itself, so your internet connection isn't busy with it. With **Make it a must**, players who decline can't join. That works on Minecraft 1.17 and newer. A few texture packs can't be used this way, because their authors only allow downloads from CurseForge's website or because they're too large for Minecraft. Voxtide tells you when that's the case.

## Connect CurseForge

Modrinth works right away. CurseForge asks every host to use a personal key, which is free:

1. Press **Connect** in Voxtide. The CurseForge page for keys opens in your browser.
2. Sign in there, open **API keys** and copy yours.
3. That's all. Voxtide notices the key on the clipboard.

The key is encrypted for your Windows account, stays on this PC, and is only sent to CurseForge.

If you'd rather not get a key, you can still use CurseForge. Voxtide then opens the website, you press **Download** there, and Voxtide picks up the file and installs it. For a modpack, take the **Server Pack** if there is one. The normal download is only a list of mods and doesn't contain them.

## What your friends need

Everybody needs the same Minecraft version, the same loader and, for most mods, the same mods as the server. Copying files around gets old quickly, so let Voxtide make a modpack.

### A modpack for your friends

![Making a modpack for friends](../images/en-export.png)

1. Open **Mods**, then **Modpack**. The mods of your server and their settings are already in it. Mods that only work on a server stay out.
2. If you like, press **Add mods, textures or shaders**. What you add there is only for your friends' games. When you add a shader, the mod that shows shaders comes along.
3. Choose **Modrinth and Prism** or **CurseForge app** and press **Save modpack**.

Send your friends the file. They open it with the app, or drag it into Prism. If your server has an address that works over the internet, it's in their server list from the first start.

Mods that Voxtide finds in the store are only named in the pack, and your friends' app downloads them from there. The others travel inside the file. That's fine among friends. Before you publish the pack for everyone, check that the authors of these mods allow it. Settings files with a password or a key inside are left out, and Voxtide tells you which ones, because some mods need them.

If your server has no mods, you can still make a pack. It then brings Fabric, so your friends can use shaders and a minimap.
