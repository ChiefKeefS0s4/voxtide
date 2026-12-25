# Mods, modpacks and CurseForge

A mod is a program that runs on your PC, so only use mods and packs you trust. Stick to Modrinth and CurseForge, prefer the ones many people use, and leave the ZIP a stranger sends you on Discord alone.

## Install a modpack

Open **Modpacks**, search for one and press **Install**. If you want to know more first, click the pack: there's a description, pictures and a list of all versions. Voxtide builds a complete server from it, with the right Minecraft version, the right loader and the right Java.

If the pack is already on your PC, there are two shortcuts. **Import a file** takes a Modrinth `.mrpack` or a CurseForge `.zip`, and you can also simply drop the file onto the window. **On this PC** lists the packs you've installed with the CurseForge app.

### Why some mods are left out

Many mods in a pack only change what a player sees: menus, shaders, nicer clouds. A server has no screen, and a good part of these mods crash as soon as they notice that. Voxtide recognizes them by what the mod says about itself and by what Modrinth knows about the file. It moves them to the `skipped-client-mods` folder and tells you which ones they were. Your friends keep them in their own game, where they belong.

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

## Connect CurseForge

Modrinth works right away. CurseForge asks every host to use a personal key, which is free:

1. Press **Connect** in Voxtide. The CurseForge page for keys opens in your browser.
2. Sign in there, open **API keys** and copy yours.
3. That's all. Voxtide notices the key on the clipboard.

The key is encrypted for your Windows account, stays on this PC, and is only sent to CurseForge.

If you'd rather not get a key, you can still use CurseForge. Voxtide then opens the website, you press **Download** there, and Voxtide picks up the file and installs it. For a modpack, take the **Server Pack** if there is one. The normal download is only a list of mods and doesn't contain them.

## What your friends need

Everybody needs the same Minecraft version, the same loader and, for most mods, the same mods as the server. Copying files around gets old quickly. The easiest way is for everyone to install the same modpack in the Modrinth or CurseForge app.
