import SwiftUI

/// The console, live. It follows the newest line until someone scrolls up.
struct ConsoleView: View {
    let computer: Computer
    let server: Server
    @Binding var typing: Bool
    @Binding var notice: String?

    @Environment(\.look) private var look
    @FocusState private var focused: Bool
    @State private var command = ""
    @State private var search = ""
    @State private var searching = false
    @State private var following = true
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
                    Color.clear.frame(height: 1).id("end").onAppear { following = true }.onDisappear { following = false }
                }
                .padding(12)
            }
            .scrollDismissesKeyboard(.interactively)
            .defaultScrollAnchor(.bottom)
            .overlay {
                if lines.isEmpty {
                    Text(search.isEmpty ? (server.open ? "Everything the server says appears here." : "The console of this server is closed. Start the server to read along.") : "Nothing found.")
                        .font(.vox(15)).foregroundStyle(Color.muted).multilineTextAlignment(.center).padding(30)
                }
            }
            .overlay(alignment: .bottomTrailing) {
                if !following {
                    Button { withAnimation { reader.scrollTo("end", anchor: .bottom) } } label: {
                        Image(systemName: "arrow.down").font(.system(size: 16, weight: .bold)).foregroundStyle(Color.night).frame(width: 44, height: 44).background(Circle().fill(look.hues.a)).glow(look.hues.a, 8)
                    }
                    .accessibilityLabel("To the newest line")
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
            .onChange(of: computer.lines.last?.id) {
                if following { reader.scrollTo("end", anchor: .bottom) }
            }
            .onChange(of: following) { _, now in
                if now { reader.scrollTo("end", anchor: .bottom) }
            }
            .animation(.spring(duration: 0.3), value: following)
        }
        .frame(maxHeight: .infinity)
        .clipShape(Cut(corner: 16))
        .glass(16)
        .accessibilityIdentifier("log")
    }

    private func row(_ line: Line) -> some View {
        VStack(alignment: .leading, spacing: 1) {
            if !line.time.isEmpty {
                Text(verbatim: line.time).font(.system(.caption2, design: .monospaced)).foregroundStyle(Color.muted.opacity(0.7))
            }
            Text(verbatim: line.text).font(.system(.footnote, design: .monospaced)).foregroundStyle(color(line.kind)).fixedSize(horizontal: false, vertical: true)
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
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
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
            TextField(server.phase == .online ? "Type a command" : "The server is off.", text: $command)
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
            .disabled(command.trimmingCharacters(in: .whitespaces).isEmpty)
            .accessibilityLabel("Send")
            .accessibilityIdentifier("send")
        }
        .padding(.leading, 14)
        .padding(.trailing, 5)
        .frame(minHeight: 52)
        .glass(12)
        .disabled(server.phase != .online)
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
                following = true
            } catch {
                notice = (error as? Trouble)?.text
            }
        }
    }
}
