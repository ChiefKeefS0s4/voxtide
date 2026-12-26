# Your first server

This takes a few minutes, and most of that is waiting for downloads. You need Voxtide on the PC that will run the server, and Minecraft: Java Edition on every PC that wants to join.

![The page for a new server](../images/en-new.png)

## Create it

Open Voxtide and go to **New server**. There are three things to decide.

**The name** is up to you. It's also the name of the folder the server lives in.

**Mods.** If you leave it at *No mods*, you get plain Minecraft, and your friends need nothing but the game. With *Fabric*, *Forge*, *NeoForge* or *Quilt* you can add mods. These four are called loaders, and mods are made for one of them. So if you already know which mods you want, look up which loader they need. Fabric is a good start for newer versions, while many of the big, well-known mods are at home on Forge and NeoForge.

**The Minecraft version** has to be the one you and your friends play. If someone has a different version, Minecraft won't let them in.

Press **CREATE**. Voxtide downloads the server from its official source and takes care of the rest: the right Java, a sensible amount of memory and a port nobody else is using. If you'd rather choose these yourself, open **Options** first.

> [!TIP]
> Already have a world? Drop its folder or ZIP onto the window. Voxtide fills in the name and the version and starts the new server with a copy.

## Start it

When everything is in place, the server's console opens. Press the round **START** button on **Home**.

The first time, you are asked about Minecraft's license agreement, the EULA. Please read it and decide for yourself. Minecraft doesn't start without your yes, and Voxtide won't give it for you.

The first start takes longer than all the others, because Minecraft has to generate the world. For plain Minecraft that's a minute or two, with a big modpack it can be ten. You'll see the liquid rise in the button, and Home tells you when the server is online.

![Home while the server is running](../images/en-home.png)

## Join

In Minecraft, click **Multiplayer**, then **Direct Connection**, and paste one of the addresses from Home:

| Who wants to join | Address |
| --- | --- |
| You, on the same PC | `localhost` |
| Friends in your Wi-Fi | the second address on Home |
| Friends who live elsewhere | needs one more step, see [Letting friends in](friends.md) |

## The next time

Open Voxtide and press **Start** next to your server under **My servers**. When you're done playing, close the console. That saves the world and stops the server. Until then your PC has to stay on and awake, otherwise everybody gets kicked out.

![The list of servers: one is online, two are off](../images/en-servers.png)

Want to look after another server in between? **My servers** at the top left of the console brings you back to the list. If a server is running, it keeps running, and the list shows that it's online. The bin takes a server off the list when you no longer need it. Only the entry goes away: the folder with the world stays where it is, and **Add a server folder** brings the server back.
