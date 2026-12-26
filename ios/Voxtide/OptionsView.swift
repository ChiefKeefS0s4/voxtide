import SwiftUI

/// One setting or rule. The computer sends the words along in the language of this device.
struct Option: Identifiable, Equatable {
    enum Kind: String {
        case toggle = "switch", choice, number
    }

    struct Pick: Identifiable, Equatable {
        let id, word: String
    }

    /// A question before a value that opens the door to strangers.
    struct Warning: Equatable {
        let title, text, yes, at: String
    }

    let id, title, note, unit: String
    let kind: Kind
    var value: String
    let picks: [Pick]
    let reach: ClosedRange<Double>?
    let limits: ClosedRange<Double>?
    let usual: String?
    var later: Bool
    let warning: Warning?

    /// The language this device shows Voxtide in, as two letters.
    static var language: String { String((Bundle.main.preferredLocalizations.first ?? "en").prefix(2)) }

    init?(_ said: Message) {
        // A kind that a newer computer knows and this app does not is left out.
        guard let key = said["key"] as? String, let kind = Kind(rawValue: said["kind"] as? String ?? ""), let value = said["value"] as? String else { return nil }
        func range(_ low: String, _ high: String) -> ClosedRange<Double>? {
            guard let low = said[low] as? Double, let high = said[high] as? Double, low < high else { return nil }
            return low...high
        }
        id = key
        self.kind = kind
        self.value = value
        title = said["title"] as? String ?? key
        note = said["note"] as? String ?? ""
        unit = said["unit"] as? String ?? ""
        picks = (said["choices"] as? [[String]] ?? []).compactMap { $0.count == 2 ? Pick(id: $0[0], word: $0[1]) : nil }
        reach = range("low", "high")
        limits = range("least", "most")
        usual = said["usual"] as? String
        later = said["later"] as? Bool ?? false
        warning = (said["ask"] as? [String: String]).map { Warning(title: $0["title"] ?? "", text: $0["text"] ?? "", yes: $0["yes"] ?? "", at: $0["at"] ?? "") }
    }
}

struct OptionGroup: Identifiable, Equatable {
    let title: String
    var rows: [Option]
    var id: String { title }

    init(title: String, rows: [Option]) {
        self.title = title
        self.rows = rows
    }

    init?(_ said: Message) {
        guard let title = said["title"] as? String, let rows = said["rows"] as? [Message] else { return nil }
        self.init(title: title, rows: rows.compactMap(Option.init))
    }
}

/// The settings of a server, or the game rules of its world. Both look the same.
struct OptionsView: View {
    private struct Reason: Equatable {
        let here: Bool
        let phase: Server.Phase
    }

    private struct Question: Identifiable {
        let row: Option
        let value: String
        let warning: Option.Warning
        var id: String { row.id }
    }

    let computer: Computer
    let server: Server
    let rules: Bool
    @Binding var writing: Bool
    @Binding var notice: String?

    @Environment(\.look) private var look
    @State private var groups: [OptionGroup] = []
    @State private var loaded = false
    @State private var find = ""
    @State private var question: Question?
    @State private var saved = 0

    var body: some View {
        VStack(spacing: 10) {
            if rules { Finder(prompt: "Find a rule", text: $find, writing: $writing) }
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 8) {
                    if !loaded { ProgressView().tint(look.hues.a).frame(maxWidth: .infinity).padding(40) }
                    if rules, loaded, find.isEmpty {
                        Text(server.phase == .online ? "The server is on, so a change counts at once." : "A change counts from the next start.")
                            .font(.vox(14, for: .subheadline)).foregroundStyle(Color.muted).padding(.horizontal, 4)
                    }
                    ForEach(shown) { group in
                        Text(verbatim: group.title).font(.vox(18, .bold, for: .headline)).foregroundStyle(look.hues.a).accessibilityAddTraits(.isHeader).padding(.top, group == shown.first && !rules ? 0 : 12).padding(.horizontal, 4)
                        ForEach(group.rows) { row in
                            OptionRow(row: row, writing: $writing) { set(row, $0) }.disabled(!computer.here)
                        }
                    }
                    if loaded, shown.isEmpty { Text("Nothing found.").font(.vox(15)).foregroundStyle(Color.soft).frame(maxWidth: .infinity).padding(30) }
                }
                .padding(.vertical, 6)
            }
            .scrollDismissesKeyboard(.immediately)
            .refreshable { await load() }
            .mask { Fade(top: 6, bottom: 14) }
            Waits(computer: computer, server: server, notice: $notice).padding(.bottom, 4)
        }
        .task(id: Reason(here: computer.here, phase: server.phase)) {
            if computer.here { await load() }
        }
        .sheet(item: $question) { asked in
            Choice(title: Text(verbatim: asked.warning.title), text: Text(verbatim: asked.warning.text), answers: [.init(verbatim: asked.warning.yes, .danger) { send(asked.row, asked.value) }])
                .environment(\.look, look)
        }
        .sensoryFeedback(.success, trigger: saved)
        .animation(.spring(duration: 0.4), value: server.waits)
    }

    private var shown: [OptionGroup] {
        guard !find.isEmpty else { return groups }
        return groups.compactMap { group in
            let rows = group.rows.filter { ($0.title + " " + $0.note + " " + $0.id).localizedCaseInsensitiveContains(find) }
            return rows.isEmpty ? nil : OptionGroup(title: group.title, rows: rows)
        }
    }

    private func set(_ row: Option, _ value: String) {
        if let warning = row.warning, warning.at == value {
            question = Question(row: row, value: value, warning: warning)
        } else {
            send(row, value)
        }
    }

    private func change(_ id: String, _ work: (inout Option) -> Void) {
        for group in groups.indices {
            if let at = groups[group].rows.firstIndex(where: { $0.id == id }) { work(&groups[group].rows[at]) }
        }
    }

    private func send(_ row: Option, _ value: String) {
        change(row.id) { $0.value = value }  // The switch must not jump back while the computer thinks about it.
        Task {
            do {
                let said = try await computer.ask(rules ? "rule" : "option", ["server": server.id, "key": row.id, "value": value])
                if rules { change(row.id) { $0.later = said["effect"] as? String == "saved" } }
                saved += 1
            } catch {
                change(row.id) { $0.value = row.value }
                notice = (error as? Trouble)?.text
            }
        }
    }

    private func load() async {
        do {
            let said = try await computer.ask(rules ? "rules" : "options", ["server": server.id, "lang": Option.language])
            groups = (said["groups"] as? [Message] ?? []).compactMap(OptionGroup.init)
            loaded = true
        } catch {
            notice = (error as? Trouble)?.text
        }
    }
}

private struct OptionRow: View {
    @Environment(\.look) private var look
    let row: Option
    @Binding var writing: Bool
    let set: (String) -> Void

    var body: some View {
        Group {
            switch row.kind {
            case .toggle:
                Toggle(isOn: Binding { row.value == "true" } set: { set($0 ? "true" : "false") }) { words }.tint(look.hues.a).accessibilityIdentifier("option-\(row.id)")
            case .choice:
                VStack(alignment: .leading, spacing: 12) {
                    words
                    ViewThatFits(in: .horizontal) {
                        HStack(spacing: 8) { ForEach(row.picks) { chip($0) } }
                        LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 8), count: 2), spacing: 8) { ForEach(row.picks) { chip($0) } }
                    }
                }
            case .number:
                NumberRow(row: row, words: words, writing: $writing, set: set)
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .glass(12)
    }

    private var words: some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(verbatim: row.title).font(.vox(16, .semibold)).foregroundStyle(.white).fixedSize(horizontal: false, vertical: true)
            if !row.note.isEmpty { Text(verbatim: row.note).font(.vox(13, for: .footnote)).foregroundStyle(Color.muted).fixedSize(horizontal: false, vertical: true) }
            if row.later {
                Text("From the next start").font(.vox(12, .semibold, for: .caption)).foregroundStyle(Color.waiting)
            } else if let usual = row.usual, usual != row.value {
                Text(row.kind == .number ? "Changed. Minecraft's own value is \(usual)." : "Changed").font(.vox(12, .semibold, for: .caption)).foregroundStyle(look.hues.b)
            }
        }
    }

    private func chip(_ pick: Option.Pick) -> some View {
        let on = pick.id == row.value
        return Button { if !on { set(pick.id) } } label: {
            Text(verbatim: pick.word).font(.vox(15, .semibold)).lineLimit(1).minimumScaleFactor(0.7)
                .foregroundStyle(on ? Color.night : Color.soft)
                .padding(.horizontal, 10)
                .frame(maxWidth: .infinity, minHeight: 42)
                .background {
                    if on {
                        Cut(corner: 9).fill(LinearGradient(colors: [look.hues.a, look.hues.c], startPoint: .leading, endPoint: .trailing)).glow(look.hues.a, 5)
                    } else {
                        Cut(corner: 9).fill(Color.white.opacity(0.05))
                    }
                }
                .contentShape(Rectangle())
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(on ? .isSelected : [])
        .accessibilityIdentifier("pick-\(row.id)-\(pick.id)")
        .animation(.spring(duration: 0.3), value: on)
    }
}

/// A number to slide, to step or to type.
private struct NumberRow<Words: View>: View {
    @Environment(\.look) private var look
    @FocusState private var typing: Bool
    @State private var text = ""
    @State private var later: Task<Void, Never>?
    let row: Option
    let words: Words
    @Binding var writing: Bool
    let set: (String) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            if row.reach == nil {
                // Long words get the whole width, and the buttons go below them.
                ViewThatFits(in: .horizontal) {
                    HStack(spacing: 12) {
                        words
                        Spacer(minLength: 0)
                        steps
                    }
                    VStack(alignment: .leading, spacing: 10) {
                        words
                        HStack {
                            Spacer(minLength: 0)
                            steps
                        }
                    }
                }
            } else {
                HStack(spacing: 12) {
                    words
                    Spacer(minLength: 0)
                    field
                }
            }
            if let reach = row.reach {
                Slider(value: Binding { min(max(Double(text) ?? reach.lowerBound, reach.lowerBound), reach.upperBound) } set: { text = String(Int($0.rounded())) }, in: reach, step: 1) { moving in
                    if !moving { commit() }
                }
                .tint(look.hues.a)
                .accessibilityLabel(Text(verbatim: row.title))
            }
        }
        .onAppear { text = row.value }
        .onChange(of: row.value) { if !typing { text = row.value } }
        .onChange(of: typing) {
            writing = typing
            if !typing { commit() }
        }
        .onDisappear {
            if later != nil { commit() }  // Whoever leaves the page at once still meant it.
        }
    }

    private var steps: some View {
        HStack(spacing: 10) {
            step(-1, "minus")
            field
            step(1, "plus")
        }
    }

    private var field: some View {
        HStack(spacing: 4) {
            TextField("", text: $text)
                .font(.vox(18, .bold, for: .headline)).monospacedDigit().foregroundStyle(look.hues.a)
                .multilineTextAlignment(.center).keyboardType(.numbersAndPunctuation).submitLabel(.done).autocorrectionDisabled()
                .focused($typing)
                .fixedSize().frame(minWidth: 30)
                .accessibilityLabel(Text(verbatim: row.title))
                .accessibilityIdentifier("number-\(row.id)")
            if !row.unit.isEmpty { Text(verbatim: row.unit).font(.vox(14)).foregroundStyle(Color.muted) }
        }
        .padding(.horizontal, 10).frame(minHeight: 40)
        .background(Cut(corner: 8).fill(Color.white.opacity(typing ? 0.12 : 0.05)))
        .onTapGesture { typing = true }
    }

    private func step(_ way: Int, _ symbol: String) -> some View {
        Button {
            // Small numbers change by one, large ones by a sensible amount.
            guard let now = Int(text) else { return }
            var size = 1
            for _ in 0..<max(0, String(abs(now)).count - 2) { size *= 10 }
            text = String(max(min(now, 0), now + way * size))
            later?.cancel()
            later = Task {
                try? await Task.sleep(for: .milliseconds(600))
                if !Task.isCancelled { commit() }
            }
        } label: {
            Image(systemName: symbol).font(.system(size: 14, weight: .bold)).foregroundStyle(.white).frame(width: 38, height: 40).glass(8)
        }
        .buttonStyle(Sink())
        .accessibilityLabel(way < 0 ? "Less" : "More of it")
    }

    private func commit() {
        later?.cancel()
        later = nil
        let typed = text.trimmingCharacters(in: .whitespaces).replacingOccurrences(of: ",", with: ".")
        guard let number = Double(typed), number.isFinite, abs(number) < 1e10 else {
            text = row.value
            return
        }
        if let limits = row.limits {
            text = String(Int(min(max(number, limits.lowerBound), limits.upperBound)))
        } else {
            text = typed
        }
        if text != row.value { set(text) }
    }
}
