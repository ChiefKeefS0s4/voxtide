# Mods, Modpacks und CurseForge

Eine Mod ist ein Programm, das auf deinem PC läuft. Benutze also nur Mods und Packs, denen du vertraust. Bleib bei Modrinth und CurseForge, nimm lieber die, die viele benutzen, und lass die Finger von der ZIP, die dir ein Fremder auf Discord schickt.

## Ein Modpack installieren

Öffne **Modpacks**, such dir eins aus und drück **Installieren**. Wenn du vorher mehr wissen willst, klick das Pack an: Dort gibt es eine Beschreibung, Bilder und eine Liste aller Versionen. Voxtide baut daraus einen vollständigen Server mit der richtigen Minecraft-Version, dem richtigen Loader und dem richtigen Java.

Liegt das Pack schon auf deinem PC, gibt es zwei Abkürzungen. **Datei importieren** nimmt eine `.mrpack` von Modrinth oder eine `.zip` von CurseForge, und du kannst die Datei auch einfach auf das Fenster ziehen. **Auf diesem PC** zeigt die Packs, die du mit der CurseForge-App installiert hast.

### Warum manche Mods weggelassen werden

Viele Mods in einem Pack ändern nur, was ein Spieler sieht: Menüs, Shader, schönere Wolken. Ein Server hat keinen Bildschirm, und ein guter Teil dieser Mods stürzt ab, sobald er das merkt. Voxtide erkennt sie daran, was die Mod über sich selbst sagt und was Modrinth über die Datei weiß. Es verschiebt sie in den Ordner `skipped-client-mods` und sagt dir, welche es waren. Deine Freunde behalten sie in ihrem eigenen Spiel, wo sie hingehören.

## Einzelne Mods hinzufügen

![Mods holen in der Konsole](../images/de-mods.png)

Öffne in der Konsole des Servers **Mods** und dann **Mods holen**. Suchen, **Installieren** drücken, fertig. Braucht die Mod andere Mods, werden sie gleich mitinstalliert. Minecraft lädt Mods nur beim Start. Läuft dein Server gerade, fragt Voxtide deshalb, ob es ihn neu starten darf.

Unter **Installiert** siehst du alles, was auf dem Server ist. Mit dem Schalter machst du eine Mod aus, ohne sie zu entfernen. Das hilft beim Herausfinden, welche gerade Ärger macht. Der Papierkorb entfernt sie, und selbst dann bleibt eine Kopie im Ordner `backups`.

Selbst heruntergeladene Mods kommen mit **Datei hinzufügen** auf den Server oder indem du sie auf das Fenster ziehst, gern auch einen ganzen Ordner auf einmal. Solange du sie über das Fenster hältst, steht dort, was gleich passiert:

![Eine Mod über dem Fenster](../images/de-drop.png)

### Eine andere Version einer Mod

**Mods holen** zeigt nur Mods, die es für deine Minecraft-Version und deinen Loader gibt. Wenn du sehen willst, was es für andere gibt, stell die beiden Menüs neben der Suche um. **Zurück zu meinem Server** bringt dich zurück.

Klick eine Mod an und öffne **Versionen**, um selbst eine auszusuchen. Der Knopf neben jeder Version sagt dir, ob sie passt:

- **Installieren** heißt: für deinen Server gemacht. So kommst du auch zu einer älteren Version zurück, wenn die neueste spinnt. Sie ersetzt die vorhandene, und die alte Datei bleibt in `backups`.
- **Versuchen** heißt: für eine andere Minecraft-Version gemacht. Manchmal klappt das, meistens nicht. Deshalb fragt Voxtide vorher.
- **Anderer Loader** kann nicht funktionieren. Mit einer Fabric-Mod kann Forge nichts anfangen.

## Datenpakete und Texturpakete

Beide haben unter **Mods** einen eigenen Reiter, mit denselben zwei Stores und derselben Suche.

Ein **Datenpaket** verändert das Spiel ganz ohne Mod: neue Bauwerke, andere Rezepte, eine andere Welt. Es kommt in die aktuelle Welt und gilt sofort. Verändert ein Paket, wie die Welt entsteht, sehen nur Orte anders aus, an denen noch niemand war.

Ein **Texturpaket** wird allen angeboten, die beitreten. Minecraft lädt es selbst aus dem Store, deine Internetleitung hat damit also nichts zu tun. Mit **Zur Pflicht machen** kommt nur herein, wer es annimmt. Das geht ab Minecraft 1.17. Ein paar Texturpakete lassen sich so nicht benutzen, weil ihre Autoren Downloads nur auf der Website von CurseForge erlauben oder weil sie für Minecraft zu groß sind. Voxtide sagt es dir dann.

## CurseForge verbinden

Modrinth funktioniert sofort. CurseForge möchte, dass jeder Host einen eigenen Schlüssel benutzt. Der ist kostenlos:

1. Drück in Voxtide auf **Verbinden**. Die CurseForge-Seite für Schlüssel öffnet sich in deinem Browser.
2. Melde dich dort an, öffne **API keys** und kopier deinen Schlüssel.
3. Das war's. Voxtide bemerkt den Schlüssel in der Zwischenablage.

Der Schlüssel wird für dein Windows-Konto verschlüsselt, bleibt auf diesem PC und geht nur an CurseForge.

Du kannst CurseForge auch ohne Schlüssel benutzen. Voxtide öffnet dann die Webseite, du drückst dort auf **Download**, und Voxtide nimmt sich die Datei und installiert sie. Bei einem Modpack nimmst du das **Server Pack**, falls es eins gibt. Der normale Download ist nur eine Liste der Mods und enthält sie nicht.

## Was deine Freunde brauchen

Alle brauchen dieselbe Minecraft-Version, denselben Loader und bei den meisten Mods auch dieselben Mods wie der Server. Dateien hin und her zu kopieren wird schnell lästig. Lass Voxtide also ein Modpack machen.

### Ein Modpack für deine Freunde

![Ein Modpack für Freunde machen](../images/de-export.png)

1. Öffne **Mods**, dann **Modpack**. Die Mods deines Servers und ihre Einstellungen sind schon drin. Mods, die nur auf einem Server arbeiten, bleiben draußen.
2. Wenn du magst, drück **Mods, Texturen oder Shader hinzufügen**. Was du dort ergänzt, ist nur für das Spiel deiner Freunde. Fügst du einen Shader hinzu, kommt die Mod mit, die Shader anzeigt.
3. Wähl **Modrinth und Prism** oder **CurseForge-App** und drück **Modpack speichern**.

Schick deinen Freunden die Datei. Sie öffnen sie mit der App oder ziehen sie in Prism. Hat dein Server eine Adresse, die über das Internet geht, steht er vom ersten Start an in ihrer Serverliste.

Mods, die Voxtide im Store findet, sind im Pack nur genannt, und die App deiner Freunde lädt sie von dort. Die anderen stecken in der Datei selbst. Unter Freunden ist das in Ordnung. Bevor du das Pack für alle veröffentlichst, prüfe, ob die Autoren dieser Mods das erlauben. Einstellungsdateien mit einem Passwort oder Schlüssel darin bleiben draußen. Voxtide sagt dir, welche es sind, denn manche Mods brauchen sie.

Hat dein Server keine Mods, kannst du trotzdem ein Pack machen. Es bringt dann Fabric mit, damit deine Freunde Shader und eine Minimap benutzen können.
