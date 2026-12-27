# Letting friends in

Which address your friends need depends on where they are.

## They're in your Wi-Fi

Send them the address labelled **For friends on your Wi-Fi** from Home. If Windows asks whether Java may use the network, allow it for private networks. Without that, their Minecraft can't find your server.

## They're somewhere else

Your router blocks connections from outside, and that's a good thing. The classic way around it is to open a port in the router, which is fiddly and doesn't work with every internet provider. Voxtide uses [Playit](https://playit.gg) instead, a service with a free plan. It gives your server a public address and passes your friends on to your PC, and your router stays as it is.

You only have to do this once:

1. Open **Friends** in the console and press **Get Playit**. Install it and link it to your Playit account.
2. Press **Open tunnels** and create a tunnel for **Minecraft Java**. As its target, enter the address Voxtide shows you, usually `127.0.0.1` and your port.
3. Playit now shows an address that looks a bit like `name.playit.gg`. Copy it and paste it into Voxtide.

The tunnel and your server have to use the same port. If you have several servers, each one may have its own. While Playit is running, **Friends** tells you when the tunnel leads somewhere else, and one press gives your server the tunnel's port. **Change port** on the same page lets you type one yourself. A running server uses it after a restart.

From now on this address is on Home as well. **Copy invitation** puts a ready-made message for your friends on the clipboard.

> [!IMPORTANT]
> Anyone who knows a public address can try to join. Turn on **Invite only** under **Players**, so only the people on your list get in.

## They need your mods

If your server has mods, your friends need the same ones. Under **Friends** you can [make a modpack](mods-and-modpacks.md#a-modpack-for-your-friends) that contains everything, and send it along with the address. If the server was made from a modpack, the invitation already has a link to the right version of it.

## Who may do what

Under **Players** you decide who gets in and who's in charge:

- **Invite only** lets in the names on your list and nobody else.
- **Operators** can use commands in the game, for example to change the time or teleport. Only give this to people you trust with your world.
- **Kick** throws someone out for now, and **Ban** keeps them out. You can manage bans and invitations while the server is off, too.
