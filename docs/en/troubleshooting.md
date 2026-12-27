# When something goes wrong

Most messages in Voxtide already say what happened, why it usually happens and what you can do. This page covers the cases where that isn't enough.

## The server doesn't start

Voxtide looks through your mods before every start. If Minecraft crashes anyway, it reads the reason, repairs what can be repaired safely and tries again. You can see on Home what it did. When it gives up, it's usually one of these:

**One mod keeps crashing.** Home tells you which one. Turn it off under **Mods**, or open its page and install a different version. If it worked yesterday and you updated it today, go back to yesterday's version.

**The port is in use.** Most of the time that's the same server, still open in another window. If not, choose a different port under **Friends**.

**There isn't enough memory.** A big modpack needs 6 to 8 GB for the server alone, plus whatever your own game uses. Close other programs, or change the amount under **Launcher**. More isn't always better: if you give Minecraft memory your PC doesn't have, it won't start at all.

**The license agreement.** Minecraft doesn't start until you accept the EULA. Press the start button again and Voxtide asks you once more.

If Voxtide turned off a mod you want to keep, turn it back on under **Mods**. It respects that and won't touch the mod again. If you'd rather do all repairs yourself, turn off **Fix start problems by itself** under **Launcher**.

## A friend can't join

First compare the basics. Everybody needs exactly the same Minecraft version, the same loader and the same mods. That explains most cases.

If your friend is **in your Wi-Fi**, make sure they use the second address from Home. `localhost` always means "this PC", so it only works for you. The Windows Firewall also has to allow Java on private networks.

If they're **somewhere else**, Playit has to be running on your PC, and its tunnel has to point to the port shown on Home. **Friends** tells you if it doesn't, and fixes it with one press.

If Minecraft says **"You are not white-listed on this server"**, the server is set to invite only. Add their name under **Players**.

## A download fails

**"The download server could not be verified"** means that Voxtide can't trust the connection and would rather download nothing. Usually the date or time of the PC is wrong, or an antivirus is reading along with encrypted connections.

**CurseForge won't hand over a file.** Some authors only allow downloads on the CurseForge website. Voxtide opens the right page for you. Press Download there, and it takes over again.

## Nothing helps

[Open an issue](https://github.com/ChiefKeefS0s4/voxtide/issues). Three things make it much easier to help you: the version number from the top left corner, what you did just before it happened, and the text of the message.

These files often contain the answer. Have a look through them before you upload them, because names and folder paths may be in there:

| File | Useful when |
| --- | --- |
| `%LOCALAPPDATA%\Voxtide\problems.txt`, on a Mac `~/Library/Application Support/Voxtide/problems.txt` | Voxtide itself showed an error |
| `logs\latest.log` in the server folder | Minecraft started and then did something odd |
| the newest file in `crash-reports` in the server folder | Minecraft crashed |
