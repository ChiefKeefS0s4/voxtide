import SwiftUI

/// The colorways of Voxtide: primary, secondary and accent, the same as on the computer.
enum Look: String, CaseIterable, Identifiable {
    case neon = "Neon", toxic = "Toxic", inferno = "Inferno", ultraviolet = "Ultraviolet", deepSea = "Deep sea", sakura = "Sakura", gold = "Gold", ghost = "Ghost"

    var id: String { rawValue }

    var hues: (a: Color, b: Color, c: Color) {
        switch self {
        case .neon: (Color(0x00F0FF), Color(0xFF2BD6), Color(0x8B5CFF))
        case .toxic: (Color(0xB8FF1F), Color(0x00FFA8), Color(0x00B7FF))
        case .inferno: (Color(0xFF8A1F), Color(0xFF2255), Color(0xFFD21F))
        case .ultraviolet: (Color(0xC05CFF), Color(0xFF4FD0), Color(0x5F74FF))
        case .deepSea: (Color(0x3FD8FF), Color(0x2F7BFF), Color(0x5CFFDB))
        case .sakura: (Color(0xFF9BD2), Color(0xFF4F93), Color(0xC9A9FF))
        case .gold: (Color(0xFFD447), Color(0xFF9A1F), Color(0xFFF3B0))
        case .ghost: (Color(0xF2F5FF), Color(0x98A2CC), Color(0x6D7DFF))
        }
    }

    var title: LocalizedStringKey { LocalizedStringKey(rawValue) }

    /// The chosen one. Views read it from the environment, this is for the start.
    static var saved: Look {
        Look(rawValue: UserDefaults.standard.string(forKey: "look") ?? "") ?? .neon
    }
}

extension Color {
    init(_ hex: UInt32) {
        self.init(red: Double(hex >> 16 & 255) / 255, green: Double(hex >> 8 & 255) / 255, blue: Double(hex & 255) / 255)
    }

    static let night = Color(0x020205)
    static let card = Color(0x0A0A12)
    static let soft = Color(0xCDD1E6)
    static let muted = Color(0x9298B4)
    static let ready = Color(0x39FF9C)
    static let waiting = Color(0xFFC22E)
    static let alarm = Color(0xFF3860)
}

extension EnvironmentValues {
    @Entry var look = Look.neon
    /// Nothing moves by itself, because iOS or the person asked for that.
    @Entry var calm = false
}

extension Font {
    /// Voxtide's own font. It grows with the text size the person has chosen in iOS.
    static func vox(_ size: CGFloat, _ weight: Weight = .medium, for style: TextStyle = .body) -> Font {
        let face = switch weight {
        case .bold: "ChakraPetch-Bold"
        case .semibold: "ChakraPetch-SemiBold"
        case .regular: "ChakraPetch-Regular"
        default: "ChakraPetch-Medium"
        }
        return .custom(face, size: size, relativeTo: style)
    }
}

/// A rectangle with two corners cut off, like the glass on the computer.
struct Cut: InsettableShape {
    var corner: CGFloat = 14
    var inset: CGFloat = 0

    func path(in rect: CGRect) -> Path {
        let box = rect.insetBy(dx: inset, dy: inset), cut = min(corner, box.width / 2, box.height / 2)
        return Path { path in
            path.move(to: CGPoint(x: box.minX, y: box.minY))
            path.addLine(to: CGPoint(x: box.maxX - cut, y: box.minY))
            path.addLine(to: CGPoint(x: box.maxX, y: box.minY + cut))
            path.addLine(to: CGPoint(x: box.maxX, y: box.maxY))
            path.addLine(to: CGPoint(x: box.minX + cut, y: box.maxY))
            path.addLine(to: CGPoint(x: box.minX, y: box.maxY - cut))
            path.closeSubpath()
        }
    }

    func inset(by amount: CGFloat) -> Cut {
        Cut(corner: corner, inset: inset + amount)
    }
}

/// Dark glass with a rim of light.
struct Pane: ViewModifier {
    @Environment(\.look) private var look
    var corner: CGFloat = 14
    var lit: Color?

    func body(content: Content) -> some View {
        let shape = Cut(corner: corner)
        content
            .background { shape.fill(Color.card.opacity(0.82)).overlay { shape.fill(sheen) } }
            .overlay { shape.strokeBorder(rim, lineWidth: 1) }
            .contentShape(shape)
    }

    private var sheen: LinearGradient {
        let first: Color = (lit ?? look.hues.a).opacity(lit == nil ? 0.08 : 0.2)
        let last: Color = look.hues.b.opacity(0.06)
        return LinearGradient(colors: [first, Color.clear, last], startPoint: .topLeading, endPoint: .bottomTrailing)
    }

    private var rim: LinearGradient {
        let first: Color = (lit ?? look.hues.a).opacity(0.75), last: Color = look.hues.b.opacity(0.7)
        let dim: Color = Color.white.opacity(0.07), dimmer: Color = Color.white.opacity(0.05)
        return LinearGradient(colors: [first, dim, dimmer, last], startPoint: .topLeading, endPoint: .bottomTrailing)
    }
}

extension View {
    func glass(_ corner: CGFloat = 14, lit: Color? = nil) -> some View {
        modifier(Pane(corner: corner, lit: lit))
    }

    func glow(_ color: Color, _ strength: CGFloat = 10) -> some View {
        shadow(color: color.opacity(0.7), radius: strength)
    }
}

/// A button of glass. The main one is filled with light.
struct VoxButton: ButtonStyle {
    enum Kind {
        case main, plain, danger
    }

    @Environment(\.look) private var look
    @Environment(\.isEnabled) private var enabled
    var kind = Kind.plain

    func makeBody(configuration: Configuration) -> some View {
        let hues = look.hues
        configuration.label
            .font(.vox(16, .semibold))
            .lineLimit(1)
            .minimumScaleFactor(0.7)
            .foregroundStyle(kind == .main ? Color.night : kind == .danger ? Color.alarm : .white)
            .padding(.horizontal, 18)
            .frame(minHeight: 48)
            .background {
                if kind == .main {
                    Cut(corner: 12).fill(LinearGradient(colors: [hues.a, hues.c, hues.b], startPoint: .leading, endPoint: .trailing)).glow(hues.a, configuration.isPressed ? 18 : 8)
                }
            }
            .modifier(Rim(on: kind != .main, lit: kind == .danger ? .alarm : nil))
            .scaleEffect(configuration.isPressed ? 0.96 : 1)
            .opacity(enabled ? 1 : 0.4)
            .animation(.spring(duration: 0.25, bounce: 0.4), value: configuration.isPressed)
            .sensoryFeedback(.impact(weight: .light), trigger: configuration.isPressed) { _, now in now }
    }

    private struct Rim: ViewModifier {
        let on: Bool
        let lit: Color?

        func body(content: Content) -> some View {
            if on { content.glass(12, lit: lit) } else { content }
        }
    }
}

extension ButtonStyle where Self == VoxButton {
    static var vox: VoxButton { VoxButton() }
    static func vox(_ kind: VoxButton.Kind) -> VoxButton { VoxButton(kind: kind) }
}

/// Slow liquid shapes behind every page.
struct Liquid: View {
    @Environment(\.look) private var look
    @Environment(\.calm) private var calm
    @Environment(\.scenePhase) private var phase

    private struct Drop {
        let x, y, size, speed: Double
        let seed: Double
        let first: Bool
    }

    private let drops = [
        Drop(x: 0.05, y: 0.12, size: 0.42, speed: 0.16, seed: 1.3, first: true),
        Drop(x: 0.98, y: 0.40, size: 0.36, speed: 0.13, seed: 4.1, first: false),
        Drop(x: 0.18, y: 0.92, size: 0.50, speed: 0.10, seed: 7.7, first: false)
    ]

    var body: some View {
        TimelineView(.animation(minimumInterval: 1 / 30, paused: calm || phase != .active)) { timeline in
            let now = timeline.date.timeIntervalSinceReferenceDate
            Canvas { context, size in
                for drop in drops { paint(drop, now, size, &context) }
            }
        }
        .background(Color.night)
        .ignoresSafeArea()
        .accessibilityHidden(true)
    }

    private func paint(_ drop: Drop, _ now: Double, _ size: CGSize, _ context: inout GraphicsContext) {
        let hues = look.hues, rim = drop.first ? hues.a : hues.b
        let path = outline(drop, now, size)
        let middle = CGPoint(x: CGFloat(drop.x) * size.width, y: CGFloat(drop.y) * size.height)
        let far = CGFloat(drop.size) * max(size.width, 500)
        context.fill(path, with: .radialGradient(Gradient(colors: [rim.opacity(0.13), hues.c.opacity(0.04)]), center: middle, startRadius: far, endRadius: 0))
        context.drawLayer { layer in
            layer.addFilter(.blur(radius: 7))
            layer.stroke(path, with: .color(rim.opacity(0.35)), lineWidth: 5)
        }
        let light = Gradient(colors: [rim.opacity(0.6), hues.c.opacity(0.3)]), corner = CGPoint(x: size.width, y: size.height)
        context.stroke(path, with: .linearGradient(light, startPoint: .zero, endPoint: corner), lineWidth: 1.3)
    }

    private func outline(_ drop: Drop, _ now: Double, _ size: CGSize) -> Path {
        let wide = Double(size.width), high = Double(size.height)
        let far: Double = drop.size * max(wide, 500)
        let t: Double = now * drop.speed
        let x: Double = (drop.x + 0.03 * sin(t * 1.7 + drop.seed)) * wide
        let y: Double = (drop.y + 0.025 * cos(t * 1.3 + drop.seed)) * high
        let count = 36  // With only a few points, a big screen shows straight edges between them.
        var points: [CGPoint] = []
        for step in 0..<count {
            let turn: Double = Double(step) * 2 * Double.pi / Double(count)
            let slow: Double = 0.13 * sin(turn * 2 + t * 2.1 + drop.seed)
            let quick: Double = 0.09 * sin(turn * 3 - t * 1.6 + drop.seed * 2)
            let reach: Double = far * (0.86 + slow + quick)
            let right: Double = x + cos(turn) * reach, down: Double = y + sin(turn) * reach
            points.append(CGPoint(x: right, y: down))
        }
        return Path { path in
            func between(_ a: CGPoint, _ b: CGPoint) -> CGPoint { CGPoint(x: (a.x + b.x) / 2, y: (a.y + b.y) / 2) }
            path.move(to: between(points[count - 1], points[0]))
            for step in 0..<count {
                path.addQuadCurve(to: between(points[step], points[(step + 1) % count]), control: points[step])
            }
            path.closeSubpath()
        }
    }
}

/// A mask for pages that roll. What leaves them fades out instead of being cut off.
struct Fade: View {
    var top: CGFloat = 0, bottom: CGFloat = 0

    var body: some View {
        VStack(spacing: 0) {
            LinearGradient(colors: [.clear, .black], startPoint: .top, endPoint: .bottom).frame(height: top)
            Color.black
            LinearGradient(colors: [.black, .clear], startPoint: .top, endPoint: .bottom).frame(height: bottom)
        }
    }
}

/// A small light with a word: how a server or a computer is doing.
struct Lamp: View {
    let word: LocalizedStringKey
    let color: Color

    var body: some View {
        HStack(spacing: 7) {
            Circle().fill(color).frame(width: 8, height: 8).glow(color, 5)
            Text(word).font(.vox(13, .semibold, for: .footnote)).foregroundStyle(color)
        }
        .accessibilityElement(children: .combine)
    }
}

/// A title in light, as on the computer.
struct Title: View {
    @Environment(\.look) private var look
    let text: LocalizedStringKey
    var size: CGFloat = 30

    var body: some View {
        Text(text)
            .font(.vox(size, .bold, for: .largeTitle))
            .foregroundStyle(LinearGradient(colors: [.white, look.hues.a], startPoint: .leading, endPoint: .trailing))
            .shadow(color: look.hues.a.opacity(0.45), radius: 10)
            .accessibilityAddTraits(.isHeader)
    }
}

/// A sentence that floats in from below and leaves by itself.
struct Toast: ViewModifier {
    @Environment(\.look) private var look
    @Binding var text: String?
    var above: CGFloat = 0  // What it must not cover at the lower edge

    func body(content: Content) -> some View {
        content.overlay(alignment: .bottom) {
            if let text {
                Text(text)
                    .font(.vox(15))
                    .foregroundStyle(.white)
                    .multilineTextAlignment(.leading)
                    .padding(.horizontal, 18)
                    .padding(.vertical, 14)
                    .background(Cut(corner: 12).fill(Color.night.opacity(0.9)))
                    .glass(12, lit: look.hues.c)
                    .padding(.horizontal, 20)
                    .padding(.bottom, 14 + above)
                    .transition(.move(edge: .bottom).combined(with: .opacity))
                    .onTapGesture { self.text = nil }
                    .task(id: text) {
                        try? await Task.sleep(for: .seconds(3 + Double(text.count) / 25))
                        if !Task.isCancelled { self.text = nil }
                    }
                    .accessibilityAddTraits(.isStaticText)
                    .accessibilityIdentifier("toast")
            }
        }
        .animation(.spring(duration: 0.45, bounce: 0.25), value: text)
    }
}

extension View {
    func toast(_ text: Binding<String?>, above: CGFloat = 0) -> some View {
        modifier(Toast(text: text, above: above))
    }
}
