import SwiftUI

/// One server: the orb, its console, its players and everything that can be set.
struct ServerView: View {
    enum Page: CaseIterable {
        case home, console, players, more

        var word: LocalizedStringKey {
            switch self {
            case .home: "Home"
            case .console: "Console"
            case .players: "Players"
            case .more: "More"
            }
        }

        var symbol: String {
            switch self {
            case .home: "power"
            case .console: "terminal"
            case .players: "person.2"
            case .more: "slider.horizontal.3"
            }
        }
    }

    private enum Question: Identifiable {
        case stop, restart, kill
        var id: Self { self }
    }

    let computer: Computer
    let id: String

    @Environment(\.look) private var look
    @Environment(\.dismiss) private var dismiss
    @Environment(\.horizontalSizeClass) private var width
    @State private var page = Page.home
    @State private var question: Question?
    @State private var notice: String?
    @State private var people: [Person] = []
    @State private var waiting = false
    @State private var path: [Stop] = []
    @State private var writing = false
    @Namespace private var space

    var body: some View {
        whole
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(Liquid())
            .toolbar(.hidden, for: .navigationBar)
            .task(id: computer.here) {
                if computer.here { await computer.watch(id) }
            }
            .onDisappear { computer.leave(id) }
            .toast($notice, above: width == .regular || page == .console && typing || page == .more && writing ? 0 : 66)
            .sheet(item: $question) { choice($0) }
            .onChange(of: computer.server(id)?.news) { _, now in
                if let now { notice = now.text }
            }
            .sensoryFeedback(trigger: computer.server(id)?.phase) { _, now in feel(now) }
    }

    @ViewBuilder
    private var whole: some View {
        if let server = computer.server(id) {
            content(server)
        } else {
            Text(Trouble("gone").text).font(.vox(16)).foregroundStyle(Color.soft).padding(30)
        }
    }

    private func choice(_ question: Question) -> Choice {
        switch question {
        case .stop:
            Choice(title: "Stop the server?", text: "Players are online. They are disconnected after the world has been saved.", answers: [.init("Stop", .danger) { wish("stop") }])
        case .restart:
            Choice(title: "Restart the server?", text: "Players are disconnected for a moment. The world is saved first.", answers: [.init("Restart", .main) { wish("restart") }])
        case .kill:
            Choice(title: "Force stop?", text: "Anything since the last save is lost. Only do this if saving hangs.", answers: [.init("Force stop", .danger) { wish("kill") }])
        }
    }

    /// The device taps back when a server is up, and in another way when it crashed.
    private func feel(_ phase: Server.Phase?) -> SensoryFeedback? {
        switch phase {
        case .online: .success
        case .crashed: .error
        default: nil
        }
    }

    @ViewBuilder
    private func content(_ server: Server) -> some View {
        VStack(spacing: 14) {
            head(server)
            if width == .regular {
                // Room for everything at once on an iPad.
                HStack(alignment: .top, spacing: 18) {
                    ScrollView { home(server) }.scrollBounceBehavior(.basedOnSize).frame(width: 360).mask { Fade(top: 12, bottom: 18) }
                    VStack(spacing: 14) {
                        tabs([.console, .players, .more])
                        switch page {
                        case .players: crowd(server)
                        case .more: more(server)
                        default: console(server)
                        }
                    }
                }
                .padding(.horizontal, 20)
            } else {
                switch page {
                case .home: ScrollView { home(server).padding(.horizontal, 20) }.mask { Fade(bottom: 18).padding(.top, -60) }
                case .console: console(server).padding(.horizontal, 12)
                case .players: crowd(server).padding(.horizontal, 20)
                case .more: more(server).padding(.horizontal, 16)
                }
                if page == .console ? !typing : page == .more ? !writing : true { tabs(Page.allCases).padding(.horizontal, 20).padding(.bottom, 6) }
            }
        }
        .animation(.spring(duration: 0.4, bounce: 0.15), value: page)
    }

    @State private var typing = false

    private func console(_ server: Server) -> some View {
        ConsoleView(computer: computer, server: server, typing: $typing, notice: $notice)
    }

    private func crowd(_ server: Server) -> some View {
        PeopleView(computer: computer, server: server, people: $people, notice: $notice)
    }

    private func more(_ server: Server) -> some View {
        MoreView(computer: computer, server: server, path: $path, writing: $writing, notice: $notice)
    }

    private func head(_ server: Server) -> some View {
        HStack(spacing: 12) {
            Button { dismiss() } label: {
                Image(systemName: "chevron.left").font(.system(size: 18, weight: .bold)).foregroundStyle(.white).frame(width: 46, height: 46).glass(10)
            }
            .accessibilityLabel("Back")
            .accessibilityIdentifier("back")
            ServerIcon(server: server, side: 42)
            VStack(alignment: .leading, spacing: 1) {
                Text(server.name).font(.vox(20, .bold, for: .title3)).foregroundStyle(.white).lineLimit(1)
                if computer.here {
                    Lamp(word: server.phase.word, color: server.phase.color)
                } else {
                    Lamp(word: "Connecting…", color: .waiting)
                }
            }
            Spacer()
        }
        .padding(.horizontal, 20)
        .padding(.top, 8)
    }

    /// The liquid flows to the page that was tapped.
    private func tabs(_ pages: [Page]) -> some View {
        let shown = pages.contains(page) ? page : pages[0]
        return HStack(spacing: 4) {
            ForEach(pages, id: \.self) { item in
                Button {
                    if item == .more, page == .more { path = [] }  // A second tap leads back to the overview, as everywhere on iOS.
                    page = item
                } label: {
                    // Four words do not fit beside their symbols on a phone.
                    let row = pages.count > 3 ? AnyLayout(VStackLayout(spacing: 3)) : AnyLayout(HStackLayout(spacing: 7))
                    row {
                        Image(systemName: item.symbol).font(.system(size: 14, weight: .bold)).frame(height: 18)
                        Text(item.word).font(.vox(pages.count > 3 ? 13 : 15, .semibold)).lineLimit(1).minimumScaleFactor(0.7)
                    }
                    .foregroundStyle(item == shown ? Color.night : Color.soft)
                    .frame(maxWidth: .infinity, minHeight: 46)
                    .background {
                        if item == shown {
                            Cut(corner: 11).fill(LinearGradient(colors: [look.hues.a, look.hues.c], startPoint: .leading, endPoint: .trailing)).glow(look.hues.a, 7).matchedGeometryEffect(id: "drop", in: space)
                        }
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(item == shown ? .isSelected : [])
                .accessibilityIdentifier("tab-\(item)")
            }
        }
        .padding(5)
        .glass(14)
        .sensoryFeedback(.selection, trigger: page)
        .animation(.spring(duration: 0.45, bounce: 0.3), value: page)
    }

    // MARK: Home

    private func home(_ server: Server) -> some View {
        VStack(spacing: 16) {
            Orb(phase: server.phase) { tap(server) }
                .frame(maxWidth: 272)
                .aspectRatio(1, contentMode: .fit)
                .disabled(!computer.here || waiting)
            if !server.trouble.isEmpty, server.phase == .crashed {
                VStack(alignment: .leading, spacing: 8) {
                    Text("What went wrong").font(.vox(17, .bold, for: .headline)).foregroundStyle(.white)
                    ForEach(server.trouble, id: \.self) { Text($0).font(.vox(15)).foregroundStyle(Color.soft).fixedSize(horizontal: false, vertical: true) }
                    if server.pages {
                        Button {
                            path = [.page("trouble")]
                            page = .more
                        } label: { Text("What helps").frame(maxWidth: .infinity) }.buttonStyle(.vox(.main)).padding(.top, 6).accessibilityIdentifier("what-helps")
                    }
                }
                .padding(16).frame(maxWidth: .infinity, alignment: .leading).glass(lit: .alarm)
                // The console may not know yet which language this phone speaks. After this it does, and says it again.
                .task { if server.pages { _ = try? await computer.ask("pages", ["server": server.id]) } }
            }
            HStack(spacing: 12) {
                fact("Players", server.running ? "\(server.players.count) / \(server.slots)" : "–", "person.2.fill")
                TimelineView(.periodic(from: .now, by: 1)) { now in
                    fact("Online for", server.since.map { ServerView.span(now.date.timeIntervalSince($0)) } ?? "–", "clock.fill")
                }
                fact("Memory", server.used > 0 ? ServerView.memory(server.used) : "–", "memorychip.fill")
            }
            if !server.invitation.isEmpty {
                ShareLink(item: server.invitation) {
                    HStack(spacing: 12) {
                        Image(systemName: "square.and.arrow.up").foregroundStyle(look.hues.a)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(server.address.isEmpty ? "Address in your home network" : "Address for friends").font(.vox(13, for: .footnote)).foregroundStyle(Color.muted)
                            Text(server.invitation).font(.vox(16, .semibold)).foregroundStyle(.white).lineLimit(1).minimumScaleFactor(0.6)
                        }
                        Spacer()
                    }
                    .padding(14).glass()
                }
                .buttonStyle(Sink())
            }
            HStack(spacing: 12) {
                Button { server.players.isEmpty ? wish("restart") : ask(.restart) } label: { Label("Restart", systemImage: "arrow.clockwise").frame(maxWidth: .infinity) }
                    .disabled(server.phase != .online)
                    .accessibilityIdentifier("restart")
                Button { wish("backup", say: "The backup is being made.") } label: { Label(server.backup ? "Backing up…" : "Back up", systemImage: "externaldrive.badge.checkmark").frame(maxWidth: .infinity) }
                    .disabled(!server.open || server.backup)
                    .accessibilityIdentifier("backup")
            }
            .buttonStyle(.vox)
            if server.running {
                Button { ask(.kill) } label: { Label("Force stop", systemImage: "exclamationmark.octagon").frame(maxWidth: .infinity) }.buttonStyle(.vox(.danger))
            }
        }
        .padding(.vertical, 10)
        .disabled(!computer.here)
        .animation(.spring(duration: 0.5), value: server.phase)
    }

    private func fact(_ word: LocalizedStringKey, _ value: String, _ symbol: String) -> some View {
        VStack(spacing: 5) {
            Image(systemName: symbol).font(.system(size: 14)).foregroundStyle(look.hues.a).frame(height: 18)
            Text(verbatim: value).font(.vox(18, .bold, for: .headline)).monospacedDigit().foregroundStyle(.white).lineLimit(1).minimumScaleFactor(0.6)
            Text(word).font(.vox(12, for: .caption)).foregroundStyle(Color.muted).lineLimit(1).minimumScaleFactor(0.7)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, 13)
        .glass(12)
        .accessibilityElement(children: .combine)
    }

    static func span(_ seconds: TimeInterval) -> String {
        let all = max(0, Int(seconds))
        return all < 3600 ? String(format: "%d:%02d", all / 60, all % 60) : String(format: "%d:%02d:%02d", all / 3600, all / 60 % 60, all % 60)
    }

    static func memory(_ megabytes: Int) -> String {
        megabytes < 1000 ? "\(megabytes) MB" : (Double(megabytes) / 1024).formatted(.number.precision(.fractionLength(1))) + " GB"
    }

    // MARK: Wishes

    private func tap(_ server: Server) {
        if server.phase == .online || server.phase == .starting {
            server.players.isEmpty ? wish("stop") : ask(.stop)
        } else {
            wish("start")
        }
    }

    private func ask(_ question: Question) {
        self.question = question
    }

    private func wish(_ what: String, say: LocalizedStringResource? = nil) {
        waiting = true
        notice = nil
        Task {
            defer { waiting = false }
            do {
                try await computer.ask(what, ["server": id])
                if let say { notice = String(localized: say) }
            } catch {
                notice = (error as? Trouble)?.text
            }
        }
    }
}
