# Installing, updating and removing Voxtide

This page is about Windows. If you have a Mac, read [Voxtide on a Mac](mac.md).

![The installer](../images/en-install.png)

## Install

Open [Voxtide-Setup.exe](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Setup.exe) and press **Install**. If you don't want to change anything, that's all.

If you do, it's all on the same page:

- **Language**, in the top right corner. It starts in the language of your Windows.
- **Colors**. Click one of the eight looks, and the window changes with it.
- **Voxtide goes to** is the folder for the program, usually `%LOCALAPPDATA%\Programs\Voxtide`. With **Change** you can put it somewhere else, for example on another drive.
- **New servers are saved in** is the folder for your servers, usually `Voxtide Servers` in your user folder. Worlds and backups grow over time, so a drive with plenty of space is a good choice.
- **Icon on the desktop**, if you want one.

Voxtide is installed for your Windows account only, which is why it doesn't ask for administrator rights. A folder that needs them, such as `Program Files`, therefore doesn't work, and Voxtide says so. To move it later, open the installer again and choose another folder.

`Voxtide-Portable.exe` is the same program without the installation. It keeps its servers right next to itself, so you can put everything on an external drive.

## Update

![The patch notes in the app](../images/en-updates.png)

Voxtide looks for a new version when you open it, every five minutes while it's open, and when you come back to its window. If there is one, the version number next to the logo turns into a glowing button. Click it, and the rest happens by itself: Voxtide downloads the new version from this page, makes sure the file is complete and unchanged, and opens again. In the meantime you can read what changed.

Version 1.5.0 and older look less often, so it can take a few hours until the button appears there. To speed that up, click the version number and press **Check again**.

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

Smart App Control is a stricter guard in Windows 11. It only lets programs run that it knows or that carry a trusted signature, and it doesn't allow exceptions. As long as it's on, this download can't run.

What helps is a second download that Microsoft checks and signs. The package for it is ready, but it isn't in the Microsoft Store yet. Once it is, you'll find the link here. Until then, run the server on a different PC.

We don't recommend turning Smart App Control off just for Voxtide. It then doesn't protect you from any other program either, and Windows may not let you turn it back on.

### Windows Security or your antivirus reports a threat

Don't open the file. Delete it and download it again from this page. If the fresh copy is reported as well, please [open an issue](https://github.com/ChiefKeefS0s4/voxtide/issues) and include the name of the threat, so it can be looked into.
