import SwiftUI

/// Follows the newest line until a finger moves the list away from it. Only a finger may do that, because the end of the list
/// also leaves the screen when the keyboard opens or many lines arrive at once. The list itself is measured for this. A mark at
/// its end that switches something whenever it appears or disappears can chase itself for ever.
@MainActor @Observable
private final class Follower {
    private(set) var follows = true
    /// Grows whenever the list has come to rest after a finger moved it.
    private(set) var rests = 0
    @ObservationIgnored private weak var list: UIScrollView?
    @ObservationIgnored private var offset: NSKeyValueObservation?
    @ObservationIgnored private var waits = false
    @ObservationIgnored private var rolls = false

    var moves: Bool { list.map { $0.isTracking || $0.isDragging || $0.isDecelerating } ?? false }

    /// All lines fit into the window of the list. It already stands right then, and a jump to the end would push the newest line out of it.
    var fits: Bool { list.map { $0.contentSize.height + $0.adjustedContentInset.top + $0.adjustedContentInset.bottom <= $0.bounds.height } ?? false }

    func watch(_ found: UIScrollView) {
        guard found !== list else { return }
        found.scrollsToTop = false
        list = found
        offset = found.observe(\.contentOffset) { [weak self] _, _ in
            MainActor.assumeIsolated { self?.moved() }
        }
    }

    func again() { follows = true }

    private func moved() {
        guard moves else { return }
        if !rolls {
            rolls = true
            Task {
                while moves { try? await Task.sleep(for: .milliseconds(60)) }
                rolls = false
                rests += 1
            }
        }
        guard !waits else { return }
        waits = true
        Task {  // A moment later, because the list may be in the middle of its layout.
            waits = false
            guard let list else { return }
            let left = list.contentSize.height + list.adjustedContentInset.bottom - list.bounds.height - list.contentOffset.y
            let now = left < (follows ? 60 : 8)
            if now != follows { follows = now }
        }
    }
}

/// Finds the list on the screen for the class above. SwiftUI only tells this itself since iOS 18.
private struct Touch: UIViewRepresentable {
    let follower: Follower

    final class Probe: UIView {
        var follower: Follower?

        override func didMoveToWindow() {
            super.didMoveToWindow()
            var above = superview
            while let view = above, !(view is UIScrollView) { above = view.superview }
            guard let list = above as? UIScrollView else { return }
            follower?.watch(list)
        }
    }

    func makeUIView(context: Context) -> Probe {
        let probe = Probe()
        probe.follower = follower
        probe.isUserInteractionEnabled = false
        return probe
    }

    func updateUIView(_ view: Probe, context: Context) {}
}

/// The console, live. It follows the newest line until someone scrolls up.
struct ConsoleView: View {
    let computer: Computer
    let server: Server
    @Binding var typing: Bool
    @Binding var notice: String?

    @Environment(\.look) private var look
    @Environment(\.accessibilityVoiceOverEnabled) private var spoken
    @FocusState private var focused: Bool
    @State private var command = ""
    @State private var search = ""
    @State private var searching = false
    @State private var follower = Follower()
    @State private var all = false
    @AppStorage("commands") private var before = ""

    private struct Quick: Identifiable {
        let word: LocalizedStringKey
        let symbol, command: String
        var id: String { command }
    }

    /// Commands every version of Minecraft knows. One that ends with a space waits for more words.
    private let quick = [
        Quick(word: "Say something", symbol: "megaphone", command: "say "),
        Quick(word: "Save world", symbol: "square.and.arrow.down", command: "save-all"),
        Quick(word: "Day", symbol: "sun.max", command: "time set day"),
        Quick(word: "Night", symbol: "moon.stars", command: "time set night"),
        Quick(word: "Clear sky", symbol: "cloud.sun", command: "weather clear"),
        Quick(word: "Rain", symbol: "cloud.rain", command: "weather rain"),
        Quick(word: "Who is here", symbol: "person.2", command: "list"),
        Quick(word: "Give", symbol: "gift", command: "give "),
        Quick(word: "Teleport", symbol: "location", command: "tp ")
    ]

    private var lines: [Line] {
        search.isEmpty ? computer.lines : computer.lines.filter { $0.text.localizedCaseInsensitiveContains(search) }
    }

    var body: some View {
        VStack(spacing: 10) {
            if searching {
                HStack(spacing: 10) {
                    Image(systemName: "magnifyingglass").foregroundStyle(Color.muted)
                    TextField("Search the console", text: $search).textInputAutocapitalization(.never).autocorrectionDisabled().foregroundStyle(.white)
                    Button { search = ""; searching = false } label: { Image(systemName: "xmark").foregroundStyle(Color.soft).frame(width: 36, height: 36) }.accessibilityLabel("Close the search")
                }
                .font(.vox(16))
                .padding(.leading, 14)
                .frame(minHeight: 46)
                .glass(11)
            }
            log
            chips
            entry
        }
        .padding(.bottom, 6)
        .onChange(of: focused) { _, now in typing = now }
        .onDisappear { typing = false }
    }

    private var log: some View {
        ScrollViewReader { reader in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 5) {
                    ForEach(lines) { line in
                        row(line)
                    }
                    Color.clear.frame(height: 1).id("end")
                }
                .padding(12)
                .background(Touch(follower: follower))
            }
            .accessibilityIdentifier("log")
            .scrollDismissesKeyboard(.interactively)
            .defaultScrollAnchor(.bottom)
            .overlay {
                if lines.isEmpty {
                    Text(search.isEmpty ? (server.open ? "Everything the server says appears here." : "The console of this server is closed. Start the server to read along.") : "Nothing found.")
                        .font(.vox(15)).foregroundStyle(Color.muted).multilineTextAlignment(.center).padding(30)
                }
            }
            .overlay(alignment: .bottomTrailing) {
                if !follower.follows || spoken {
                    Button { follower.again(); glide(reader) } label: {
                        Image(systemName: "arrow.down").font(.system(size: 16, weight: .bold)).foregroundStyle(Color.night).frame(width: 44, height: 44).background(Circle().fill(look.hues.a)).glow(look.hues.a, 8)
                    }
                    .accessibilityLabel("To the newest line")
                    .accessibilityIdentifier("newest")
                    .padding(14)
                    .transition(.scale.combined(with: .opacity))
                }
            }
            .overlay(alignment: .topTrailing) {
                if !searching {
                    Button { searching = true } label: {
                        Image(systemName: "magnifyingglass").font(.system(size: 15, weight: .bold)).foregroundStyle(Color.soft).frame(width: 40, height: 40).background(Circle().fill(Color.night.opacity(0.8)))
                    }
                    .accessibilityLabel("Search the console")
                    .padding(8)
                }
            }
            .onChange(of: computer.lines.last?.id) { stay(reader) }
            .onChange(of: follower.follows) { if follower.follows, !follower.moves, !spoken { glide(reader) } }
            .onChange(of: follower.rests) { if follower.follows, !spoken { glide(reader) } }  // A swipe may end just before the newest line.
            .onChange(of: focused) {
                Task {  // The keyboard takes a moment to open or close.
                    try? await Task.sleep(for: .milliseconds(450))
                    stay(reader)
                }
            }
            .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { _ in stay(reader) }
            .animation(.spring(duration: 0.3), value: follower.follows)
        }
        .frame(maxHeight: .infinity)
        .clipShape(Cut(corner: 16))
        .glass(16)
    }

    /// To the newest line, unless somebody reads further up or moves the list right now. VoiceOver reads line by line, so there the list never jumps.
    private func stay(_ reader: ScrollViewProxy) {
        guard follower.follows, !follower.moves, !spoken else { return }
        if follower.fits {
            Task {  // The lines that have just arrived may be the ones that no longer fit. The list knows that a moment later.
                try? await Task.sleep(for: .milliseconds(50))
                if follower.follows, !follower.moves, !follower.fits { reader.scrollTo("end", anchor: .bottom) }
            }
        } else {
            reader.scrollTo("end", anchor: .bottom)
        }
    }

    /// The same with a movement one can see. The list only guesses how high the lines are that it has not shown yet, so the end is
    /// a little further than it thinks. The second step goes the rest of the way.
    private func glide(_ reader: ScrollViewProxy) {
        guard !follower.fits else { return }
        withAnimation { reader.scrollTo("end", anchor: .bottom) }
        Task {
            try? await Task.sleep(for: .milliseconds(400))
            if follower.follows, !follower.moves { reader.scrollTo("end", anchor: .bottom) }
        }
    }

    private func row(_ line: Line) -> some View {
        VStack(alignment: .leading, spacing: 1) {
            if !line.time.isEmpty {
                Text(verbatim: line.time).font(.system(.caption2, design: .monospaced)).foregroundStyle(Color.muted.opacity(0.7))
            }
            // Paths and names of classes are no language. Otherwise iOS breaks them like words and invents a hyphen that is not in the file's name.
            Text(verbatim: line.text).font(.system(.footnote, design: .monospaced)).typesettingLanguage(Locale.Language(identifier: "zxx")).foregroundStyle(color(line.kind)).fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .textSelection(.enabled)
        .accessibilityElement(children: .combine)
    }

    private func color(_ kind: String) -> Color {
        switch kind {
        case "error": .alarm
        case "warn": .waiting
        case "chat": look.hues.a
        case "command": look.hues.b
        case "ready": .ready
        default: .soft
        }
    }

    private var chips: some View {
        HStack(spacing: 8) {
            if focused {
                Button { focused = false } label: {
                    Image(systemName: "keyboard.chevron.compact.down").font(.system(size: 15, weight: .semibold)).foregroundStyle(look.hues.a).frame(width: 46, height: 40).glass(9)
                }
                .buttonStyle(Sink())
                .accessibilityLabel("Hide the keyboard")
                .accessibilityIdentifier("hide")
                .transition(.move(edge: .leading).combined(with: .opacity))
            }
            words
        }
        .animation(.spring(duration: 0.3), value: focused)
    }

    private var words: some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                if server.pages { chip("square.grid.2x2", Text("All commands")) { focused = false; all = true }.accessibilityIdentifier("all-commands") }
                ForEach(before.split(separator: "\n").prefix(4).map(String.init), id: \.self) { old in
                    chip("clock.arrow.circlepath", Text(verbatim: "/" + old)) { command = old; focused = true }
                }
                ForEach(quick) { item in
                    chip(item.symbol, Text(item.word)) {
                        if item.command.hasSuffix(" ") {
                            command = item.command
                            focused = true
                        } else {
                            send(item.command)
                        }
                    }
                }
            }
            .padding(.vertical, 2)
        }
        .disabled(server.phase != .online)
        .opacity(server.phase == .online ? 1 : 0.4)
        .sheet(isPresented: $all) { PageSheet(computer: computer, id: server.id, first: .page("quick")).environment(\.look, look) }
    }

    private func chip(_ symbol: String, _ word: Text, _ work: @escaping () -> Void) -> some View {
        Button(action: work) {
            HStack(spacing: 7) {
                Image(systemName: symbol).font(.system(size: 13, weight: .semibold)).foregroundStyle(look.hues.a)
                word.font(.vox(14, .semibold)).foregroundStyle(.white).lineLimit(1)
            }
            .padding(.horizontal, 13)
            .frame(minHeight: 40)
            .glass(9)
        }
        .buttonStyle(Sink())
    }

    private var entry: some View {
        HStack(spacing: 10) {
            Text(verbatim: "/").font(.system(.body, design: .monospaced).bold()).foregroundStyle(look.hues.b)
            TextField(prompt, text: $command)
                .font(.system(.body, design: .monospaced))
                .foregroundStyle(.white)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .submitLabel(.send)
                .focused($focused)
                .onSubmit { send(command); focused = true }
                .accessibilityIdentifier("command")
            Button { send(command) } label: {
                Image(systemName: "paperplane.fill").font(.system(size: 16, weight: .bold)).foregroundStyle(Color.night).frame(width: 44, height: 40).background(Cut(corner: 9).fill(look.hues.a))
            }
            .disabled(blank)
            .opacity(blank || server.phase != .online ? 0.35 : 1)
            .animation(.easeOut(duration: 0.2), value: blank)
            .accessibilityLabel("Send")
            .accessibilityIdentifier("send")
        }
        .padding(.leading, 14)
        .padding(.trailing, 5)
        .frame(minHeight: 52)
        .glass(12)
        .disabled(server.phase != .online)
    }

    private var blank: Bool { command.trimmingCharacters(in: .whitespaces).isEmpty }

    /// What the empty field says. While the server starts or saves, it is not off.
    private var prompt: LocalizedStringKey {
        switch server.phase {
        case .online: "Type a command"
        case .off, .crashed: "The server is off."
        default: server.phase.word
        }
    }

    private func send(_ text: String) {
        let clean = text.trimmingCharacters(in: .whitespaces).trimmingPrefix("/")
        guard !clean.isEmpty else { return }
        Task {
            do {
                try await computer.ask("command", ["server": server.id, "text": String(clean)])
                if text == command {
                    command = ""
                    let old = before.split(separator: "\n").map(String.init).filter { $0 != clean }
                    before = ([String(clean)] + old).prefix(8).joined(separator: "\n")
                }
                follower.again()
            } catch {
                notice = (error as? Trouble)?.text
            }
        }
    }
}
