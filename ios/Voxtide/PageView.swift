import PhotosUI
import SwiftUI

/// One row of a page the computer describes. Kinds this app does not know are left out.
struct Row: Identifiable, Equatable {
    enum Kind: String {
        case toggle = "switch", choice, number, text, button, item, page, share, link, info, motd, colors, picture
    }

    /// What to ask before the wish is sent: a question, some fields, or which player is meant.
    struct Form: Equatable {
        struct Field: Equatable {
            let hint, value: String
            let lines: Int
        }

        let title, text, yes: String
        let danger: Bool
        let fields: [Field]
        let who: [Option.Pick]

        init(_ said: Message) {
            title = said["title"] as? String ?? ""
            text = said["text"] as? String ?? ""
            yes = said["yes"] as? String ?? "OK"
            danger = said["danger"] as? Bool ?? false
            fields = (said["fields"] as? [Message] ?? []).map { Field(hint: $0["hint"] as? String ?? "", value: $0["value"] as? String ?? "", lines: $0["lines"] as? Int ?? 1) }
            who = Row.picks(said["who"])
        }
    }

    let id, title, note, more, value, hint, symbol, tone, mark, style, text, motd: String
    let kind: Kind
    let off, secret: Bool
    let lines: Int
    let picks: [Option.Pick]
    let art: UIImage?
    let form: Form?
    let buttons: [Row]
    /// The same row as a setting, for a switch, a choice or a number.
    let option: Option?

    init?(_ said: Message) {
        guard let key = said["key"] as? String, let kind = Kind(rawValue: said["kind"] as? String ?? "") else { return nil }
        func word(_ name: String) -> String { said[name] as? String ?? "" }
        id = key
        self.kind = kind
        title = word("title")
        note = word("note")
        more = word("more")
        value = word("value")
        hint = word("hint")
        symbol = word("symbol")
        tone = word("tone")
        mark = word("mark")
        style = word("style")
        text = word("text")
        motd = word("motd")
        off = said["off"] as? Bool ?? false
        secret = said["secret"] as? Bool ?? false
        lines = said["lines"] as? Int ?? 1
        picks = Row.picks(said["choices"])
        art = (said["art"] as? String).flatMap { Data(base64Encoded: $0) }.flatMap(UIImage.init)
        form = (said["form"] as? Message).map(Form.init)
        buttons = (said["buttons"] as? [Message] ?? []).compactMap(Row.init)
        option = [.toggle, .choice, .number].contains(kind) ? Option(said) : nil
        if option == nil, [.toggle, .choice, .number].contains(kind) { return nil }
    }

    fileprivate static func picks(_ said: Any?) -> [Option.Pick] {
        (said as? [[String]] ?? []).compactMap { $0.count == 2 ? Option.Pick(id: $0[0], word: $0[1]) : nil }
    }

    static func == (a: Row, b: Row) -> Bool {
        a.id == b.id && a.kind == b.kind && a.title == b.title && a.note == b.note && a.more == b.more && a.value == b.value && a.mark == b.mark && a.style == b.style && a.text == b.text && a.motd == b.motd
            && a.off == b.off && a.form == b.form && a.buttons == b.buttons && a.option == b.option && a.picks == b.picks && (a.art == nil) == (b.art == nil)
    }

    var color: Color? {
        switch tone {
        case "alarm": .alarm
        case "ready": .ready
        case "waiting": .waiting
        default: nil
        }
    }

    func matches(_ find: String) -> Bool {
        "\(title) \(note) \(id)".localizedCaseInsensitiveContains(find)
    }
}

struct RowGroup: Identifiable, Equatable {
    let id: Int
    let title, note: String
    var rows: [Row]

    /// Many buttons with nothing but a word stand side by side.
    var short: Bool { rows.count > 3 && rows.allSatisfy { $0.kind == .button && $0.note.isEmpty && $0.buttons.isEmpty && $0.style.isEmpty } }
}

/// A page the way the computer describes it, and what its rows do.
@MainActor @Observable
final class Sheet {
    struct Question: Identifiable {
        let row: Row
        let form: Row.Form
        var id: String { row.id }
    }

    struct Doubt: Identifiable {
        let row: Row
        let value: String
        let warning: Option.Warning
        var id: String { row.id }
    }

    let computer: Computer
    let server: String
    private(set) var key: String
    private(set) var title = ""
    private(set) var note = ""
    private(set) var find = ""
    private(set) var here = ""
    private(set) var next = ""
    private(set) var at = ""
    private(set) var tabs: [Option.Pick] = []
    private(set) var groups: [RowGroup] = []
    /// What the computer searches for.
    @ObservationIgnored var query = ""
    private(set) var loaded = false
    /// It could not be read, so there is nothing to wait for.
    private(set) var failed = false
    /// What it was about does not exist any more, such as a text that was just removed.
    private(set) var gone = false
    private(set) var busy = false
    /// Grows with everything that was done, so that the device can tap back.
    private(set) var done = 0
    private(set) var again: Double = 0
    /// What is being asked before a wish is sent.
    var question: Question?
    var doubt: Doubt?
    var notice: String?
    private(set) var chosen: [String: String] = [:]  // A switch must not jump back while the computer thinks about it.
    private(set) var working: Set<String> = []
    private var longer = false
    @ObservationIgnored private var asked = 0
    @ObservationIgnored private var flying: String?

    init(_ computer: Computer, _ server: String, _ key: String) {
        self.computer = computer
        self.server = server
        self.key = key
    }

    func turn(to key: String) {
        self.key = key
        groups = []
        loaded = false
        longer = false
    }

    /// The same question is not asked twice at once. "after" a change it is, because the answer on its way can be older.
    private func load(_ query: String, afresh: Bool, after change: Bool) async throws {
        let question = key + "\n" + query
        if !afresh, !change, flying == question { return }
        asked += 1
        flying = question
        let number = asked
        defer { if number == asked { flying = nil } }
        let said: Message
        do {
            said = try await computer.ask("page", ["server": server, "key": key, "text": query, "lang": Option.language])
        } catch {
            if number == asked, let trouble = error as? Trouble {
                failed = true
                if trouble.code == "missing", loaded {
                    gone = true
                    return
                }
            }
            throw error
        }
        guard number == asked else { return }  // Something else was typed meanwhile.
        failed = false
        title = said["title"] as? String ?? ""
        note = said["note"] as? String ?? ""
        find = said["find"] as? String ?? ""
        here = said["here"] as? String ?? ""
        at = said["at"] as? String ?? ""
        tabs = Row.picks(said["tabs"])
        again = said["again"] as? Double ?? 0
        let fresh = read(said)
        if longer, !afresh {
            // The list was read on. Only what is known better now changes, so it does not jump.
            let known = Dictionary(fresh.flatMap(\.rows).map { ($0.id, $0) }) { first, _ in first }
            for group in groups.indices { groups[group].rows = groups[group].rows.map { known[$0.id] ?? $0 } }
        } else {
            groups = fresh
            next = said["next"] as? String ?? ""
            longer = false
        }
        loaded = true
    }

    /// The next part of a long list.
    func readOn() async {
        guard !next.isEmpty, !busy else { return }
        busy = true
        defer { busy = false }
        let number = asked
        guard let said = try? await computer.ask("page", ["server": server, "key": next, "text": query, "lang": Option.language]), number == asked, !groups.isEmpty else { return }
        let known = Set(groups.flatMap(\.rows).map(\.id))
        groups[groups.count - 1].rows += read(said).flatMap(\.rows).filter { !known.contains($0.id) }
        next = said["next"] as? String ?? ""
        longer = true
    }

    func press(_ row: Row) {
        if let form = row.form { question = Question(row: row, form: form) } else { send(row, "") }
    }

    func send(_ row: Row, _ value: String, who: String = "", sure: Bool = false) {
        if !sure, let warning = row.option?.warning, warning.at == value {
            doubt = Doubt(row: row, value: value, warning: warning)
            return
        }
        if row.option != nil { chosen[row.id] = value }
        working.insert(row.id)
        Task {
            do {
                if let text = try await act(row.id, value, who: who) { notice = text }
            } catch {
                notice = (error as? Trouble)?.text
            }
            if !gone { await look(after: true) }
            chosen[row.id] = nil
            working.remove(row.id)
        }
    }

    /// Loads the page the way it is searched right now, and says what went wrong.
    func look(afresh: Bool = false, after change: Bool = false) async {
        do {
            try await load(query, afresh: afresh, after: change)
        } catch {
            if !(error is CancellationError) { notice = (error as? Trouble)?.text }
        }
    }

    /// Returns what the computer says about it.
    private func act(_ key: String, _ value: String, who: String = "") async throws -> String? {
        let said = try await computer.ask("act", ["server": server, "key": key, "value": value, "name": who, "lang": Option.language])
        if said["refused"] as? Bool != true { done += 1 }
        if said["gone"] as? Bool == true { gone = true }
        try? await Task.sleep(for: .seconds(said["again"] as? Double ?? 0.2))
        let text = said["text"] as? String ?? ""
        return text.isEmpty || said["effect"] != nil ? nil : text
    }

    private func read(_ said: Message) -> [RowGroup] {
        (said["groups"] as? [Message] ?? []).enumerated().map { at, group in
            RowGroup(id: at, title: group["title"] as? String ?? "", note: group["note"] as? String ?? "", rows: (group["rows"] as? [Message] ?? []).compactMap(Row.init))
        }
    }
}

/// Where a row leads.
enum Stop: Hashable {
    case settings, rules, backups, mods
    case page(String, String = "")

    /// Some pages this app draws itself.
    init(_ key: String, _ text: String = "") {
        self = switch key {
        case "settings": .settings
        case "rules": .rules
        case "backups": .backups
        case "mods": .mods
        default: .page(key, text)
        }
    }
}

/// A whole page with its search and its tabs.
struct PageView: View {
    let computer: Computer
    let server: Server
    @Binding var writing: Bool
    @Binding var notice: String?
    @Binding var title: String
    let open: (Stop) -> Void
    let leave: () -> Void

    @Environment(\.look) private var look
    @State private var sheet: Sheet
    @State private var find: String

    init(computer: Computer, server: Server, key: String, find: String = "", writing: Binding<Bool>, notice: Binding<String?>, title: Binding<String>, leave: @escaping () -> Void, open: @escaping (Stop) -> Void) {
        self.computer = computer
        self.server = server
        _writing = writing
        _notice = notice
        _title = title
        self.open = open
        self.leave = leave
        _sheet = State(initialValue: Sheet(computer, server.id, key))
        _find = State(initialValue: find)
    }

    var body: some View {
        VStack(spacing: 10) {
            if !sheet.find.isEmpty || !sheet.here.isEmpty { Finder(words: sheet.find.isEmpty ? sheet.here : sheet.find, text: $find, writing: $writing) }
            if sheet.tabs.count > 1 { tabs }
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 8) {
                    if !sheet.loaded, !sheet.failed { ProgressView().tint(look.hues.a).frame(maxWidth: .infinity).padding(40) }
                    if !sheet.note.isEmpty { Text(verbatim: sheet.note).font(.vox(14, for: .subheadline)).foregroundStyle(Color.soft).fixedSize(horizontal: false, vertical: true).padding(.horizontal, 4) }
                    PageRows(sheet: sheet, find: sheet.here.isEmpty ? "" : find, writing: $writing, open: open)
                    if sheet.loaded, !sheet.next.isEmpty {
                        ProgressView().tint(look.hues.a).frame(maxWidth: .infinity).padding(20)
                            .task(id: sheet.next) { await sheet.readOn() }
                    }
                }
                .padding(.vertical, 6)
            }
            .scrollDismissesKeyboard(.interactively)
            .refreshable { await sheet.look(afresh: true) }
            .mask { Fade(top: 6, bottom: 14) }
            if !writing { Waits(computer: computer, server: server, notice: $notice).padding(.bottom, 4) }  // The keyboard leaves no room for it.
        }
        .modifier(Work(sheet: sheet, notice: $notice))
        .task(id: Query(text: sheet.here.isEmpty ? find : "", key: sheet.key)) {
            // Whoever types goes on typing. The store is asked when the fingers rest.
            if sheet.loaded { try? await Task.sleep(for: .milliseconds(450)) }
            if Task.isCancelled { return }
            sheet.query = sheet.here.isEmpty ? find : ""
            if computer.here { await sheet.look(afresh: sheet.loaded) }
        }
        .onChange(of: sheet.title, initial: true) { title = sheet.title }
        .onChange(of: sheet.gone) { if sheet.gone { leave() } }
        .animation(.spring(duration: 0.4), value: server.waits)
    }

    private struct Query: Equatable {
        let text, key: String
    }

    private var tabs: some View {
        HStack(spacing: 8) {
            ForEach(sheet.tabs) { tab in
                Chip(word: tab.word, on: tab.id == sheet.at) { sheet.turn(to: tab.id) }.accessibilityIdentifier("shop-\(tab.word)")
            }
        }
    }
}

/// The rows of a page. They can also stand above something else, in a list that belongs to somebody else.
struct PageRows: View {
    let sheet: Sheet
    var find = ""
    @Binding var writing: Bool
    let open: (Stop) -> Void

    @Environment(\.look) private var look

    private var shown: [RowGroup] {
        guard !find.isEmpty else { return sheet.groups }
        return sheet.groups.map { group in
            var left = group
            left.rows = group.rows.filter { $0.matches(find) }
            return left
        }.filter { !$0.rows.isEmpty }
    }

    var body: some View {
        ForEach(shown) { group in
            if !group.title.isEmpty {
                Text(verbatim: group.title).font(.vox(18, .bold, for: .headline)).foregroundStyle(look.hues.a).accessibilityAddTraits(.isHeader).padding(.top, group.id == shown.first?.id ? 0 : 12).padding(.horizontal, 4)
            }
            if !group.note.isEmpty { Text(verbatim: group.note).font(.vox(13, for: .footnote)).foregroundStyle(Color.muted).fixedSize(horizontal: false, vertical: true).padding(.horizontal, 4) }
            if group.short {
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 150), spacing: 8)], spacing: 8) { ForEach(group.rows) { view($0, tall: true) } }
            } else {
                ForEach(group.rows) { view($0) }
            }
        }
        if sheet.loaded, shown.isEmpty, sheet.note.isEmpty, !sheet.find.isEmpty || !find.isEmpty {
            Text("Nothing found.").font(.vox(15)).foregroundStyle(Color.soft).frame(maxWidth: .infinity).padding(30)
        }
    }

    private func view(_ row: Row, tall: Bool = false) -> some View {
        RowView(row: row, chosen: sheet.chosen[row.id], working: sheet.working.contains(row.id), tall: tall, writing: $writing, ask: sheet.press, send: { sheet.send($0, $1) }, open: open)
            .disabled(!sheet.computer.here)
    }
}

/// Keeps a page up to date and asks its questions. This belongs around the list and not into it, because a list forgets
/// whatever is not on the screen.
struct Work: ViewModifier {
    private struct Reason: Equatable {
        let here: Bool
        let phase: Server.Phase?
        let players: [String]
        let news: Int
    }

    @Bindable var sheet: Sheet
    var on = true
    @Binding var notice: String?
    @Environment(\.look) private var look

    private var server: Server? { sheet.computer.server(sheet.server) }

    func body(content: Content) -> some View {
        content
            .task(id: Reason(here: sheet.computer.here, phase: server?.phase, players: server?.players ?? [], news: server?.news?.number ?? 0)) {
                guard on else { return }
                if sheet.computer.here { await sheet.look() }
                while !Task.isCancelled, sheet.again > 0 {
                    try? await Task.sleep(for: .seconds(sheet.again))
                    if !Task.isCancelled { await sheet.look() }
                }
            }
            .onChange(of: sheet.notice) {
                guard let text = sheet.notice else { return }
                notice = text
                sheet.notice = nil
            }
            .sheet(item: $sheet.question) { asked in
                FormView(form: asked.form) { value, who in sheet.send(asked.row, value, who: who) }.environment(\.look, look)
            }
            .background {
                Color.clear.sheet(item: $sheet.doubt) { asked in
                    Choice(title: Text(verbatim: asked.warning.title), text: Text(verbatim: asked.warning.text), answers: [.init(verbatim: asked.warning.yes, .danger) { sheet.send(asked.row, asked.value, sure: true) }])
                        .environment(\.look, look)
                }
            }
            .sensoryFeedback(.success, trigger: sheet.done)
    }
}

/// A word that can be chosen.
struct Chip: View {
    @Environment(\.look) private var look
    let word: String
    let on: Bool
    let tap: () -> Void

    var body: some View {
        Button { if !on { tap() } } label: {
            Text(verbatim: word).font(.vox(15, .semibold)).lineLimit(1).minimumScaleFactor(0.7)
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
        .animation(.spring(duration: 0.3), value: on)
    }
}

// MARK: Rows

private struct RowView: View {
    @Environment(\.look) private var look
    let row: Row
    let chosen: String?
    let working: Bool
    let tall: Bool  // Beside others, all are as high as the highest one.
    @Binding var writing: Bool
    let ask: (Row) -> Void
    let send: (Row, String) -> Void
    let open: (Stop) -> Void

    var body: some View {
        switch row.kind {
        case .toggle, .choice, .number:
            if var option = row.option {
                let _ = option.value = chosen ?? option.value
                card {
                    HStack(alignment: .center, spacing: 13) {
                        picture
                        OptionBody(row: option, writing: $writing) { send(row, $0) }
                    }
                    if !row.mark.isEmpty { mark }
                }
            }
        case .text: card { TextRow(row: row, writing: $writing) { send(row, $0) } }
        case .button: Button { ask(row) } label: { line(arrow: false) }.buttonStyle(Sink()).disabled(row.off || working).opacity(row.off ? 0.45 : 1).accessibilityIdentifier("do-\(row.id)")
        case .page: Button { open(Stop(row.id, row.text)) } label: { line(arrow: true) }.buttonStyle(Sink()).accessibilityIdentifier("open-\(row.id)")
        case .share: ShareLink(item: row.text) { line(arrow: false) }.buttonStyle(Sink()).accessibilityIdentifier("share-\(row.id)")
        case .link: if let url = URL(string: row.id), url.scheme == "https" { Link(destination: url) { line(arrow: false) }.buttonStyle(Sink()) }
        case .item, .info: card { HStack(alignment: row.kind == .info ? .top : .center, spacing: 13) { picture; words; Spacer(minLength: 0) } }
        case .motd: Motd(raw: row.motd).frame(maxWidth: .infinity, alignment: .leading).padding(16).background(Cut(corner: 12).fill(Color(0x05050A))).glass(12)
        case .colors: card { words; Swatches(picks: row.picks) { send(row, $0) }.disabled(working) }
        case .picture: PictureRow(working: working, label: line(arrow: false)) { send(row, $0) }
        }
    }

    private func card<Inside: View>(@ViewBuilder _ inside: () -> Inside) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            inside()
            if !row.buttons.isEmpty {
                Flow(spacing: 8) { ForEach(row.buttons) { small($0) } }
            }
        }
        .padding(14)
        .frame(maxWidth: .infinity, alignment: .leading)
        .glass(12, lit: row.color)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("row-\(row.id)")
    }

    /// Buttons that belong to a row.
    @ViewBuilder
    private func small(_ button: Row) -> some View {
        switch button.kind {
        case .button: Button { ask(button) } label: { face(button) }.buttonStyle(.plain).disabled(button.off || working).accessibilityIdentifier("do-\(button.id)")
        case .page: Button { open(Stop(button.id, button.text)) } label: { face(button) }.buttonStyle(.plain).accessibilityIdentifier("open-\(button.id)")
        case .link: if let url = URL(string: button.id), url.scheme == "https" { Link(destination: url) { face(button) }.buttonStyle(.plain) }
        default: EmptyView()
        }
    }

    private func face(_ button: Row) -> some View {
        let main = button.style == "main"
        return HStack(spacing: 7) {
            if !button.symbol.isEmpty { Image(systemName: button.symbol).font(.system(size: 13, weight: .bold)) }
            Text(verbatim: button.title).font(.vox(14, .semibold, for: .subheadline)).lineLimit(1)
        }
        .foregroundStyle(main ? Color.night : button.symbol == "trash" ? Color.alarm : Color.soft)
        .padding(.horizontal, 14).frame(minHeight: 38)
        .background {
            if main {
                Cut(corner: 9).fill(LinearGradient(colors: [look.hues.a, look.hues.c], startPoint: .leading, endPoint: .trailing)).glow(look.hues.a, 5)
            } else {
                Cut(corner: 9).fill(Color.white.opacity(0.07))
            }
        }
        .opacity(working ? 0.5 : 1)
        .contentShape(Rectangle())
    }

    /// A whole row to tap.
    private func line(arrow: Bool) -> some View {
        let main = row.style == "main"
        return HStack(spacing: tall ? 9 : 14) {
            if !row.symbol.isEmpty {
                Image(systemName: row.symbol).font(.system(size: 18, weight: .semibold)).foregroundStyle(main ? Color.night : row.style == "danger" ? Color.alarm : row.color ?? look.hues.a).frame(width: tall ? 24 : 30)
            }
            if row.motd.isEmpty {
                VStack(alignment: .leading, spacing: 3) {
                    Text(verbatim: row.title).font(.vox(16, .semibold)).foregroundStyle(main ? Color.night : row.style == "danger" ? Color.alarm : .white).multilineTextAlignment(.leading)
                    if !row.note.isEmpty { Text(verbatim: row.note).font(.vox(13, for: .footnote)).foregroundStyle(main ? Color.night.opacity(0.8) : Color.muted).multilineTextAlignment(.leading) }
                }
                .fixedSize(horizontal: false, vertical: true)
            } else {
                Motd(raw: row.motd)
            }
            Spacer(minLength: 0)
            if !row.mark.isEmpty { mark }
            if working { ProgressView().tint(main ? Color.night : look.hues.a) } else if arrow { Image(systemName: "chevron.right").font(.system(size: 13, weight: .bold)).foregroundStyle(Color.muted) }
        }
        .padding(tall ? 11 : 14)
        .frame(maxWidth: .infinity, minHeight: 52, maxHeight: tall ? .infinity : nil, alignment: .leading)
        .background { if main { Cut(corner: 12).fill(LinearGradient(colors: [look.hues.a, look.hues.c, look.hues.b], startPoint: .leading, endPoint: .trailing)).glow(look.hues.a, 8) } }
        .modifier(Glass(on: !main, lit: row.color))
    }

    private struct Glass: ViewModifier {
        let on: Bool
        let lit: Color?
        func body(content: Content) -> some View { if on { content.glass(12, lit: lit) } else { content } }
    }

    @ViewBuilder
    private var picture: some View {
        if let art = row.art {
            Image(uiImage: art).resizable().interpolation(art.size.width < 90 ? .none : .high).scaledToFit().frame(width: 44, height: 44).clipShape(Cut(corner: 7))
        } else if !row.symbol.isEmpty {
            Image(systemName: row.symbol).font(.system(size: 19, weight: .semibold)).foregroundStyle(row.color ?? look.hues.a).frame(width: row.kind == .info ? 26 : 36)
        }
    }

    private var words: some View {
        VStack(alignment: .leading, spacing: 4) {
            if !row.title.isEmpty || !row.mark.isEmpty {
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Text(verbatim: row.title).font(.vox(16, .semibold)).foregroundStyle(.white).fixedSize(horizontal: false, vertical: true)
                    if !row.mark.isEmpty { mark }
                }
            }
            if !row.note.isEmpty { Text(verbatim: row.note).font(.vox(row.title.isEmpty ? 15 : 13, for: row.title.isEmpty ? .body : .footnote)).foregroundStyle(row.title.isEmpty ? Color.soft : Color.muted).fixedSize(horizontal: false, vertical: true).textSelection(.enabled) }
            if !row.more.isEmpty { Text(verbatim: row.more).font(.vox(12, for: .caption)).foregroundStyle(Color.muted.opacity(0.85)) }
        }
    }

    private var mark: some View {
        Text(verbatim: row.mark).font(.vox(12, .semibold, for: .caption)).foregroundStyle(row.color ?? Color.ready).lineLimit(1)
    }
}

/// Something to write, with a button that appears when it has changed.
private struct TextRow: View {
    @Environment(\.look) private var look
    @FocusState private var typing: Bool
    @State private var text = ""
    let row: Row
    @Binding var writing: Bool
    let save: (String) -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            VStack(alignment: .leading, spacing: 3) {
                Text(verbatim: row.title).font(.vox(16, .semibold)).foregroundStyle(.white).fixedSize(horizontal: false, vertical: true)
                if !row.note.isEmpty { Text(verbatim: row.note).font(.vox(13, for: .footnote)).foregroundStyle(Color.muted).fixedSize(horizontal: false, vertical: true) }
            }
            HStack(alignment: .bottom, spacing: 8) {
                Entry(hint: row.hint, lines: row.lines, secret: row.secret, name: "text-\(row.id)", text: $text, focus: $typing) { if text != row.value { save(text) } }
                if text != row.value {
                    Button {
                        typing = false
                        save(text)
                    } label: { Image(systemName: "checkmark").font(.system(size: 16, weight: .bold)).foregroundStyle(Color.night).frame(width: 46, height: 46).background(Cut(corner: 9).fill(look.hues.a)) }
                        .buttonStyle(Sink())
                        .accessibilityLabel("Save")
                        .accessibilityIdentifier("save-\(row.id)")
                }
            }
        }
        .onAppear { text = row.value }
        .onChange(of: row.value) { if !typing { text = row.value } }
        .onChange(of: typing) { writing = typing }
        .animation(.spring(duration: 0.3), value: text != row.value)
    }
}

/// A field for one line or for several.
private struct Entry: View {
    let hint: String
    let lines: Int
    var secret = false
    let name: String
    @Binding var text: String
    var focus: FocusState<Bool>.Binding
    var done: () -> Void = {}

    var body: some View {
        Group {
            if secret {
                SecureField("", text: $text, prompt: prompt).onSubmit(done)
            } else if lines > 1 {
                TextField("", text: $text, prompt: prompt, axis: .vertical).lineLimit(lines...max(lines, 6))
            } else {
                TextField("", text: $text, prompt: prompt).submitLabel(.done).onSubmit(done)
            }
        }
        .font(.vox(16)).foregroundStyle(.white)
        .textInputAutocapitalization(.never).autocorrectionDisabled()
        .focused(focus)
        .accessibilityIdentifier(name)
        .padding(.horizontal, 12).padding(.vertical, 11)
        .frame(minHeight: 46)
        .background(Cut(corner: 9).fill(Color.white.opacity(0.07)))
    }

    private var prompt: Text { Text(verbatim: hint).foregroundStyle(Color.muted.opacity(0.7)) }
}

/// The question before something happens, with everything the computer has to know.
private struct FormView: View {
    @Environment(\.dismiss) private var dismiss
    @Environment(\.look) private var look
    @State private var high: CGFloat = 300
    @State private var texts: [String]
    @State private var who: String?
    @FocusState private var typing: Bool
    let form: Row.Form
    let send: (String, String) -> Void

    init(form: Row.Form, send: @escaping (String, String) -> Void) {
        self.form = form
        self.send = send
        _texts = State(initialValue: form.fields.map(\.value))
        _who = State(initialValue: form.who.count == 1 ? form.who[0].id : nil)
    }

    /// The reason for a kick may stay empty. A field with an example wants to be filled.
    private var ready: Bool {
        (form.who.isEmpty || who != nil) && zip(form.fields, texts).allSatisfy { $0.hint.isEmpty && form.danger || !$1.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
    }

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text(verbatim: form.title).font(.vox(22, .bold, for: .title2)).foregroundStyle(.white).accessibilityAddTraits(.isHeader)
                if !form.text.isEmpty { Text(verbatim: form.text).font(.vox(16)).foregroundStyle(Color.soft).fixedSize(horizontal: false, vertical: true) }
                if !form.who.isEmpty {
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 110), spacing: 8)], spacing: 8) {
                        ForEach(form.who) { person in Chip(word: person.word, on: who == person.id) { who = person.id }.accessibilityIdentifier("who-\(person.id)") }
                    }
                }
                ForEach(form.fields.indices, id: \.self) { at in
                    Entry(hint: form.fields[at].hint, lines: form.fields[at].lines, name: "field-\(at)", text: $texts[at], focus: $typing) { if form.fields.count == 1, ready { finish() } }
                }
                Button(action: finish) { Text(verbatim: form.yes).frame(maxWidth: .infinity) }
                    .buttonStyle(.vox(form.danger ? .danger : .main)).disabled(!ready).accessibilityIdentifier("answer")
                Button { dismiss() } label: { Text("Cancel").frame(maxWidth: .infinity) }.buttonStyle(.vox).accessibilityIdentifier("cancel")
            }
            .padding(24)
            .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { high = $0 }
        }
        .scrollBounceBehavior(.basedOnSize)
        .presentationDetents([.height(high)])
        .presentationDragIndicator(.visible)
        .presentationBackground(Color.card)
        .preferredColorScheme(.dark)
    }

    private func finish() {
        dismiss()
        let value = texts.count > 1 ? (try? JSONSerialization.data(withJSONObject: texts)).map { String(decoding: $0, as: UTF8.self) } ?? "" : texts.first ?? ""
        send(value, who ?? "")
    }
}

/// Colors and blends to tap.
private struct Swatches: View {
    let picks: [Option.Pick]
    let pick: (String) -> Void

    var body: some View {
        LazyVGrid(columns: [GridItem(.adaptive(minimum: 40), spacing: 8)], spacing: 8) {
            ForEach(picks) { swatch in
                Button { pick(swatch.id) } label: {
                    Cut(corner: 8).fill(LinearGradient(colors: swatch.id.split(separator: ",").compactMap { Motd.color(String($0)) }, startPoint: .leading, endPoint: .trailing))
                        .overlay(Cut(corner: 8).strokeBorder(Color.white.opacity(0.18), lineWidth: 1))
                        .frame(height: 38)
                }
                .buttonStyle(Sink())
                .accessibilityLabel(Text(verbatim: swatch.id))
                .accessibilityIdentifier("color-\(swatch.id)")
            }
        }
    }
}

/// A picture from the photos of this device. iOS shows the choice itself, so the app never sees the others.
private struct PictureRow<Words: View>: View {
    @State private var item: PhotosPickerItem?
    let working: Bool
    let label: Words
    let send: (String) -> Void

    var body: some View {
        PhotosPicker(selection: $item, matching: .images) { label }
            .buttonStyle(Sink())
            .disabled(working)
            .accessibilityIdentifier("photo")
            .onChange(of: item) { _, now in
                guard let now else { return }
                item = nil
                Task {
                    if let data = try? await now.loadTransferable(type: Data.self), let picture = UIImage(data: data) { send(Self.small(picture)) }
                }
            }
    }

    /// Minecraft shows 64 by 64 points. Twice as many leave room for a good reduction and still fit into one message.
    private static func small(_ picture: UIImage) -> String {
        let side: CGFloat = 128, scale = side / min(picture.size.width, picture.size.height)
        let size = CGSize(width: picture.size.width * scale, height: picture.size.height * scale)
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        let result = UIGraphicsImageRenderer(size: CGSize(width: side, height: side), format: format).image { _ in
            picture.draw(in: CGRect(x: (side - size.width) / 2, y: (side - size.height) / 2, width: size.width, height: size.height))
        }
        let png = result.pngData() ?? Data()
        return (png.count < 40000 ? png : result.jpegData(compressionQuality: 0.85) ?? png).base64EncodedString()
    }
}

/// A text of the server list in its colors.
struct Motd: View {
    let raw: String

    private static let colors: [Character: UInt32] = ["0": 0x000000, "1": 0x0000AA, "2": 0x00AA00, "3": 0x00AAAA, "4": 0xAA0000, "5": 0xAA00AA, "6": 0xFFAA00, "7": 0xAAAAAA,
                                                      "8": 0x555555, "9": 0x5555FF, "a": 0x55FF55, "b": 0x55FFFF, "c": 0xFF5555, "d": 0xFF55FF, "e": 0xFFFF55, "f": 0xFFFFFF]

    static func color(_ hex: String) -> Color? {
        UInt32(hex.dropFirst(), radix: 16).map { Color($0) }
    }

    var body: some View {
        Text(Motd.read(raw)).multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
    }

    static func read(_ raw: String) -> AttributedString {
        var result = AttributedString(), color = Color(0xAAAAAA), styles: Set<Character> = [], piece = ""
        func close() {
            guard !piece.isEmpty else { return }
            var part = AttributedString(piece)
            part.foregroundColor = color
            part.font = styles.contains("o") ? .vox(16, styles.contains("l") ? .bold : .medium).italic() : .vox(16, styles.contains("l") ? .bold : .medium)
            if styles.contains("n") { part.underlineStyle = .single }
            if styles.contains("m") { part.strikethroughStyle = .single }
            result += part
            piece = ""
        }
        let letters = Array(raw)
        var at = 0
        while at < letters.count {
            guard letters[at] == "§", at + 1 < letters.count else {
                piece.append(letters[at])
                at += 1
                continue
            }
            close()
            let code = Character(letters[at + 1].lowercased())
            if code == "#", at + 7 < letters.count, let exact = Motd.color(String(letters[(at + 1)...(at + 7)])) {
                color = exact
                styles = []
                at += 8
                continue
            }
            if let classic = colors[code] {
                color = Color(classic)
                styles = []
            } else if code == "r" {
                color = Color(0xAAAAAA)
                styles = []
            } else {
                styles.insert(code)
            }
            at += 2
        }
        close()
        return result
    }
}

/// Buttons side by side. What does not fit goes into the next line.
struct Flow: Layout {
    var spacing: CGFloat = 8

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let spots = place(subviews, proposal.width ?? .infinity)
        return CGSize(width: spots.map(\.maxX).max() ?? 0, height: spots.map(\.maxY).max() ?? 0)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        for (view, spot) in zip(subviews, place(subviews, bounds.width)) {
            view.place(at: CGPoint(x: bounds.minX + spot.minX, y: bounds.minY + spot.minY), proposal: ProposedViewSize(spot.size))
        }
    }

    private func place(_ views: Subviews, _ width: CGFloat) -> [CGRect] {
        var x: CGFloat = 0, y: CGFloat = 0, high: CGFloat = 0
        return views.map { view in
            var size = view.sizeThatFits(.unspecified)
            size.width = min(size.width, width)
            if x > 0, x + size.width > width {
                x = 0
                y += high + spacing
                high = 0
            }
            defer {
                x += size.width + spacing
                high = max(high, size.height)
            }
            return CGRect(origin: CGPoint(x: x, y: y), size: size)
        }
    }
}

/// Pages that open above another one: the commands behind the console, and one player.
struct PageSheet: View {
    @Environment(\.dismiss) private var dismiss
    @Environment(\.look) private var look
    @State private var path: [Stop] = []
    @State private var titles: [Stop: String] = [:]
    @State private var writing = false
    @State private var notice: String?
    let computer: Computer
    let id: String
    let first: Stop

    var body: some View {
        let stop = path.last ?? first
        VStack(spacing: 10) {
            HStack(spacing: 10) {
                if !path.isEmpty {
                    Button { path.removeLast() } label: { Image(systemName: "chevron.left").font(.system(size: 16, weight: .bold)).foregroundStyle(look.hues.a).frame(width: 40, height: 44).contentShape(Rectangle()) }.accessibilityLabel("Back")
                }
                Text(verbatim: titles[stop] ?? "").font(.vox(22, .bold, for: .title2)).foregroundStyle(.white).lineLimit(1).minimumScaleFactor(0.7).accessibilityAddTraits(.isHeader)
                Spacer()
                Button { dismiss() } label: { Image(systemName: "xmark").font(.system(size: 15, weight: .bold)).foregroundStyle(Color.soft).frame(width: 44, height: 44).glass(10) }
                    .accessibilityLabel("Close").accessibilityIdentifier("close")
            }
            if let server = computer.server(id), case .page(let key, let text) = stop {
                PageView(computer: computer, server: server, key: key, find: text, writing: $writing, notice: $notice, title: Binding { titles[stop] ?? "" } set: { titles[stop] = $0 }, leave: leave) { path.append($0) }
                    .id(stop)
            }
        }
        .padding(.horizontal, 18).padding(.top, 20)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
        .toast($notice)
        .presentationDetents([.large])
        .presentationDragIndicator(.visible)
        .presentationBackground(Color.card)
        .preferredColorScheme(.dark)
    }

    private func leave() {
        if path.isEmpty { dismiss() } else { path.removeLast() }
    }
}
