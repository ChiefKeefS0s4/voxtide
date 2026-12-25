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

## CurseForge verbinden

Modrinth funktioniert sofort. CurseForge möchte, dass jeder Host einen eigenen Schlüssel benutzt. Der ist kostenlos:

1. Drück in Voxtide auf **Verbinden**. Die CurseForge-Seite für Schlüssel öffnet sich in deinem Browser.
2. Melde dich dort an, öffne **API keys** und kopier deinen Schlüssel.
3. Das war's. Voxtide bemerkt den Schlüssel in der Zwischenablage.

Der Schlüssel wird für dein Windows-Konto verschlüsselt, bleibt auf diesem PC und geht nur an CurseForge.

Du kannst CurseForge auch ohne Schlüssel benutzen. Voxtide öffnet dann die Webseite, du drückst dort auf **Download**, und Voxtide nimmt sich die Datei und installiert sie. Bei einem Modpack nimmst du das **Server Pack**, falls es eins gibt. Der normale Download ist nur eine Liste der Mods und enthält sie nicht.

## Was deine Freunde brauchen

Alle brauchen dieselbe Minecraft-Version, denselben Loader und bei den meisten Mods auch dieselben Mods wie der Server. Dateien hin und her zu kopieren wird schnell lästig. Am einfachsten ist es, wenn alle dasselbe Modpack in der App von Modrinth oder CurseForge installieren.
