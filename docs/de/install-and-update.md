# Installieren, aktualisieren, entfernen

![Das Installationsprogramm](../images/de-install.png)

## Installieren

Öffne [Voxtide-Setup.exe](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Setup.exe) und drücke **Installieren**. Voxtide kommt nach `%LOCALAPPDATA%\Programs\Voxtide`, nur für dein Windows-Konto und ohne Administratorrechte. Neue Server landen in `Voxtide Servers` in deinem Benutzerordner. Das kannst du unter **Optionen** ändern.

`Voxtide-Portable.exe` ist dasselbe Programm ohne Installation. Es speichert Server neben sich.

## Aktualisieren

![Patchnotes](../images/de-updates.png)

Die Version steht oben links neben dem Zeichen. Voxtide sucht beim Öffnen und danach alle paar Stunden nach neuen Versionen. Gibt es eine, wird die Version zu einem leuchtenden Knopf:

1. Klicke darauf, um zu lesen, was neu ist.
2. Drücke **Jetzt updaten**. Voxtide lädt die Version von dieser Seite, prüft, ob die Datei vollständig und unverändert ist, und öffnet sich neu.

Serverkonsolen aktualisieren sich genauso. Läuft der Server, fragt Voxtide erst, speichert die Welt und startet ihn danach wieder. Lässt sich die neue Version nicht öffnen, kommt die alte zurück.

Klicke jederzeit auf die Version, um alle Patchnotes zu lesen.

## Entfernen

Windows-Einstellungen, **Apps**, **Installierte Apps**, Voxtide, **Deinstallieren**. Deine Server, Welten und Einstellungen bleiben. Jeder Server lässt sich weiter mit `Open Console.bat` in seinem Ordner öffnen. Willst du auch die loswerden, lösche die Serverordner und `%LOCALAPPDATA%\Voxtide` selbst.

## Meldungen von Windows

Voxtide wird öffentlich von GitHub aus dem Code auf dieser Seite gebaut, hat aber keine bezahlte Signatur. Windows kennt es nicht, und es gibt drei verschiedene Meldungen:

**„Der Computer wurde durch Windows geschützt“**, ein blaues Fenster. Das ist SmartScreen. Es erscheint bei Programmen, die wenige benutzen. Wenn du die Datei von dieser Seite hast und ihr vertraust, drücke **Weitere Informationen**, dann **Trotzdem ausführen**.

**Smart App Control hat eine möglicherweise unsichere App blockiert.** Das gehört zu Windows 11 und kennt keine Ausnahme für einzelne Programme. Nur ein signiertes Voxtide läuft damit. Man kann es ausschalten, dann schützt es dich aber auch vor keinem anderen Programm mehr, und Windows lässt es dich vielleicht nicht wieder einschalten. Das ist deine Entscheidung. Ein anderer Weg ist, den Server auf einem anderen PC laufen zu lassen.

**Windows-Sicherheit oder ein Virenscanner meldet eine Bedrohung.** Starte die Datei nicht. Lösche sie und lade sie von dieser Seite neu. Wird sie wieder gemeldet, [schreib bitte ein Issue](https://github.com/ChiefKeefS0s4/voxtide/issues) mit dem Namen der Bedrohung.
