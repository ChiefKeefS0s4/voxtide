import CoreMotion
import SwiftUI

/// Which way is down. The liquid in the orb stays level when the phone is tilted.
@MainActor @Observable
final class Tilt {
    private(set) var angle = 0.0
    @ObservationIgnored private let sensor = CMMotionManager()

    func start() {
        guard sensor.isDeviceMotionAvailable, !sensor.isDeviceMotionActive else { return }
        sensor.deviceMotionUpdateInterval = 1 / 30
        sensor.startDeviceMotionUpdates(to: .main) { [weak self] motion, _ in
            guard let gravity = motion?.gravity else { return }
            MainActor.assumeIsolated {
                guard let self else { return }
                // Flat on a table there is no clear "down", so the liquid calms there.
                let upright = min(1, hypot(gravity.x, gravity.y) * 1.6)
                let wanted = max(-0.6, min(0.6, Tilt.lean(gravity.x, gravity.y, Tilt.held))) * upright
                let next = self.angle + (wanted - self.angle) * 0.12
                if abs(next - self.angle) > 0.0008 { self.angle = next }
            }
        }
    }

    func stop() {
        sensor.stopDeviceMotionUpdates()
    }

    /// How the page stands on the screen right now.
    private static var held: UIInterfaceOrientation {
        let scenes = UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }
        return (scenes.first { $0.activationState == .foregroundActive } ?? scenes.first)?.effectiveGeometry.interfaceOrientation ?? .portrait
    }

    /// The turn that keeps the liquid level. The sensor always measures as if the device stood upright, however the page is turned.
    nonisolated static func lean(_ x: Double, _ y: Double, _ held: UIInterfaceOrientation) -> Double {
        let (right, up) = switch held {
        case .landscapeRight: (-y, x)
        case .landscapeLeft: (y, -x)
        case .portraitUpsideDown: (-x, -y)
        default: (x, y)
        }
        return atan2(-right, -up)
    }
}

/// The heart of the server page: a ball of glass, filled as far as the server is awake. Tap it to start or stop.
struct Orb: View {
    let phase: Server.Phase
    let action: () -> Void

    @Environment(\.look) private var look
    @Environment(\.calm) private var calm
    @Environment(\.scenePhase) private var scene
    @State private var tilt = Tilt()

    var body: some View {
        Button(action: action) {
            TimelineView(.animation(minimumInterval: 1 / 60, paused: calm || scene != .active)) { timeline in
                Ball(level: phase.level, angle: tilt.angle, now: timeline.date.timeIntervalSinceReferenceDate, colors: colors, busy: phase.busy)
                    .animation(.spring(duration: 1.6, bounce: 0.35), value: phase.level)
            }
            .overlay {
                VStack(spacing: 8) {
                    if phase.busy {
                        ProgressView().tint(.white).controlSize(.large).frame(height: 44)
                    } else {
                        Image(systemName: phase.symbol).font(.system(size: 40, weight: .bold)).frame(height: 44)
                    }
                    Text(phase.wish).font(.vox(17, .bold)).textCase(.uppercase).kerning(1.5)
                }
                .foregroundStyle(.white)
                .shadow(color: .black.opacity(0.7), radius: 6)
            }
            .contentShape(Circle())
        }
        .buttonStyle(Press())
        .disabled(phase.busy && phase != .starting)
        .onAppear { if !calm { tilt.start() } }
        .onDisappear { tilt.stop() }
        .accessibilityLabel(Text(phase.wish))
        .accessibilityValue(Text(phase.word))
        .accessibilityIdentifier("orb")
    }

    private var colors: (top: Color, bottom: Color, rim: Color) {
        switch phase {
        case .crashed, .blocked: (.alarm, Color(0x7A1230), .alarm)
        case .online: (look.hues.a, look.hues.b, look.hues.a)
        default: (look.hues.a.opacity(0.85), look.hues.c, look.hues.c)
        }
    }

    private struct Press: ButtonStyle {
        func makeBody(configuration: Configuration) -> some View {
            configuration.label
                .scaleEffect(configuration.isPressed ? 0.94 : 1)
                .animation(.spring(duration: 0.35, bounce: 0.5), value: configuration.isPressed)
                .sensoryFeedback(.impact(weight: .heavy), trigger: configuration.isPressed) { _, now in now }
        }
    }
}

private struct Ball: View, Animatable {
    var level: Double
    let angle, now: Double
    let colors: (top: Color, bottom: Color, rim: Color)
    let busy: Bool

    private let room: CGFloat = 40  // The light around the ball reaches beyond its frame.

    var animatableData: Double {
        get { level }
        set { level = newValue }
    }

    var body: some View {
        Canvas { context, size in
            let side: CGFloat = min(size.width, size.height) - 2 * room, edge: CGFloat = side * 0.1
            let box = CGRect(x: (size.width - side) / 2, y: (size.height - side) / 2, width: side, height: side).insetBy(dx: edge, dy: edge)
            let ball = Path(ellipseIn: box), middle = CGPoint(x: box.midX, y: box.midY)
            context.drawLayer { layer in
                layer.addFilter(.blur(radius: edge * 0.5))
                layer.stroke(ball, with: .color(colors.rim.opacity(0.35 + 0.45 * level)), lineWidth: edge * 0.7)
            }
            context.fill(ball, with: .radialGradient(Gradient(colors: [Color(0x0B0B16), Color(0x030307)]), center: CGPoint(x: middle.x, y: box.minY), startRadius: 0, endRadius: box.height))
            context.drawLayer { layer in
                layer.clip(to: ball)
                layer.translateBy(x: middle.x, y: middle.y)
                layer.rotate(by: .radians(angle))
                let half = Double(box.width) / 2
                let high: Double = half - 2 * half * level
                let wave: Double = half * (busy ? 0.09 : 0.05)
                layer.fill(surface(half, high, wave, now * 1.3 + 2), with: .color(colors.bottom.opacity(0.45)))
                let light = Gradient(colors: [colors.top.opacity(0.95), colors.bottom.opacity(0.9)])
                layer.fill(surface(half, high, wave, now * 1.9), with: .linearGradient(light, startPoint: CGPoint(x: -half, y: high), endPoint: CGPoint(x: half, y: half)))
                for bubble in 0..<6 {
                    let seed: Double = Double(bubble) * 1.7
                    let speed: Double = 0.09 + 0.02 * seed.truncatingRemainder(dividingBy: 2)
                    let climb: Double = (now * speed + seed).truncatingRemainder(dividingBy: 1)
                    let x: Double = half * 0.6 * sin(seed * 3 + now * 0.4)
                    let y: Double = half - climb * (half - high)
                    let radius: Double = half * (0.025 + 0.014 * Double(bubble % 3))
                    let shine: Double = 0.5 * sin(climb * Double.pi)
                    let round = Path(ellipseIn: CGRect(x: x - radius, y: y - radius, width: 2 * radius, height: 2 * radius))
                    layer.stroke(round, with: .color(Color.white.opacity(shine)), lineWidth: 1.4)
                }
            }
            context.stroke(ball, with: .linearGradient(Gradient(colors: [.white.opacity(0.85), colors.rim, colors.bottom]), startPoint: box.origin, endPoint: CGPoint(x: box.maxX, y: box.maxY)), lineWidth: 2.4)
            var shine = Path()
            shine.addArc(center: middle, radius: box.width * 0.43, startAngle: .degrees(200), endAngle: .degrees(250), clockwise: false)
            context.stroke(shine, with: .color(.white.opacity(0.4)), style: StrokeStyle(lineWidth: 4, lineCap: .round))
        }
        .padding(-room)
    }

    /// Everything below the waves, seen from the middle of the ball.
    private func surface(_ half: Double, _ high: Double, _ wave: Double, _ time: Double) -> Path {
        Path { path in
            path.move(to: CGPoint(x: -half * 1.5, y: half * 1.6))
            for step in 0...40 {
                let place: Double = Double(step) * 3 / 40 - 1.5
                let long: Double = sin(place * 3 + time)
                let short: Double = 0.5 * sin(place * 5.2 - time * 1.4)
                path.addLine(to: CGPoint(x: place * half, y: high + wave * (long + short)))
            }
            path.addLine(to: CGPoint(x: half * 1.5, y: half * 1.6))
            path.closeSubpath()
        }
    }
}

extension Server.Phase {
    var level: Double {
        switch self {
        case .online: 0.8
        case .starting: 0.55
        case .opening, .busy, .saving: 0.42
        case .off, .blocked: 0.32
        case .crashed: 0.2
        }
    }

    var busy: Bool {
        switch self {
        case .opening, .busy, .starting, .saving: true
        default: false
        }
    }

    var symbol: String { self == .online ? "stop.fill" : "play.fill" }

    /// What the orb does when it is tapped, or what it is doing.
    var wish: LocalizedStringKey {
        switch self {
        case .online: "Stop"
        case .off, .blocked: "Start"
        case .crashed: "Try again"
        default: word
        }
    }

    var word: LocalizedStringKey {
        switch self {
        case .off: "Off"
        case .opening: "Opening"
        case .busy: "Checking"
        case .starting: "Starting"
        case .online: "Online"
        case .saving: "Saving"
        case .crashed: "Crashed"
        case .blocked: "Port in use"
        }
    }

    var color: Color {
        switch self {
        case .online: .ready
        case .off: .muted
        case .crashed, .blocked: .alarm
        default: .waiting
        }
    }
}
