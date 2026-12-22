import SwiftUI
import UIKit

/// Native iOS share/save sheet for an exported diagnostics log file (W52.capture-log-export).
/// Supports Save to Files, AirDrop, Mail, and any other system destination without extra permissions.
struct ActivityShareSheet: UIViewControllerRepresentable {
    let url: URL

    func makeUIViewController(context: Context) -> UIActivityViewController {
        UIActivityViewController(activityItems: [url], applicationActivities: nil)
    }

    func updateUIViewController(_ uiViewController: UIActivityViewController, context: Context) {}
}
