# When something fails

Voxtide tells you what is wrong, why it usually happens and what helps. This page is for the rest.

## The server does not start

Before every start, Voxtide checks the mods. If Minecraft still stops, it reads the reason, repairs what it can and tries again by itself. Home shows what was done. If it cannot help:

- **A mod crashes.** Home names it. Turn it off under **Mods**, or install another version of it.
- **The port is in use.** The server is probably open in another window. Otherwise choose another port under **Rules**.
- **Not enough memory.** Close other programs or choose less memory under **Launcher**. Big modpacks need 6 to 8 GB for the server alone.
- **Minecraft's license.** Without your yes to the EULA, it does not start. Press start again to be asked again.

A mod was turned off that you want? Turn it on by hand under **Mods**, and Voxtide leaves it alone. **Fix start problems by itself** under **Launcher** turns all repairs off.

## Friends cannot join

- Same Minecraft version, same loader, same mods?
- **In your Wi-Fi:** use the second address, not `localhost`. Windows Firewall must allow Java for private networks.
- **From anywhere:** Playit has to be running, and its tunnel has to point to the port on Home.
- **"You are not white-listed"**: add the name under **Players**.

## Downloads fail

- **"The download server could not be verified"**: check the date and time of Windows, and any antivirus that reads connections.
- **CurseForge finds nothing:** some authors do not allow downloads outside CurseForge. Voxtide then opens the page, and you press Download there.

## Still stuck

[Open an issue](https://github.com/ChiefKeefS0s4/voxtide/issues) with the version of Voxtide, what you did, and the message. These files help, but look through them first, because they can contain names and folder paths:

- `%LOCALAPPDATA%\Voxtide\problems.txt` for errors of the launcher
- `logs\latest.log` and `crash-reports` in the server folder for errors of Minecraft
