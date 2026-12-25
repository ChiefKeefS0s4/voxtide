# Befehle für deine Spieler

Minecraft hat viele Befehle, aber fast alle sind nur für Operatoren. Deine Freunde kommen nicht einmal nach Hause, ohne den Weg zu kennen. Voxtide ergänzt die Befehle, die einem auf einem Server mit Freunden fehlen. Sie gehen ab Minecraft 1.13, mit Fabric, Forge, NeoForge, Quilt oder ganz ohne Mods, und deine Freunde installieren nichts.

![Die Befehle in der Konsole](../images/de-commands.png)

## Einschalten

Ein neuer Server hat sie vom ersten Start an. Bei einem Server, den du schon länger hast, öffnest du **Spieler**, dann **Befehle**, und legst oben den Schalter um. Ab dem nächsten Start sind sie da.

Im Spiel zeigt `/menu` alles, was ein Spieler tun kann, und jede Zeile lässt sich anklicken.

## Was Spieler tippen können

| Befehl | Was er macht |
| --- | --- |
| `/sethome`, `/home`, `/delhome` | Merkt sich den Ort, an dem du stehst, bringt dich dorthin zurück, vergisst ihn. Mit einem Namen, zum Beispiel `/sethome mine`, kannst du mehrere haben. Drei pro Spieler sind üblich, mit **Ändern** daneben stellst du etwas anderes ein |
| `/spawn` | Zum Anfang der Welt |
| `/warp shop` | Zu einem Ort, den Operatoren für alle angelegt haben. Ohne Namen kommt die Liste |
| `/tpa Alex` | Fragt Alex, ob du kommen darfst. Alex bekommt zwei Knöpfe im Chat oder tippt `/tpaccept` oder `/tpdeny`. Nach anderthalb Minuten verfällt die Frage |
| `/back` | Dorthin, wo du gestorben bist oder wo du vor dem Teleportieren warst |
| `/daily` | Einmal am Tag ein Geschenk. Wer Tag für Tag wiederkommt, bekommt bessere, nach einer Liste, die du ändern kannst |
| `/vote sun` | Fragt alle. Es gibt `day`, `night`, `sun`, `rain` und `storm`. Mehr als die Hälfte der Spieler entscheidet, oder wer innerhalb von 45 Sekunden geantwortet hat |
| `/hug Alex`, `/dice`, `/firework`, `/here` | Zum Spaß, und um den anderen zu sagen, wo du bist |
| `/playtime` | Wie lange jemand gespielt hat, und die besten drei |

Der Weg zurück an den Ort, an dem du gestorben bist, braucht Minecraft 1.19 oder neuer, weil ältere Versionen ihn nicht aufschreiben. `/back` nach dem Teleportieren geht überall.

## Was Operatoren tippen können

`/setspawn`, `/setwarp shop` und `/delwarp shop` verwalten die Orte für alle. `/restart` warnt alle Spieler und startet den Server nach einer Minute neu, `/backup` macht dasselbe und sichert dazwischen die Welt, und `/broadcast` zeigt allen einen großen Titel. Andere Spieler sehen diese Befehle gar nicht erst.

Zum Operator machst du jemanden unter **Spieler**.

## Deine eigenen Befehle

Drück **Dein eigener Befehl**, tipp ein Wort wie `discord` und dann, was passieren soll:

- Ein Text wird dem Spieler gezeigt, der den Befehl getippt hat. Links lassen sich anklicken.
- Beginnt er mit `/`, wird er auf dem Server ausgeführt. `<player>` steht für den, der ihn getippt hat, und `;` trennt mehrere Befehle. Ein `/kit` könnte `/give <player> bread 8; /give <player> torch 16` sein.

Diese Befehle laufen mit vollen Rechten, und alle Spieler können sie benutzen. Schreib also nichts hinein, was du nicht für jeden tun würdest.

## Die Begrüßung

Wer beitritt, sieht den eigenen Namen auf dem Bildschirm. Mit **Ändern** neben **Begrüßung** kommt eine Zeile darunter. Ist jemand zum ersten Mal da, bekommen die anderen einen Hinweis, hallo zu sagen.

## Gut zu wissen

- Jeder Teil hat einen eigenen Schalter. Du kannst also das Zuhause behalten und die Besuche bei anderen weglassen.
- Hat eine Mod schon einen Befehl mit demselben Namen, bleibt der von der Mod, und in der Liste steht das dabei.
- In den neuesten Minecraft-Versionen, zum Beispiel 26.4, erscheint ein Befehl, den du bei laufendem Server hinzufügst oder einschaltest, erst nach dem nächsten Start. Ältere Versionen zeigen ihn sofort.
- Zuhause, Reiseziele und Spielzeiten liegen im Ordner `Console` deines Servers. Sie bleiben auf deinem PC.
- Voxtide verändert dafür keine Serverdateien. Beim Start wird ein kleiner Helfer neben Minecraft geladen. Ohne Voxtide läuft der Server wie vorher, nur eben ohne diese Befehle. Wenn du neugierig bist: [So funktioniert es](../building.md#how-home-gets-into-minecraft) (auf Englisch).