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

        // TOUR_PART "talk", "options" or "pages" walks only one part, so that several devices can share the way.
        let part = given["TOUR_PART"] ?? ""
        if part.isEmpty || part == "talk" { talk() }
        if part.isEmpty || part == "options" { change() }
        if part == "pages" { browse() }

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
        print("The app says: \(toast.label)")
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
        flip("option-player/op/Steve")
        shot("player")
        app.buttons["close"].tap()
        gone(app.buttons["close"], "the page of the player")
        until("the list shows the new right", 20) { steve.label != "" && steve.staticTexts.count + steve.label.split(separator: ",").count > 2 }
        shot("operator")
    }

    /// The pages the computer describes by itself. The pretend server and its store come from the test script.
    private func browse() {
        // Every command as a button, and the question who is meant.
        app.buttons["tab-console"].tap()
        press("all-commands")
        see(app.buttons["do-quick/do/Rain"], "the commands")
        find("do-quick/do/Heal").tap()
        press("who-Steve")
        shot("who")
        app.buttons["answer"].tap()
        gone(app.buttons["answer"], "the question who is meant")
        shot("commands")
        find("do-quick/do/Who is online").tap()
        see(toast, "the answer of the server")
        shot("answer")
        app.buttons["close"].tap()
        gone(app.buttons["close"], "the commands")

        // The players, with a button for somebody who is not there yet.
        app.buttons["tab-players"].tap()
        press("do-player/add")
        see(app.textFields["field-0"], "the field for a name")
        shot("add-player")
        press("cancel")
        gone(app.textFields["field-0"], "the question for a name")
        shot("players")
        app.buttons["player-Steve"].tap()
        see(app.switches["option-player/op/Steve"], "the page of a player")
        shot("player")
        app.buttons["close"].tap()
        gone(app.buttons["close"], "the page of the player")

        // The overview, and one page after the other.
        app.buttons["tab-more"].tap()
        see(find("place-voxtide"), "the last page of the overview")
        shot("overview")
        for name in ["friends", "worlds", "packs", "voxtide"] {
            find("place-\(name)").tap()
            see(app.descendants(matching: .any).matching(NSPredicate(format: "identifier BEGINSWITH 'row-' OR identifier BEGINSWITH 'do-' OR identifier BEGINSWITH 'open-'")).firstMatch, "something on the page \(name)")
            shot(name)
            back()
        }

        // Commands for friends.
        find("place-commands").tap()
        flip("option-commands/on")
        write("text-commands/welcome", "Hello there", save: "save-commands/welcome")
        shot("friends-commands")
        scroll()
        shot("friends-commands-below")
        back()

        // The text in the server list gets a color, and a second one beside it.
        find("place-list").tap()
        press("do-list/add")
        type("Open tonight", "field-0")
        RunLoop.current.run(until: .now.addingTimeInterval(1))  // The question makes room for the keyboard first.
        shot("new-text")
        app.buttons["answer"].tap()
        see(find("open-text 1"), "the second text")
        find("open-text 0").tap()
        press("color-#55FFFF")
        shot("text")
        back()
        until("the list is back") { self.app.buttons["open-text 0"].exists }
        shot("list")
        back()

        // Every setting, with a search.
        find("place-all").tap()
        type("seed", "find")
        write("text-all/level-seed", "42", save: "save-all/level-seed")
        shot("all")
        back()

        // A mod out of the store, and an older version of it.
        find("place-mods").tap()
        press("get-mods")
        see(find("row-project Modrinth:0"), "the first mod of the store")
        shot("store")
        type("lamp", "find")
        until("only one is left") { !self.app.descendants(matching: .any)["row-project Modrinth:1"].exists }
        app.textFields["find"].typeText("\n")
        app.buttons["open-builds mods Modrinth:0"].tap()
        let old = app.buttons["do-store/mods/Modrinth:0 lamps-1.jar"]
        see(old, "an older version")
        shot("versions")
        old.tap()
        press("answer")
        gone(app.buttons["answer"], "the question before the restart")
        back()
        back()
        until("the new mod is in the list", 60) { self.app.switches["mod-lamps-1.jar"].exists }
        shot("mods")
        back()

        // Something goes wrong, and the app shows what helps.
        app.buttons["tab-console"].tap()
        let field = app.textFields["command"]
        until("online again", 40) { field.isEnabled }
        field.tap()
        field.typeText("say break it\n")
        if app.buttons["hide"].exists { app.buttons["hide"].tap() }
        if app.buttons["tab-home"].exists { app.buttons["tab-home"].tap() }
        see(app.buttons["what-helps"], "the way to what helps", 30)
        shot("trouble")
        app.buttons["what-helps"].tap()
        let solve = app.buttons.matching(NSPredicate(format: "identifier BEGINSWITH 'do-trouble/solve'")).firstMatch
        see(solve, "the button that repairs it")
        shot("what-helps")
        solve.tap()
        if app.buttons["tab-home"].exists { app.buttons["tab-home"].tap() }
        until("online without the broken mod", 60) { self.app.buttons["restart"].isEnabled }
        RunLoop.current.run(until: .now.addingTimeInterval(3))
        if app.buttons["place-settings"].exists { return }
        if !app.buttons["tab-home"].exists { back() }
    }

    /// Waits for a button and taps it when it stands still.
    private func press(_ name: String) {
        let button = app.buttons[name].firstMatch
        see(button, name)
        until("\(name) can be tapped") { button.isHittable }
        button.tap()
    }

    /// On an iPad the pages are on the right side, so the finger stays there.
    private func scroll(up: Bool = false) {
        let start = app.coordinate(withNormalizedOffset: CGVector(dx: 0.7, dy: up ? 0.32 : 0.62)), end = app.coordinate(withNormalizedOffset: CGVector(dx: 0.7, dy: up ? 0.62 : 0.32))
        start.press(forDuration: 0.02, thenDragTo: end, withVelocity: .default, thenHoldForDuration: 0.1)
    }

    private func back() {
        press("back-more")
        RunLoop.current.run(until: .now.addingTimeInterval(0.7))
    }

    /// Scrolls until something can be tapped.
    private func find(_ name: String) -> XCUIElement {
        let wanted = app.descendants(matching: .any)[name].firstMatch
        for turn in 0..<18 {
            let there = wanted.waitForExistence(timeout: turn == 0 ? 4 : 0.4)
            if there, wanted.isHittable, wanted.frame.minY > 110, wanted.frame.maxY < app.frame.maxY - 8 { return wanted }
            scroll(up: there ? wanted.frame.minY < 200 : turn > 8)
        }
        shot("missing")
        XCTFail("Not there: \(name)\n\(app.debugDescription)")
        return wanted
    }

    /// A field only takes words once the keyboard belongs to it, and a tap while the page still moves gets lost.
    private func type(_ text: String, _ name: String) {
        let field = app.descendants(matching: .any).matching(NSPredicate(format: "identifier == %@ AND elementType IN {49, 50, 52}", name)).firstMatch
        see(field, name)
        for _ in 1...4 {
            field.tap()
            let end = Date.now.addingTimeInterval(2.5)
            while Date.now < end {
                if field.value(forKey: "hasKeyboardFocus") as? Bool == true { break }
                RunLoop.current.run(until: .now.addingTimeInterval(0.2))
            }
            if field.value(forKey: "hasKeyboardFocus") as? Bool == true { break }
        }
        field.typeText(text)
    }

    private func write(_ name: String, _ text: String, save: String) {
        _ = find(name)
        type(text, name)
        press(save)
        gone(app.buttons[save], "the button to save")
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
