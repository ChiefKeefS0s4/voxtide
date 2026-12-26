# Voxtide on a Mac

This is a test version. It can do what the Windows version does, and it runs on a MacBook with an M1 as well as on GitHub's test machines with an Apple chip and with an Intel processor, all of them with macOS 15. But no one has spent an evening playing on it yet. So start with a new world, and if you'd like to try one that matters to you, make a copy of it first.

You need macOS 11 or newer, at least 8 GB of memory and a few GB of free space.

## Pick the right file

Open the Apple menu in the top left corner and choose **About This Mac**.

| It says | Download |
| --- | --- |
| **Chip** Apple M1, M2, M3 or another M | [Voxtide-Mac-Apple-chip.dmg](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Mac-Apple-chip.dmg) |
| **Processor** Intel | [Voxtide-Mac-Intel.dmg](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Mac-Intel.dmg) |

Open the file and drag **Voxtide** onto the **Applications** folder next to it. After that you can eject the disk image and throw the download away.

## The first start

Your Mac will stop you once. Apple only lets apps through without a question if their makers pay for a developer account and send every version to Apple first. Voxtide is free and doesn't have that, so macOS says it couldn't check the app. This is how you allow it:

**macOS 15 and newer**

1. Open Voxtide from your Applications folder. A message says that it was not opened. Click **Done**.
2. Open **System Settings**, then **Privacy & Security**, and scroll down until you see the line about Voxtide.
3. Click **Open Anyway** and confirm with your password or Touch ID.

**macOS 11 to 14**

Hold the Control key, click Voxtide in your Applications folder, choose **Open**, and then **Open** again.

You only do this once, also for later updates. The exception is for Voxtide alone, and the protection stays on for everything else. If you'd like to read Apple's side of it, they [explain these messages here](https://support.apple.com/en-us/102445).

> [!IMPORTANT]
> If macOS says that the app is damaged or contains malware, don't open it. Delete it, download it again from this page, and [tell us](https://github.com/ChiefKeefS0s4/voxtide/issues) if the message comes back.

If you want to be sure that the download is the file GitHub built, compare its fingerprint. Type `shasum -a 256` and a space into the Terminal, drag the file into the window and press Return. The same long number has to be next to the file on the [release page](https://github.com/ChiefKeefS0s4/voxtide/releases/latest), under **Assets**.

## What's different from Windows

Setting up a server works exactly as in [the first guide](first-server.md). A few things have a different place:

| | On a Mac |
| --- | --- |
| Your servers | `Voxtide Servers` in your home folder, unless you choose another one |
| Opening a server without the launcher | Double-click `Open Console.voxtide` in its folder |
| Settings and downloaded Java versions | `~/Library/Application Support/Voxtide` |
| Your CurseForge key | In your Mac's keychain |
| Every open server | Has its own icon in the Dock |

**Sleep.** While a server runs, Voxtide keeps the Mac awake. The screen may still turn off. What it can't prevent is a MacBook falling asleep when you close the lid, and then everybody gets kicked out. So leave it open and plugged in.

**The firewall.** It's off on most Macs. If you've turned it on, macOS asks whether Java or Voxtide may accept connections. Your friends can only join if you allow that.

**Playit**, for [friends who live elsewhere](friends.md), also has a version for the Mac. Its own page doesn't offer a finished download for Macs, but its makers publish one on GitHub. Under **Friends**, **Get Playit** loads it and shows you the three steps. You allow it the same way you allowed Voxtide. After that you can turn on **Start Playit with the server**, and Voxtide finds Playit by itself.

**Your iPhone** can control the servers on your Mac, and with Xcode on the same Mac you also have what you need to get the app. [This guide](phone.md) shows how.

**Friends with Windows** can play on your server, and you can give them your setup. Under **New server**, **Options**, the button **Make a setup ZIP for a friend instead** creates a small file, which they drop onto their own Voxtide. It works in the other direction too.

## Help us test it

If you have ten minutes, this covers the most important parts:

1. Create a server without mods, in the version you play. Start it, join it, put down a block and leave.
2. Close the console, open the server again under **My servers**, and see whether your block is still there.
3. Move through the pages for a while. Do the waves run smoothly? Does the text look sharp? Do the menus open where they should?
4. Resize the window, make it fill the screen, and drop a mod or a world onto it.

[Tell us how it went](https://github.com/ChiefKeefS0s4/voxtide/issues), also if everything worked. Please add which Mac you have and which version of macOS.

## Updating and removing

Voxtide updates itself on the Mac as well. When there is a new version, a glowing button shows up next to the logo. One click on it is enough.

To remove it, drag Voxtide from your Applications folder to the Trash. If you control it from your phone, turn that off first on the page **Phone**, and **Ready after a restart** too. Your servers and worlds stay where they are. If you want those and the settings gone too, delete `Voxtide Servers` and `~/Library/Application Support/Voxtide`.

## When something goes wrong

Messages in Voxtide say what happened and what helps. If you'd like to report an error, the details are in `problems.txt`. Press **Shift-Command-G** in the Finder and paste `~/Library/Application Support/Voxtide` to get there. Look through the file before you send it, because names and folder paths may be in it. Everything else is in [When something goes wrong](troubleshooting.md).
