# Mods and modpacks

Only use mods and packs you trust. They run code on your PC.

## Install a modpack

Open **Modpacks**, search, and press **Install**. Click a pack to read about it and to choose an older version. Voxtide builds a server with the right Minecraft version, loader and Java.

You already have a file? **Import a file** takes a Modrinth `.mrpack` or a CurseForge `.zip`. You can also drop it onto the window. **On this PC** lists packs from the CurseForge app.

Mods that only work in a player's game would crash a server. Voxtide sorts them out and tells you which ones.

## Add mods

![Mods](../images/en-mods.png)

In the console, open **Mods**, then **Get mods**, and press **Install**. Mods it needs come along. If the server is running, Voxtide asks once, restarts it and installs the mod.

**Installed** shows every mod with a switch and a bin. Removed mods are kept in the `backups` folder.

Your own `.jar` files go in with **Add a file**, or by dropping them onto the window. A whole folder of mods works too. While you hold files over the window, Voxtide says what it will do with them.

![A mod held over the window](../images/en-drop.png)

### Other versions and loaders

**Get mods** only shows what fits your server: the same Minecraft version and the same loader. The two menus beside the search let you look around in others. **Back to my server** returns to what fits.

Click a mod and open **Versions** to see all of them:

- **Install** fits your server. Use it for an older version too, if the newest one makes trouble. It replaces the one you have, and the old file is kept in `backups`.
- **Try it** is made for another Minecraft version. It rarely works, so Voxtide asks first.
- **Other loader** cannot run on your server at all.


## Connect CurseForge

Modrinth works right away. CurseForge wants every host to have their own free key:

1. Press **Connect** in Voxtide. CurseForge opens in your browser.
2. Sign in, open **API keys** and copy your key.
3. Voxtide notices the copied key by itself.

The key is encrypted for your Windows account and never leaves this PC except to CurseForge.

**Without a key**, the CurseForge website opens instead. Press **Download** there, and Voxtide installs the file by itself. For modpacks, choose the **Server Pack**.

## What friends need

Everyone needs the same Minecraft version, the same loader and usually the same mods. The easiest way: everyone installs the same modpack in the Modrinth or CurseForge app.
