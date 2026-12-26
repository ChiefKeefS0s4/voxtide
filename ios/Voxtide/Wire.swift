import CryptoKit
import Foundation
import Network

/// What travels between the phone and the computer: one line of JSON per message.
typealias Message = [String: Any]

/// Why something did not work, in words that help the person who holds the phone.
struct Trouble: Error, Equatable {
    let code: String

    init(_ code: String) {
        self.code = code
    }

    var text: String {
        switch code {
        case "stranger": String(localized: "This computer no longer knows this device. Scan a new code on it.")
        case "used": String(localized: "This code was used before or is too old. Choose New code on the computer.")
        case "blocked": String(localized: "Voxtide may not look for devices in your network. Allow Local Network for Voxtide in the Settings app.")
        case "foreign": String(localized: "Another computer answered. Voxtide did not connect, to keep your servers safe.")
        case "unreachable": String(localized: "The computer does not answer. Is it on, and is this device in the same Wi-Fi?")
        case "away": String(localized: "Not connected to the computer.")
        case "gone": String(localized: "This server is no longer on the computer.")
        case "closed": String(localized: "The console of this server is closed. Start the server first.")
        case "eula": String(localized: "Minecraft's license has to be accepted once on the computer. Open the server there and choose Start.")
        case "port": String(localized: "Another program uses the port of this server. Is the server already running somewhere else?")
        case "busy": String(localized: "The server is busy right now. Try again in a moment.")
        case "off": String(localized: "The server is off.")
        case "silent": String(localized: "The computer took too long to answer.")
        case "name": String(localized: "That is not the name of a Minecraft player.")
        case "value": String(localized: "This value is not possible here.")
        case "missing": String(localized: "This is no longer on the computer.")
        case "changed": String(localized: "Something changed in the meantime. Look at it again, then decide.")
        case "unknown": String(localized: "Voxtide on the computer is too old for this. Update it there.")
        default: String(localized: "That did not work. Look at the console on the computer.")
        }
    }
}

/// An encrypted line to a computer. It only accepts the one certificate whose fingerprint was in the code on the screen,
/// so nobody in between can read along or pretend to be the computer.
final class Wire: @unchecked Sendable {
    /// Everything the computer says, in order. The stream ends together with the line.
    let messages: AsyncStream<[Message]>

    private let connection: NWConnection
    private let queue: DispatchQueue
    private let inlet: AsyncStream<[Message]>.Continuation
    private var rest = Data()
    private var carries = true

    fileprivate init(_ connection: NWConnection, on queue: DispatchQueue) {
        self.connection = connection
        self.queue = queue
        let pipe = AsyncStream.makeStream(of: [Message].self)
        messages = pipe.stream
        inlet = pipe.continuation
        connection.stateUpdateHandler = { [weak self] state in
            switch state {
            case .failed, .cancelled: self?.inlet.finish()
            default: break
            }
        }
        // Whoever leaves the Wi-Fi should not look at old news until the next question goes unanswered.
        connection.viabilityUpdateHandler = { [weak self] carries in
            self?.carries = carries
            if !carries {
                queue.asyncAfter(deadline: .now() + 4) { if self?.carries == false { self?.close() } }
            }
        }
        listen()
    }

    /// Tries all addresses at once. The first one that answers with the right certificate wins.
    static func open(places: [String], seal: Data) async throws -> Wire {
        let race = Race(places: places, seal: seal)
        return try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { race.start($0) }
        } onCancel: {
            race.stop()
        }
    }

    func send(_ message: Message) {
        guard var data = try? JSONSerialization.data(withJSONObject: message) else { return }
        data.append(10)
        connection.send(content: data, completion: .contentProcessed { [weak self] error in
            if error != nil { self?.close() }
        })
    }

    func close() {
        connection.cancel()
        inlet.finish()
    }

    private func listen() {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 256 * 1024) { [weak self] data, _, complete, error in
            guard let self else { return }
            if let data { self.take(data) }
            if complete || error != nil || self.rest.count > 8_000_000 {
                self.close()
            } else {
                self.listen()
            }
        }
    }

    private func take(_ data: Data) {
        rest.append(data)
        var found: [Message] = []
        while let end = rest.firstIndex(of: 10) {
            if let message = try? JSONSerialization.jsonObject(with: Data(rest[rest.startIndex..<end])) as? Message {
                found.append(message)
            }
            rest = Data(rest[rest.index(after: end)...])
        }
        if !found.isEmpty { inlet.yield(found) }
    }
}

private final class Race: @unchecked Sendable {
    private let queue = DispatchQueue(label: "voxtide.line")
    private let places: [String]
    private let seal: Data
    private var runners: [NWConnection] = []
    private var finish: CheckedContinuation<Wire, Error>?
    private var over = false, foreign = false, blocked = false

    init(places: [String], seal: Data) {
        self.places = places
        self.seal = seal
    }

    func start(_ finish: CheckedContinuation<Wire, Error>) {
        queue.async { [self] in
            guard !over else {
                finish.resume(throwing: CancellationError())
                return
            }
            self.finish = finish
            for place in places {
                guard let target = Race.target(place) else { continue }
                let runner = NWConnection(to: target, using: parameters())
                runner.stateUpdateHandler = { [weak self, weak runner] state in
                    guard let self, let runner else { return }
                    self.changed(runner, state)
                }
                runners.append(runner)
                runner.start(queue: queue)
            }
            queue.asyncAfter(deadline: .now() + 9) { [weak self] in self?.lose() }
        }
    }

    func stop() {
        queue.async { [self] in
            guard !over else { return }
            end()
            finish?.resume(throwing: CancellationError())
        }
    }

    private func changed(_ runner: NWConnection, _ state: NWConnection.State) {
        guard !over else { return }
        switch state {
        case .ready:
            runners.removeAll { $0 === runner }
            end()
            finish?.resume(returning: Wire(runner, on: queue))
        case .waiting:
            // It may still work, for example when the person has just allowed the local network.
            if runner.currentPath?.unsatisfiedReason == .localNetworkDenied { blocked = true }
        case .failed:
            runners.removeAll { $0 === runner }
            if runners.isEmpty { lose() }
        default:
            break
        }
    }

    private func lose() {
        guard !over else { return }
        end()
        finish?.resume(throwing: Trouble(foreign ? "foreign" : blocked ? "blocked" : "unreachable"))
    }

    private func end() {
        over = true
        runners.forEach { $0.cancel() }
        runners = []
    }

    private func parameters() -> NWParameters {
        let secure = NWProtocolTLS.Options()
        sec_protocol_options_set_min_tls_protocol_version(secure.securityProtocolOptions, .TLSv12)
        sec_protocol_options_set_verify_block(secure.securityProtocolOptions, { [weak self] _, trust, answer in
            let chain = SecTrustCopyCertificateChain(sec_trust_copy_ref(trust).takeRetainedValue()) as? [SecCertificate]
            let known = chain?.first.map { Data(SHA256.hash(data: SecCertificateCopyData($0) as Data)) == self?.seal } ?? false
            if !known { self?.foreign = true }
            answer(known)
        }, queue)
        let plain = NWProtocolTCP.Options()
        plain.noDelay = true
        plain.enableKeepalive = true
        plain.keepaliveIdle = 20
        plain.connectionTimeout = 8
        return NWParameters(tls: secure, tcp: plain)
    }

    /// "192.168.1.20:25580" or "name.playit.gg:12345"
    private static func target(_ place: String) -> NWEndpoint? {
        guard let colon = place.lastIndex(of: ":"), let number = UInt16(place[place.index(after: colon)...]), let port = NWEndpoint.Port(rawValue: number) else { return nil }
        let host = String(place[..<colon])
        return host.isEmpty ? nil : .hostPort(host: NWEndpoint.Host(host), port: port)
    }
}

/// What the code on the computer's screen says.
struct Invitation: Identifiable, Equatable {
    let key: String
    let seal: Data
    let places: [String]
    let name: String
    var id: String { key }

    /// Nil if this is some other code.
    init?(_ text: String) {
        guard let parts = URLComponents(string: text.trimmingCharacters(in: .whitespacesAndNewlines)), parts.scheme?.lowercased() == "voxtide", parts.host == "pair" else { return nil }
        func value(_ name: String) -> String {
            parts.queryItems?.first { $0.name == name }?.value ?? ""
        }
        let mark = value("f").replacingOccurrences(of: "-", with: "+").replacingOccurrences(of: "_", with: "/")
        guard let seal = Data(base64Encoded: mark + "="), seal.count == 32 else { return nil }
        key = value("k")
        places = value("a").split(separator: ",").map(String.init)
        name = value("n").isEmpty ? "Voxtide" : value("n")
        self.seal = seal
        if key.isEmpty || places.isEmpty { return nil }
    }
}
