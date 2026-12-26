import Foundation
import Observation
import Security
import UIKit

/// A server the way the computer describes it.
struct Server: Identifiable, Equatable {
    enum Phase {
        case off, opening, busy, starting, online, saving, crashed, blocked
    }

    let id: String
    var name = "", loader = "", game = "", state = "OFFLINE", address = "", near = ""
    var open = false, backup = false
    var players: [String] = [], trouble: [String] = []
    var port = 25565, slots = 20, used = 0, most = 0
    /// Something was changed that only counts after a restart.
    var waits = false
    /// The console on the computer is new enough for settings, rules, backups and mods.
    var able = false
    /// It is even newer and describes all its other pages by itself.
    var pages = false
    var news: News?
    var since: Date?
    var icon: Data?

    /// The end of something that took a while, such as a backup.
    struct News: Equatable {
        let number: Int
        let text: String
    }

    init?(_ said: Message, before: Server? = nil) {
        guard let id = said["id"] as? String else { return nil }
        self.id = id
        name = said["name"] as? String ?? ""
        loader = said["loader"] as? String ?? ""
        game = said["game"] as? String ?? ""
        state = said["state"] as? String ?? "OFFLINE"
        address = said["address"] as? String ?? ""
        near = (said["near"] as? [String])?.first ?? ""
        open = said["open"] as? Bool ?? false
        backup = said["backup"] as? Bool ?? false
        players = said["players"] as? [String] ?? []
        trouble = said["trouble"] as? [String] ?? []
        port = said["port"] as? Int ?? 25565
        slots = said["slots"] as? Int ?? 20
        used = said["used"] as? Int ?? 0
        most = said["most"] as? Int ?? 0
        waits = said["waits"] as? Bool ?? false
        able = (said["does"] as? [String])?.contains("options") ?? false
        pages = (said["does"] as? [String])?.contains("pages") ?? false
        if let last = said["news"] as? [Any], last.count == 3, let number = last[0] as? Int, let text = last[1] as? String { news = News(number: number, text: text) }
        if let up = said["up"] as? Int, up > 0 {
            let start = Date.now.addingTimeInterval(-Double(up))
            // The computer counts whole seconds. Without this the clock on the screen would jump back and forth.
            since = before?.since.map { abs($0.timeIntervalSince(start)) < 3 ? $0 : start } ?? start
        }
        icon = (said["icon"] as? String).flatMap { Data(base64Encoded: $0) } ?? before?.icon
    }

    var phase: Phase {
        switch state {
        case "READY": .online
        case "OPENING": .opening
        case "STARTING": .starting
        case "CHECKING", "REPAIRING": .busy
        case "STOPPING", "KILLING": .saving
        case "FAILED": .crashed
        case "PORT BUSY": .blocked
        default: .off
        }
    }

    var modded: Bool { !loader.isEmpty && loader.lowercased() != "vanilla" }

    var running: Bool { phase == .online || phase == .starting || phase == .saving }

    /// What a friend types into Minecraft.
    var invitation: String {
        if !address.isEmpty { return address }
        return near.isEmpty ? "" : port == 25565 ? near : "\(near):\(port)"
    }
}

/// One line of the console.
struct Line: Identifiable, Equatable {
    let id: Int
    let kind, time, text: String

    private static let shape = try! NSRegularExpression(pattern: #"^\[(?:\S+ )?(\d\d:\d\d:\d\d)[^\]]*\] \[[^\]]*\](?: \[[^\]]*\])?: ?(.*)$"#)

    init(id: Int, kind: String, raw: String) {
        self.id = id
        self.kind = kind
        let all = NSRange(raw.startIndex..., in: raw)
        if let found = Line.shape.firstMatch(in: raw, range: all), let time = Range(found.range(at: 1), in: raw), let text = Range(found.range(at: 2), in: raw) {
            self.time = String(raw[time])
            self.text = String(raw[text])
        } else {
            time = ""
            text = raw
        }
    }
}

struct Person: Identifiable, Equatable {
    let name: String
    let online, leads, allowed, banned: Bool
    var id: String { name }

    init?(_ said: Message) {
        guard let name = said["name"] as? String else { return nil }
        func yes(_ key: String) -> Bool { (said[key] as? NSNumber)?.boolValue ?? false }
        self.name = name
        online = yes("online")
        leads = yes("op")
        allowed = yes("allowed")
        banned = yes("banned")
    }
}

/// A paired computer. While the app is open it holds a line to it and comes back by itself after a break.
@MainActor @Observable
final class Computer: Identifiable {
    struct Card: Codable, Equatable {
        var device, name, system, version: String
        var seal: Data
        var places: [String]
    }

    enum Standing: Equatable {
        case resting, looking, here, lost(Trouble)
    }

    nonisolated let id: String
    private(set) var card: Card
    private(set) var servers: [Server] = []
    private(set) var standing = Standing.resting
    private(set) var lines: [Line] = []
    private(set) var watched: String?
    /// The addresses may change. Then the card has to be saved again.
    @ObservationIgnored var changed: () -> Void = {}
    /// Someone removed this phone on the computer.
    @ObservationIgnored var removed: () -> Void = {}

    @ObservationIgnored private var wire: Wire?
    @ObservationIgnored private var work: Task<Void, Never>?
    @ObservationIgnored private var waiting: [Int: CheckedContinuation<Message, Error>] = [:]
    @ObservationIgnored private var count = 0
    @ObservationIgnored private var lineCount = 0

    init(_ card: Card) {
        self.card = card
        id = card.device
    }

    var here: Bool { standing == .here }

    func server(_ id: String) -> Server? {
        servers.first { $0.id == id }
    }

    // MARK: The line

    func wake() {
        guard work == nil else { return }
        standing = .looking
        work = Task { [weak self] in
            var tries = 0
            while !Task.isCancelled {
                do {
                    try await self?.session()
                    tries = 0
                } catch let trouble as Trouble {
                    guard let self, !Task.isCancelled else { return }
                    self.standing = .lost(trouble)
                    if trouble.code == "stranger" {
                        self.work = nil
                        return
                    }
                    tries += 1
                } catch {
                    return
                }
                try? await Task.sleep(for: .seconds(min(10, 1 + tries * 2)))
            }
        }
    }

    func rest() {
        work?.cancel()
        work = nil
        wire?.close()
        standing = .resting
    }

    private func session() async throws {
        let wire = try await Wire.open(places: card.places, seal: card.seal)
        guard !Task.isCancelled else {
            wire.close()
            return
        }
        self.wire = wire
        let greeting = Task { try await self.greet(over: wire) }
        for await messages in wire.messages {
            messages.forEach(hear)
        }
        wire.close()
        if self.wire === wire {
            self.wire = nil
            let left = waiting
            waiting = [:]
            left.values.forEach { $0.resume(throwing: Trouble("away")) }
            if standing == .here { standing = .looking }
        }
        greeting.cancel()
        try await greeting.value
    }

    /// Say who we are, then make sure every now and then that the other side is still there.
    private func greet(over wire: Wire) async throws {
        do {
            learn(try await ask("hello", ["device": card.device, "key": Safe.read(card.device) ?? ""]))
        } catch {
            wire.close()  // Without a greeting the line is of no use. Closed at once, the next try can begin.
            throw error
        }
        standing = .here
        while !Task.isCancelled {
            do {
                try await Task.sleep(for: .seconds(25))
            } catch {
                return
            }
            if (try? await ask("ping")) == nil { wire.close() }
        }
    }

    private func learn(_ said: Message) {
        if let computer = said["computer"] as? Message {
            card.name = computer["name"] as? String ?? card.name
            card.system = computer["system"] as? String ?? card.system
            card.version = computer["version"] as? String ?? card.version
        }
        if let places = said["places"] as? [String], !places.isEmpty { card.places = places }
        changed()
        take(said["servers"])
    }

    private func take(_ list: Any?) {
        guard let list = list as? [Message] else { return }
        servers = list.compactMap { said in Server(said, before: servers.first { $0.id == said["id"] as? String }) }
    }

    private func hear(_ message: Message) {
        if let number = message["id"] as? Int {
            guard let answer = waiting.removeValue(forKey: number) else { return }
            if message["ok"] as? Bool == true {
                answer.resume(returning: message)
            } else {
                answer.resume(throwing: Trouble(message["code"] as? String ?? "failed"))
            }
            return
        }
        switch message["event"] as? String {
        case "state":
            guard let said = message["server"] as? Message, let id = said["id"] as? String else { return }
            if let at = servers.firstIndex(where: { $0.id == id }), let now = Server(said, before: servers[at]) {
                if servers[at] != now { servers[at] = now }
            } else if let fresh = Server(said) {
                servers.append(fresh)
            }
        case "lines" where message["server"] as? String == watched:
            add(message["lines"])
        case "history" where message["server"] as? String == watched:
            lines = []
            add(message["lines"])
        case "removed":
            removed()
        default:
            break
        }
    }

    private func add(_ raw: Any?) {
        guard let raw = raw as? [[String]] else { return }
        lines += raw.compactMap { pair in
            guard pair.count == 2 else { return nil }
            lineCount += 1
            return Line(id: lineCount, kind: pair[0], raw: pair[1])
        }
        if lines.count > 1500 { lines.removeFirst(lines.count - 1200) }
    }

    // MARK: Wishes

    @discardableResult
    func ask(_ wish: String, _ more: Message = [:]) async throws -> Message {
        guard let wire else { throw Trouble("away") }
        count += 1
        let number = count
        var message = more
        message["id"] = number
        message["do"] = wish
        if message["lang"] == nil { message["lang"] = Option.language }  // What the computer says about it later is meant for this phone.
        return try await withCheckedThrowingContinuation { answer in
            waiting[number] = answer
            wire.send(message)
            Task { [weak self] in
                try? await Task.sleep(for: .seconds(18))
                self?.waiting.removeValue(forKey: number)?.resume(throwing: Trouble("silent"))
            }
        }
    }

    func refresh() async {
        if let said = try? await ask("servers") { take(said["servers"]) }
    }

    /// Read along with the console of this server from now on.
    func watch(_ id: String) async {
        if watched != id {
            watched = id
            lines = []
        }
        guard let said = try? await ask("watch", ["server": id]), watched == id else { return }
        lines = []
        add(said["lines"])
    }

    func leave(_ id: String) {
        guard watched == id else { return }
        watched = nil
        lines = []
        Task { try? await ask("leave") }
    }

    func people(_ id: String) async throws -> [Person] {
        (try await ask("people", ["server": id])["people"] as? [Message] ?? []).compactMap(Person.init)
    }

    // MARK: Pairing

    /// Use up the code from the screen. Returns the card and the password this device gets.
    static func pair(_ invitation: Invitation) async throws -> (card: Card, token: String) {
        let wire = try await Wire.open(places: invitation.places, seal: invitation.seal)
        defer { wire.close() }
        wire.send(["id": 1, "do": "pair", "key": invitation.key, "name": UIDevice.current.name, "model": "\(UIDevice.current.systemName) \(UIDevice.current.systemVersion)"])
        for await messages in wire.messages {
            guard let said = messages.first else { continue }
            guard said["ok"] as? Bool == true, let device = said["device"] as? String, let token = said["token"] as? String else { throw Trouble("used") }
            let computer = said["computer"] as? Message ?? [:]
            return (Card(device: device, name: computer["name"] as? String ?? invitation.name, system: computer["system"] as? String ?? "", version: computer["version"] as? String ?? "",
                         seal: invitation.seal, places: said["places"] as? [String] ?? invitation.places), token)
        }
        throw Trouble("unreachable")
    }
}

/// All paired computers.
@MainActor @Observable
final class Shelf {
    private(set) var computers: [Computer] = []
    /// A sentence to show for a moment.
    var notice: String?
    private var awake = false

    init() {
        let saved = UserDefaults.standard.data(forKey: "computers").flatMap { try? JSONDecoder().decode([Computer.Card].self, from: $0) } ?? []
        computers = saved.map(Computer.init)
        computers.forEach(prepare)
    }

    func wake() {
        awake = true
        computers.forEach { $0.wake() }
    }

    func rest() {
        awake = false
        computers.forEach { $0.rest() }
    }

    func add(_ card: Computer.Card, token: String) {
        // The same computer again: the new card replaces the old one.
        computers.filter { $0.card.seal == card.seal }.forEach(remove)
        Safe.keep(token, for: card.device)
        let computer = Computer(card)
        prepare(computer)
        computers.append(computer)
        save()
        if awake { computer.wake() }
    }

    func remove(_ computer: Computer) {
        computer.rest()
        Safe.forget(computer.id)
        computers.removeAll { $0.id == computer.id }
        save()
    }

    private func prepare(_ computer: Computer) {
        computer.changed = { [weak self] in self?.save() }
        computer.removed = { [weak self, weak computer] in
            guard let self, let computer else { return }
            self.remove(computer)
            self.notice = String(localized: "\(computer.card.name) removed this device.")
        }
    }

    private func save() {
        UserDefaults.standard.set(try? JSONEncoder().encode(computers.map(\.card)), forKey: "computers")
    }
}

/// The passwords for the computers lie in the keychain and never leave this device.
enum Safe {
    private static func entry(_ device: String) -> [CFString: Any] {
        [kSecClass: kSecClassGenericPassword, kSecAttrService: "voxtide", kSecAttrAccount: device]
    }

    static func keep(_ token: String, for device: String) {
        forget(device)
        var fresh = entry(device)
        fresh[kSecValueData] = Data(token.utf8)
        fresh[kSecAttrAccessible] = kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        SecItemAdd(fresh as CFDictionary, nil)
    }

    static func read(_ device: String) -> String? {
        var question = entry(device)
        question[kSecReturnData] = true
        var found: CFTypeRef?
        guard SecItemCopyMatching(question as CFDictionary, &found) == errSecSuccess, let data = found as? Data else { return nil }
        return String(data: data, encoding: .utf8)
    }

    static func forget(_ device: String) {
        SecItemDelete(entry(device) as CFDictionary)
    }
}
