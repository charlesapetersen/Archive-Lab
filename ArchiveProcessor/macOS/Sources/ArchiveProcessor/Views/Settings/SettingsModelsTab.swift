import SwiftUI

struct IndividualModelDownloads: View {
    @ObservedObject private var storage = LocalAIStorageStatus.shared
    @ObservedObject private var gemma = ManagedGemma.shared
    @ObservedObject private var managedOCR = ManagedLocalOCR.shared
    @AppStorage(DefaultsKeys.useGateway) private var useGateway = false
    @AppStorage(DefaultsKeys.gatewayManagedModel) private var gatewayManagedModel = ""
    @State private var confirmOCRDownload: ManagedOCRModel?
    @State private var confirmNCDownload: ManagedOCRModel?
    @State private var confirmOCRRemove: ManagedOCRModel?
    @State private var confirmGemmaDownload = false

    var body: some View {
        Form {
            if let issue = storage.issue {
                Text(issue).fixedSize(horizontal: false, vertical: true)
            } else {
                localModelsSection
            }
        }
        .formStyle(.grouped)
        .disabled(storage.switching)
        .confirmationDialog(gemma.installed ? "Retry Gemma setup?" : "Download Gemma 3 12B?",
                            isPresented: $confirmGemmaDownload, titleVisibility: .visible) {
            Button(gemma.installed ? "Retry Setup" : "Download") { gemma.download() }
        } message: {
            Text(ManagedGemma.sizeNote)
        }
        .confirmationDialog("Download \(confirmOCRDownload?.model.name ?? "the model")?",
                            isPresented: Binding(get: { confirmOCRDownload != nil }, set: { if !$0 { confirmOCRDownload = nil } }),
                            titleVisibility: .visible, presenting: confirmOCRDownload) { m in
            Button("Download") { managedOCR.download(m) }
        } message: { m in
            Text(m.downloadNote)
        }
        .sheet(item: $confirmNCDownload) { m in
            NonCommercialLicenseSheet(models: [m], summary: m.downloadNote) {
                confirmNCDownload = nil
                managedOCR.download(m)
            } onCancel: {
                confirmNCDownload = nil
            }
        }
        .confirmationDialog("Remove \(confirmOCRRemove?.model.name ?? "the model")?",
                            isPresented: Binding(get: { confirmOCRRemove != nil }, set: { if !$0 { confirmOCRRemove = nil } }),
                            titleVisibility: .visible, presenting: confirmOCRRemove) { m in
            Button("Remove", role: .destructive) { Task { await managedOCR.remove(m) } }
        } message: { m in
            Text("Frees up to \(Int(m.model.downloadGB.rounded())) GB. If this is your Reader, processing switches to Apple Vision.")
        }
    }

    // MARK: Managed page readers (W49.proc-managed-local-ocr)

    @ViewBuilder private func managedOCRRow(_ m: ManagedOCRModel, recommended: Bool) -> some View {
        let state = managedOCR.state(m)
        VStack(alignment: .leading, spacing: 4) {
            LabeledContent(recommended ? "\(m.pick.name) (recommended)" : m.pick.name) {
                HStack(spacing: 8) {
                    switch state {
                    case .notInstalled, .failed:
                        Button(state == .notInstalled ? "Download…" : "Try Again…") {
                            if m.license.requiresClickThrough { confirmNCDownload = m }
                            else { confirmOCRDownload = m }
                        }
                            .accessibilityIdentifier("ap.managedOCR.download.\(m.shortID)")
                        if managedOCR.partial.contains(m) {
                            Button("Remove…") { confirmOCRRemove = m }
                                .accessibilityIdentifier("ap.managedOCR.remove.\(m.shortID)")
                        }
                    case .removing:
                        ProgressView().controlSize(.small)
                    case .installing(_, let share):
                        if let share {
                            ProgressView(value: share).frame(width: 120)
                            Text("\(Int(share * 100))%").font(.caption).monospacedDigit()
                        } else {
                            ProgressView().controlSize(.small)
                        }
                        Button("Cancel") { managedOCR.cancel(m) }
                            .accessibilityIdentifier("ap.managedOCR.cancel.\(m.shortID)")
                    case .installed:
                        if useGateway && gatewayManagedModel == m.rawValue {
                            Text("Current Reader").foregroundStyle(.primary)
                        } else if m.canBeDefaultReader {
                            Button("Use as Reader") { managedOCR.use(m) }
                                .accessibilityIdentifier("ap.managedOCR.use.\(m.shortID)")
                        }
                        Button("Remove…") { confirmOCRRemove = m }
                            .accessibilityIdentifier("ap.managedOCR.remove.\(m.shortID)")
                    }
                }
            }
            readerMetrics(m)
            if m == .ovisOCR3 {
                Text("For individual photographs of print and typescript. Choose OvisOCR3 from the page menu in Process Files. See Local model benchmarks for setup.")
                    .font(.caption)
                    .fixedSize(horizontal: false, vertical: true)
                    .accessibilityIdentifier("ap.managedOCR.ovisocr3.pageUsage")
            }
            if m == .miniCPMOCR {
                Text("For individual pages. Choose MiniCPM-OCR in Retry OCR or Improve OCR.")
                    .font(.caption)
                Link("MiniCPM-OCR license", destination: ManagedOCRModel.miniCPMTermsURL).font(.caption)
            }
            if m == .ememIndic {
                if let caveat = m.license.caveat {
                    Text(caveat + " Choose this reader in Retry OCR or Improve OCR.")
                        .font(.caption).fixedSize(horizontal: false, vertical: true)
                }
                Link("emem Indic model license and notice", destination: m.license.termsURL).font(.caption)
            }
            if m == .churro3B {
                Text("Historical print & manuscripts (non-commercial / research use only). Choose CHURRO-3B in Retry OCR or Improve OCR.")
                    .font(.caption)
                    .fixedSize(horizontal: false, vertical: true)
                if let caveat = m.license.caveat {
                    Text(caveat)
                        .font(.caption).foregroundStyle(.secondary)
                        .fixedSize(horizontal: false, vertical: true)
                        .accessibilityIdentifier("ap.managedOCR.churro-3b.caveat")
                }
                Link("CHURRO-3B license (\(m.license.category.rawValue))", destination: m.license.termsURL).font(.caption)
            }
            Group {
                switch state {
                case .installing(let status, _): Text(status)
                case .failed(let why): Text(why)
                case .removing: Text("Removing…")
                case .notInstalled where managedOCR.partial.contains(m): Text("Download resumes where it left off.")
                case .notInstalled, .installed: EmptyView()
                }
            }
            .font(.caption).foregroundStyle(.primary)
            .fixedSize(horizontal: false, vertical: true)
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("ap.managedOCR.\(m.shortID)")
    }

    private func readerMetrics(_ model: ManagedOCRModel) -> some View {
        // W46.model-sweep-photo-layout's 96 staged photographs, with the app's 4,096-token cap.
        let score: Double? = switch model {
        case .ovisOCR3: 92.07
        case .miniCPMOCR: 90.50
        case .churro3B, .ememIndic: nil
        default: SettingsRouteTable.bundled?.stage("reading")?.route(model.benchmarkRouteID)?.strict("overall")
        }
        let quality = Self.qualityMetric(for: model, score: score)
        return HStack(spacing: 16) {
            readerMetric("Download", systemImage: "arrow.down.circle",
                         value: "\(model.model.downloadGB.formatted(.number.precision(.fractionLength(0...1)))) GB")
                .accessibilityIdentifier("ap.managedOCR.metric.download")
            if model.model.installedGB != model.model.downloadGB {
                readerMetric("Disk", systemImage: "internaldrive",
                             value: "\(model.model.installedGB.formatted(.number.precision(.fractionLength(0...1)))) GB")
                    .accessibilityIdentifier("ap.managedOCR.metric.disk")
            }
            readerMetric("Speed", systemImage: "speedometer", value: "\(Int(model.pick.secondsPerPage.rounded())) s/page")
                .accessibilityIdentifier("ap.managedOCR.metric.speed")
            readerMetric("Quality", systemImage: "text.badge.checkmark", value: quality.value)
                .help(quality.help)
                .accessibilityIdentifier("ap.managedOCR.metric.quality")
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("ap.managedOCR.metrics.\(model.shortID)")
    }

    static func qualityMetric(for model: ManagedOCRModel, score: Double?) -> (value: String, help: String) {
        if let score {
            return ("\(Int(score.rounded()))/100", "Overall text match on test pages. Failed pages score zero.")
        }
        if model == .churro3B {
            return ("Historical", "Historical specialist trained on CHURRO-DS; scores on overlapping sources are disclosed separately.")
        }
        return ("Not measured", "Not measured on the general test set.")
    }

    private func readerMetric(_ name: String, systemImage: String, value: String) -> some View {
        Label {
            VStack(alignment: .leading, spacing: 2) {
                Text(name).foregroundStyle(.secondary)
                Text(value).fontWeight(.medium).monospacedDigit()
            }
        } icon: {
            Image(systemName: systemImage).foregroundStyle(.secondary)
        }
        .font(.caption)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(name), \(value)")
    }

    // MARK: Local models

    @ViewBuilder private var localModelsSection: some View {
        Section {
            if ManagedGemma.supportedArchitecture {
                let offered = ManagedOCRModel.offered()
                ForEach(offered) { m in managedOCRRow(m, recommended: m == offered.first) }
                if offered.isEmpty {
                    Text("Downloadable readers need at least 16 GB of memory.")
                        .font(.caption).foregroundStyle(.primary)
                        .fixedSize(horizontal: false, vertical: true)
                } else {
                    Link("Local model benchmarks", destination: Handbook.Section.localModels.url)
                        .accessibilityIdentifier("ap.settings.localModelBenchmarks")
                }
            } else {
                Text("Downloadable readers and specialized models require Apple silicon.")
                    .font(.caption)
            }
        } header: {
            Text("Page readers")
        }
        .id(SettingsSearchDestination.readers)
        .accessibilityIdentifier("ap.settings.individualModels")
        if ManagedGemma.supportedArchitecture {
            specializedModelsSection
        }
    }

    private var specializedModelsSection: some View {
        Section {
            VStack(alignment: .leading, spacing: 4) {
                LabeledContent("Gemma 3 12B (box and folder labels)") {
                    if gemma.installed, gemma.runtimeStatus == nil {
                        Text("Installed").foregroundStyle(.primary)
                    } else if ManagedGemma.supported {
                        if gemma.installing {
                            Button("Pause Download") { gemma.pauseDownload() }
                        } else {
                            Button(gemma.installed ? "Retry Setup…" : "Download…") { confirmGemmaDownload = true }
                                .accessibilityIdentifier("ap.gemma.settingsDownload")
                        }
                    } else {
                        Text("Not available on this Mac").foregroundStyle(.primary)
                    }
                }
                Group {
                    if let status = gemma.runtimeStatus { Text(status) }
                    else if !gemma.installed && ManagedGemma.supported { Text("8 GB download") }
                    else if !ManagedGemma.supported { Text(ManagedGemma.requirements) }
                    if let status = gemma.installStatus { Text(status) }
                    Link("Gemma terms", destination: ManagedGemmaBanner.termsURL)
                }
                .font(.caption).foregroundStyle(.primary)
                .fixedSize(horizontal: false, vertical: true)
            }
            .id(SettingsSearchDestination.gemma)
            SpecialistDownloadRow(helper: .publication, title: "Qwen3.5 4B (item publication dates)",
                                  identifier: "ap.managedItemFieldsText", requirements: "Needs 16 GB Apple silicon",
                                  detail: "Up to 4.4 GB disk space · 4.8 GB memory in use.")
            .id(SettingsSearchDestination.itemModel)
            if LocalSegmenter.defaultWeightsPublished {
                SpecialistDownloadRow(helper: .segmenter, title: "Qwen3.5 2B (document breaks)",
                                      identifier: "ap.managedSegmenter", requirements: "Needs 16 GB Apple silicon",
                                      detail: "About 6 GB peak memory on measured batches. Choose local document grouping separately.")
            }
            VStack(alignment: .leading, spacing: 4) {
                Text("Newspaper layout helper")
                NewspaperLayoutDownloadRow()
            }
            .id(SettingsSearchDestination.newspaperHelper)
        } header: {
            Text("Specialized models")
        }
    }
}

private struct SpecialistDownloadRow: View {
    @ObservedObject var helper: ManagedSpecialist
    let title: String
    let identifier: String
    let requirements: String
    let detail: String
    @State private var confirmDownload = false
    @State private var confirmRemove = false

    private var size: String { "\(helper.model.downloadGB.formatted()) GB" }

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            LabeledContent(title) {
                HStack(spacing: 8) {
                    switch helper.state {
                    case .notInstalled, .failed:
                        if helper.supported {
                            Button(helper.state == .notInstalled ? "Download…" : "Try Again…") {
                                confirmDownload = true
                            }
                            .accessibilityIdentifier("\(identifier).download")
                        } else {
                            Text(requirements).foregroundStyle(.primary)
                        }
                        if helper.partial {
                            Button("Remove…") { confirmRemove = true }
                                .accessibilityIdentifier("\(identifier).remove")
                        }
                    case .removing:
                        ProgressView().controlSize(.small)
                    case .installing(_, let share):
                        if let share {
                            ProgressView(value: share).frame(width: 120)
                            Text("\(Int(share * 100))%").font(.caption).monospacedDigit()
                        } else {
                            ProgressView().controlSize(.small)
                        }
                        Button("Cancel") { helper.cancel() }
                            .accessibilityIdentifier("\(identifier).cancel")
                    case .installed:
                        Text("Installed").foregroundStyle(.primary)
                        Button("Remove…") { confirmRemove = true }
                            .accessibilityIdentifier("\(identifier).remove")
                    }
                }
            }
            Group {
                switch helper.state {
                case .installing(let status, _): Text(status)
                case .failed(let why): Text(why)
                case .removing: Text("Removing…")
                case .notInstalled where helper.supported:
                    Text(helper.partial ? "Download resumes where it left off." : "\(size) download")
                case .notInstalled, .installed: EmptyView()
                }
            }
            .font(.caption).foregroundStyle(.primary)
            .fixedSize(horizontal: false, vertical: true)
        }
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier(identifier)
        .confirmationDialog("Download \(helper.model.name)?", isPresented: $confirmDownload, titleVisibility: .visible) {
            Button("Download") { helper.download() }
        } message: {
            Text("\(size) download from Hugging Face (Apache 2.0). \(detail)")
        }
        .confirmationDialog("Remove \(helper.model.name)?", isPresented: $confirmRemove, titleVisibility: .visible) {
            Button("Remove", role: .destructive) { Task { await helper.remove() } }
        } message: {
            Text("Removes \(title) from this folder and frees up to \(size).")
        }
    }
}

/// Reusable in-app click-through confirmation for opt-in non-commercial / research-use-only model downloads
/// (`qwen-research`, `CC BY-NC`, `CC BY-NC-SA`, `Modified OpenRAIL-M`; owner, 2026-12-22).
struct NonCommercialLicenseSheet: View {
    let models: [ManagedOCRModel]
    let summary: String
    let onConfirm: () -> Void
    let onCancel: () -> Void
    @State private var accepted = false

    private var title: String {
        models.count == 1 ? "Non-Commercial License — \(models[0].model.name)" : "Non-Commercial Model Licenses"
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text(title)
                .font(.title3.weight(.semibold))
                .accessibilityIdentifier("ap.models.ncTermsTitle")
            Text(summary)
                .font(.callout)
                .fixedSize(horizontal: false, vertical: true)
            Divider()
            ForEach(models) { model in
                VStack(alignment: .leading, spacing: 6) {
                    Text("\(model.model.name) · \(model.license.category.rawValue)")
                        .font(.headline)
                    Text(model.license.notice)
                        .font(.callout)
                        .fixedSize(horizontal: false, vertical: true)
                    if let caveat = model.license.caveat {
                        Label(caveat, systemImage: "info.circle")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                    Link("View \(model.model.name) license terms", destination: model.license.termsURL)
                        .font(.caption)
                }
            }
            Divider()
            Toggle("I confirm this download is for non-commercial or research use under these license terms.", isOn: $accepted)
                .toggleStyle(.checkbox)
                .accessibilityIdentifier("ap.models.ncTermsAccept")
            HStack {
                Spacer()
                Button("Cancel", role: .cancel, action: onCancel)
                    .keyboardShortcut(.cancelAction)
                    .accessibilityIdentifier("ap.models.ncTermsCancel")
                Button("Download", action: onConfirm)
                    .buttonStyle(.borderedProminent)
                    .disabled(!accepted)
                    .accessibilityIdentifier("ap.models.ncTermsDownload")
            }
        }
        .padding(20)
        .frame(width: 520)
        .accessibilityElement(children: .contain)
        .accessibilityIdentifier("ap.models.ncTermsSheet")
    }
}
