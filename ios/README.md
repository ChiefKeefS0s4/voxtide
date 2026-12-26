# Voxtide for iPhone and iPad

The remote control for the servers on your PC or Mac. If you only want to use it, [the guide](../docs/en/phone.md) ([Deutsch](../docs/de/phone.md)) takes you from Xcode to the first scan. This page is for people who want to change something.

Open `Voxtide.xcodeproj` with Xcode 16.4 or newer. The app needs iOS 17 and uses nothing but Apple's own frameworks.

| File in `Voxtide` | What's in there |
| --- | --- |
| `VoxtideApp.swift` | The start, the list of computers and servers, the page for looks |
| `Computer.swift` | What the app knows about a computer and its servers, and the keys in the keychain |
| `Wire.swift` | The connection: finding the computer, checking its certificate, one JSON object per line |
| `PairView.swift` | The camera, and the question before pairing |
| `ServerView.swift`, `Orb.swift` | A server, and the round button that starts it |
| `ConsoleView.swift`, `PeopleView.swift` | The console and the players |
| `MoreView.swift`, `OptionsView.swift` | The page **More**, settings, game rules, backups and mods |
| `PageView.swift` | Draws every other page the way the computer describes it |
| `Look.swift` | Colors, glass, buttons and the liquid in the background |

How the two sides talk to each other is described in [Building Voxtide](../docs/building.md#how-the-phone-reaches-the-computer).

## Trying it without a phone

Start Voxtide on the same Mac, open **Phone**, turn on **Control from your phone** and choose **Copy as link**. Run the app in a simulator, press **Scan the code** and paste the link there, and you're connected.

`Tour` does that on its own and walks through the app. The pages the computer describes come with `TOUR_PART=pages`, and need a pretend store on the other side. Read the comment at the top of `Tour.swift` first, because it starts and stops the server it finds.

## Signing

The project has no team and no fixed identifier. Choose your own team under **Signing & Capabilities**, and Xcode makes an identifier from it. That way everybody can build the app with their own account.
