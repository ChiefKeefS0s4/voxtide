# Deine Server auf iPhone und iPad

Du sitzt auf dem Sofa, jemand schreibt, dass er gern spielen würde, und der PC steht im anderen Zimmer. Mit der Voxtide-App startest du den Server von dort, wo du bist, siehst, wann er bereit ist, und schaust zu, wer beitritt.

Die Server laufen weiterhin in Voxtide auf deinem PC oder Mac. Die App ist die Fernbedienung dafür, der Computer muss also an und wach sein.

## Was du damit machen kannst

- Alle deine Server sehen, mit Zustand, Spielern und Speicher, und sie starten, stoppen oder neu starten. Das Fenster des Servers muss dafür nicht offen sein.
- Die Konsole live mitlesen, durchsuchen und Befehle senden. Alle Befehle, die Voxtide als Knöpfe hat, gibt es auch hier, und wenn einer für einen Spieler gedacht ist, fragt dich die App, für wen.
- Sehen, wer online ist, und jemanden kicken, bannen, erlauben oder zum Operator machen. Du kannst sie auch nur für ein paar Stunden bannen, ihren Spielmodus ändern oder jemanden hereinlassen, der noch nie bei dir war.
- Ein Backup der Welt anlegen, bevor du etwas Gewagtes ausprobierst, und dorthin zurückkehren, wenn es schiefging.
- Unter **Mehr** die Einstellungen des Servers und die Spielregeln von Minecraft ändern, von der Schwierigkeit bis zu der Frage, ob du nach dem Tod deine Sachen behältst. Die App sagt dir, was sofort gilt und was einen Neustart braucht.
- Neue Mods, Datenpakete und Texturpakete auf Modrinth und CurseForge suchen und mit einem Tipp installieren. Mods kannst du entfernen oder aus- und wieder einschalten. Schaltest du mehrere aus, startet der Server für alle nur einmal neu.
- Farben, Texte und Bild aussuchen, die deine Freunde in der Serverliste von Minecraft sehen, und ihnen Befehle wie `/home` und `/spawn` geben.
- Einem Freund die Adresse deines Servers schicken, eine andere Welt vom Computer holen, dein Modpack und Voxtide selbst aktualisieren.
- Wenn der Server nicht gestartet ist, nachlesen, woran es lag, und Voxtide die schuldige Mod ausschalten lassen.

Die App hat dieselben acht Looks und sieben Sprachen wie Voxtide. Sie braucht iOS oder iPadOS 17 oder neuer, und auf dem Computer Voxtide 1.5.0 oder neuer. Einstellungen, Regeln, Mods und die Liste der Backups brauchen 1.8.0, alles andere unter **Mehr** braucht 1.9.1.

Ein paar Dinge bleiben mit Absicht am Computer: einen neuen Server anlegen, weil du dort die Lizenz von Minecraft akzeptieren musst, der Befehl, der Java startet, Anmeldungen bei anderen Diensten, und das Auswählen von Dateien und Ordnern.

## So bekommst du die App

Dieser Teil verlangt etwas Geduld, und das hat einen Grund. Im App Store gibt es nur Apps, deren Macher jedes Jahr für ein Entwicklerkonto bezahlen. Voxtide ist kostenlos und hat keins, deshalb bringst du die App vorerst selbst auf dein Gerät. Dafür brauchst du einen Mac, aber nur für diesen Schritt. Danach steuert die App Server unter Windows genauso gut.

1. Installiere auf deinem Mac [Xcode](https://apps.apple.com/app/xcode/id497799835) aus dem App Store, Version 16.4 oder neuer. Es ist kostenlos, aber groß, also gib ihm etwas Zeit. Öffne es einmal und lass es die Unterstützung für iOS hinzufügen, wenn es danach fragt.

   Im App Store gibt es nur das neueste Xcode, und das verlangt ein sehr neues macOS. Wenn es ablehnt, brauchst du keinen neuen Mac. Installiere die Updates, die dir die Systemeinstellungen für dein macOS anbieten. Such dann [in Apples Tabelle](https://developer.apple.com/support/xcode/) das neueste Xcode dafür heraus und lade genau diese Version nach dem Anmelden von [Apples Downloadseite](https://developer.apple.com/download/all/?q=Xcode). Mit macOS 15.6 oder einem späteren 15 ist das Xcode 26.3.
2. [Lade den Quelltext von Voxtide herunter](https://github.com/ChiefKeefS0s4/voxtide/archive/refs/heads/main.zip), entpacke ihn und öffne `ios/Voxtide.xcodeproj`.
3. Wähle in Xcode im Menü **Settings**, dann **Accounts**, und melde dich mit deinem Apple Account an. Ein normaler reicht.
4. Klick links ganz oben in der Liste auf den blauen Eintrag **Voxtide**, wähle das Ziel **Voxtide**, dann **Signing & Capabilities**, und wähle bei **Team** dich selbst aus.
5. Entsperre dein iPhone oder iPad und verbinde es mit einem Kabel mit dem Mac. Fragt der Mac, ob er das Zubehör verbinden darf, erlaube es. Wähle auf dem Gerät **Vertrauen** und gib seinen Code ein.

   Mit Xcode 27 und iOS 27 oder neuer [bietet Apple auch einen Weg ohne Kabel an](https://developer.apple.com/documentation/xcode/managing-your-simulated-and-physical-devices-in-device-hub). Beide müssen dafür im selben WLAN sein. Wähle im Menü von Xcode **Open Developer Tool**, **Device Hub**, dann **+** und **Pair Nearby Device**.
6. Schalte jetzt auf dem Gerät den **Entwicklermodus** ein, unter **Einstellungen**, **Datenschutz & Sicherheit**, ganz unten. Den Schalter gibt es erst, wenn das Gerät deinen Mac kennt. Das Gerät startet neu und fragt nach dem Entsperren noch einmal, ob du sicher bist.
7. Such dein Gerät oben im Fenster von Xcode aus, dort, wo die Liste der Simulatoren ist, und drück den Abspielknopf. Voxtide kommt jetzt auf dein Gerät, öffnet sich beim ersten Mal aber noch nicht, weil dein Gerät nicht weiß, von wem diese App ist.
8. Öffne auf dem Gerät **Einstellungen**, **Allgemein**, **VPN und Geräteverwaltung**, tippe auf dein eigenes Konto und wähle **Vertrauen**. Das Gerät braucht dafür Internet. Jetzt kannst du Voxtide öffnen.

> [!NOTE]
> Mit einem kostenlosen Konto lässt Apple die App sieben Tage laufen. Danach öffnet sie sich erst wieder, wenn du in Xcode noch einmal den Abspielknopf drückst. Deine gekoppelten Computer bleiben in der App. Mit einem bezahlten Entwicklerkonto läuft sie ein Jahr.

## Mit deinem Computer koppeln

1. Öffne Voxtide auf deinem PC oder Mac und wähle **Handy**. In der Konsole eines Servers findest du es unter **Launcher**, **Dein Handy**.
2. Schalte **Steuerung vom Handy** ein. Falls Windows fragt, ob Voxtide das Netzwerk nutzen darf, erlaube es für private Netzwerke. Ein Code erscheint.
3. Wähle in der App **Code scannen** und halte das Gerät davor. Wenn iOS fragt, ob Voxtide Geräte in deinem Netzwerk finden darf, wähle **Erlauben**.

![Die Seite Handy in Voxtide, mit einem Code zum Scannen](../images/de-pair.png)

Das war's. Ab jetzt findet die App den Computer von allein, solange beide im selben WLAN sind. Du kannst mehrere Geräte koppeln, und ein Gerät mit mehreren Computern.

Jeder Code gilt einmal und zehn Minuten lang. Hat dein Gerät keine Kamera, die geht, wähle am Computer **Als Link kopieren** und schick dir den Link.

## Wenn du nicht zu Hause bist

Dein Router lässt niemanden von außen herein. Wie bei deinen Freunden kann [Playit](friends.md) die Brücke bauen:

1. Richte Playit auf dem Computer ein, falls du das noch nicht getan hast.
2. Öffne in Voxtide **Handy** und drück **Tunnel öffnen**. Lege einen Tunnel vom Typ **TCP** an. Das Ziel ist die Adresse, die Voxtide auf dieser Seite zeigt, meistens `127.0.0.1:25580`.
3. Füge die öffentliche Adresse in Voxtide ein und drück **Speichern**. Ein gekoppeltes Gerät erfährt sie, wenn es sich das nächste Mal zu Hause verbindet, also öffne die App dort einmal.

Der Tunnel reicht die Verbindung nur weiter. Sie ist vom Handy bis zu deinem Computer verschlüsselt, und Playit kann sie nicht lesen.

## Ist das sicher?

Wer deinen Server steuert, kann sich auch selbst zum Operator machen. Deshalb haben wir uns hier Mühe gegeben:

- Nichts wartet auf Verbindungen, bis du **Steuerung vom Handy** einschaltest, und mit dem Ausschalten ist wieder Schluss.
- Nur Geräte, die einen Code gescannt haben, können sich verbinden. Alle anderen werden abgewiesen, bevor sie irgendetwas erfahren, auch nicht die Namen deiner Server.
- Im Code steckt der Fingerabdruck deines Computers. Die App lehnt jeden anderen Computer ab, auch wenn er unter derselben Adresse antwortet.
- Dein Computer speichert vom Schlüssel jedes Geräts nur einen Fingerabdruck. Der Schlüssel selbst liegt im Schlüsselbund deines Handys.
- **Entfernen** neben einem Gerät sperrt es sofort aus. Mach das, falls du dein Handy verlierst.
- Es gibt keinen Voxtide-Server dazwischen, und niemand sammelt etwas darüber.

Die App kann nur das, was auf ihren Knöpfen steht, und dazu die Befehle, die du für Minecraft eintippst. Dateien oder Programme auf deinem Computer kann sie nicht öffnen. Mods kann sie holen, aber nur von Modrinth und CurseForge. Eine Mod ist ein Programm, das auf deinem Computer läuft, also such sie genauso sorgfältig aus wie dort. Die Lizenz von Minecraft akzeptierst du selbst am Computer, einmal für jeden Server.

## Wenn die App den Computer nicht findet

- **Ist der Computer wach?** Solange ein Server läuft, hält Voxtide ihn wach. Läuft keiner, geht er schlafen wie immer, und die App kann ihn nicht wecken. Willst du Server aus der Ferne starten, stell in den Energieeinstellungen ein, dass er länger anbleibt.
- **Ist das Gerät im selben WLAN?** Gastnetze halten Geräte oft voneinander fern.
- **Darf die App das lokale Netzwerk nutzen?** Schau auf deinem iPhone unter **Einstellungen**, **Datenschutz & Sicherheit**, **Lokales Netzwerk** nach.
- **Wurde der Computer neu gestartet?** Schalte auf der Seite **Handy** die Option **Nach einem Neustart bereit** ein. Ohne sie öffnest du Voxtide einmal. Den Schalter gibt es, wenn Voxtide mit dem Installationsprogramm installiert wurde oder auf deinem Mac im Ordner Programme liegt.
- **Hast du bei der Frage von Windows Nein gesagt?** Öffne über das Startmenü **Apps über die Windows-Firewall zulassen** und setz bei Voxtide den Haken für private Netzwerke.

Meldet die App, dass ein anderer Computer geantwortet hat, wurde deiner wahrscheinlich neu eingerichtet oder hat einen neuen Voxtide-Ordner. Entferne ihn in der App und scanne einen neuen Code. Trifft beides nicht zu, kopple nicht und schau nach, wer sonst noch in deinem Netzwerk ist.
