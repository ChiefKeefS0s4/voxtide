# Wenn etwas nicht klappt

Die meisten Meldungen in Voxtide sagen schon, was passiert ist, woran es meistens liegt und was du tun kannst. Auf dieser Seite geht es um die Fälle, in denen das nicht reicht.

## Der Server startet nicht

Voxtide sieht vor jedem Start deine Mods durch. Stürzt Minecraft trotzdem ab, liest es den Grund aus, repariert, was sich gefahrlos reparieren lässt, und versucht es noch einmal. Auf der Startseite siehst du, was es gemacht hat. Wenn es aufgibt, liegt es meistens an einem dieser Punkte:

**Eine Mod stürzt immer wieder ab.** Die Startseite sagt dir, welche. Schalte sie unter **Mods** aus, oder öffne ihre Seite und installiere eine andere Version. Lief sie gestern noch und du hast sie heute aktualisiert, geh zurück zur Version von gestern.

**Der Port ist belegt.** Meistens ist das derselbe Server, der noch in einem anderen Fenster offen ist. Falls nicht, wähl unter **Freunde** einen anderen Port.

**Der Speicher reicht nicht.** Ein großes Modpack braucht allein für den Server 6 bis 8 GB, und dein eigenes Spiel kommt noch dazu. Schließ andere Programme oder ändere die Menge unter **Launcher**. Mehr ist nicht immer besser: Gibst du Minecraft Speicher, den dein PC nicht hat, startet es gar nicht erst.

**Die Lizenzvereinbarung.** Minecraft startet nicht, bevor du der EULA zugestimmt hast. Drück noch einmal auf den Startknopf, dann fragt Voxtide dich wieder.

Hat Voxtide eine Mod ausgeschaltet, die du behalten willst, schalte sie unter **Mods** wieder ein. Es hält sich daran und lässt die Mod in Zukunft in Ruhe. Wenn du alles lieber selbst reparierst, schalte unter **Launcher** die Option **Startprobleme selbst beheben** aus.

## Jemand kann nicht beitreten

Vergleicht zuerst die Grundlagen. Alle brauchen genau dieselbe Minecraft-Version, denselben Loader und dieselben Mods. Damit sind die meisten Fälle schon erklärt.

**In deinem WLAN** muss es die zweite Adresse von der Startseite sein. `localhost` bedeutet immer „dieser PC“ und funktioniert deshalb nur bei dir. Außerdem muss die Windows-Firewall Java in privaten Netzwerken erlauben.

**Von woanders** muss Playit auf deinem PC laufen, und der Tunnel muss auf den Port zeigen, der auf der Startseite steht. Stimmt das nicht, sagt es dir **Freunde** und behebt es mit einem Klick.

Sagt Minecraft **„You are not white-listed on this server“**, kommt man auf den Server nur mit Einladung. Trag den Namen unter **Spieler** ein.

## Ein Download schlägt fehl

**„Die Echtheit des Download-Servers ließ sich nicht prüfen“** heißt, dass Voxtide der Verbindung nicht trauen kann und lieber nichts lädt. Meistens stimmen Datum oder Uhrzeit des PCs nicht, oder ein Virenscanner liest verschlüsselte Verbindungen mit.

**CurseForge rückt eine Datei nicht heraus.** Manche Autoren erlauben Downloads nur auf der CurseForge-Webseite. Voxtide öffnet dir die richtige Seite. Drück dort auf Download, dann übernimmt es wieder.

## Nichts davon hilft

[Schreib ein Issue](https://github.com/ChiefKeefS0s4/voxtide/issues). Drei Angaben machen es viel leichter, dir zu helfen: die Versionsnummer von oben links, was du direkt davor gemacht hast, und der Text der Meldung.

In diesen Dateien steht oft schon die Antwort. Sieh sie durch, bevor du sie hochlädst, denn es können Namen und Ordnerpfade darin stehen:

| Datei | Hilft, wenn |
| --- | --- |
| `%LOCALAPPDATA%\Voxtide\problems.txt`, auf dem Mac `~/Library/Application Support/Voxtide/problems.txt` | Voxtide selbst einen Fehler gezeigt hat |
| `logs\latest.log` im Serverordner | Minecraft gestartet ist und sich dann seltsam verhält |
| die neueste Datei in `crash-reports` im Serverordner | Minecraft abgestürzt ist |
