# Your servers on your iPhone and iPad

You're on the sofa, a friend writes that they'd like to play, and the PC is in the other room. With the Voxtide app you start the server from where you are, see when it's ready and watch who joins.

Voxtide on your PC or Mac still runs the servers. The app is a remote control for it, so the computer has to be on and awake.

## What you can do with it

- See all your servers with their state, players and memory, and start, stop or restart them. The server's window doesn't have to be open for that.
- Read the console live, search it and send commands. All the commands Voxtide has as buttons are there too, and those that are meant for a player ask you which one.
- See who is online, and kick, ban, allow or make someone an operator. You can also ban them for a few hours only, change their game mode or let somebody in who has never played with you.
- Make a backup of the world before you try something daring, and go back to it if it went wrong.
- Under **More**, change the server's settings and Minecraft's game rules, from the difficulty to keeping your things after death. The app tells you what counts at once and what needs a restart.
- Look for new mods, data packs and texture packs on Modrinth and CurseForge and install them with one tap. You can remove mods or turn them off and on again. If you turn off several, the server restarts only once for all of them.
- Choose the colors, texts and picture your friends see in Minecraft's server list, and give them commands like `/home` and `/spawn`.
- Send the address of your server to a friend, bring in another world from the computer, update your modpack and Voxtide itself.
- If the server didn't start, read what went wrong and let Voxtide turn off the mod that is to blame.

The app has the same eight looks and seven languages as Voxtide. It needs iOS or iPadOS 17 or newer, and Voxtide 1.5.0 or newer on the computer. Settings, rules, mods and the list of backups need 1.8.0, everything else under **More** needs 1.9.1.

A few things stay at the computer on purpose: creating a new server, because you have to accept Minecraft's license there, the command that starts Java, signing in to other services, and choosing files or folders.

## Getting the app

This part takes some patience, and there's a reason for it. Apple only offers apps in the App Store whose makers pay for a developer account every year. Voxtide is free and doesn't have one, so for now you put the app on your device yourself. You need a Mac for that, but only for this step. Afterwards the app controls servers on Windows just as well.

1. Install [Xcode](https://apps.apple.com/app/xcode/id497799835) from the App Store on your Mac, version 16.4 or newer. It's free, but large, so give it some time. Open it once and let it add support for iOS when it asks.

   The App Store only has the newest Xcode, and that one wants a very recent macOS. If it refuses, you don't need a new Mac. Install the updates that System Settings offers for the macOS you have, then look up the newest Xcode for it [in Apple's table](https://developer.apple.com/support/xcode/) and get exactly that version from [Apple's download page](https://developer.apple.com/download/all/?q=Xcode) after signing in. With macOS 15.6 or a later 15, that is Xcode 26.3.
2. [Download the source of Voxtide](https://github.com/ChiefKeefS0s4/voxtide/archive/refs/heads/main.zip), unpack it, and open `ios/Voxtide.xcodeproj`.
3. In Xcode, choose **Settings** from the menu, then **Accounts**, and sign in with your Apple Account. A normal one is enough.
4. Click the blue **Voxtide** entry at the very top of the list on the left, choose the target **Voxtide**, then **Signing & Capabilities**, and pick yourself under **Team**.
5. Unlock your iPhone or iPad and connect it to the Mac with a cable. If the Mac asks whether the accessory may connect, allow it. On the device, choose **Trust** and enter its code.

   With Xcode 27 and iOS 27 or newer, [Apple also offers a way without a cable](https://developer.apple.com/documentation/xcode/managing-your-simulated-and-physical-devices-in-device-hub). Both have to be in the same Wi-Fi. In Xcode's menu, choose **Open Developer Tool**, **Device Hub**, then **+** and **Pair Nearby Device**.
6. Now turn on the **Developer Mode** on the device, under **Settings**, **Privacy & Security**, at the very bottom. The switch only appears once the device knows your Mac. The device restarts, and after you unlock it, it asks once more whether you're sure.
7. Select your device at the top of the Xcode window, where the list of simulators is, and press the play button. Voxtide is now put on your device, but the first time it won't open, because your device doesn't know yet who made this app.
8. On the device, open **Settings**, **General**, **VPN & Device Management**, tap your own account and choose **Trust**. The device needs the internet for this. Now you can open Voxtide.

> [!NOTE]
> With a free account, Apple lets the app run for seven days. After that it no longer opens until you press the play button in Xcode again. Your paired computers stay in the app. With a paid developer account it runs for a year.

## Pairing it with your computer

1. Open Voxtide on your PC or Mac and choose **Phone**. It's on the left in the list of servers and in the console of every server.
2. Turn on **Control from your phone**. If Windows asks whether Voxtide may use the network, allow it for private networks. A code appears.
3. In the app, choose **Scan the code** and hold the device in front of it. When iOS asks whether Voxtide may find devices in your network, choose **Allow**.

![The page Phone in Voxtide, with a code to scan](../images/en-pair.png)

That's all. From now on the app finds the computer by itself as long as both are in the same Wi-Fi. You can pair several devices, and one device with several computers.

Each code works once and for ten minutes. If your device has no working camera, choose **Copy as link** on the computer and send yourself the link.

## When you're not at home

Your router doesn't let anyone in from outside. As with your friends, [Playit](friends.md) can build the bridge:

1. Set up Playit on the computer if you haven't yet.
2. In Voxtide, open **Phone** and press **Open tunnels**. Create a tunnel of the type **TCP**. The target is the address that Voxtide shows on that page, usually `127.0.0.1:25580`.
3. Paste the public address into Voxtide and press **Save**. A paired device learns the address the next time it connects at home, so open the app there once.

The tunnel only passes the connection on. It's encrypted from your phone to your computer, and Playit can't read it.

## Is that safe?

Whoever controls your server can also give themselves operator rights, so this was built carefully:

- Nothing listens until you turn on **Control from your phone**, and it stops when you turn it off.
- Only devices that scanned a code can connect. Everybody else is turned away before they learn anything, even the names of your servers.
- The code contains the fingerprint of your computer. The app refuses every other computer, even if it answers at the same address.
- Your computer only keeps a fingerprint of each device's key. The key itself is in the keychain of your phone.
- **Remove** next to a device locks it out at once. Do that if you lose your phone.
- There is no Voxtide server in between, and nothing about it is collected.

The app can only do what's on its buttons, plus the commands you type for Minecraft. It can't open files or programs on your computer. It can get mods, but only from Modrinth and CurseForge. A mod is a program that runs on your computer, so choose them as carefully as you would there. Minecraft's license is something you accept on the computer yourself, once for every server.

## When the app doesn't find the computer

- **Is the computer awake?** While a server runs, Voxtide keeps it awake. While none runs, it goes to sleep as usual, and the app can't wake it. If you'd like to start servers from afar, tell it in the energy settings to stay on longer.
- **Is the device in the same Wi-Fi?** Guest networks often keep devices apart from each other.
- **May the app use the local network?** On your iPhone, look under **Settings**, **Privacy & Security**, **Local Network**.
- **Did the computer restart?** Turn on **Ready after a restart** on the page **Phone**. Without it, open Voxtide once. The switch is there when Voxtide was installed with the setup program, or lies in the Applications folder of your Mac.
- **Did you say no to the Windows question?** Open **Allow an app through Windows Firewall** from the Start menu and tick Voxtide for private networks.

If the app says that another computer answered, your old one was probably set up again or has a new Voxtide folder. Remove it in the app and scan a new code. If neither is the case, don't pair, and have a look at who else is in your network.
