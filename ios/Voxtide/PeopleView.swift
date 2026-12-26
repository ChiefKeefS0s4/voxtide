import SwiftUI

/// Everyone this server knows, the ones who are playing first.
struct PeopleView: View {
    let computer: Computer
    let server: Server
    @Binding var people: [Person]
    @Binding var notice: String?

    @Environment(\.look) private var look
    @State private var chosen: Person?
    @State private var opened: Opened?
    @State private var top: Sheet
    @State private var writing = false
    @State private var loaded = false

    private struct Opened: Identifiable {
        let id: String
    }

    /// Asks again when the players change, when someone changed a right, and when the line is back.
    private struct Reason: Equatable {
        let here: Bool
        let players: [String]
        let count: Int
    }

    @State private var count = 0

    init(computer: Computer, server: Server, people: Binding<[Person]>, notice: Binding<String?>) {
        self.computer = computer
        self.server = server
        _people = people
        _notice = notice
        _top = State(initialValue: Sheet(computer, server.id, "players"))
    }

    var body: some View {
        ScrollView {
            LazyVStack(spacing: 10) {
                if server.pages { PageRows(sheet: top, writing: $writing) { _ in } }
                if people.isEmpty, loaded {
                    VStack(spacing: 14) {
                        Image(systemName: "person.2.wave.2").font(.system(size: 38)).foregroundStyle(look.hues.a)
                        Text("Nobody has played here yet. Share the address of your server, and your friends appear here.").font(.vox(16)).foregroundStyle(Color.soft).multilineTextAlignment(.center)
                    }
                    .padding(30).frame(maxWidth: .infinity).glass()
                }
                ForEach(people) { person in
                    Button { if server.pages { opened = Opened(id: person.name) } else { chosen = person } } label: { row(person) }
                        .buttonStyle(Sink())
                        .accessibilityIdentifier("player-\(person.name)")
                }
            }
            .padding(.vertical, 8)
        }
        .refreshable { await load() }
        .onChange(of: top.done) { again() }
        .modifier(Work(sheet: top, on: server.pages, notice: $notice))
        .sheet(item: $opened, onDismiss: again) { PageSheet(computer: computer, id: server.id, first: .page("player \($0.id)")).environment(\.look, look) }
        .task(id: Reason(here: computer.here, players: server.players, count: count)) {
            if computer.here { await load() }
        }
        .sheet(item: $chosen) { person in
            PersonSheet(person: person, online: server.phase == .online) { what, text in act(person, what, text) }
                .environment(\.look, look)
        }
        .animation(.spring(duration: 0.4), value: people)
    }

    private func row(_ person: Person) -> some View {
        HStack(spacing: 14) {
            Face(name: person.name, lit: person.online)
            VStack(alignment: .leading, spacing: 3) {
                Text(verbatim: person.name).font(.vox(17, .semibold, for: .headline)).foregroundStyle(.white).lineLimit(1)
                HStack(spacing: 8) {
                    if person.online { Lamp(word: "Online", color: .ready) } else { Lamp(word: "Offline", color: .muted) }
                    if person.leads { tag("Operator", look.hues.b) }
                    if person.allowed { tag("Allowed", look.hues.a) }
                    if person.banned { tag("Banned", .alarm) }
                }
            }
            Spacer(minLength: 0)
            Image(systemName: "ellipsis").foregroundStyle(Color.muted)
        }
        .padding(12)
        .glass(13, lit: person.online ? .ready : person.banned ? .alarm : nil)
    }

    private func tag(_ word: LocalizedStringKey, _ color: Color) -> some View {
        Text(word).font(.vox(12, .semibold, for: .caption)).foregroundStyle(color).lineLimit(1)
    }

    private func load() async {
        do {
            people = try await computer.people(server.id)
            loaded = true
        } catch {
            notice = (error as? Trouble)?.text
        }
    }

    /// Minecraft writes its lists a moment later.
    private func again() {
        Task {
            try? await Task.sleep(for: .milliseconds(900))
            count += 1
        }
    }

    private func act(_ person: Person, _ what: String, _ text: String) {
        Task {
            do {
                try await computer.ask("player", ["server": server.id, "name": person.name, "what": what, "text": text])
                try? await Task.sleep(for: .milliseconds(700))  // Minecraft writes its lists a moment later.
                count += 1
            } catch {
                notice = (error as? Trouble)?.text
            }
        }
    }
}

/// The first letter in light. No picture is loaded from anywhere, so nobody learns who plays with you.
struct Face: View {
    let name: String
    let lit: Bool

    var body: some View {
        let number: Int = name.unicodeScalars.reduce(7) { sum, letter in (sum &* 31 &+ Int(letter.value)) & 0xFFFF }
        let hue = Double(number % 360) / 360, next = Double((number + 43) % 360) / 360
        Text(verbatim: String(name.prefix(1)).uppercased())
            .font(.vox(20, .bold))
            .foregroundStyle(.white)
            .frame(width: 44, height: 44)
            .background(Cut(corner: 9).fill(LinearGradient(colors: [Color(hue: hue, saturation: 0.75, brightness: lit ? 0.85 : 0.4), Color(hue: next, saturation: 0.8, brightness: lit ? 0.55 : 0.25)], startPoint: .topLeading, endPoint: .bottomTrailing)))
            .accessibilityHidden(true)
    }
}

private struct PersonSheet: View {
    @Environment(\.dismiss) private var dismiss
    @State private var high: CGFloat = 320
    let person: Person
    let online: Bool
    let act: (String, String) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 14) {
                Face(name: person.name, lit: person.online)
                Text(verbatim: person.name).font(.vox(22, .bold, for: .title2)).foregroundStyle(.white).lineLimit(1)
            }
            .padding(.bottom, 4)
            if person.online && online {
                button("Kick", "door.right.hand.open", "kick", .plain)
            }
            if person.leads {
                button("Take away operator rights", "shield.slash", "deop", .plain)
            } else {
                button("Make operator", "shield.lefthalf.filled", "op", .plain)
            }
            if person.allowed {
                button("No longer allow", "person.badge.minus", "disallow", .plain)
            } else {
                button("Allow", "person.badge.plus", "allow", .plain)
            }
            if person.banned {
                button("Lift the ban", "lock.open", "pardon", .plain)
            } else {
                button("Ban", "hand.raised.slash", "ban", .danger)
            }
        }
        .padding(24)
        .fixedSize(horizontal: false, vertical: true)
        .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { high = $0 }
        .presentationDetents([.height(high)])
        .presentationDragIndicator(.visible)
        .presentationBackground(Color.card)
        .preferredColorScheme(.dark)
    }

    private func button(_ word: LocalizedStringKey, _ symbol: String, _ what: String, _ kind: VoxButton.Kind) -> some View {
        Button {
            dismiss()
            act(what, "")
        } label: {
            Label(word, systemImage: symbol).frame(maxWidth: .infinity)
        }
        .buttonStyle(.vox(kind))
        .accessibilityIdentifier("do-\(what)")
    }
}
