# Voxtide installieren, aktualisieren und entfernen

Auf dieser Seite geht es um Windows. Für den Mac gibt es [eine eigene](mac.md).

![Das Installationsprogramm](../images/de-install.png)

## Installieren

Öffne [Voxtide-Setup.exe](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Setup.exe) und drück **Installieren**. Wenn du nichts ändern willst, war es das schon.

Falls doch, steht alles auf derselben Seite:

- **Sprache**, oben rechts. Am Anfang ist es die Sprache deines Windows.
- **Farben**. Klick einen der acht Looks an, und das Fenster zieht mit.
- **Voxtide kommt nach** ist der Ordner für das Programm, normalerweise `%LOCALAPPDATA%\Programs\Voxtide`. Mit **Ändern** legst du es woandershin, zum Beispiel auf ein anderes Laufwerk.
- **Neue Server kommen nach** ist der Ordner für deine Server, normalerweise `Voxtide Servers` in deinem Benutzerordner. Welten und Backups wachsen mit der Zeit, ein Laufwerk mit viel Platz ist also eine gute Wahl.
- **Symbol auf dem Desktop**, wenn du eins möchtest.

Voxtide wird nur für dein Windows-Konto installiert, deshalb fragt es nicht nach Administratorrechten. Ein Ordner, der welche braucht, zum Beispiel `Program Files`, geht deshalb nicht, und Voxtide sagt dir das. Willst du es später umziehen, öffne das Installationsprogramm noch einmal und wähl einen anderen Ordner.

`Voxtide-Portable.exe` ist dasselbe Programm ohne Installation. Es legt seine Server direkt neben sich ab. So passt alles zusammen auf eine externe Festplatte.

## Aktualisieren

![Die Patchnotes in der App](../images/de-updates.png)

Voxtide sucht beim Öffnen nach einer neuen Version, danach alle fünf Minuten und immer, wenn du in sein Fenster zurückkommst. Gibt es eine, wird die Versionsnummer neben dem Logo zu einem leuchtenden Knopf. Klick darauf, und der Rest geht von allein: Voxtide lädt die neue Version von dieser Seite, prüft, ob die Datei vollständig und unverändert ist, und öffnet sich neu. In der Zwischenzeit kannst du nachlesen, was sich geändert hat.

Version 1.5.0 und ältere schauen seltener nach, dort kann es ein paar Stunden dauern, bis der Knopf erscheint. Schneller geht es, wenn du auf die Versionsnummer klickst und **Erneut prüfen** drückst.

Serverkonsolen aktualisieren sich genauso. Läuft der Server gerade, fragt Voxtide vorher, speichert die Welt und startet den Server danach wieder. Sollte sich die neue Version aus irgendeinem Grund nicht öffnen lassen, kommt die alte zurück.

Die Notizen aller Versionen kannst du jederzeit lesen, wenn du auf die Versionsnummer klickst.

## Entfernen

Öffne die Windows-Einstellungen, geh auf **Apps** und **Installierte Apps**, such Voxtide und wähl **Deinstallieren**.

Deine Server, Welten und Einstellungen bleiben unberührt. Jeder Server lässt sich weiter mit der Datei `Open Console.bat` in seinem Ordner öffnen. Wenn auch die weg sollen, lösch die Serverordner und `%LOCALAPPDATA%\Voxtide` von Hand.

## Meldungen von Windows

Jede Version von Voxtide wird von GitHub öffentlich aus dem Code auf dieser Seite gebaut. Was ihr fehlt, ist die digitale Signatur mit einem bezahlten Zertifikat. Ohne sie weiß Windows nicht, von wem das Programm ist, und wird vorsichtig. Es gibt drei verschiedene Meldungen, und sie bedeuten nicht dasselbe.

### „Der Computer wurde durch Windows geschützt“

Das blaue Fenster kommt von SmartScreen. Es erscheint bei Programmen, die bisher nur wenige heruntergeladen haben, egal was sie tun. Wenn du die Datei von dieser Seite hast und ihr vertraust, klick auf **Weitere Informationen** und dann auf **Trotzdem ausführen**.

### „Smart App Control hat eine möglicherweise unsichere App blockiert“

Smart App Control ist ein strengerer Wächter in Windows 11. Er lässt nur Programme laufen, die er kennt oder die eine vertrauenswürdige Signatur tragen, und Ausnahmen gibt es bei ihm nicht. Solange er an ist, läuft dieser Download also nicht.

Was hilft, ist ein zweiter Download, den Microsoft prüft und signiert. Das Paket dafür ist fertig, aber noch nicht im Microsoft Store. Sobald es dort ist, findest du den Link hier. Bis dahin lass den Server auf einem anderen PC laufen.

Nur für Voxtide solltest du Smart App Control nicht ausschalten. Es schützt dich dann auch vor keinem anderen Programm mehr, und Windows lässt es dich vielleicht nicht wieder einschalten.

### Windows-Sicherheit oder dein Virenscanner meldet eine Bedrohung

Öffne die Datei nicht. Lösch sie und lade sie von dieser Seite neu herunter. Wird auch die frische Kopie gemeldet, [schreib bitte ein Issue](https://github.com/ChiefKeefS0s4/voxtide/issues) mit dem Namen der Bedrohung, damit das untersucht werden kann.
