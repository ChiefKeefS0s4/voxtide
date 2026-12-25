# Privacy

Voxtide has no accounts, no advertising and no tracking. There is no Voxtide server, so there's nobody who could collect anything about you. This page describes what the program does with your data anyway, because you should know.

## What stays on your computer

- Your servers, worlds and backups, in the folders you chose.
- Your settings: language, look, the list of servers you opened last.
- Your CurseForge key, if you entered one. Windows encrypts it for your user account. On a Mac it lies in the keychain. You can remove it in Voxtide at any time.
- The names of players on your server. They are in the files Minecraft itself writes into the server folder, and in the console window while it's open.
- If you use the commands for players: their homes, how long they've played, and when they got their last daily gift. That's in `Console/players.json` in the server folder.
- If you turn on control from your phone: the names and models of your paired devices, when each was here last, and a fingerprint (a hash) of its key. That's in the folder `phone` beside the settings.

Nobody but you, and the devices you paired, gets to see any of that through Voxtide. Delete a server's folder and what belongs to it is gone.

## What goes out to the internet

Voxtide contacts other services only for what you ask it to do, and to look for updates. Like every website you visit, these services see your IP address when that happens, and the name and version of the program.

| Service | What for |
| --- | --- |
| Mojang, Fabric, Quilt, Forge, NeoForge | Lists of versions, and the server files you install. If you put a player on a list who was never on your server, Voxtide asks Mojang for the ID that belongs to the name |
| Eclipse Adoptium, on some Macs Azul | The Java that Minecraft needs |
| Modrinth, CurseForge | Searching and downloading mods and modpacks. To find out which mod a file is, Voxtide sends its fingerprint (a hash) to Modrinth, and to CurseForge if you make a modpack for its app with a key connected, never the file itself. When you offer a texture pack, your players download it from the store, which then sees their IP address. Your CurseForge key goes to CurseForge only |
| GitHub | Looking for a new version of Voxtide, and downloading it. The files of Eclipse Adoptium lie there too |
| Playit | Only if you set it up yourself, so friends from elsewhere can reach your server, or your phone can reach your computer. What your phone and your computer say to each other is encrypted, so Playit can't read it |

What these services do with it is described in their own privacy policies. The Minecraft server you run is a program by Mojang. When friends join, it checks their accounts with Mojang and Microsoft.

## The app for iPhone and iPad

The app only talks to the computers you paired it with. It keeps their names and addresses on your device and the key for each of them in the device's keychain. The camera is used to read the code, and no picture is saved or sent. The app doesn't collect anything and doesn't contact any other service.

## Questions

[Open an issue](https://github.com/ChiefKeefS0s4/voxtide/issues). Please don't write anything private in there, because everyone can read it.

If something about this changes, this page changes with it. You can see every earlier version in the history of this file.

---

# Datenschutz

Voxtide hat keine Konten, keine Werbung und kein Tracking. Es gibt keinen Voxtide-Server, also auch niemanden, der etwas über dich sammeln könnte. Diese Seite beschreibt trotzdem, was das Programm mit deinen Daten macht, denn das solltest du wissen.

## Was auf deinem Computer bleibt

- Deine Server, Welten und Backups, in den Ordnern, die du gewählt hast.
- Deine Einstellungen: Sprache, Aussehen, die Liste der zuletzt geöffneten Server.
- Dein CurseForge-Schlüssel, falls du einen eingetragen hast. Windows verschlüsselt ihn für dein Benutzerkonto, auf dem Mac liegt er im Schlüsselbund. Du kannst ihn jederzeit in Voxtide entfernen.
- Die Namen der Spieler auf deinem Server. Sie stehen in den Dateien, die Minecraft selbst in den Serverordner schreibt, und im Konsolenfenster, solange es offen ist.
- Wenn du die Befehle für Spieler benutzt: ihr Zuhause, wie lange sie gespielt haben und wann sie ihr letztes Tagesgeschenk bekommen haben. Das steht in `Console/players.json` im Serverordner.
- Wenn du die Steuerung vom Handy einschaltest: Namen und Modelle deiner gekoppelten Geräte, wann jedes zuletzt da war, und ein Fingerabdruck (ein Hash) seines Schlüssels. Das liegt im Ordner `phone` neben den Einstellungen.

Über Voxtide bekommt das niemand zu sehen außer dir und den Geräten, die du gekoppelt hast. Löschst du den Ordner eines Servers, ist weg, was dazugehört.

## Was ins Internet geht

Voxtide spricht andere Dienste nur für das an, was du von ihm willst, und um nach Updates zu schauen. Wie jede Webseite, die du besuchst, sehen diese Dienste dabei deine IP-Adresse und dazu Name und Version des Programms.

| Dienst | Wofür |
| --- | --- |
| Mojang, Fabric, Quilt, Forge, NeoForge | Versionslisten und die Serverdateien, die du installierst. Setzt du jemanden auf eine Liste, der noch nie auf deinem Server war, fragt Voxtide Mojang nach der ID zu dem Namen |
| Eclipse Adoptium, auf manchen Macs Azul | Das Java, das Minecraft braucht |
| Modrinth, CurseForge | Mods und Modpacks suchen und herunterladen. Um zu erkennen, welche Mod eine Datei ist, schickt Voxtide ihren Fingerabdruck (einen Hash) an Modrinth, und an CurseForge, wenn du mit verbundenem Schlüssel ein Modpack für dessen App machst, nie die Datei selbst. Bietest du ein Texturpaket an, laden es deine Spieler aus dem Store, der dabei ihre IP-Adresse sieht. Dein CurseForge-Schlüssel geht nur an CurseForge |
| GitHub | Nach einer neuen Version von Voxtide schauen und sie herunterladen. Auch die Dateien von Eclipse Adoptium liegen dort |
| Playit | Nur wenn du es selbst einrichtest, damit Freunde von anderswo auf deinen Server kommen oder dein Handy deinen Computer erreicht. Was Handy und Computer sich sagen, ist verschlüsselt, Playit kann es also nicht lesen |

Was diese Dienste damit machen, steht in ihren eigenen Datenschutzerklärungen. Der Minecraft-Server, den du betreibst, ist ein Programm von Mojang. Wenn Freunde beitreten, prüft er ihre Konten bei Mojang und Microsoft.

## Die App für iPhone und iPad

Die App spricht nur mit den Computern, mit denen du sie gekoppelt hast. Deren Namen und Adressen behält sie auf deinem Gerät, und den Schlüssel für jeden davon im Schlüsselbund des Geräts. Die Kamera liest den Code, dabei wird kein Bild gespeichert oder verschickt. Die App sammelt nichts und spricht keinen anderen Dienst an.

## Fragen

[Öffne ein Issue](https://github.com/ChiefKeefS0s4/voxtide/issues). Schreib dort bitte nichts Privates hinein, denn jeder kann es lesen.

Ändert sich etwas daran, ändert sich diese Seite mit. Jede frühere Fassung findest du im Verlauf dieser Datei.