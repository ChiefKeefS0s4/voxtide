import AVFoundation
import SwiftUI

/// Scan the code from the computer, or paste it as a link.
struct PairView: View {
    @Environment(Shelf.self) private var shelf
    @Environment(\.look) private var look
    @Environment(\.dismiss) private var dismiss
    @State var invitation: Invitation?
    @State private var working = false
    @State private var slow = false
    @State private var problem: String?
    @State private var attempt: Task<Void, Never>?
    @State private var camera = AVCaptureDevice.authorizationStatus(for: .video)

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                HStack {
                    Title(text: "Pair a computer", size: 26)
                    Spacer()
                    Button("Cancel") { dismiss() }.buttonStyle(.vox)
                }
                if let invitation {
                    connect(invitation)
                } else {
                    scan
                }
                if let problem {
                    Text(problem)
                        .font(.vox(15)).foregroundStyle(.white).fixedSize(horizontal: false, vertical: true)
                        .padding(16).frame(maxWidth: .infinity, alignment: .leading).glass(lit: .alarm)
                        .accessibilityIdentifier("problem")
                }
            }
            .padding(24)
        }
        .presentationBackground(Color.night)
        .preferredColorScheme(.dark)
        .interactiveDismissDisabled(working)
        .animation(.spring(duration: 0.4), value: problem)
        .onDisappear { attempt?.cancel() }
    }

    @ViewBuilder
    private var scan: some View {
        Text("On your computer, open Voxtide, choose Phone and hold this device in front of the code.").font(.vox(16)).foregroundStyle(Color.soft).fixedSize(horizontal: false, vertical: true)
        Group {
            if AVCaptureDevice.default(for: .video) == nil {
                hint("video.slash", "This device has no camera. Choose Copy as link on the computer and paste it here.")
            } else if camera == .denied || camera == .restricted {
                VStack(spacing: 14) {
                    hint("video.slash", "Voxtide may not use the camera. You can allow it in the Settings app, or paste the code as a link.")
                    Link("Open Settings", destination: URL(string: UIApplication.openSettingsURLString)!).buttonStyle(.vox)
                }
            } else {
                Scanner { text in take(text) }
                    .aspectRatio(1, contentMode: .fit)
                    .frame(maxWidth: 420)
                    .clipShape(Cut(corner: 30))
                    .overlay(Cut(corner: 30).strokeBorder(LinearGradient(colors: [look.hues.a, look.hues.c, look.hues.b], startPoint: .topLeading, endPoint: .bottomTrailing), lineWidth: 2).glow(look.hues.a, 8))
                    .accessibilityLabel("Camera")
            }
        }
        .frame(maxWidth: .infinity)
        // The system's own button may read the clipboard without asking.
        PasteButton(payloadType: String.self) { texts in
            Task { @MainActor in take(texts.first ?? "") }
        }
        .buttonBorderShape(.roundedRectangle)
        .tint(look.hues.c)
        .frame(maxWidth: .infinity)
    }

    private func hint(_ symbol: String, _ text: LocalizedStringKey) -> some View {
        VStack(spacing: 14) {
            Image(systemName: symbol).font(.system(size: 34)).foregroundStyle(look.hues.a)
            Text(text).font(.vox(15)).foregroundStyle(.white).multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
        }
        .padding(22).frame(maxWidth: .infinity).glass()
    }

    @ViewBuilder
    private func connect(_ invitation: Invitation) -> some View {
        VStack(spacing: 18) {
            Image(systemName: "desktopcomputer").font(.system(size: 44)).foregroundStyle(look.hues.a).glow(look.hues.a)
            Text(invitation.name).font(.vox(22, .bold, for: .title2)).foregroundStyle(.white).multilineTextAlignment(.center)
            if working {
                ProgressView().controlSize(.large).tint(look.hues.a)
                Text(slow ? "Still looking. If iOS asks whether Voxtide may find devices in your network, choose Allow." : "Connecting…").font(.vox(15)).foregroundStyle(Color.soft).multilineTextAlignment(.center)
            } else {
                Text("Control the servers on this computer from here? Only go on if this is your own computer, or if its owner invited you.").font(.vox(15)).foregroundStyle(Color.soft).multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
                Button { begin(invitation) } label: { Text("Connect").frame(maxWidth: .infinity) }.buttonStyle(.vox(.main)).accessibilityIdentifier("connect")
                Button { self.invitation = nil; problem = nil } label: { Text("Scan another code").frame(maxWidth: .infinity) }.buttonStyle(.vox)
            }
        }
        .padding(24)
        .frame(maxWidth: .infinity)
        .glass(18)
    }

    private func take(_ text: String) {
        guard !working, invitation == nil else { return }
        guard let found = Invitation(text) else {
            problem = String(localized: "This is not a code from Voxtide.")
            return
        }
        problem = nil
        invitation = found
        begin(found)  // Whoever scans or pastes a code has decided already.
    }

    private func begin(_ invitation: Invitation) {
        working = true
        slow = false
        problem = nil
        attempt = Task {
            defer { working = false }
            // The first time, iOS asks about the local network. Until that is answered nothing can be reached.
            for round in 1...4 {
                do {
                    let (card, token) = try await Computer.pair(invitation)
                    shelf.add(card, token: token)
                    shelf.notice = String(localized: "Connected to \(card.name).")
                    UINotificationFeedbackGenerator().notificationOccurred(.success)
                    dismiss()
                    return
                } catch let trouble as Trouble {
                    slow = true
                    let again = trouble.code == "unreachable" || trouble.code == "blocked"
                    if !again || round == 4 {
                        problem = trouble.text
                        if trouble.code == "used" { self.invitation = nil }
                        return
                    }
                } catch {
                    return
                }
            }
        }
    }
}

/// The camera, looking for QR codes.
private struct Scanner: UIViewRepresentable {
    let found: (String) -> Void

    func makeUIView(context: Context) -> Eye {
        Eye(found)
    }

    func updateUIView(_ eye: Eye, context: Context) {}

    static func dismantleUIView(_ eye: Eye, coordinator: ()) {
        eye.stop()
    }

    final class Eye: UIView, AVCaptureMetadataOutputObjectsDelegate {
        private let session = AVCaptureSession()
        private let queue = DispatchQueue(label: "voxtide.camera")
        private let found: (String) -> Void
        private var last = ""
        private var turning: AVCaptureDevice.RotationCoordinator?
        private var watching: NSKeyValueObservation?

        override class var layerClass: AnyClass { AVCaptureVideoPreviewLayer.self }

        private var preview: AVCaptureVideoPreviewLayer { layer as! AVCaptureVideoPreviewLayer }

        init(_ found: @escaping (String) -> Void) {
            self.found = found
            super.init(frame: .zero)
            backgroundColor = .black
            preview.session = session
            preview.videoGravity = .resizeAspectFill
            AVCaptureDevice.requestAccess(for: .video) { [weak self] allowed in
                if allowed { DispatchQueue.main.async { self?.start() } }
            }
        }

        required init?(coder: NSCoder) {
            fatalError("Only made in code")
        }

        private func start() {
            guard let device = AVCaptureDevice.default(for: .video), let input = try? AVCaptureDeviceInput(device: device), session.canAddInput(input) else { return }
            session.addInput(input)
            let output = AVCaptureMetadataOutput()
            guard session.canAddOutput(output) else { return }
            session.addOutput(output)
            output.setMetadataObjectsDelegate(self, queue: .main)
            output.metadataObjectTypes = [.qr]
            // The picture stays upright when an iPad is turned.
            let turning = AVCaptureDevice.RotationCoordinator(device: device, previewLayer: preview)
            self.turning = turning
            watching = turning.observe(\.videoRotationAngleForHorizonLevelPreview, options: [.initial, .new]) { [weak self] turning, _ in
                let angle = turning.videoRotationAngleForHorizonLevelPreview
                DispatchQueue.main.async {
                    if let connection = self?.preview.connection, connection.isVideoRotationAngleSupported(angle) { connection.videoRotationAngle = angle }
                }
            }
            queue.async { [session] in session.startRunning() }
        }

        func stop() {
            watching = nil
            queue.async { [session] in session.stopRunning() }
        }

        func metadataOutput(_ output: AVCaptureMetadataOutput, didOutput objects: [AVMetadataObject], from connection: AVCaptureConnection) {
            guard let text = (objects.first as? AVMetadataMachineReadableCodeObject)?.stringValue, text != last else { return }
            last = text
            found(text)
        }
    }
}
