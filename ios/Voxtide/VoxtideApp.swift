import SwiftUI

@main
struct VoxtideApp: App {
    @State private var shelf = Shelf()
    @AppStorage("look") private var look = Look.neon
    @AppStorage("calm") private var calm = false
    @Environment(\.scenePhase) private var phase
    @Environment(\.accessibilityReduceMotion) private var still

    var body: some Scene {
        WindowGroup {
            HomeView()
                .environment(shelf)
                .environment(\.look, look)
                .environment(\.calm, calm || still)
                .tint(look.hues.a)
                .preferredColorScheme(.dark)
        }
        .onChange(of: phase, initial: true) { _, now in
            switch now {
            case .active: shelf.wake()
            case .background: shelf.rest()
            default: break
            }
        }
    }
}

/// All computers and their servers.
struct HomeView: View {
    @Environment(Shelf.self) private var shelf
    @Environment(\.look) private var look
    @State private var path: [Place] = []
    @State private var pairing: Pairing?
    @State private var settings = false
    @State private var leaving: Computer?

    /// A server on a computer.
    struct Place: Hashable {
        let computer, server: String
    }

    struct Pairing: Identifiable {
        let id = UUID()
        var invitation: Invitation?
    }

    var body: some View {
        @Bindable var shelf = shelf
        NavigationStack(path: $path) {
            ScrollView {
                VStack(alignment: .leading, spacing: 26) {
                    header
                    if shelf.computers.isEmpty {
                        Welcome { pairing = Pairing() }
                    }
                    ForEach(shelf.computers) { computer in
                        section(computer)
                    }
                }
                .padding(.horizontal, 20)
                .padding(.vertical, 12)
                .frame(maxWidth: 1100)
                .frame(maxWidth: .infinity)
            }
            .mask { Fade(top: 12).ignoresSafeArea(edges: [.horizontal, .bottom]) }  // Nothing rolls under the clock.
            .refreshable {
                for computer in shelf.computers { await computer.refresh() }
            }
            .background(Liquid())
            .toolbar(.hidden, for: .navigationBar)
            .navigationDestination(for: Place.self) { place in
                if let computer = shelf.computers.first(where: { $0.id == place.computer }) {
                    ServerView(computer: computer, id: place.server)
                }
            }
        }
        .toast($shelf.notice)
        .sheet(item: $pairing) { pairing in
            PairView(invitation: pairing.invitation).environment(shelf).environment(\.look, look)
        }
        .sheet(isPresented: $settings) {
            SettingsView().environment(\.look, look)
        }
        .sheet(item: $leaving) { computer in
            Choice(title: "Remove this computer?", text: "This device can then no longer control its servers. The servers themselves stay as they are.", answers: [
                .init("Remove", .danger) { shelf.remove(computer) }
            ])
        }
        .onOpenURL { url in
            // From the camera app, or from a link that the person sent to this device.
            if let invitation = Invitation(url.absoluteString) {
                settings = false
                leaving = nil
                path = []
                pairing = Pairing(invitation: invitation)
            } else {
                shelf.notice = String(localized: "This is not a code from Voxtide.")
            }
        }
        .onChange(of: shelf.computers.map(\.id)) { _, left in
            path.removeAll { !left.contains($0.computer) }
        }
    }

    private var header: some View {
        HStack(spacing: 12) {
            Image("Logo").resizable().scaledToFit().frame(width: 44, height: 44).accessibilityHidden(true)
            Title(text: "Voxtide")
            Spacer()
            Button { settings = true } label: {
                Image(systemName: "paintpalette").font(.system(size: 18, weight: .semibold)).frame(width: 46, height: 46).glass(10)
            }
            .accessibilityLabel("Look")
            .accessibilityIdentifier("look")
            if !shelf.computers.isEmpty {
                Button { pairing = Pairing() } label: {
                    Image(systemName: "plus").font(.system(size: 18, weight: .bold)).frame(width: 46, height: 46).glass(10)
                }
                .accessibilityLabel("Pair a computer")
                .accessibilityIdentifier("pair")
            }
        }
        .foregroundStyle(.white)
    }

    private func section(_ computer: Computer) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(spacing: 10) {
                Image(systemName: computer.card.system == "Mac" ? "macwindow" : "desktopcomputer").foregroundStyle(look.hues.a)
                VStack(alignment: .leading, spacing: 1) {
                    Text(computer.card.name).font(.vox(19, .bold, for: .title3)).foregroundStyle(.white).lineLimit(1)
                    standing(computer)
                }
                Spacer()
                Menu {
                    Button("Remove this computer", systemImage: "trash", role: .destructive) { leaving = computer }
                } label: {
                    Image(systemName: "ellipsis").font(.system(size: 17, weight: .bold)).foregroundStyle(Color.soft).frame(width: 44, height: 44).contentShape(Rectangle())
                }
                .accessibilityLabel("More")
            }
            if case .lost(let trouble) = computer.standing {
                VStack(alignment: .leading, spacing: 12) {
                    Text(trouble.text).font(.vox(15)).foregroundStyle(Color.soft).fixedSize(horizontal: false, vertical: true)
                    if trouble.code == "stranger" {
                        Button("Scan a new code") { pairing = Pairing() }.buttonStyle(.vox(.main))
                    }
                }
                .padding(16)
                .frame(maxWidth: .infinity, alignment: .leading)
                .glass(lit: .alarm)
            } else if computer.here, computer.servers.isEmpty {
                Text("There is no server on this computer yet. Create one there, and it appears here.").font(.vox(15)).foregroundStyle(Color.soft).padding(16).frame(maxWidth: .infinity, alignment: .leading).glass()
            }
            LazyVGrid(columns: [GridItem(.adaptive(minimum: 320), spacing: 14)], spacing: 14) {
                ForEach(computer.servers) { server in
                    NavigationLink(value: Place(computer: computer.id, server: server.id)) {
                        ServerCard(server: server)
                    }
                    .buttonStyle(Sink())
                    .accessibilityIdentifier("server-\(server.name)")
                }
            }
            .disabled(!computer.here)
            .opacity(computer.here ? 1 : 0.45)
            .animation(.easeOut(duration: 0.3), value: computer.here)
        }
    }

    @ViewBuilder
    private func standing(_ computer: Computer) -> some View {
        switch computer.standing {
        case .here: Lamp(word: "Connected", color: .ready)
        case .looking, .resting: Lamp(word: "Looking for it…", color: .waiting)
        case .lost: Lamp(word: "Not reachable", color: .alarm)
        }
    }
}

/// A card gives way under the finger.
struct Sink: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .scaleEffect(configuration.isPressed ? 0.97 : 1)
            .brightness(configuration.isPressed ? 0.06 : 0)
            .animation(.spring(duration: 0.3, bounce: 0.4), value: configuration.isPressed)
    }
}

private struct ServerCard: View {
    @Environment(\.look) private var look
    let server: Server

    var body: some View {
        HStack(spacing: 14) {
            ServerIcon(server: server, side: 56)
            VStack(alignment: .leading, spacing: 4) {
                Text(server.name).font(.vox(18, .semibold, for: .headline)).foregroundStyle(.white).lineLimit(1)
                Text(verbatim: "\(server.loader) \(server.game)").font(.vox(13, for: .footnote)).foregroundStyle(Color.muted).lineLimit(1)
                Lamp(word: server.phase.word, color: server.phase.color)
            }
            Spacer(minLength: 4)
            if server.phase == .online {
                VStack(spacing: 0) {
                    Text(verbatim: "\(server.players.count)").font(.vox(24, .bold, for: .title2)).foregroundStyle(look.hues.a).contentTransition(.numericText())
                    Text(verbatim: "/ \(server.slots)").font(.vox(12, for: .caption)).foregroundStyle(Color.muted)
                }
                .accessibilityElement(children: .ignore)
                .accessibilityLabel("Players")
                .accessibilityValue(Text(verbatim: "\(server.players.count) / \(server.slots)"))
            }
            Image(systemName: "chevron.right").font(.system(size: 14, weight: .bold)).foregroundStyle(Color.muted)
        }
        .padding(14)
        .glass(16, lit: server.phase == .online ? .ready : nil)
    }
}

struct ServerIcon: View {
    @Environment(\.look) private var look
    let server: Server
    let side: CGFloat

    var body: some View {
        Group {
            if let icon = server.icon.flatMap(UIImage.init(data:)) {
                Image(uiImage: icon).resizable().interpolation(.none).scaledToFill()
            } else {
                ZStack {
                    LinearGradient(colors: [look.hues.a.opacity(0.35), look.hues.b.opacity(0.35)], startPoint: .topLeading, endPoint: .bottomTrailing)
                    Text(verbatim: String(server.name.prefix(1)).uppercased()).font(.vox(side * 0.46, .bold)).foregroundStyle(.white)
                }
            }
        }
        .frame(width: side, height: side)
        .clipShape(Cut(corner: side * 0.2))
        .accessibilityHidden(true)
    }
}

/// The first page: three steps to the first computer.
private struct Welcome: View {
    @Environment(\.look) private var look
    let pair: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 20) {
            Text("Your Minecraft servers, in your hand.").font(.vox(24, .bold, for: .title)).foregroundStyle(.white).fixedSize(horizontal: false, vertical: true)
            Text("Voxtide runs your servers on your Windows PC or Mac. Pair it once, then start, stop and look after them from here.").font(.vox(16)).foregroundStyle(Color.soft).fixedSize(horizontal: false, vertical: true)
            step(1, "Open Voxtide on your computer and choose Phone.")
            step(2, "Turn on Control from your phone.")
            step(3, "Scan the code that appears there.")
            Button(action: pair) {
                Label("Scan the code", systemImage: "qrcode.viewfinder").frame(maxWidth: .infinity)
            }
            .buttonStyle(.vox(.main))
            .accessibilityIdentifier("scan")
        }
        .frame(maxWidth: 560, alignment: .leading)
        .frame(maxWidth: .infinity)
        .padding(.top, 20)
    }

    private func step(_ number: Int, _ text: LocalizedStringKey) -> some View {
        HStack(spacing: 14) {
            Text(verbatim: "\(number)").font(.vox(20, .bold)).foregroundStyle(look.hues.a).frame(width: 40, height: 40).glass(9)
            Text(text).font(.vox(16)).foregroundStyle(.white).fixedSize(horizontal: false, vertical: true)
        }
        .accessibilityElement(children: .combine)
    }
}

/// A question in Voxtide's own look instead of a system message.
struct Choice: View {
    struct Answer: Identifiable {
        let id = UUID()
        let word: Text
        let kind: VoxButton.Kind
        let name: String
        let work: () -> Void

        init(_ word: LocalizedStringKey, _ kind: VoxButton.Kind = .plain, name: String = "answer", _ work: @escaping () -> Void) {
            self.word = Text(word)
            self.kind = kind
            self.name = name
            self.work = work
        }

        init(verbatim word: String, _ kind: VoxButton.Kind, _ work: @escaping () -> Void) {
            self.word = Text(verbatim: word)
            self.kind = kind
            name = "answer"
            self.work = work
        }
    }

    @Environment(\.dismiss) private var dismiss
    @State private var high: CGFloat = 260
    let title: Text
    let text: Text
    let answers: [Answer]

    init(title: Text, text: Text, answers: [Answer]) {
        self.title = title
        self.text = text
        self.answers = answers
    }

    init(title: LocalizedStringKey, text: LocalizedStringKey, answers: [Answer]) {
        self.init(title: Text(title), text: Text(text), answers: answers)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            title.font(.vox(22, .bold, for: .title2)).foregroundStyle(.white).accessibilityAddTraits(.isHeader)
            text.font(.vox(16)).foregroundStyle(Color.soft).fixedSize(horizontal: false, vertical: true)
            ForEach(answers) { answer in
                Button {
                    dismiss()
                    answer.work()
                } label: {
                    answer.word.frame(maxWidth: .infinity)
                }
                .buttonStyle(.vox(answer.kind))
                .accessibilityIdentifier(answer.name)
            }
            Button { dismiss() } label: { Text("Cancel").frame(maxWidth: .infinity) }.buttonStyle(.vox)
        }
        .padding(24)
        .fixedSize(horizontal: false, vertical: true)
        .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { high = $0 }
        .presentationDetents([.height(high)])
        .presentationDragIndicator(.visible)
        .presentationBackground(Color.card)
    }
}

/// Colors, version and where to find help.
struct SettingsView: View {
    @AppStorage("look") private var chosen = Look.neon
    @AppStorage("calm") private var calm = false
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                HStack {
                    Title(text: "Look", size: 26)
                    Spacer()
                    Button("Done") { dismiss() }.buttonStyle(.vox)
                }
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 140), spacing: 12)], spacing: 12) {
                    ForEach(Look.allCases) { look in
                        Button { withAnimation { chosen = look } } label: {
                            VStack(alignment: .leading, spacing: 10) {
                                Capsule().fill(LinearGradient(colors: [look.hues.a, look.hues.c, look.hues.b], startPoint: .leading, endPoint: .trailing)).frame(height: 12).glow(look.hues.a, 6)
                                Text(look.title).font(.vox(16, .semibold)).foregroundStyle(.white)
                            }
                            .padding(14)
                            .glass(12, lit: chosen == look ? look.hues.a : nil)
                        }
                        .buttonStyle(Sink())
                        .accessibilityAddTraits(chosen == look ? .isSelected : [])
                    }
                }
                .sensoryFeedback(.selection, trigger: chosen)
                Toggle(isOn: $calm) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Calm background").font(.vox(16, .semibold)).foregroundStyle(.white)
                        Text("The liquid rests. That saves battery.").font(.vox(13, for: .footnote)).foregroundStyle(Color.muted)
                    }
                }
                .tint(chosen.hues.a)
                .padding(14)
                .glass(12)
                Link(destination: URL(string: "https://github.com/ChiefKeefS0s4/voxtide")!) {
                    Label("Voxtide on GitHub", systemImage: "arrow.up.right.square")
                }
                .buttonStyle(.vox)
                Text("Version \(Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "")").font(.vox(13, for: .footnote)).foregroundStyle(Color.muted)
                Text("Voxtide talks only to your own computers. It collects nothing.").font(.vox(13, for: .footnote)).foregroundStyle(Color.muted)
                Text("Voxtide is not an official Minecraft product and is not connected to Mojang or Microsoft.").font(.vox(13, for: .footnote)).foregroundStyle(Color.muted)
            }
            .padding(24)
        }
        .presentationDetents([.medium, .large])
        .presentationBackground(Color.night)
        .preferredColorScheme(.dark)
    }
}
