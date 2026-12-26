import SwiftUI

/// Everything about a server that is not needed every day: settings, game rules, backups and mods.
struct MoreView: View {
    enum Place: CaseIterable {
        case settings, rules, backups, mods

        var word: LocalizedStringKey {
            switch self {
            case .settings: "Settings"
            case .rules: "Game rules"
            case .backups: "Backups"
            case .mods: "Mods"
            }
        }

        var note: LocalizedStringKey {
            switch self {
            case .settings: "Game mode, difficulty, view distance and memory."
            case .rules: "Keep your things after death, stop the fire from spreading and much more."
            case .backups: "Save the world, or go back to an earlier one."
            case .mods: "Turn single mods off and on again."
            }
        }

        var symbol: String {
            switch self {
            case .settings: "slider.horizontal.3"
            case .rules: "list.bullet.rectangle"
            case .backups: "clock.arrow.circlepath"
            case .mods: "shippingbox"
            }
        }
    }

    let computer: Computer
    let server: Server
    @Binding var place: Place?
    @Binding var writing: Bool
    @Binding var notice: String?

    @Environment(\.look) private var look

    var body: some View {
        Group {
            if !server.open {
                closed
            } else if !server.able {
                hint("arrow.down.circle", Text(Trouble("unknown").text))
            } else if let place {
                VStack(spacing: 10) {
                    head(place)
                    switch place {
                    case .settings: OptionsView(computer: computer, server: server, rules: false, writing: $writing, notice: $notice)
                    case .rules: OptionsView(computer: computer, server: server, rules: true, writing: $writing, notice: $notice)
                    case .backups: BackupsView(computer: computer, server: server, notice: $notice)
                    case .mods: ModsView(computer: computer, server: server, writing: $writing, notice: $notice)
                    }
                }
                .transition(.move(edge: .trailing).combined(with: .opacity))
            } else {
                list.transition(.move(edge: .leading).combined(with: .opacity))
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
        .animation(.spring(duration: 0.4, bounce: 0.12), value: place)
        .onChange(of: place) { writing = false }
    }

    private var list: some View {
        ScrollView {
            VStack(spacing: 12) {
                ForEach(Place.allCases.filter { $0 != .mods || server.modded }, id: \.self) { item in
                    Button { place = item } label: {
                        HStack(spacing: 16) {
                            Image(systemName: item.symbol).font(.system(size: 22, weight: .semibold)).foregroundStyle(look.hues.a).glow(look.hues.a, 6).frame(width: 34)
                            VStack(alignment: .leading, spacing: 3) {
                                Text(item.word).font(.vox(18, .bold, for: .headline)).foregroundStyle(.white)
                                Text(item.note).font(.vox(14, for: .subheadline)).foregroundStyle(Color.soft).multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
                            }
                            Spacer(minLength: 0)
                            Image(systemName: "chevron.right").font(.system(size: 14, weight: .bold)).foregroundStyle(Color.muted)
                        }
                        .padding(18)
                        .glass()
                    }
                    .buttonStyle(Sink())
                    .accessibilityIdentifier("place-\(item)")
                }
                Waits(computer: computer, server: server, notice: $notice)
            }
            .padding(.vertical, 8)
        }
        .scrollBounceBehavior(.basedOnSize)
    }

    private func head(_ place: Place) -> some View {
        HStack(spacing: 10) {
            Button { self.place = nil } label: {
                HStack(spacing: 10) {
                    Image(systemName: "chevron.left").font(.system(size: 15, weight: .bold)).foregroundStyle(look.hues.a)
                    Text(place.word).font(.vox(20, .bold, for: .title3)).foregroundStyle(.white).accessibilityAddTraits(.isHeader)
                }
                .frame(minHeight: 44)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            .accessibilityIdentifier("back-more")
            Spacer()
        }
    }

    private var closed: some View {
        VStack(spacing: 16) {
            hint("macwindow", Text("The console of this server is closed. Open it to change something. The server itself stays off."))
            Button {
                Task {
                    do { try await computer.ask("open", ["server": server.id]) } catch { notice = (error as? Trouble)?.text }
                }
            } label: { Text("Open the console").frame(maxWidth: .infinity) }
                .buttonStyle(.vox(.main))
                .disabled(!computer.here || server.phase == .opening)
                .accessibilityIdentifier("open")
        }
        .padding(.top, 8)
    }

    private func hint(_ symbol: String, _ text: Text) -> some View {
        VStack(spacing: 14) {
            Image(systemName: symbol).font(.system(size: 36)).foregroundStyle(look.hues.a)
            text.font(.vox(16)).foregroundStyle(Color.soft).multilineTextAlignment(.center)
        }
        .padding(28).frame(maxWidth: .infinity).glass()
    }
}

/// Changes that only count once the server has started again.
struct Waits: View {
    let computer: Computer
    let server: Server
    @Binding var notice: String?

    var body: some View {
        if server.waits, server.running {
            Bar(text: "Some changes count after a restart.", ready: server.phase == .online && computer.here) {
                Task {
                    do { try await computer.ask("restart", ["server": server.id]) } catch { notice = (error as? Trouble)?.text }
                }
            }
            .transition(.move(edge: .bottom).combined(with: .opacity))
        }
    }
}

/// A sentence and the button to restart, side by side where there is room for both.
private struct Bar: View {
    let text: LocalizedStringKey
    let ready: Bool
    var cancel: (() -> Void)?
    let restart: () -> Void

    var body: some View {
        ViewThatFits(in: .horizontal) {
            HStack(spacing: 14) {
                words
                Spacer(minLength: 0)
                buttons(wide: false)
            }
            VStack(alignment: .leading, spacing: 10) {
                words.fixedSize(horizontal: false, vertical: true).padding(.horizontal, 4)
                buttons(wide: true)
            }
        }
        .padding(12)
        .background(Cut(corner: 14).fill(Color.night.opacity(0.9)))
        .glass(lit: .waiting)
    }

    private var words: some View {
        Text(text).font(.vox(15)).foregroundStyle(.white)
    }

    private func buttons(wide: Bool) -> some View {
        HStack(spacing: 10) {
            if let cancel { Button(action: cancel) { Image(systemName: "xmark") }.buttonStyle(.vox).accessibilityLabel("Cancel") }
            Button(action: restart) { Text("Restart now").frame(maxWidth: wide ? .infinity : nil) }
                .buttonStyle(.vox(.main)).disabled(!ready).accessibilityIdentifier("restart-now")
        }
    }
}

/// A field to look for something in a list.
struct Finder: View {
    @Environment(\.look) private var look
    @FocusState private var focus: Bool
    let prompt: LocalizedStringKey
    @Binding var text: String
    @Binding var writing: Bool

    var body: some View {
        HStack(spacing: 10) {
            Image(systemName: "magnifyingglass").foregroundStyle(look.hues.a)
            TextField(prompt, text: $text)
                .font(.vox(16)).foregroundStyle(.white)
                .textInputAutocapitalization(.never).autocorrectionDisabled().submitLabel(.done)
                .focused($focus)
                .accessibilityIdentifier("find")
            if !text.isEmpty {
                Button { text = "" } label: { Image(systemName: "xmark").foregroundStyle(Color.soft).frame(width: 36, height: 36) }.accessibilityLabel("Close the search")
            }
        }
        .padding(.leading, 14).padding(.trailing, 6)
        .frame(minHeight: 46)
        .glass(12)
        .onChange(of: focus) { writing = focus }
    }
}

// MARK: Backups

/// A copy of the world on the computer.
struct Backup: Identifiable, Equatable {
    let id, name: String
    let when: Date?
    let size: Int
    let before: Bool

    init?(_ said: Message) {
        guard let key = said["key"] as? String else { return nil }
        id = key
        name = said["name"] as? String ?? key
        when = (said["when"] as? Int).flatMap { $0 > 0 ? Date(timeIntervalSince1970: Double($0)) : nil }
        size = said["size"] as? Int ?? 0
        before = said["before"] as? Bool ?? false
    }

    var title: String { when?.formatted(date: .abbreviated, time: .shortened) ?? name }
}

private struct BackupsView: View {
    private enum Question: Identifiable {
        case pick(Backup), drop(Backup)

        var id: String {
            switch self {
            case .pick(let backup): "pick " + backup.id
            case .drop(let backup): "drop " + backup.id
            }
        }
    }

    private struct Reason: Equatable {
        let here, busy: Bool
        let news, count: Int
    }

    let computer: Computer
    let server: Server
    @Binding var notice: String?

    @Environment(\.look) private var look
    @State private var backups: [Backup] = []
    @State private var after = false
    @State private var loaded = false
    @State private var count = 0
    @State private var question: Question?

    var body: some View {
        ScrollView {
            LazyVStack(spacing: 10) {
                Button { wish("backup", say: "The backup is being made.") } label: {
                    Label(server.backup ? "Backing up…" : "Back up now", systemImage: "externaldrive.badge.checkmark").frame(maxWidth: .infinity)
                }
                .buttonStyle(.vox(.main))
                .disabled(server.backup || !computer.here)
                .accessibilityIdentifier("backup-now")
                Toggle(isOn: Binding { after } set: { on in
                    after = on
                    wish("option", ["key": "@backup", "value": on ? "true" : "false"])
                }) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Back up after every session").font(.vox(16, .semibold)).foregroundStyle(.white)
                        Text("A copy is made each time the server stops.").font(.vox(13, for: .footnote)).foregroundStyle(Color.muted)
                    }
                }
                .tint(look.hues.a).padding(14).glass(12)
                .disabled(!loaded)
                if backups.isEmpty, loaded {
                    Text("No backups yet. Press Back up now to save a copy of your world.").font(.vox(15)).foregroundStyle(Color.soft).multilineTextAlignment(.center).padding(24)
                }
                ForEach(backups) { backup in
                    Button { question = .pick(backup) } label: { row(backup) }
                        .buttonStyle(Sink())
                        .accessibilityIdentifier("backup-row")
                }
            }
            .padding(.vertical, 8)
        }
        .scrollClipDisabled()  // The light of the big button may reach over the edge.
        .mask { Fade(top: 6, bottom: 14).padding(.horizontal, -40) }
        .refreshable { await load() }
        .task(id: Reason(here: computer.here, busy: server.backup, news: server.news?.number ?? 0, count: count)) {
            if computer.here { await load() }
        }
        .sheet(item: $question) { ask($0).environment(\.look, look) }
        .animation(.spring(duration: 0.4), value: backups)
    }

    private func row(_ backup: Backup) -> some View {
        HStack(spacing: 14) {
            Image(systemName: backup.before ? "globe" : "archivebox").font(.system(size: 20)).foregroundStyle(backup.before ? look.hues.b : look.hues.a).frame(width: 32)
            VStack(alignment: .leading, spacing: 3) {
                Text(verbatim: backup.title).font(.vox(16, .semibold)).foregroundStyle(.white)
                Group {
                    if backup.before { Text("Your world before it was replaced") } else { Text(verbatim: Int64(backup.size).formatted(.byteCount(style: .file))) }
                }
                .font(.vox(13, for: .footnote)).foregroundStyle(Color.muted)
            }
            Spacer(minLength: 0)
            Image(systemName: "ellipsis").foregroundStyle(Color.muted)
        }
        .padding(14)
        .glass(12)
    }

    private func ask(_ question: Question) -> Choice {
        switch question {
        case .pick(let backup):
            Choice(title: Text(verbatim: backup.title),
                   text: server.running ? Text("Go back to this world? The one you have now is kept and appears in this list. The server stops for this and starts again afterwards.")
                       : Text("Go back to this world? The one you have now is kept and appears in this list."),
                   answers: [.init("Restore", .main) { wish("restore", ["key": backup.id], say: "The backup is being restored.") },
                             .init("Delete", .danger, name: "delete") {
                                 Task {  // One sheet has to be gone before the next one can come.
                                     try? await Task.sleep(for: .milliseconds(500))
                                     self.question = .drop(backup)
                                 }
                             }])
        case .drop(let backup):
            Choice(title: Text("Delete this backup?"), text: Text(verbatim: backup.title + "\n") + Text("This cannot be undone."), answers: [.init("Delete", .danger) { wish("drop", ["key": backup.id]) }])
        }
    }

    private func load() async {
        do {
            let said = try await computer.ask("backups", ["server": server.id])
            backups = (said["backups"] as? [Message] ?? []).compactMap(Backup.init)
            after = said["after"] as? Bool ?? false
            loaded = true
        } catch {
            notice = (error as? Trouble)?.text
        }
    }

    private func wish(_ what: String, _ more: Message = [:], say: LocalizedStringResource? = nil) {
        Task {
            do {
                try await computer.ask(what, more.merging(["server": server.id]) { old, _ in old })
                if let say { notice = String(localized: say) }
            } catch {
                notice = (error as? Trouble)?.text
            }
            count += 1
        }
    }
}

// MARK: Mods

struct Mod: Identifiable, Equatable {
    let id, title, version, note: String
    var on: Bool
    let art: UIImage?

    init?(_ said: Message) {
        guard let key = said["key"] as? String else { return nil }
        id = key
        title = said["title"] as? String ?? key
        version = said["version"] as? String ?? ""
        note = said["note"] as? String ?? ""
        on = said["on"] as? Bool ?? true
        art = (said["art"] as? String).flatMap { Data(base64Encoded: $0) }.flatMap(UIImage.init)
    }
}

private struct ModsView: View {
    private struct Reason: Equatable {
        let here, running: Bool
        let news: Int
    }

    let computer: Computer
    let server: Server
    @Binding var writing: Bool
    @Binding var notice: String?

    @Environment(\.look) private var look
    @State private var mods: [Mod] = []
    @State private var wanted: [String: Bool] = [:]  // Collected while the server runs, so that it restarts only once.
    @State private var loaded = false
    @State private var find = ""

    var body: some View {
        VStack(spacing: 10) {
            Finder(prompt: "Find a mod", text: $find, writing: $writing)
            ScrollView {
                LazyVStack(spacing: 8) {
                    if !loaded {
                        ProgressView().tint(look.hues.a).padding(40)
                    } else if shown.isEmpty {
                        Text(find.isEmpty ? "No mods are installed on this server." : "Nothing found.").font(.vox(15)).foregroundStyle(Color.soft).padding(30)
                    }
                    ForEach(shown) { mod in row(mod) }
                }
                .padding(.vertical, 6)
            }
            .refreshable { await load() }
            .mask { Fade(top: 6, bottom: 14) }
            if !wanted.isEmpty { bar }
        }
        .task(id: Reason(here: computer.here, running: server.running, news: server.news?.number ?? 0)) {
            if computer.here { await load() }
        }
        .animation(.spring(duration: 0.4), value: wanted.isEmpty)
    }

    private var shown: [Mod] {
        find.isEmpty ? mods : mods.filter { ($0.title + $0.id + $0.note).localizedCaseInsensitiveContains(find) }
    }

    private var bar: some View {
        Bar(text: "The server restarts once for all changes.", ready: computer.here && server.phase == .online) { wanted = [:] } restart: { send(wanted) }
        .padding(.bottom, 4)
        .transition(.move(edge: .bottom).combined(with: .opacity))
    }

    private func row(_ mod: Mod) -> some View {
        let on = wanted[mod.id] ?? mod.on
        return Toggle(isOn: Binding { on } set: { turn(mod, $0) }) {
            HStack(spacing: 13) {
                Group {
                    if let art = mod.art {
                        Image(uiImage: art).resizable().scaledToFit()
                    } else {
                        Image(systemName: "shippingbox").font(.system(size: 20)).foregroundStyle(look.hues.a)
                    }
                }
                .frame(width: 42, height: 42)
                .clipShape(Cut(corner: 7))
                .saturation(on ? 1 : 0)
                .opacity(on ? 1 : 0.5)
                VStack(alignment: .leading, spacing: 2) {
                    HStack(alignment: .firstTextBaseline, spacing: 8) {
                        Text(verbatim: mod.title).font(.vox(16, .semibold)).foregroundStyle(on ? .white : Color.muted).lineLimit(1)
                        Text(verbatim: mod.version).font(.vox(12, for: .caption)).foregroundStyle(Color.muted).lineLimit(1).layoutPriority(-1)
                    }
                    if !mod.note.isEmpty { Text(verbatim: mod.note).font(.vox(13, for: .footnote)).foregroundStyle(Color.muted).lineLimit(2) }
                }
            }
        }
        .tint(look.hues.a)
        .padding(12)
        .glass(12, lit: wanted[mod.id] == nil ? nil : .waiting)
        .accessibilityIdentifier("mod-\(mod.id)")
    }

    private func turn(_ mod: Mod, _ on: Bool) {
        if server.running {
            wanted[mod.id] = on == mod.on ? nil : on
        } else {
            send([mod.id: on])
        }
    }

    private func send(_ changes: [String: Bool]) {
        let before = mods
        for at in mods.indices { mods[at].on = changes[mods[at].id] ?? mods[at].on }
        wanted = [:]
        Task {
            do {
                let text = String(decoding: try JSONSerialization.data(withJSONObject: changes), as: UTF8.self)
                try await computer.ask("mod", ["server": server.id, "value": text])
            } catch {
                mods = before
                notice = (error as? Trouble)?.text
            }
        }
    }

    private func load() async {
        do {
            mods = (try await computer.ask("mods", ["server": server.id, "lang": Option.language])["mods"] as? [Message] ?? []).compactMap(Mod.init)
            wanted = wanted.filter { key, on in mods.contains { $0.id == key && $0.on != on } }
            loaded = true
        } catch {
            notice = (error as? Trouble)?.text
        }
    }
}
