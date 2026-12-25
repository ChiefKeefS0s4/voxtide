# Wenn etwas nicht klappt

Voxtide sagt dir, was falsch ist, woran es meistens liegt und was hilft. Diese Seite ist für den Rest.

## Der Server startet nicht

Vor jedem Start prüft Voxtide die Mods. Stoppt Minecraft trotzdem, liest es den Grund, repariert, was geht, und versucht es selbst noch einmal. Die Startseite zeigt, was gemacht wurde. Wenn das nicht hilft:

- **Eine Mod stürzt ab.** Die Startseite nennt sie. Schalte sie unter **Mods** aus oder installiere eine andere Version.
- **Der Port ist belegt.** Wahrscheinlich ist der Server schon in einem anderen Fenster offen. Sonst wähle unter **Regeln** einen anderen Port.
- **Zu wenig Speicher.** Schließe andere Programme oder wähle unter **Launcher** weniger Speicher. Große Modpacks brauchen allein für den Server 6 bis 8 GB.
- **Die Lizenz von Minecraft.** Ohne dein Ja zur EULA startet es nicht. Drücke noch einmal auf Starten, um wieder gefragt zu werden.

Eine Mod wurde ausgeschaltet, die du willst? Schalte sie unter **Mods** von Hand ein, dann lässt Voxtide sie in Ruhe. **Startprobleme selbst beheben** unter **Launcher** schaltet alle Reparaturen aus.

## Freunde können nicht beitreten

- Dieselbe Minecraft-Version, derselbe Loader, dieselben Mods?
- **In deinem WLAN:** Nimm die zweite Adresse, nicht `localhost`. Die Windows-Firewall muss Java für private Netzwerke erlauben.
- **Von überall:** Playit muss laufen, und der Tunnel muss auf den Port von der Startseite zeigen.
- **„You are not white-listed“**: Füge den Namen unter **Spieler** hinzu.

## Downloads schlagen fehl

- **Der Download-Server konnte nicht bestätigt werden:** Prüfe Datum und Uhrzeit von Windows und jeden Virenscanner, der Verbindungen mitliest.
- **CurseForge liefert eine Datei nicht:** Manche Autoren erlauben Downloads nur auf CurseForge. Voxtide öffnet dann die Seite, und du drückst dort auf Download.

## Hilft alles nichts

[Schreib ein Issue](https://github.com/ChiefKeefS0s4/voxtide/issues) mit der Version von Voxtide, dem, was du getan hast, und der Meldung. Diese Dateien helfen. Sieh sie vorher durch, denn sie können Namen und Ordnerpfade enthalten:

- `%LOCALAPPDATA%\Voxtide\problems.txt` für Fehler des Launchers
- `logs\latest.log` und `crash-reports` im Serverordner für Fehler von Minecraft
