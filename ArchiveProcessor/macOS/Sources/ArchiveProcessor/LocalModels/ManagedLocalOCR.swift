import Combine
import Foundation
import ProcessorCore

/// W49.proc-managed-local-ocr — the page readers the app downloads and runs itself, with no server to install. The
/// curated set is the local route's measured picks (`LocalModelRoute.picks`), each pinned to the revision the bench
/// read: Qwen3.5 9B (91.95 NES on the owner's 96, the best reader measured on a Mac) and Qwen3-VL 8B (89.68), against
/// Apple Vision's 83.07. Gemma 3 12B is not offered: it read the 96 at 52.5 (`segbench-results/ocr-gemma3-12b.md`).
/// The raw value is stored in `DefaultsKeys.gatewayManagedModel`.
enum ManagedOCRModel: String, CaseIterable, Identifiable, Sendable {
    case qwen35_9B = "mlx-community/Qwen3.5-9B-4bit"
    case qwen3VL8B = "mlx-community/Qwen3-VL-8B-Instruct-4bit"
    case lightOnOCR3_4B = "prithivMLmods/LightOnOCR-3-4B-MLX/8bit"
    case ovisOCR3 = "ATH-MaaS/OvisOCR3"
    case miniCPMOCR = "nativ-community/MiniCPM-OCR-1.0-bf16"

    var id: String { rawValue }
    var canBeDefaultReader: Bool { LocalModelRoute.automaticPicks.contains(pick) }
    /// For accessibility identifiers.
    var shortID: String {
        switch self {
        case .qwen35_9B: "qwen35-9b"
        case .qwen3VL8B: "qwen3vl-8b"
        case .lightOnOCR3_4B: "lightonocr3-4b"
        case .ovisOCR3: "ovisocr3"
        case .miniCPMOCR: "minicpm-ocr"
        }
    }

    /// The address a managed gateway carries. Nothing is sent to it: the supervisor gives each request its worker's.
    static let baseURL = "app-managed://this-mac"

    var benchmarkRouteID: String {
        switch self {
        case .qwen35_9B: "qwen3.5-9b-mlx4"
        case .qwen3VL8B: "qwen3-vl-8b-mlx4"
        case .lightOnOCR3_4B: "lightonocr-3-4b-mlx8"
        case .ovisOCR3: "ovisocr3-bf16"
        case .miniCPMOCR: "minicpm-ocr-1.0-mlx-bf16"
        }
    }

    var pick: LocalModelRoute.Pick {
        switch self {
        case .qwen35_9B: LocalModelRoute.qwen35_9B4
        case .qwen3VL8B: LocalModelRoute.qwen3VL8B4
        case .lightOnOCR3_4B: LocalModelRoute.lightOnOCR3_4B8
        case .ovisOCR3: LocalModelRoute.ovisOCR3
        case .miniCPMOCR: LocalModelRoute.miniCPMOCR
        }
    }

    /// Revisions as `ocr_mac_local.py` and `rotation_routes.py` read them; peaks the whole process's on the 18 GB M3
    /// Pro (`ocr-mac-local*.md`, 99 full pages; in-app 4-line scratch proofs peaked at 7.95 GB for Qwen3.5 9B,
    /// 7.71 GB for Qwen3-VL 8B, and 7.24 GB for LightOnOCR-3 4B); downloads measured on this Mac (Qwen3.5 9B: 5.98 GB /
    /// 5.57 GiB, W49.proc-managed-ocr-9b-check; Qwen3-VL 8B: 5.8 GB / 5.4 GiB; LightOnOCR-3 4B 8-bit: 5.16 GB / 4.81 GiB,
    /// W49.proc-kind-split-mac-fu).
    var model: LocalModelSupervisor.Model {
        switch self {
        case .qwen35_9B:
            LocalModelSupervisor.Model(name: "Qwen3.5 9B", repo: rawValue,
                                       revision: "8b2b98c00a6b4d291155e4890773ca8f769aee53", peakGB: 9.1, downloadGB: 6.0)
        case .qwen3VL8B:
            LocalModelSupervisor.Model(name: "Qwen3-VL 8B", repo: rawValue,
                                       revision: "defcdea7cc7a4b0858fea563cbbce171d328e457", peakGB: 8.4, downloadGB: 5.8)
        case .lightOnOCR3_4B:
            LocalModelSupervisor.Model(name: "LightOnOCR-3 4B", repo: "prithivMLmods/LightOnOCR-3-4B-MLX",
                                       revision: "e93084acf44a380776866b23b122f48fe47cab7f", peakGB: 7.9, downloadGB: 5.2,
                                       subpath: "8bit")
        case .ovisOCR3:
            LocalModelSupervisor.Model(name: "OvisOCR3", repo: rawValue,
                                       revision: "5b252386ba615bd464a5a26597560eaba87dae5c",
                                       peakGB: pick.memoryGiB, downloadGB: 1.7)
        case .miniCPMOCR:
            LocalModelSupervisor.Model(name: "MiniCPM-OCR 1.0", repo: rawValue,
                                       revision: "e25a68a1434d6696b2ed98b4c6ef6746e1c7b405",
                                       peakGB: pick.memoryGiB, downloadGB: 2.621146275,
                                       requiresCompactRuntime: true, files: Self.miniCPMFiles)
        }
    }

    /// The shared software (uv, Python and mlx-vlm), measured: about 1.3 GB, once for every model.
    static let softwareGB = 1.3

    /// SHA256SUMS at the pinned BF16 conversion revision, limited to runtime files.
    private static let miniCPMFiles: [String: LocalModelSupervisor.PinnedFile] = [
        "chat_template.jinja": .init(bytes: 7_698, sha256: "5ab57b7da5912d92dd9ab46a77b14964bd86a919bce9722eda0dfcc950620706"),
        "config.json": .init(bytes: 3_262, sha256: "0c1c7791d0db9e73b09b0d0758ce82d8ab5fc0909b743695d65b8a4f705dda2d"),
        "conversion.json": .init(bytes: 435, sha256: "c1dcc26be9a21005a2653de1b3cf49187a2ed9d12069e7ed64a3cb2dd28dbbb4"),
        "generation_config.json": .init(bytes: 186, sha256: "b648cbc1b915542198fbfd98657705ebef2c354204ed4706cb859efefb90ce00"),
        "model.safetensors": .init(bytes: 2_601_072_861, sha256: "a8a8a3cfc3fc1ef2eebe5ceb456cbfe45d9b04bbb6395ab7f64f375fcf0520ff"),
        "model.safetensors.index.json": .init(bytes: 65_304, sha256: "7b66e3d82eeeab9b2da6f7db33b7a58d8a886e24c312ebc7da02bb24ee21926d"),
        "preprocessor_config.json": .init(bytes: 374, sha256: "ace5e0b55828c4f2f7ca8bddc2ef378dc5e8033aedffe927fb0c19c8ceed9002"),
        "processor_config.json": .init(bytes: 1_049, sha256: "6ba5c8a09416302f846f7b5d4c5535c4344a02ef5c016b499703284a27373e22"),
        "tokenizer.json": .init(bytes: 19_993_565, sha256: "6269eb38f25c20c0f2ba676577f2e5603f79eab3be573dfdaa727ca6eeb5522d"),
        "tokenizer_config.json": .init(bytes: 1_201, sha256: "7f534ec298b3213a633776ad7f3375a949598ca204dc4938bf52267eedfba6b8"),
        "video_preprocessor_config.json": .init(bytes: 340, sha256: "e64a82b0663a284c1bc27ede70d1fe51f1e60628b6df725a581e5609f1432153"),
    ]

    static let miniCPMTermsURL = URL(string: "https://huggingface.co/openbmb/MiniCPM-OCR-1.0#license")!

    /// What it needs, said before the download starts.
    var sizeNote: String {
        let m = model
        return "\(Self.gb(m.downloadGB)) GB download · up to \(Self.gb(m.downloadGB + Self.softwareGB)) GB disk space "
            + "· \(Self.gb(m.peakGB)) GB memory in use."
    }

    var downloadNote: String {
        if self == .miniCPMOCR {
            let softwareGB = Double(LocalModelSupervisor.compactRuntimeMB) / 1000
            let software = LocalModelSupervisor.compactRuntimeInstalled ? "" : " Allow \(Self.gb(softwareGB)) GB more on this Mac for shared software."
            return "2.621 GB of weights · English and Chinese page OCR · runs on this Mac. "
                + "OpenBMB Apache 2.0 weights. MLX conversion by Nativ." + software
        }
        return sizeNote + " From Hugging Face (Apache 2.0)."
    }

    private static func gb(_ value: Double) -> String {
        value.rounded() == value ? String(Int(value)) : String(format: "%.1f", value)
    }

    /// The models this Mac can run, recommended first. OvisOCR3 is a page choice on the measured 18 GB class and up.
    static func offered(memoryGB: Double? = nil) -> [ManagedOCRModel] {
        guard ManagedGemma.supportedArchitecture else { return [] }
#if DEBUG
        let memoryGB = memoryGB ?? ProcessorUITestConfiguration.managedOCRMemoryGB ?? LocalModelRoute.thisMacMemoryGB
#else
        let memoryGB = memoryGB ?? LocalModelRoute.thisMacMemoryGB
#endif
        let suggested = LocalModelRoute.picks(memoryGB: memoryGB).compactMap { p in allCases.first { $0.pick == p } }
        return memoryGB >= 18 ? suggested + [.ovisOCR3, .miniCPMOCR] : suggested
    }

    static func stored(_ d: UserDefaults = .standard) -> ManagedOCRModel? {
        ManagedOCRModel(rawValue: d.string(forKey: DefaultsKeys.gatewayManagedModel) ?? "")
    }

    /// W49.proc-managed-mac-image-calls — the Mac's page-image calls to Qwen3-VL 8B (the date search in
    /// `DateRoute.runLocal`, the image half of `ItemFieldExtractor`'s `.mac` call). With the app's own copy installed,
    /// the request goes to its worker through `LocalModelSupervisor.withEndpoint` (its secret, one model loaded, one
    /// request at a time); otherwise to the mlx-vlm server only with internal storage. The body and its
    /// limits are the caller's either way. A managed failure throws, which the callers read as no reply.
    static func sendImageCall(_ request: URLRequest) async throws -> (Data, URLResponse) {
        let supervisor = await LocalModelSupervisor.serving
        let model = qwen3VL8B.model
        guard await supervisor.isInstalled(model) else {
            // An external store must not turn a managed request into a server-side model fetch.
            if await supervisor.usesExternalWeights { throw LocalModelSupervisor.Failure.runtime }
            return try await supervisor.withExternalServerTurn(named: model.name) {
                try await NetworkSession.data(for: request, policy: .nonIdempotent, maxRetries: 0, followRedirects: false)
            }
        }
        return try await supervisor.withEndpoint(model) { url, secret in
            var pointed = request
            pointed.url = url
            pointed.setValue(secret, forHTTPHeaderField: "Authorization")
            return try await NetworkSession.data(for: pointed, policy: .nonIdempotent, maxRetries: 0, followRedirects: false)
        }
    }

    /// W49.proc-managed-item-fields-text — the Mac item-field call's Qwen3.5 4B text half (publication date).
    /// With the app's own Qwen3.5 4B installed, routes through `LocalModelSupervisor.withEndpoint` (one model loaded at
    /// a time, never beside Qwen3-VL 8B); otherwise falls back to the mlx-vlm server at 127.0.0.1:8080 only with internal storage.
    static func sendItemFieldTextCall(_ request: URLRequest) async throws -> (Data, URLResponse) {
        let supervisor = await LocalModelSupervisor.serving
        let model = LocalModelSupervisor.qwen35_4b
        guard await supervisor.isInstalled(model) else {
            // An external store must not turn a managed request into a server-side model fetch.
            if await supervisor.usesExternalWeights { throw LocalModelSupervisor.Failure.runtime }
            return try await supervisor.withExternalServerTurn(named: model.name) {
                try await NetworkSession.data(for: request, policy: .nonIdempotent, maxRetries: 0, followRedirects: false)
            }
        }
        return try await supervisor.withEndpoint(model) { url, secret in
            var pointed = request
            pointed.url = url
            pointed.setValue(secret, forHTTPHeaderField: "Authorization")
            return try await NetworkSession.data(for: pointed, policy: .nonIdempotent, maxRetries: 0, followRedirects: false)
        }
    }
}

/// Independent download state for each specialist, sharing the supervisor and its selected store.
@MainActor
final class ManagedSpecialist: ObservableObject {
    static let segmenter = ManagedSpecialist(model: LocalSegmenter.model,
        supported: supportsManagedModels && LocalSegmenter.defaultWeightsPublished)
    static let publication = ManagedSpecialist(model: LocalModelSupervisor.qwen35_4b,
                                                supported: supportsManagedModels)

    private static var supportsManagedModels: Bool {
        ManagedGemma.supportedArchitecture && LocalModelSupervisor.currentProfile.supportsLocalModels
    }

    @Published private(set) var state: ManagedLocalOCR.State = .notInstalled
    @Published private(set) var partial = false
    private var installation: Task<Void, Never>?
    private let supervisor: LocalModelSupervisor

    let model: LocalModelSupervisor.Model
    let supported: Bool

    init(model: LocalModelSupervisor.Model, supported: Bool, supervisor: LocalModelSupervisor = .shared) {
        self.model = model
        self.supported = supported
        self.supervisor = supervisor
        refresh()
    }

    func refresh(changedFolder: Bool = false) {
        guard installation == nil, state != .removing else { return }
        if !changedFolder, case .failed = state, !supervisor.isInstalled(model) { return }
        state = supervisor.isInstalled(model) ? .installed : .notInstalled
        partial = state == .notInstalled && supervisor.downloadedBytes(model) > 0
    }

    func download() {
        guard installation == nil, state != .removing, supported || KeychainHelper.isHeadlessTestMode else { return }
        do {
            if let spaceIssue = try supervisor.spaceError(for: model) {
                state = .failed(spaceIssue)
                return
            }
        } catch {
            state = .failed(supervisor.storageIssue ?? error.localizedDescription)
            return
        }
        state = .installing("Preparing the download…", nil)
        installation = Task {
            defer { installation = nil }
            do {
                try await supervisor.install(model) { step in
                    guard case .installing = self.state else { return }
                    self.state = switch step {
                    case .waiting: .installing("Waiting for another model’s download to finish…", nil)
                    case .software: .installing("Installing shared software…", nil)
                    case .model(let share): .installing("Downloading \(self.model.name)…", share)
                    }
                }
                state = .installed
                partial = false
            } catch {
                if supervisor.downloadedBytes(model) > 0 { partial = true }
                if error as? LocalModelSupervisor.Failure == .tooLarge {
                    state = .failed("The model needs more memory than this Mac can spare.")
                } else if case LocalModelSupervisor.Failure.insufficientSpace(let message) = error {
                    state = .failed(message)
                } else {
                    state = Task.isCancelled || error is CancellationError
                        ? .failed("Download cancelled. What arrived is kept; Download again resumes it.")
                        : .failed(supervisor.storageIssue ?? "The model could not be downloaded. Check your connection and free disk space, then try again.")
                }
            }
        }
    }

    func cancel() { installation?.cancel() }
    func cancelAll() { installation?.cancel() }

    func remove() async {
        guard installation == nil, state != .removing else { return }
        let before = state
        state = .removing
        do {
            try await supervisor.remove(model)
            state = .notInstalled
            partial = false
        } catch LocalModelSupervisor.Failure.installing {
            state = before
        } catch {
            state = supervisor.isInstalled(model) ? before
                : .failed("The model could not be removed completely. Quit the app and try again.")
        }
    }
}

/// The downloads, removals and failures the operator sees for the managed page readers. `LocalModelSupervisor` installs
/// and runs them; this keeps each one's state for Settings › Models.
@MainActor
final class ManagedLocalOCR: ObservableObject {
    static let shared = ManagedLocalOCR()

    enum State: Equatable {
        case notInstalled
        case installing(String, Double?)
        case failed(String)
        case installed
        case removing
    }

    @Published private(set) var states: [ManagedOCRModel: State] = [:]
    /// Models with a download's files left on disk but not installed (a cancel or a failure): Remove deletes them.
    @Published private(set) var partial: Set<ManagedOCRModel> = []
    private var installations: [ManagedOCRModel: Task<Void, Never>] = [:]
    private let supervisor: LocalModelSupervisor

    init(supervisor: LocalModelSupervisor = .shared) {
        self.supervisor = supervisor
        refresh()
    }

    func refresh(changedFolder: Bool = false) {
        for m in ManagedOCRModel.allCases where installations[m] == nil && state(m) != .removing {
            if !changedFolder, case .failed = state(m), !supervisor.isInstalled(m.model) { continue }
            partial.remove(m)
            states[m] = supervisor.isInstalled(m.model) ? .installed : .notInstalled
            if states[m] == .notInstalled, supervisor.hasPartialDownload(m.model) { partial.insert(m) }
        }
    }

    func state(_ m: ManagedOCRModel) -> State { states[m] ?? .notInstalled }

    /// Downloads the model (and the shared software, if it is missing). Also the retry after a failure: the installer
    /// keeps what already arrived and fetches the rest.
    func download(_ m: ManagedOCRModel) {
        guard installations[m] == nil, state(m) != .removing, ManagedOCRModel.offered().contains(m) || KeychainHelper.isHeadlessTestMode else { return }
        do {
            if let spaceIssue = try supervisor.spaceError(for: m.model) {
                states[m] = .failed(spaceIssue)
                return
            }
        } catch {
            states[m] = .failed(supervisor.storageIssue ?? error.localizedDescription)
            return
        }
        states[m] = .installing("Preparing the download…", nil)
        installations[m] = Task {
            defer { installations[m] = nil }
            do {
                try await supervisor.install(m.model) { step in
                    guard case .installing = self.states[m] else { return }
                    self.states[m] = switch step {
                    case .waiting: .installing("Waiting for another model’s download to finish…", nil)
                    case .software: .installing("Installing the reader’s software…", nil)
                    case .model(let share): .installing("Downloading \(m.model.name)…", share)
                    }
                }
                states[m] = .installed
                partial.remove(m)
            } catch {
                if supervisor.hasPartialDownload(m.model) { partial.insert(m) }
                // A Reader chosen before its download finished (Local HD) is not left on a model that never arrived.
                let d = UserDefaults.standard
                if supervisor.storageIssue == nil, ManagedOCRModel.stored(d) == m, d.bool(forKey: DefaultsKeys.useGateway), !supervisor.isInstalled(m.model) {
                    ReaderChoice.appleVision.apply(d)
                }
                states[m] = Task.isCancelled || error is CancellationError
                    ? .failed("Download cancelled. What arrived is kept; Download again resumes it.")
                    : .failed(supervisor.storageIssue ?? Self.failure(error))
            }
        }
    }

    func cancel(_ m: ManagedOCRModel) { installations[m]?.cancel() }

    /// Cancels every in-flight download task (e.g. on app termination, S-058).
    func cancelAll() { for m in Array(installations.keys) { installations[m]?.cancel() } }

    /// Removes the model's files. If it was the Reader, Apple Vision becomes the Reader, so a run never waits on a model
    /// that is gone.
    func remove(_ m: ManagedOCRModel, defaults d: UserDefaults = .standard) async {
        guard installations[m] == nil, state(m) != .removing else { return }
        let before = state(m)
        states[m] = .removing
        do {
            try await supervisor.remove(m.model)
            states[m] = .notInstalled
            partial.remove(m)
        } catch let error as LocalModelStorage.Failure {
            states[m] = .failed(error.localizedDescription)
            return
        } catch LocalModelSupervisor.Failure.installing {
            states[m] = before
            return
        } catch {
            states[m] = supervisor.isInstalled(m.model) ? before
                : .failed("The model could not be removed completely. Quit the app and try again.")
            if supervisor.isInstalled(m.model) || supervisor.storageIssue != nil { return }
        }
        if ManagedOCRModel.stored(d) == m {
            if d.bool(forKey: DefaultsKeys.useGateway) { ReaderChoice.appleVision.apply(d) }
            d.set("", forKey: DefaultsKeys.gatewayManagedModel)
        }
    }

    /// Makes the installed model the Reader.
    func use(_ m: ManagedOCRModel, defaults d: UserDefaults = .standard) {
        guard m.canBeDefaultReader, state(m) == .installed else { return }
        ReaderChoice.managed(m).apply(d)
    }

    private static func failure(_ error: Error) -> String {
        if case LocalModelSupervisor.Failure.insufficientSpace(let message) = error {
            return message
        }
        if (error as? URLError)?.code == .notConnectedToInternet {
            return "You’re offline. Reconnect to the internet and try the download again."
        }
        let reason = switch error as? LocalModelSupervisor.Failure {
        case .runtime, .installer: "The installer could not be prepared."
        case .software: "The reader's software could not be installed."
        case .model: "The model could not be downloaded."
        case .tooLarge: "The model needs more memory than this Mac can spare."
        default: "The model could not be set up."
        }
        return reason + " Check your connection and free disk space, then try again."
    }
}
