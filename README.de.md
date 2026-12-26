<p align="center"><img src="docs/images/banner-de.png" width="100%" alt="Voxtide. Minecraft-Server für dich und deine Freunde, auf deinem eigenen PC"></p>

<p align="center">
<a href="https://github.com/ChiefKeefS0s4/voxtide/releases/latest"><img src="https://img.shields.io/github/v/release/ChiefKeefS0s4/voxtide?style=flat-square&label=Version&labelColor=0B0B16&color=00C2D6" alt="Neueste Version"></a>
<a href="https://github.com/ChiefKeefS0s4/voxtide/actions"><img src="https://img.shields.io/github/actions/workflow/status/ChiefKeefS0s4/voxtide/release.yml?style=flat-square&label=Build&labelColor=0B0B16&color=8A5CFF" alt="Stand des Builds"></a>
<img src="https://img.shields.io/badge/Windows-10%20%7C%2011-FF2BD6?style=flat-square&labelColor=0B0B16" alt="Für Windows 10 und 11">
<a href="docs/de/mac.md"><img src="https://img.shields.io/badge/macOS%2011%2B-Testversion-8A5CFF?style=flat-square&labelColor=0B0B16" alt="Testversion für macOS 11 und neuer"></a>
<a href="LICENSE"><img src="https://img.shields.io/github/license/ChiefKeefS0s4/voxtide?style=flat-square&label=Lizenz&labelColor=0B0B16&color=5A6BFF" alt="MIT-Lizenz"></a>
</p>

<p align="center">
<b>Herunterladen</b> &nbsp; <a href="https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Setup.exe"><b>für Windows</b></a>
&nbsp;·&nbsp; <a href="https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Mac-Apple-chip.dmg"><b>für den Mac mit Apple-Chip</b></a>
&nbsp;·&nbsp; <a href="https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Mac-Intel.dmg"><b>für den Mac mit Intel-Prozessor</b></a>
</p>

<p align="center">
<a href="docs/de/phone.md">Die iPhone-App</a>
&nbsp;·&nbsp; <a href="docs/de/first-server.md">Den ersten Server einrichten</a>
&nbsp;·&nbsp; <a href="CHANGELOG.md">Neuigkeiten</a>
&nbsp;·&nbsp; <a href="README.md">English</a>
</p>

Einen Minecraft-Server für ein paar Freunde aufzusetzen beginnt meistens mit einem Wiki-Artikel. Welches Java brauche ich, was gehört in das Startskript, warum stürzt er ab, und welche der 180 Mods ist schuld? Diesen Teil übernimmt Voxtide. Du gibst einen Namen ein, wählst eine Minecraft-Version, drückst einen Knopf und hast einen Server, der auf deinem PC läuft, mit einem richtigen Fenster, um ihn zu verwalten.

<p align="center"><img src="docs/images/demo.webp" width="900" alt="Ein Rundgang durch die Konsole eines laufenden Servers: Mods, Spielregeln, Konsole und ein Farbwechsel"></p>

## Vom Download bis zum Spielen

Angenommen, ihr wollt heute Abend mit Mods spielen. Du öffnest in Voxtide **Modpacks**, suchst das Pack und drückst **Installieren**. Während der Balken läuft, passiert im Hintergrund Folgendes:

1. Das Pack und der passende Server für Fabric, Forge, NeoForge oder Quilt werden aus den offiziellen Quellen geladen.
2. Voxtide schaut, welche Minecraft-Version es ist, und sucht das passende Java. Fehlt es auf deinem PC, holt es sich eine eigene Kopie und lässt das vorhandene Java in Ruhe.
3. Mods, die nur auf dem Bildschirm eines Spielers etwas tun, zum Beispiel Shader-Loader oder neue Menüs, werden beiseitegelegt. Auf einem Server bringen viele davon den Start zum Absturz.
4. Der Speicher wird so eingestellt, wie dein PC es hergibt, und ein freier Port wird gewählt.

Danach öffnet sich die Konsole des Servers. Drück den großen runden Knopf, und auf derselben Seite erscheint die Adresse für deine Freunde.

Kein bestimmtes Modpack im Kopf? **Neuer Server** macht das Gleiche für normales Minecraft oder einen leeren Server mit Mods. Wenn du schon eine Welt hast, zieh sie auf das Fenster, und der Server startet mit einer Kopie davon.

## Was du damit machen kannst

### Mods holen, ohne das Fenster zu verlassen

Durchsuche Modrinth und CurseForge mit Bildern und Beschreibungen. In der Liste steht nur, was auf deinem Server läuft. Du kannst also nicht aus Versehen eine Fabric-Mod für einen Forge-Server nehmen. Bibliotheken, die eine Mod braucht, werden gleich mitinstalliert. Und wenn die neueste Version kaputt ist, öffnest du die Seite der Mod und nimmst eine ältere.

Du kannst auch Dateien über das Fenster halten. Voxtide sagt dir dann, was es damit machen würde, bevor du loslässt.

![Suche nach Mods, die zum Server passen](docs/images/de-mods.png)

Datenpakete und Texturpakete haben eigene Reiter, ebenfalls aus beiden Stores. Dein Texturpaket wird allen angeboten, die beitreten, und du entscheidest, ob es Pflicht ist.

### Deinen Spielern /home geben

Minecraft kennt keinen Befehl, um nach Hause zu gehen, einen Freund zu besuchen oder über Sonnenschein abzustimmen. Dein Server schon: `/home`, `/spawn`, `/warp`, `/tpa`, `/back`, ein Geschenk am Tag und noch ein paar mehr, in jeder Version ab 1.13, mit und ohne Mods. Dafür muss niemand etwas installieren. Du kannst jeden Teil abschalten und eigene Befehle wie `/discord` ergänzen. [In der Anleitung stehen alle](docs/de/player-commands.md).

![Die Befehle, die Spieler tippen können](docs/images/de-commands.png)

### Das Modpack aktuell halten

Modpacks bekommen ständig neue Versionen. Gibt es eine für deins, steht das auf der Startseite, und ein Klick bringt deinen Server auf den neuesten Stand. Voxtide zeigt dir, was sich ändert, sichert die Welt und lässt deine eigenen Mods und Einstellungen in Ruhe. Startet die neue Version nicht, holt es von selbst die alte zurück. Und wenn du magst, erledigt ein Schalter das alles von allein, während niemand spielt. [So funktioniert es](docs/de/mods-and-modpacks.md#ein-modpack-aktuell-halten).

![Was eine neue Version eines Modpacks ändert](docs/images/de-pack.png)

### Deinen Freunden die richtigen Mods geben

Ein Server mit Mods macht nur Spaß, wenn alle dieselben haben. Voxtide macht aus deinem ein Modpack: eine Datei mit den Mods, ihren Einstellungen und der Adresse deines Servers, für die Modrinth-App, Prism oder CurseForge. Ergänze Shader, ein Texturpaket oder eine Minimap, wenn du magst. Der Server braucht sie nicht, aber deine Freunde werden es dir danken.

![Ein Modpack für Freunde machen](docs/images/de-export.png)

### Den Server steuern, ohne Befehle zu kennen

Über 25 Knöpfe unter der Konsole decken ab, was du sonst nachschlagen müsstest: Tag machen, Creeper davon abhalten, das Haus zu sprengen, alle heilen, Steve fünf Diamanten geben oder in einer Minute neu starten, mit Warnung im Chat. Eigene Befehle kannst du ebenfalls als Knöpfe speichern. Und wenn du die Befehle kennst, tippst du sie einfach ein.

![Die Konsole mit Schnellbefehlen für einen Spieler](docs/images/de-console.png)

### Vom Sofa aus nach ihm sehen

Mit der App für iPhone und iPad startest und stoppst du deine Server, liest in der Konsole mit und hilfst deinen Spielern, wo du auch bist. Du kannst auch Mods installieren, Einstellungen und Regeln ändern, zu einem Backup zurückkehren und nachlesen, woran es liegt, wenn ein Server nicht startet. Scanne den Code, den Voxtide auf deinem Computer zeigt, und die beiden kennen sich. Die Verbindung ist verschlüsselt und geht direkt zu deinem Computer, ohne Konto und ohne einen Server von uns dazwischen.

![Die App auf einem iPhone: ein laufender Server, seine Konsole und seine Spieler](docs/images/de-phone.png)

Der App Store kostet jedes Jahr Geld, deshalb bringst du die App vorerst selbst auf dein Handy, mit einem Mac und einem Kabel. [Die Anleitung führt dich Schritt für Schritt hindurch](docs/de/phone.md).

### Regeln ändern, während gespielt wird

Jede Spielregel und jede Servereinstellung gibt es als Schalter, Regler oder Feld, auch die Regeln, die von Mods kommen. Spielregeln gelten sofort. Einstellungen wie die Spielerzahl gelten nach dem nächsten Neustart, und den nimmt dir Voxtide auf Wunsch ab.

![Spielregeln als Schalter](docs/images/de-rules.png)

### Dem Server ein Gesicht geben

Schreib den Text, den deine Freunde in ihrer Serverliste sehen, gib ihm Farbe und füge Bilder oder ein GIF hinzu. Mit dem lebendigen Eintrag zeigt er bei jedem Aktualisieren der Liste etwas Neues.

![Der Editor für den Eintrag in der Serverliste](docs/images/de-list.png)

Es gibt noch mehr: [Backups und eigene Welten](docs/de/worlds-rules-looks.md), Einladungen, Operatoren und Sperren, [eine Adresse für Freunde, die woanders wohnen](docs/de/friends.md), acht Looks samt Editor für einen eigenen und sieben Sprachen (Deutsch, Englisch, Spanisch, Französisch, Portugiesisch, Russisch und Chinesisch).

![Acht Looks zur Auswahl](docs/images/de-looks.png)

## Wenn ein Server nicht startet

Hier steckt die meiste Arbeit drin. Ein Server mit Mods, der abstürzt, schreibt ein paar Hundert Zeilen, und irgendwo dazwischen steht die eine, auf die es ankommt. Voxtide liest sie für dich.

```mermaid
flowchart TD
    A([Start]) --> B[Mods prüfen]
    B --> C[Minecraft starten]
    C -->|läuft| D([Online])
    C -->|abgestürzt| E[Grund auslesen]
    E -->|gefahrlos lösbar| F[Reparieren]
    F --> C
    E -->|deine Entscheidung| G([Auf Start erklären])
```

Voxtide kann eine fehlende Bibliothek holen, eine Mod abschalten, die nicht auf einen Server gehört, die ältere von zwei Kopien abschalten, eine beschädigte Einstellungsdatei erneuern, auf das richtige Java wechseln oder den Speicher ändern. Danach versucht es den Start von selbst noch einmal. Gelöscht wird dabei nichts: Eine abgeschaltete Mod bleibt in der Liste, mit dem Grund daneben, und du kannst sie wieder einschalten.

Eine Mod, die vorher funktioniert hat, schaltet Voxtide nicht von selbst ab. In deiner Welt könnten Blöcke daraus stehen, und die wären dann weg. In so einem Fall erklärt es dir, was passiert ist, und überlässt dir die Entscheidung.

## Installieren

| Dein Computer | Download |
| --- | --- |
| Windows 10 oder 11 (64 Bit) | **[Voxtide-Setup.exe](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Setup.exe)** |
| Mac mit Apple-Chip (M1, M2, M3 und so weiter) | **[Voxtide-Mac-Apple-chip.dmg](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Mac-Apple-chip.dmg)** |
| Mac mit Intel-Prozessor | **[Voxtide-Mac-Intel.dmg](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Mac-Intel.dmg)** |

Das sind immer die neuesten Dateien. Du brauchst mindestens 8 GB Arbeitsspeicher und ein paar GB freien Platz. Für große Modpacks sind 16 GB sinnvoll, wenn du auf demselben Computer spielst.

### Unter Windows

Lade **[Voxtide-Setup.exe](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Setup.exe)** herunter, öffne sie und drück **Installieren**. Sprache, Farben und Ordner lassen sich auf derselben Seite ändern. Administratorrechte oder ein Konto brauchst du nicht. Wenn du lieber nichts installieren willst: [Voxtide-Portable.exe](https://github.com/ChiefKeefS0s4/voxtide/releases/latest/download/Voxtide-Portable.exe) ist dasselbe Programm und läuft aus jedem Ordner.

Ab da hält sich Voxtide selbst aktuell. Gibt es eine neue Version, erscheint neben dem Logo ein leuchtender Knopf. Klick darauf, und Voxtide installiert sie und öffnet sich wieder. Hier noch einmal herunterladen musst du es nie.

> [!NOTE]
> Windows warnt dich vielleicht vor einem unbekannten Programm. Voxtide ist nicht signiert, weil ein Zertifikat dafür jedes Jahr Geld kostet. In der Anleitung steht, [was die einzelnen Meldungen bedeuten und was du tun kannst](docs/de/install-and-update.md#meldungen-von-windows).

### Auf dem Mac

Öffne das Image und zieh Voxtide auf den Ordner Programme daneben. Wenn du nicht weißt, welchen Chip dein Mac hat, öffne das Apple-Menü und wähl **Über diesen Mac**. Du brauchst macOS 11 oder neuer.

Dein Mac hält den ersten Start an, aus demselben Grund wie Windows. In der [Anleitung für den Mac](docs/de/mac.md#der-erste-start) steht, wie du ihn erlaubst und was sonst noch anders ist.

Die Mac-Version kann alles, was hier beschrieben ist, und aktualisiert sich auch selbst. Wir nennen sie noch Testversion, weil ihr ein langer Abend mit echten Spielern fehlt. Fang also mit einer neuen Welt an.

## Anleitungen

| | Deutsch | English |
| --- | --- | --- |
| Den ersten Server einrichten | [Lesen](docs/de/first-server.md) | [Read](docs/en/first-server.md) |
| Mods, Modpacks und CurseForge | [Lesen](docs/de/mods-and-modpacks.md) | [Read](docs/en/mods-and-modpacks.md) |
| Freunde auf den Server lassen | [Lesen](docs/de/friends.md) | [Read](docs/en/friends.md) |
| Befehle für deine Spieler | [Lesen](docs/de/player-commands.md) | [Read](docs/en/player-commands.md) |
| Welten, Befehle, Regeln und Looks | [Lesen](docs/de/worlds-rules-looks.md) | [Read](docs/en/worlds-rules-looks.md) |
| Installieren, aktualisieren, entfernen | [Lesen](docs/de/install-and-update.md) | [Read](docs/en/install-and-update.md) |
| Voxtide auf dem Mac | [Lesen](docs/de/mac.md) | [Read](docs/en/mac.md) |
| Die App für iPhone und iPad | [Lesen](docs/de/phone.md) | [Read](docs/en/phone.md) |
| Wenn etwas nicht klappt | [Lesen](docs/de/troubleshooting.md) | [Read](docs/en/troubleshooting.md) |
| Selbst bauen, und wie es innen funktioniert | | [Read](docs/building.md) |

## Fragen

<details>
<summary><b>Muss mein PC anbleiben?</b></summary>
<br>

Ja. Der Server ist ein Programm auf deinem PC, also können deine Freunde nur spielen, solange er läuft. Wenn die Welt Tag und Nacht erreichbar sein soll, ist ein gemieteter Server die bessere Wahl.

</details>

<details>
<summary><b>Brauchen meine Freunde Voxtide?</b></summary>
<br>

Nein, nur du. Sie brauchen Minecraft: Java Edition in derselben Version und bei einem Server mit Mods denselben Loader und dieselben Mods. Voxtide macht ihnen auf Wunsch [ein Modpack](docs/de/mods-and-modpacks.md#ein-modpack-für-deine-freunde), in dem alles steckt.

</details>

<details>
<summary><b>Was schickt Voxtide ins Internet?</b></summary>
<br>

Es gibt kein Tracking und auch keinen Voxtide-Server, der etwas sammeln könnte. Einzelheiten stehen auf der [Seite zum Datenschutz](PRIVACY.md#datenschutz). Das Programm spricht mit Modrinth, CurseForge, Mojang, den Mod-Loadern und Eclipse Adoptium (auf einem Mac mit Apple-Chip für alte Minecraft-Versionen auch mit Azul), um zu finden und zu laden, was du installierst, und mit GitHub, um nach Updates zu sehen. Um herauszufinden, welche Mod in einer Datei steckt, schickt es den Fingerabdruck der Datei (einen Hash) an Modrinth, oder an CurseForge, wenn du ein Pack für dessen App machst, nicht die Datei selbst.

Ein CurseForge-Schlüssel wird für dein Windows-Konto verschlüsselt und geht nur an CurseForge. Auf dem Mac liegt er in deinem Schlüsselbund. Einstellungen liegen in `%LOCALAPPDATA%\Voxtide`, auf dem Mac in `~/Library/Application Support/Voxtide`, und Server in dem Ordner, den du wählst.

</details>

<details>
<summary><b>Kann ich den Server auch ohne Voxtide benutzen?</b></summary>
<br>

Ja. Es ist ein ganz normaler Serverordner mit `server.properties`, `mods` und `world`. Du kannst ihn kopieren, bearbeiten oder von Hand starten.

</details>

<details>
<summary><b>Kann ich ihn auch mit einem Android-Handy steuern?</b></summary>
<br>

Noch nicht, bisher gibt es nur eine App für iPhone und iPad. Wie Handy und Computer miteinander reden, ist [für Entwickler beschrieben](docs/building.md#how-the-phone-reaches-the-computer) (auf Englisch), und nichts davon hängt an Apple.

</details>

<details>
<summary><b>Gibt es eine Version für Mac oder Linux?</b></summary>
<br>

Für den Mac ja, als [Testversion](docs/de/mac.md). Für Linux gibt es zurzeit keine. Voxtide benutzt vieles direkt vom jeweiligen System, vom Fensterrahmen bis zu der Art, wie es deinen Schlüssel speichert. Deshalb macht jedes System eigene Arbeit.

</details>

## Womit es gebaut ist

Die Liste aller Bausteine mit ihren Lizenzen steht in der [englischen Fassung](README.md#built-with), die vollständigen Lizenztexte liegen in [src/design/licenses](src/design/licenses). Voxtide selbst steht unter der [MIT-Lizenz](LICENSE). Du darfst es also benutzen, verändern und weitergeben.

## Etwas ist kaputt, oder du hast eine Idee?

[Eröffne ein Issue](https://github.com/ChiefKeefS0s4/voxtide/issues), auf Deutsch oder Englisch. Schreib bei einem Fehler bitte die Versionsnummer von oben links dazu und was in der Meldung stand.

<sub>Voxtide ist kein offizielles Minecraft-Produkt und weder von Mojang oder Microsoft genehmigt noch mit ihnen verbunden, ebenso wenig mit CurseForge, Modrinth oder Playit. Um einen Server zu betreiben, musst du der <a href="https://www.minecraft.net/eula">Minecraft-EULA</a> selbst zustimmen. Voxtide fragt dich vor dem ersten Start danach.</sub>
