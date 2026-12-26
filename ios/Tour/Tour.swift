import XCTest

/// A walk through the whole app with a real Voxtide on the other side.
///
/// It needs a running Voxtide and a fresh pairing link ("Copy as link" on the page Phone):
///
///     TEST_RUNNER_PAIR_LINK="voxtide://pair?…" xcodebuild test -project Voxtide.xcodeproj -scheme Voxtide -destination "platform=iOS Simulator,name=iPhone 17"
///
/// The server should be a pretend one, because the tour starts and stops it, makes a player operator and says a few words.
final class Tour: XCTestCase {
    private let app = XCUIApplication()
    private let given = ProcessInfo.processInfo.environment
    private var step = 0

    override func setUp() {
        continueAfterFailure = false
    }

    func testTour() throws {
        guard let link = given["PAIR_LINK"], let url = URL(string: link) else { throw XCTSkip("No PAIR_LINK was given.") }
        let language = given["TOUR_LANGUAGE"] ?? "en"
        app.launchArguments = ["-calm", "<true/>", "-look", given["TOUR_LOOK"] ?? "Neon", "-AppleLanguages", "(\(language))", "-AppleLocale", language]
        app.launch()

        // Nothing is paired yet.
        see(app.buttons["scan"], "the first page")
        shot("welcome")
        app.buttons["scan"].tap()
        shot("scan")
        app.swipeDown(velocity: .fast)

        // A wrong code, then the right one.
        app.open(URL(string: "voxtide://pair?k=nonsense")!)
        see(toast, "words about the wrong code")
        app.open(url)
        see(app.buttons["connect"], "the question before pairing", 20)
        shot("pair")
        app.buttons["connect"].tap()
        let card = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH 'server-'")).firstMatch
        see(card, "the server of the computer", 40)
        gone(app.buttons["connect"], "the sheet")
        shot("servers")

        // The license is for the computer, and the phone says so.
        card.tap()
        see(orb, "the server page")
        until("connected") { self.orb.isEnabled }
        orb.tap()
        see(toast, "words about the license")
        shot("license")

        // Start, and wait for the players.
        until("free again") { self.orb.isEnabled }
        orb.tap()
        until("the restart button wakes up when the server is online", 60) { self.app.buttons["restart"].isEnabled }
        RunLoop.current.run(until: .now.addingTimeInterval(3))  // Both players are there then.
        shot("online")

        // TOUR_PART "talk" or "options" walks only one half, so that two devices can share the way.
        let part = given["TOUR_PART"] ?? ""
        if part != "options" { talk() }
        if part != "talk" { change() }

        // Stop. Somebody is playing, so the app asks first.
        if app.buttons["tab-home"].exists { app.buttons["tab-home"].tap() }
        see(orb, "the orb")
        orb.tap()
        see(app.buttons["answer"], "the question before stopping")
        shot("question")
        app.buttons["answer"].tap()
        until("the server is off", 40) { !self.app.buttons["restart"].isEnabled && self.orb.isEnabled }
        shot("off")

        // The backup.
        app.buttons["backup"].tap()
        see(toast, "words about the backup")
        app.buttons["tab-more"].tap()
        if app.buttons["back-more"].waitForExistence(timeout: 2), !app.buttons["place-backups"].exists { app.buttons["back-more"].tap() }
        see(app.buttons["place-backups"], "the overview")
        until("the overview stands still") { !self.app.buttons["back-more"].exists && self.app.buttons["place-backups"].isHittable }
        app.buttons["place-backups"].tap()
        let copy = app.buttons["backup-row"].firstMatch
        see(copy, "the backup in the list", 30)
        shot("backups")
        copy.tap()
        shot("backup")
        app.buttons["answer"].tap()
        until("the world from before is in the list", 30) { self.app.buttons.matching(identifier: "backup-row").count == 2 }
        copy.tap()
        see(app.buttons["delete"], "the button to delete")
        app.buttons["delete"].tap()
        until("the second question") { !self.app.buttons["delete"].exists && self.app.buttons["answer"].exists }
        app.buttons["answer"].tap()
        until("one backup is gone", 20) { self.app.buttons.matching(identifier: "backup-row").count == 1 }

        // A new start of the app needs no code.
        app.terminate()
        app.launch()
        see(card, "the server after a new start", 40)
        until("connected again", 40) { card.isEnabled }
        app.buttons["look"].tap()
        shot("look")
        app.swipeDown(velocity: .fast)

        // The computer removes this device. The script does that when it reads these words.
        until("the card can be tapped") { card.isHittable }
        card.tap()
        until("connected") { self.orb.isEnabled }
        orb.tap()
        until("online again", 60) { self.app.buttons["restart"].isEnabled }
        app.buttons["tab-console"].tap()
        let field = app.textFields["command"]
        field.tap()
        field.typeText("say forget me\n")
        see(app.buttons["scan"], "the first page again", 30)
        shot("removed")
    }

    /// The console and the players.
    private func talk() {
        // The console.
        let tabs = app.buttons["tab-console"].exists
        XCTAssert(tabs, "There is no console")
        app.buttons["tab-console"].tap()
        see(words("Steve joined the game"), "a line of the console")
        shot("console")
        until("the newest of few lines can be seen", 5) { self.whole("<Alex> on my way with the wool") }
        let field = app.textFields["command"]
        field.tap()
        field.typeText("say Hello from the phone\n")
        see(words("[Server] Hello from the phone"), "the answer of the server")
        shot("command")

        // Reading further up, and back to the newest line.
        app.scrollViews["log"].swipeDown()
        see(app.buttons["newest"], "the way back to the newest line")
        shot("further-up")
        app.buttons["newest"].tap()
        gone(app.buttons["newest"], "the way back to the newest line")

        // However the list is moved, with few lines and with many, the app goes on answering.
        for many in [false, true] {
            if many {
                field.tap()
                field.typeText("say fill the console\n")
                see(words("Line 400"), "many lines", 30)
            }
            let log = app.scrollViews["log"]
            for turn in 1...4 {
                log.swipeDown(velocity: turn.isMultiple(of: 2) ? .fast : .slow)
                log.swipeDown()
                log.swipeUp(velocity: turn.isMultiple(of: 2) ? .slow : .fast)
            }
            if app.buttons["newest"].exists { app.buttons["newest"].tap() }
            gone(app.buttons["newest"], "the way back after moving the list")
        }
        until("the newest line can be seen") {
            self.whole("Line 400")
        }
        shot("many-lines")

        // The players.
        if app.buttons["hide"].exists { app.buttons["hide"].tap() }
        until("the pages are back") { self.app.buttons["tab-players"].isHittable }
        app.buttons["tab-players"].tap()
        let steve = app.buttons["player-Steve"]
        see(steve, "a player")
        shot("players")
        steve.tap()
        see(app.buttons["do-op"], "what can be done with a player")
        shot("player")
        app.buttons["do-op"].tap()
        until("operator", 20) { !self.app.buttons["do-op"].exists }
        until("the list shows the new right", 20) { steve.label != "" && steve.staticTexts.count + steve.label.split(separator: ",").count > 2 }
        shot("operator")
    }

    /// Settings, game rules and mods.
    private func change() {
        // What else can be changed. A setting waits for a restart, a rule counts at once.
        app.buttons["tab-more"].tap()
        see(app.buttons["place-settings"], "the settings")
        shot("more")
        app.buttons["place-settings"].tap()
        flip("option-pvp")
        app.buttons["pick-difficulty-hard"].tap()
        see(app.buttons["restart-now"], "the question about a restart")
        shot("settings")
        app.swipeUp()
        app.swipeUp()
        shot("settings-below")
        app.buttons["back-more"].tap()
        app.buttons["place-rules"].tap()
        see(app.switches["option-keepInventory"], "the game rules", 25)
        shot("rules")
        app.textFields["find"].tap()
        app.textFields["find"].typeText("keepInv")
        flip("option-keepInventory")
        shot("rule")
        app.textFields["find"].typeText("\n")
        app.buttons["back-more"].tap()
        app.buttons["place-mods"].tap()
        flip("mod-jei-15.jar")
        flip("mod-waystones-forge.jar")
        shot("mods")
        app.buttons["restart-now"].tap()
        if app.buttons["tab-home"].exists { app.buttons["tab-home"].tap() }
        until("the restart begins", 20) { !self.app.buttons["restart"].isEnabled }
        until("online with the other mods", 60) { self.app.buttons["restart"].isEnabled }
        RunLoop.current.run(until: .now.addingTimeInterval(3))
        if !app.switches["mod-jei-15.jar"].exists { app.buttons["tab-more"].tap() }  // On an iPad the page is still there.
        see(app.switches["mod-jei-15.jar"], "the mods after the restart")
        until("both mods are off") { self.app.switches["mod-jei-15.jar"].value as? String == "0" && self.app.switches["mod-waystones-forge.jar"].value as? String == "0" }
        XCTAssertFalse(app.buttons["restart-now"].exists, "Nothing waits any more")
    }

    private var orb: XCUIElement { app.buttons["orb"] }
    private var toast: XCUIElement { app.staticTexts["toast"] }

    private func words(_ text: String) -> XCUIElement {
        app.descendants(matching: .any).matching(NSPredicate(format: "label CONTAINS %@", text)).firstMatch
    }

    /// Whether this line of the console can be seen down to its lower edge. Since iOS 27 a line that can be selected claims some room
    /// around it, so its words themselves are measured.
    private func whole(_ text: String) -> Bool {
        let exact = app.staticTexts[text]
        let line = exact.exists ? exact : words(text)
        return line.exists && line.frame.maxY <= app.scrollViews["log"].frame.maxY + 1
    }

    /// Moves a switch. Only the switch itself answers, not the words beside it.
    private func flip(_ name: String) {
        let row = app.switches[name]
        see(row, name)
        let before = row.value as? String
        for turn in 1...3 {
            row.coordinate(withNormalizedOffset: CGVector(dx: 1, dy: 0.5)).withOffset(CGVector(dx: -28, dy: 0)).tap()
            let end = Date.now.addingTimeInterval(4)
            while Date.now < end, row.value as? String == before { RunLoop.current.run(until: .now.addingTimeInterval(0.1)) }
            if row.value as? String != before { return }
            print("LOST TAP \(turn) on \(name)")
        }
        shot("waiting")
        XCTFail("\(name) does not move")
    }

    private func see(_ element: XCUIElement, _ what: String, _ seconds: TimeInterval = 15) {
        if !element.waitForExistence(timeout: seconds) {
            shot("missing")
            XCTFail("Not there: \(what)\n\(app.debugDescription)")
        }
    }

    private func gone(_ element: XCUIElement, _ what: String) {
        until("\(what) is gone") { !element.exists }
    }

    private func until(_ what: String, _ seconds: TimeInterval = 15, _ good: () -> Bool) {
        let end = Date.now.addingTimeInterval(seconds)
        while Date.now < end {
            if good() { return }
            RunLoop.current.run(until: .now.addingTimeInterval(0.2))
        }
        shot("waiting")
        XCTFail("Did not happen: \(what)\n\(app.debugDescription)")
    }

    private func shot(_ name: String) {
        step += 1
        RunLoop.current.run(until: .now.addingTimeInterval(0.8))
        let picture = XCUIScreen.main.screenshot()
        let kept = XCTAttachment(screenshot: picture)
        kept.name = name
        kept.lifetime = .keepAlways
        add(kept)
        if let folder = given["SHOTS"] {
            try? picture.pngRepresentation.write(to: URL(fileURLWithPath: folder).appendingPathComponent(String(format: "%02d-%@.png", step, name)))
        }
    }
}
