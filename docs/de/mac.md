# Voxtide auf dem Mac

Das hier ist eine Testversion. Sie kann dasselbe wie die Version für Windows und läuft auf einem MacBook mit M1 und auf den Testrechnern von GitHub, einem mit Apple-Chip und einem mit Intel-Prozessor, alle mit macOS 15. Einen ganzen Abend hat aber noch niemand darauf gespielt. Fang also mit einer neuen Welt an. Und wenn du eine ausprobieren willst, die dir wichtig ist, mach vorher eine Kopie davon.

Du brauchst macOS 11 oder neuer, mindestens 8 GB Arbeitsspeicher und ein paar GB freien Platz.

## Die richtige Datei

Öffne das Apple-Menü oben links und wähl **Über diesen Mac**.

| Dort steht | Das lädst du herunter |
| --- | --- |
| **Chip** Apple M1, M2, M3 oder ein anderer M-Chip | [Voxtide-Mac-Apple-chip.dmg](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Mac-Apple-chip.dmg) |
| **Prozessor** Intel | [Voxtide-Mac-Intel.dmg](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Mac-Intel.dmg) |

Öffne die Datei und zieh **Voxtide** auf den Ordner **Programme** daneben. Danach kannst du das Image auswerfen und den Download löschen.

## Der erste Start

Einmal hält dich dein Mac auf. Apple lässt Apps nur dann ohne Nachfrage durch, wenn ihre Macher ein Entwicklerkonto bezahlen und jede Version vorher an Apple schicken. Voxtide ist kostenlos und hat das nicht. Deshalb sagt macOS, dass es die App nicht überprüfen konnte. So erlaubst du sie:

**Ab macOS 15**

1. Öffne Voxtide aus dem Ordner Programme. Es erscheint die Meldung, dass es nicht geöffnet wurde. Klick auf **Fertig**.
2. Öffne die **Systemeinstellungen**, geh auf **Datenschutz & Sicherheit** und scroll nach unten bis zur Zeile über Voxtide.
3. Klick auf **Dennoch öffnen** und bestätige mit deinem Passwort oder mit Touch ID.

**macOS 11 bis 14**

Halte die Control-Taste gedrückt, klick im Ordner Programme auf Voxtide, wähl **Öffnen** und dann noch einmal **Öffnen**.

Das machst du nur ein einziges Mal, auch für spätere Updates. Die Ausnahme gilt nur für Voxtide, für alles andere bleibt der Schutz an. Wie Apple das sieht, [steht hier](https://support.apple.com/de-de/102445).

> [!IMPORTANT]
> Meldet macOS, dass die App beschädigt ist oder Schadsoftware enthält, öffne sie nicht. Lösch sie, lade sie von dieser Seite neu herunter und [sag uns Bescheid](https://github.com/ChiefKeefS0s4/voxtide/issues), wenn die Meldung wiederkommt.

Wenn du sichergehen willst, dass dein Download die Datei ist, die GitHub gebaut hat, vergleich ihren Fingerabdruck. Tipp `shasum -a 256` und ein Leerzeichen ins Terminal, zieh die Datei in das Fenster und drück die Eingabetaste. Dieselbe lange Nummer muss auf der [Seite der Version](https://github.com/ChiefKeefS0s4/voxtide/releases/latest) unter **Assets** neben der Datei stehen.

## Was anders ist als unter Windows

Einen Server richtest du genauso ein wie in der [ersten Anleitung](first-server.md). Ein paar Dinge haben einen anderen Platz:

| | Auf dem Mac |
| --- | --- |
| Deine Server | `Voxtide Servers` in deinem Benutzerordner, wenn du nichts anderes wählst |
| Einen Server ohne den Launcher öffnen | Doppelklick auf `Open Console.voxtide` in seinem Ordner |
| Einstellungen und geladene Java-Versionen | `~/Library/Application Support/Voxtide` |
| Dein CurseForge-Schlüssel | Im Schlüsselbund deines Macs |
| Jeder geöffnete Server | Hat ein eigenes Symbol im Dock |

**Ruhezustand.** Solange ein Server läuft, hält Voxtide den Mac wach. Der Bildschirm darf trotzdem ausgehen. Nicht verhindern lässt sich, dass ein MacBook beim Zuklappen einschläft, und dann fliegen alle raus. Lass es also offen und am Strom.

**Die Firewall.** Auf den meisten Macs ist sie aus. Hast du sie eingeschaltet, fragt macOS, ob Java oder Voxtide Verbindungen annehmen darf. Deine Freunde kommen nur rein, wenn du das erlaubst.

**Playit**, für [Freunde, die woanders wohnen](friends.md), gibt es auch für den Mac. Auf der Seite von Playit findest du keinen fertigen Download für den Mac, die Macher veröffentlichen ihn aber auf GitHub. Unter **Freunde** lädt **Playit holen** ihn herunter und zeigt dir die drei Schritte. Du erlaubst ihn genauso wie Voxtide. Danach kannst du **Playit mit dem Server starten** einschalten, und Voxtide findet Playit von allein.

**Dein iPhone** kann die Server auf deinem Mac steuern, und mit Xcode auf demselben Mac hast du auch gleich, was du für die App brauchst. [Diese Anleitung](phone.md) zeigt, wie es geht.

**Freunde mit Windows** können auf deinem Server spielen, und du kannst ihnen dein Setup geben. Unter **Neuer Server**, **Optionen** macht der Knopf **Lieber ein Setup-ZIP für einen Freund machen** eine kleine Datei daraus, die sie auf ihr eigenes Voxtide ziehen. Andersherum geht das auch.

## Hilf uns beim Testen

Wenn du zehn Minuten hast, deckt das die wichtigsten Teile ab:

1. Erstell einen Server ohne Mods, in der Version, die du spielst. Starte ihn, geh drauf, setz einen Block und geh wieder raus.
2. Schließ die Konsole, öffne den Server unter **Meine Server** noch einmal und schau, ob dein Block noch da ist.
3. Klick dich eine Weile durch die Seiten. Laufen die Wellen flüssig? Ist die Schrift scharf? Gehen die Menüs dort auf, wo sie sollen?
4. Ändere die Größe des Fensters, mach es bildschirmfüllend und zieh eine Mod oder eine Welt darauf.

[Schreib uns, wie es war](https://github.com/ChiefKeefS0s4/voxtide/issues), auch wenn alles geklappt hat. Bitte schreib dazu, welchen Mac und welche Version von macOS du hast.

## Aktualisieren und entfernen

Voxtide aktualisiert sich auch auf dem Mac selbst. Gibt es eine neue Version, erscheint neben dem Logo ein leuchtender Knopf. Ein Klick darauf genügt.

Zum Entfernen ziehst du Voxtide aus dem Ordner Programme in den Papierkorb. Steuerst du es vom Handy, schalte das vorher auf der Seite **Handy** aus, und **Nach einem Neustart bereit** auch. Deine Server und Welten bleiben, wo sie sind. Wenn auch die und die Einstellungen weg sollen, lösch `Voxtide Servers` und `~/Library/Application Support/Voxtide`.

## Wenn etwas nicht klappt

Die Meldungen in Voxtide sagen, was passiert ist und was hilft. Wenn du einen Fehler melden möchtest: Die Einzelheiten stehen in `problems.txt`. Drück im Finder **Umschalt-Befehl-G** und füg `~/Library/Application Support/Voxtide` ein, dann bist du im richtigen Ordner. Lies die Datei durch, bevor du sie verschickst, denn Namen und Ordnerpfade können darin stehen. Alles Weitere steht unter [Wenn etwas nicht klappt](troubleshooting.md).
