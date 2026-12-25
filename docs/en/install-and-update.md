# Install, update, remove

![The installer](../images/en-install.png)

## Install

Open [Voxtide-Setup.exe](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Setup.exe) and press **Install**. Voxtide goes to `%LOCALAPPDATA%\Programs\Voxtide`, only for your Windows account, without administrator rights. New servers are saved in `Voxtide Servers` in your user folder. You can change that under **Options**.

`Voxtide-Portable.exe` is the same program without installation. It saves servers beside itself.

## Update

![Patch notes](../images/en-updates.png)

The version stands beside the sign at the top left. Voxtide looks for new versions when it opens and every few hours after that. When there is one, the version turns into a glowing button:

1. Click it to read what is new.
2. Press **Update now**. Voxtide downloads the version from this page, checks that the file is complete and unchanged, and opens again.

Server consoles update in the same way. If the server is running, Voxtide asks first, saves the world, and starts it again afterwards. If the new version cannot be opened, the old one comes back.

Click the version at any time to read all patch notes.

## Remove

Windows Settings, **Apps**, **Installed apps**, Voxtide, **Uninstall**. Your servers, worlds and settings stay. Every server can still be opened with `Open Console.bat` in its folder. To remove those too, delete the server folders and `%LOCALAPPDATA%\Voxtide` yourself.

## Messages from Windows

Voxtide is built in the open by GitHub from the code on this page, but it has no paid signature. Windows does not know it, and there are three different messages:

**"Windows protected your PC"**, a blue window. This is SmartScreen. It appears for programs few people use. If you got the file from this page and trust it, press **More info**, then **Run anyway**.

**"Smart App Control blocked an app that may be unsafe"**. This is part of Windows 11 and has no exception for a single program. Only a signed Voxtide runs with it. It can be switched off, but then it protects you from no other program either, and Windows may not let you switch it on again. That is your decision. Another way is to host the server on a different PC.

**Windows Security or an antivirus reports a threat.** Do not start the file. Delete it and download it again from this page. If it is reported again, please [open an issue](https://github.com/ChiefKeefS0s4/voxtide/issues) with the name of the threat.
