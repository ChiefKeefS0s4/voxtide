# Texts for the Microsoft Store

What to enter when handing in the package. Copy each block into the field of the same name.

## Description, English

Needs an internet connection the first time. Voxtide downloads the Minecraft server, the mod loader and Java from their makers.

Voxtide runs a Minecraft: Java Edition server on your own PC, for you and your friends. You pick a name, a version and a loader, and it takes care of the rest: Java, memory, ports, the start.

- Vanilla, Fabric, Forge, NeoForge and Quilt
- Search Modrinth and CurseForge, and install mods and whole modpacks with a click
- Drop in modpacks, mods and your own worlds
- Reads crash reports, tells you what went wrong and repairs what it safely can
- Backups, game rules, players and quick commands without typing
- Your own entry in the server list, with colors, pictures and changing text
- Eight looks and an editor for your own
- English, German, Spanish, French, Portuguese, Russian and Chinese

Free, open source, no ads, no tracking.

You need Minecraft: Java Edition to play on the server, and you have to accept the Minecraft EULA before the first start. Not an official Minecraft product. Not approved by or associated with Mojang or Microsoft.

## Description, German

Braucht beim ersten Mal eine Internetverbindung. Voxtide lädt den Minecraft-Server, den Mod-Loader und Java bei ihren Herstellern herunter.

Voxtide betreibt einen Server für Minecraft: Java Edition auf deinem eigenen PC, für dich und deine Freunde. Du wählst Name, Version und Loader, um den Rest kümmert es sich: Java, Speicher, Ports, der Start.

- Vanilla, Fabric, Forge, NeoForge und Quilt
- Modrinth und CurseForge durchsuchen, Mods und ganze Modpacks mit einem Klick installieren
- Modpacks, Mods und eigene Welten einfach hineinziehen
- Liest Absturzberichte, sagt dir, was los war, und repariert, was sich gefahrlos reparieren lässt
- Backups, Spielregeln, Spieler und Schnellbefehle ohne Tippen
- Dein eigener Eintrag in der Serverliste, mit Farben, Bildern und wechselndem Text
- Acht Looks und ein Editor für deinen eigenen
- Englisch, Deutsch, Spanisch, Französisch, Portugiesisch, Russisch und Chinesisch

Kostenlos, quelloffen, ohne Werbung, ohne Tracking.

Zum Spielen auf dem Server brauchst du Minecraft: Java Edition, und vor dem ersten Start musst du die Minecraft-EULA akzeptieren. Kein offizielles Minecraft-Produkt. Nicht von Mojang oder Microsoft genehmigt oder mit ihnen verbunden.

## Other fields

| Field | Value |
| --- | --- |
| Category | Utilities & tools |
| Price | Free |
| Privacy policy | https://github.com/ChiefKeefS0s4/voxtide/blob/main/PRIVACY.md |
| Website | https://github.com/ChiefKeefS0s4/voxtide |
| Support | https://github.com/ChiefKeefS0s4/voxtide/issues |
| Pictures | `docs/images`, the ones starting with `en-` and `de-` |

Why it needs `runFullTrust`:

> Voxtide is a desktop program that sets up and runs a Minecraft server for the user. It starts Java as a separate process, writes the server files into folders the user chooses and listens on a local network port. These things are not possible inside the app container.

Notes for the testers:

> No account or key is needed. Open Voxtide, keep all settings on the first page and create the server. The console opens by itself. Press Start. Minecraft's license is shown before the first start and has to be accepted by the person who runs the server. CurseForge asks for the user's own key, everything else works without one.