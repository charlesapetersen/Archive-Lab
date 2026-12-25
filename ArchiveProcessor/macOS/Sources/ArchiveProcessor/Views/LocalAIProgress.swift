import ProcessorCore
import SwiftUI

/// The planner, wizard and Process Files follow the same manager lifetimes.
/// Only the supervisor knows which of the queued MLX models has the current turn.
@MainActor
struct LocalAIObservation: DynamicProperty {
    @ObservedObject var storage = LocalAIStorageStatus.shared
    @ObservedObject private var ocr = ManagedLocalOCR.shared
    @ObservedObject private var segmenter = ManagedSpecialist.segmenter
    @ObservedObject private var fields = ManagedSpecialist.publication
    @ObservedObject private var gemma = ManagedGemma.shared
    @ObservedObject var newspaper = NewspaperLayoutDownload.shared
    @ObservedObject var scans = NewspaperLayoutDownload.scans

    var inventory: LocalAIInventory { LocalAIInventory() }
}

struct LocalAIProgress: View {
    let identifier: String
    @ObservedObject private var supervisor = LocalModelSupervisor.shared
    private var localAI = LocalAIObservation()

    @State private var dismissed: String?

    var body: some View {
        let failure = localAI.inventory.failures.first
        Group {
            ForEach(Array(Self.managedRows(supervisor).enumerated()), id: \.element.name) { index, status in
                row(status, suffix: index == 0 ? "" : ".\(status.name)")
            }
            if case .fetching(let fraction) = localAI.newspaper.state {
                row("Newspaper layout", mb: localAI.newspaper.transferMB, fraction: fraction, suffix: ".layout")
            }
            if case .fetching(let fraction) = localAI.scans.state {
                row("Scanned newspaper layout", mb: localAI.scans.transferMB, fraction: fraction, suffix: ".scans")
            }
            if let failure, failure != dismissed {
                HStack(alignment: .top) {
                    Text(failure + " Check Settings › Models.")
                        .font(.callout).fixedSize(horizontal: false, vertical: true)
                        .accessibilityIdentifier(identifier + ".failure")
                    Button { dismissed = failure } label: {
                        Label("Dismiss download message", systemImage: "xmark.circle")
                            .labelStyle(.iconOnly)
                    }
                    .buttonStyle(.plain)
                }
            }
        }
        .onChange(of: failure) { dismissed = nil }
    }

    struct RowStatus {
        let name: String
        let text: String
        let fraction: Double?
        let activity: String
    }

    static func managedRows(_ supervisor: LocalModelSupervisor) -> [RowStatus] {
        let finishing = supervisor.finishingInstalls.sorted { $0.key.name < $1.key.name }.map { model, phase in
            let message = phase == .waitingForReading
                ? "Waiting for the current reading run to finish…"
                : "Preparing model for this Mac…"
            return RowStatus(name: model.name, text: "\(model.name) · \(message)", fraction: nil, activity: message)
        }
        guard let model = supervisor.installingModel, supervisor.finishingInstalls[model] == nil else { return finishing }
        return [downloadStatus(model.name, mb: Int((model.downloadGB * 1000).rounded()), fraction: supervisor.downloadFraction)]
            + finishing
    }

    private static func downloadStatus(_ name: String, mb: Int, fraction: Double?) -> RowStatus {
        let progress = LocalModelProgress(totalMB: mb, fraction: fraction)
        let status = progress.fraction.map { "Downloading · \(Int($0 * 100))%" } ?? "Preparing software"
        return RowStatus(name: name, text: "\(name) · \(status) · about \(LocalAIDownload.size(progress.remainingMB)) left",
                         fraction: progress.fraction,
                         activity: progress.fraction == nil ? "Preparing software for \(name)" : "Downloading \(name)")
    }

    private func row(_ name: String, mb: Int, fraction: Double?, suffix: String) -> some View {
        row(Self.downloadStatus(name, mb: mb, fraction: fraction), suffix: suffix)
    }

    private func row(_ status: RowStatus, suffix: String) -> some View {
        VStack(alignment: .leading, spacing: 3) {
            Text(status.text)
                .font(.callout).monospacedDigit()
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityIdentifier(identifier + suffix)
            if let fraction = status.fraction {
                ProgressView(value: fraction)
                    .progressViewStyle(.linear)
                    .accessibilityLabel(status.activity)
                    .id(status.name)
            } else {
                ProgressView()
                    .progressViewStyle(.circular)
                    .controlSize(.small)
                    .accessibilityLabel(status.activity)
            }
        }
    }
}
