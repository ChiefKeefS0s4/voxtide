# Installing, updating and removing Voxtide

This page is about Windows. If you have a Mac, read [Voxtide on a Mac](mac.md).

![The installer](../images/en-install.png)

## Install

Open [Voxtide-Setup.exe](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Setup.exe) and press **Install**. That's the whole installer. Voxtide is installed for your Windows account only, in `%LOCALAPPDATA%\Programs\Voxtide`, which is why it doesn't ask for administrator rights.

New servers are saved in a folder called `Voxtide Servers` in your user folder. If you'd like them on another drive, choose a different folder under **Options** when you create one.

`Voxtide-Portable.exe` is the same program without the installation. It keeps its servers right next to itself, so you can put everything on an external drive.

## Update

![The patch notes in the app](../images/en-updates.png)

Voxtide looks for a new version when you open it and every few hours after that. If there is one, the version number next to the logo turns into a glowing button. Click it, read what changed, and press **Update now**. Voxtide downloads the new version from this page, makes sure the file is complete and unchanged, and opens again.

Server consoles update the same way. If the server is running, Voxtide asks first, saves the world and starts the server again when it's done. Should the new version refuse to open for some reason, the old one is put back.

You can read the notes of all versions at any time by clicking the version number.

## Remove

Open the Windows settings, go to **Apps** and **Installed apps**, look for Voxtide and choose **Uninstall**.

Your servers, worlds and settings are not touched. Each server can still be opened with the `Open Console.bat` in its folder. If you want those gone too, delete the server folders and `%LOCALAPPDATA%\Voxtide` by hand.

## Messages from Windows

Every version of Voxtide is built by GitHub, in public, from the code on this page. What it doesn't have is a digital signature from a paid certificate. Without one, Windows has no idea who made the program and gets careful. There are three different messages, and they don't mean the same thing.

### "Windows protected your PC"

The blue window comes from SmartScreen. It shows up for programs that only few people have downloaded so far, whatever they do. If you got the file from this page and trust it, click **More info** and then **Run anyway**.

### "Smart App Control blocked an app that may be unsafe"

Smart App Control is a stricter guard in Windows 11. It only lets signed or widely known programs run and doesn't allow exceptions, so Voxtide can't run while it's on. You can turn it off, but think about it first: it then doesn't protect you from any other program either, and Windows may not let you turn it back on. If you don't want that, run the server on a different PC.

### Windows Security or your antivirus reports a threat

Don't open the file. Delete it and download it again from this page. If the fresh copy is reported as well, please [open an issue](https://github.com/ChiefKeefS0s4/voxtide/issues) and include the name of the threat, so it can be looked into.
