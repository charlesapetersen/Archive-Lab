import Combine
import CryptoKit
import Darwin
import Foundation
import os
import ProcessorCore

/// W49.proc-local-model-supervisor — the one owner of the models this app downloads and runs on the Mac. Everything
/// that starts, keeps or stops such a model goes through it (`scripts/check-local-model-seam.sh` fails on a Python
/// or MLX lifecycle anywhere else), so these hold for every caller at once:
///
/// - **One runtime.** uv, a pinned Python and a pinned mlx-vlm are installed once under `root`; each model adds only
///   its pinned weights. `LocalModelWorker.py` serves whichever model the supervisor names.
/// - **One large model resident.** A read for a model that is not loaded first stops the loaded one and waits for its
///   process to exit before the next starts, so two large models are never in memory together. A model whose
///   measured peak passes `memoryCeilingGB` is refused, and one read runs at a time.
/// - **Keep-alive by context.** A loaded model stays `keepAliveLiveCapture` after its last read while a Live Capture
///   session is receiving (a model load costs seconds on every label otherwise), `keepAliveIdle` when none is. Memory
///   pressure unloads an idle model at once.
/// - **Stage batching.** A stage that reads many pages with one model (`withStage`) keeps that model loaded between
///   reads. Other models wait for the stage to end, though the stage itself can take an external server turn.
@MainActor
final class LocalModelSupervisor: ObservableObject {
    struct PinnedFile: Hashable, Codable, Sendable {
        let bytes: Int
        let sha256: String
    }

    struct Model: Hashable, Sendable {
        let name: String
        let repo: String
        let revision: String
        /// Optional subdirectory inside the Hugging Face repo (e.g. "8bit" for multi-quantization repos).
        let subpath: String?
        /// The peak memory measured while it reads, in binary GiB (`2^30` bytes; Apple's "GB" RAM unit).
        let peakGB: Double
        /// What its pinned weights take to download, in GB (the download's progress is measured against it).
        let downloadGB: Double
        /// Installed disk footprint in GB when local quantization shrinks the upstream download. Defaults to `downloadGB`.
        let installedGB: Double
        /// Temporary disk headroom required during download/conversion in GB. Defaults to `downloadGB`.
        let stagingGB: Double
        let requiresCompactRuntime: Bool
        /// Optional on-device MLX quantization bit width (e.g. 8 for CHURRO-3B).
        let quantizeBits: Int?
        let files: [String: PinnedFile]

        init(name: String, repo: String, revision: String, peakGB: Double, downloadGB: Double, subpath: String? = nil,
             requiresCompactRuntime: Bool = false, quantizeBits: Int? = nil, installedGB: Double? = nil,
             stagingGB: Double? = nil, files: [String: PinnedFile] = [:]) {
            self.name = name
            self.repo = repo
            self.revision = revision
            self.subpath = subpath
            self.peakGB = peakGB
            self.downloadGB = downloadGB
            self.installedGB = installedGB ?? downloadGB
            self.stagingGB = stagingGB ?? downloadGB
            self.requiresCompactRuntime = requiresCompactRuntime
            self.quantizeBits = quantizeBits
            self.files = files
        }
    }

    /// The box and folder label reader (W47.ct-capture-gemma): 8.95 and 9.00 GiB lifetime peak footprint through this
    /// supervisor on the 18 GB M3 Pro, one synthetic label each; 8.92 GiB (`9,573 MB` decimal) over 45 calls in
    /// `segbench-results/processor-round5-memory.md` (`8.04 GiB` MLX-only GPU peak in `segbench-results/ct-read.md`).
    nonisolated static let gemma3_12b = Model(name: "Gemma 3 12B", repo: "mlx-community/gemma-3-12b-it-4bit",
                                  revision: "86cc6a8dedbc456dd0e4af01a9d09f396f77e558", peakGB: 9.0,
                                  downloadGB: 8.0)

    /// The Mac item-field text reader for publication dates (W49.proc-managed-item-fields-text): exact repo and
    /// revision measured in `segbench-results/item-fields-score.md` (~5.0 s/doc, 4.8 GB peak, 3.06 GB / 2.85 GiB).
    nonisolated static let qwen35_4b = Model(name: "Qwen3.5 4B", repo: "lmstudio-community/Qwen3.5-4B-MLX-4bit",
                                             revision: "c43ee1d65576a5d98de1e8405cac93c371a655c1", peakGB: 4.8,
                                             downloadGB: 3.1)

    /// Adaptive admission ceiling on `model.peakGB` in binary GiB for the current Mac's memory profile
    /// (`MacLocalModelProfile`: `0` below 16 GB, `10.0 GiB` on 16–18 GB, `16.0 GiB` on 24 GB, and
    /// `min(memoryGB - 10, floor(memoryGB * 0.75))` on 32+ GB; W52.proc-mac-adaptive-ram-profiles).
    /// Contracts check `ri_lifetime_max_phys_footprint / 2^30` against it; running workers are not killed if they exceed it.
    nonisolated static var currentProfile: MacLocalModelProfile {
#if DEBUG
        if let simulated = ProcessorUITestConfiguration.managedOCRMemoryGB {
            return MacLocalModelProfile.forMemoryGB(simulated)
        }
#endif
        return MacLocalModelProfile.current
    }
    nonisolated static var memoryCeilingGB: Double { currentProfile.memoryCeilingGB }
    static func memoryCeilingGB(forMemoryGB memoryGB: Double) -> Double {
        MacLocalModelProfile.forMemoryGB(memoryGB).memoryCeilingGB
    }
    static let keepAliveLiveCapture: Duration = .seconds(300)
    static let keepAliveIdle: Duration = .seconds(30)
    /// A first read also loads the model (about 8 GB from disk). External or network volumes read slower (S-331).
    static let loadTimeout: Duration = .seconds(90)
    static let externalLoadTimeout: Duration = .seconds(300)

    nonisolated static let defaultRoot = URL.applicationSupportDirectory.appending(
        path: "ArchiveProcessor/Local Models/v1", directoryHint: .isDirectory)
    nonisolated static var runtimeInstalled: Bool { runtimeInstalled(at: defaultRoot) }
    nonisolated static func runtimeInstalled(at root: URL) -> Bool {
        compactRuntimeInstalled(at: root)
            || environmentReady(standardEnvironment(root))
    }
    nonisolated static var compactRuntimeInstalled: Bool { compactRuntimeInstalled(at: defaultRoot) }
    /// Startup-disk headroom for the environment, Python and the package cache.
    nonisolated static let compactRuntimeMB = 2000

    static let shared = LocalModelSupervisor(root: defaultRoot, storage: .shared)

#if DEBUG
    /// A contract's own supervisor, used in place of `shared` by the clients that read through one.
    static var testOverride: LocalModelSupervisor?
    static var serving: LocalModelSupervisor { testOverride ?? shared }
#else
    static var serving: LocalModelSupervisor { shared }
#endif

    enum Failure: Error, Equatable {
        case runtime, installer, software, model, conversion, tooLarge, unload, start, reader, stopped, installing
        case insufficientSpace(String)
    }

    enum ExternalServerFailure: LocalizedError {
        case unload, stopped

        var errorDescription: String? {
            switch self {
            case .unload:
                "The app’s managed model did not exit, so the request to your model server was skipped."
            case .stopped:
                "The request to your model server on this Mac was stopped."
            }
        }
    }

    /// Which part of an install is running; the model's download says how much of it has arrived (0 to 1).
    enum InstallStep: Sendable, Equatable { case waiting, waitingForReading, preparing, software, model(Double) }

    private static let uvURL = URL(string: "https://github.com/astral-sh/uv/releases/download/0.11.21/uv-aarch64-apple-darwin.tar.gz")!
    private static let uvDigest = "1f921d491ba5ffeea774eb04d6681ecee379101341cbb1500394993b541bf3f4"

    let root: URL
    let profile: MacLocalModelProfile
    var memoryCeilingGB: Double { profile.memoryCeilingGB }
    private let storage: LocalModelStorage
    private var changingFolder = false
    /// Includes operations waiting for a turn. A queued removal must never target a different store.
    private var storageUsers = 0
    private let interpreterOverride: URL?
    private let scriptOverride: URL?
    var keepAliveLiveCapture = LocalModelSupervisor.keepAliveLiveCapture
    var keepAliveIdle = LocalModelSupervisor.keepAliveIdle
    var loadTimeout = LocalModelSupervisor.loadTimeout
    var externalLoadTimeout = LocalModelSupervisor.externalLoadTimeout
#if DEBUG
    /// Test hooks for S-320 (free-space checks) and S-331 (external-volume load timeout).
    var availableBytesOverride: ((URL) -> Int?)?
    var externalVolumeOverride: ((URL) -> Bool)?
    var useOfflineWeightFixture = false
#endif
    private let session: URLSession
    private var pressure: DispatchSourceMemoryPressure?

    private final class Worker {
        let model: Model
        let process = Process()
        let parent = Pipe()
        let output = Pipe()
        let secret = UUID().uuidString
        var line = ""
        var port: UInt16?
        init(model: Model) { self.model = model }
    }

    private var resident: Worker?
    /// Stopped workers whose processes may not have exited yet. Nothing loads until they have.
    private var retiring: [Worker] = []
    private var busy = false
    /// Identifies the caller's scope even when the stage calls across actors.
    @TaskLocal private static var stageScope: UUID?
    /// `used` once a read in the stage has run: only then does the stage hold its model loaded.
    /// `loadFailed` once a load fails inside the stage, so subsequent documents fail immediately instead of retrying (S-331).
    private var stage: (model: Model, scopes: Set<UUID>, used: Bool, loadFailed: Bool)?
    /// Bumped when a model's reader is turned off, so reads already waiting for it stop.
    private var evictions: [Model: Int] = [:]
    /// Memory pressure that came while a read ran or a stage held the model: acted on when they finish. True if critical.
    private var pendingPressure: Bool?
    private var waiters: [(id: UUID, cont: CheckedContinuation<Void, Error>)] = []
    private var liveCaptures: Set<ObjectIdentifier> = []
    private var idle: Task<Void, Never>?
    private var generation = 0
    /// One software setup or weights download at a time. A converter releases this slot before taking its model turn.
    @Published private(set) var installingModel: Model?
    /// Setup and conversion can hold different turns, but must never use the same environment concurrently.
    private var settingUpEnvironment: String?
    private var convertingEnvironment: String?
    private var servingEnvironment: String?
    /// Post-download phases can remain visible after a converter releases the download slot.
    @Published private(set) var finishingInstalls: [Model: InstallStep] = [:]
    /// Every model currently inside `install(_:)`, including a quantized install waiting for a reading stage after
    /// releasing `installingModel` so non-quantized downloads can proceed.
    private var activeInstallModels: Set<Model> = []
    /// Only the installer holding the runtime can report progress. Waiting jobs
    /// must not replace the active name or reset its bar.
    @Published private(set) var downloadFraction: Double?
    /// A removal is deleting files: installs and reads wait for it.
    private var removing = false
#if DEBUG
    private var standInConversionCancelledOnce: Set<Model> = []
#endif

    private final class NoRedirects: NSObject, URLSessionTaskDelegate {
        func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                        newRequest request: URLRequest, completionHandler: @escaping @Sendable (URLRequest?) -> Void) {
            completionHandler(nil)
        }
    }

    private init(root: URL, interpreter: URL? = nil, script: URL? = nil, storage: LocalModelStorage,
                 profile: MacLocalModelProfile = LocalModelSupervisor.currentProfile) {
        self.profile = profile
        self.storage = storage
        self.root = root
        interpreterOverride = interpreter
        scriptOverride = script
        let config = URLSessionConfiguration.ephemeral
        config.connectionProxyDictionary = [:]
        session = URLSession(configuration: config, delegate: NoRedirects(), delegateQueue: nil)
        let source = DispatchSource.makeMemoryPressureSource(eventMask: [.warning, .critical], queue: .main)
        source.setEventHandler { [weak self, weak source] in
            let critical = source?.data.contains(.critical) ?? false
            MainActor.assumeIsolated { self?.memoryPressure(critical: critical) }
        }
        source.resume()
        pressure = source
    }

    // MARK: - The runtime

    nonisolated private static func standardEnvironment(_ root: URL) -> URL {
        root.appending(path: "env", directoryHint: .isDirectory)
    }

    nonisolated private static func compactEnvironment(_ root: URL) -> URL {
        root.appending(path: "env-mlx-0.8.5", directoryHint: .isDirectory)
    }

    nonisolated private static func compactRuntimeInstalled(at root: URL) -> Bool {
        environmentReady(compactEnvironment(root))
    }

    nonisolated private static func environmentReady(_ environment: URL) -> Bool {
        FileManager.default.fileExists(atPath: environment.appending(path: "ready").path)
            && FileManager.default.isExecutableFile(atPath: environment.appending(path: "bin/python").path)
    }

    private var unfinishedCompactEnvironment: URL? {
        let environment = Self.compactEnvironment(root)
        guard !Self.compactRuntimeInstalled(at: root), !LocalModelStorage.isLink(environment),
              FileManager.default.fileExists(atPath: environment.path) else { return nil }
        return environment
    }

    private var python: URL {
        interpreterOverride ?? (Self.compactRuntimeInstalled(at: root)
                                 ? Self.compactEnvironment(root).appending(path: "bin/python")
                                 : Self.standardEnvironment(root).appending(path: "bin/python"))
    }
    private var pythonEnvironment: URL { python.deletingLastPathComponent().deletingLastPathComponent() }
    private var script: URL? { scriptOverride ?? Bundle.main.url(forResource: "LocalModelWorker", withExtension: "py") }

    func setWeightsFolder(_ folder: URL?) async throws {
        guard !busy, storageUsers == 0 else { throw LocalModelStorage.Failure.busy }
        changingFolder = true
        busy = true
        defer {
            changingFolder = false
            release()
        }
        try await unload()
        try Task.checkCancellation()
        try storage.select(folder)
    }

    private func environment(_ model: Model) throws -> [String: String] {
        var env = [
            "HOME": root.path, "PATH": "/usr/bin:/bin", "LC_CTYPE": "UTF-8",
            "UV_CACHE_DIR": root.appending(path: "uv-cache").path,
            "UV_PYTHON_INSTALL_DIR": root.appending(path: "python").path,
            "UV_SYSTEM_CERTS": "true",
            "HF_HOME": try weightsRoot(model).appending(path: "model-store").path,
            "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1",
            "HF_HUB_DISABLE_TELEMETRY": "1",
            "HF_HUB_DISABLE_PROGRESS_BARS": "1",
            // Plain downloads into the model's own folder: the progress shown is measured there, and Xet's chunk cache
            // would hold a second copy of the weights on disk.
            "HF_HUB_DISABLE_XET": "1",
            "ARCHIVE_MODEL_REPO": model.repo, "ARCHIVE_MODEL_REVISION": model.revision,
        ]
        if let subpath = model.subpath, !subpath.isEmpty {
            env["ARCHIVE_MODEL_SUBPATH"] = subpath
        }
        if !model.files.isEmpty {
            env["ARCHIVE_MODEL_FILES"] = String(decoding: try JSONEncoder().encode(model.files), as: UTF8.self)
        }
        if let bits = model.quantizeBits, bits > 0 {
            env["ARCHIVE_MODEL_QUANTIZE_BITS"] = String(bits)
        }
        if model.requiresCompactRuntime { env["ARCHIVE_MODEL_REQUIRED_MODULE"] = "minicpm_ocr" }
#if DEBUG
        if useOfflineWeightFixture { env["HF_HUB_OFFLINE"] = "1" }
#endif
        return env
    }

    nonisolated private static func marker(_ model: Model, root: URL) -> URL {
        let sub = model.subpath.flatMap { $0.isEmpty ? nil : "@\($0.replacingOccurrences(of: "/", with: "-"))" } ?? ""
        return root.appending(path: "installed/\(model.repo.replacingOccurrences(of: "/", with: "--"))@\(model.revision)\(sub)")
    }

    private func weightsRoot(_ model: Model) throws -> URL {
        try Self.weightsRoot(model, storage: storage)
    }

    /// Never follow a redirected store during removal, marker writes or downloads. The
    /// snapshot's own links to blobs inside the cache are expected and left alone.
    nonisolated private static func weightsRoot(_ model: Model, storage: LocalModelStorage) throws -> URL {
        let weights = try storage.weightsRoot()
        let cache = weights.appending(path: "model-store")
        let hub = cache.appending(path: "hub")
        let repo = store(model, root: weights)
        let directories = [weights.appending(path: "installed"), cache, hub, repo, repo.appending(path: "blobs"),
                           repo.appending(path: "snapshots"), hub.appending(path: ".locks")]
        guard !directories.contains(where: LocalModelStorage.isLink) else { throw LocalModelStorage.Failure.unavailable }
        return weights
    }

    var usesExternalWeights: Bool { storage.externalPath != nil }
    var storageIssue: String? { storage.issue }

    func isInstalled(_ model: Model) -> Bool { Self.isInstalled(model, storage: storage) }

    /// Run settings are also built off the main actor. The default root names the runtime,
    /// never an override of a saved folder choice. Explicit scratch roots stay isolated.
    nonisolated static func isInstalled(_ model: Model, root: URL = defaultRoot) -> Bool {
        isInstalled(model, storage: root == defaultRoot ? .shared : LocalModelStorage(defaults: nil, runtime: root))
    }

    nonisolated static func isInstalled(_ model: Model, storage: LocalModelStorage) -> Bool {
        if model.requiresCompactRuntime && !compactRuntimeInstalled(at: storage.runtime) { return false }
        if storage === LocalModelStorage.shared, storage.externalPath != nil, !runtimeInstalled { return false }
        return hasDownloadedWeights(model, storage: storage)
    }

    nonisolated static func hasDownloadedWeights(_ model: Model, storage: LocalModelStorage = .shared) -> Bool {
        guard let weights = try? weightsRoot(model, storage: storage) else { return false }
        let completed = marker(model, root: weights)
        return !LocalModelStorage.isLink(completed)
            && (try? completed.resourceValues(forKeys: [.isRegularFileKey]).isRegularFile) == true
    }

    /// The model's own folder in the download store (Hugging Face's layout: its blobs and the snapshot pointing at them).
    nonisolated private static func store(_ model: Model, root: URL) -> URL {
        root.appending(path: "model-store/hub/models--\(model.repo.replacingOccurrences(of: "/", with: "--"))")
    }

    /// The bytes of the model's weights on disk so far, partial files included.
    func downloadedBytes(_ model: Model) -> UInt64 {
        guard let weights = try? weightsRoot(model),
              let files = FileManager.default.enumerator(at: Self.store(model, root: weights),
                                                         includingPropertiesForKeys: [.isRegularFileKey, .fileSizeKey]) else {
            return 0
        }
        var total: UInt64 = 0
        for case let file as URL in files {
            // The snapshot's entries are links to the blobs: counted once, as blobs.
            guard let values = try? file.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey]),
                  values.isRegularFile == true else { continue }
            total += UInt64(values.fileSize ?? 0)
        }
        return total
    }

    func hasPartialDownload(_ model: Model) -> Bool {
        (model.requiresCompactRuntime && unfinishedCompactEnvironment != nil) || downloadedBytes(model) > 0
    }

    nonisolated static func existingDirectory(for url: URL) -> URL {
        let fm = FileManager.default
        var current = url
        while !fm.fileExists(atPath: current.path), current.path != "/" {
            let parent = current.deletingLastPathComponent()
            if parent.path == current.path { break }
            current = parent
        }
        return current
    }

    nonisolated static func sharesVolume(_ a: URL, _ b: URL) -> Bool {
        let fm = FileManager.default
        guard let first = try? fm.attributesOfFileSystem(forPath: existingDirectory(for: a).path)[.systemNumber] as? NSNumber,
              let second = try? fm.attributesOfFileSystem(forPath: existingDirectory(for: b).path)[.systemNumber] as? NSNumber
        else { return true }
        return first == second
    }

    nonisolated static func systemAvailableBytes(at location: URL) -> Int? {
#if DEBUG
        if let bytes = ProcessorUITestConfiguration.managedDownloadAvailableBytes { return bytes }
#endif
        let target = existingDirectory(for: location)
        return try? target.resourceValues(forKeys: [.volumeAvailableCapacityKey]).volumeAvailableCapacity
    }

    func availableBytes(at location: URL) -> Int? {
#if DEBUG
        if let override = availableBytesOverride { return override(location) }
#endif
        return Self.systemAvailableBytes(at: location)
    }

    nonisolated static func checkDiskSpace(
        weightsMB: Int, softwareMB: Int, internalDisk: URL, weightsLocation: URL, sharedDisk: Bool,
        insufficientWeightsMessage: String = "There isn’t enough space for this download. Free up space or choose another drive.",
        availableBytes: (URL) -> Int? = systemAvailableBytes(at:)
    ) -> String? {
        if softwareMB > 0 {
            guard let free = availableBytes(internalDisk) else {
                return "Couldn’t check free space on this Mac for the shared software."
            }
            if free / 1_000_000 < softwareMB {
                return "Free up space on this Mac for the shared software."
            }
        }
        let needed = weightsMB + (sharedDisk ? softwareMB : 0)
        if needed > 0 {
            guard let free = availableBytes(weightsLocation) else {
                return "Couldn’t check free space at the selected model folder."
            }
            if free / 1_000_000 < needed {
                return insufficientWeightsMessage
            }
        }
        return nil
    }

    func spaceError(for model: Model) throws -> String? {
#if DEBUG
        if availableBytesOverride == nil, ProcessorUITestConfiguration.standsInManagedDownload { return nil }
#endif
        let weights = try weightsRoot(model)
        let runtimeReady = interpreterOverride.map { FileManager.default.isExecutableFile(atPath: $0.path) }
            ?? Self.runtimeInstalled(at: root)
        let softwareMB = model.requiresCompactRuntime && !Self.compactRuntimeInstalled(at: root)
            ? Self.compactRuntimeMB
            : (runtimeReady ? 0 : Int(ManagedOCRModel.softwareGB * 1000))
        let totalStagingMB = Int((model.stagingGB * 1000).rounded(.up))
        let alreadyOnDiskMB = Int(downloadedBytes(model) / 1_000_000)
        var weightsMB = Self.hasDownloadedWeights(model, storage: storage) ? 0 : max(0, totalStagingMB - alreadyOnDiskMB)
        // Reserve remaining staging headroom for other active installs (e.g. a quantized install waiting to convert).
        for other in activeInstallModels where other != model && !Self.hasDownloadedWeights(other, storage: storage) {
            let otherTotal = Int((other.stagingGB * 1000).rounded(.up))
            let otherOnDisk = Int(downloadedBytes(other) / 1_000_000)
            weightsMB += max(0, otherTotal - otherOnDisk)
        }
        return Self.checkDiskSpace(weightsMB: weightsMB, softwareMB: softwareMB,
                                   internalDisk: root, weightsLocation: weights,
                                   sharedDisk: Self.sharesVolume(weights, root),
                                   availableBytes: availableBytes(at:))
    }

    func isExternalVolume(_ location: URL) -> Bool {
#if DEBUG
        if let override = externalVolumeOverride { return override(location) }
#endif
        let target = Self.existingDirectory(for: location)
        if let values = try? target.resourceValues(forKeys: [.volumeIsInternalKey, .volumeIsLocalKey]) {
            if values.volumeIsLocal == false || values.volumeIsInternal == false { return true }
        }
        return !Self.sharesVolume(target, root)
    }

    func effectiveLoadTimeout(for weights: URL) -> Duration {
        isExternalVolume(weights) ? externalLoadTimeout : loadTimeout
    }

    /// Installs the shared runtime if it is missing, then the model's pinned weights. `step` says which part is running
    /// and how far the download has come. One install runs at a time; another waits (`.waiting`) until it ends.
    func install(_ model: Model, step: @escaping (InstallStep) -> Void) async throws {
        guard !changingFolder else { throw LocalModelStorage.Failure.busy }
        storageUsers += 1
        defer { storageUsers -= 1 }
        guard model.peakGB <= memoryCeilingGB else { throw Failure.tooLarge }
        guard let script else { throw Failure.runtime }
        let started = generation
        if installingModel != nil || activeInstallModels.contains(model) || removing { step(.waiting) }
        while installingModel != nil || activeInstallModels.contains(model) || removing { try await wait() }
        guard started == generation else { throw Failure.stopped }
        _ = try weightsRoot(model)
        if let spaceIssue = try spaceError(for: model) { throw Failure.insufficientSpace(spaceIssue) }
        activeInstallModels.insert(model)
        defer {
            finishingInstalls.removeValue(forKey: model)
            activeInstallModels.remove(model)
            wakeAll()
        }
        var holdsInstallSlot = true
        installingModel = model
        func releaseInstallSlot() {
            guard holdsInstallSlot else { return }
            holdsInstallSlot = false
            if installingModel == model {
                installingModel = nil
                downloadFraction = nil
            }
            wakeAll()
        }
        defer { releaseInstallSlot() }
        func reportFinishing(_ phase: InstallStep) {
            finishingInstalls[model] = phase
            step(phase)
        }
        func report(_ fraction: Double) {
            guard holdsInstallSlot else { return }
            // Quantization replaces the larger source cache with smaller weights.
            let highWater = max(downloadFraction ?? 0, fraction)
            downloadFraction = highWater
            step(.model(highWater))
        }
#if DEBUG
        // UI tests take the real install turn, but never fetch software or weights.
        if ProcessorUITestConfiguration.standsInManagedDownload {
            if ProcessInfo.processInfo.arguments.contains("-APUITestOfflineDownload") {
                throw URLError(.notConnectedToInternet)
            }
            if ProcessInfo.processInfo.arguments.contains("-APUITestManagedDownloadConvert"),
               let bits = model.quantizeBits, bits > 0 {
                report(1.0)
                reportFinishing(.waitingForReading)
                releaseInstallSlot()
                try await withExclusiveInstallTurn(started: started, converting: root.appending(path: "env").path) {
                    reportFinishing(.preparing)
                    if !standInConversionCancelledOnce.contains(model) {
                        standInConversionCancelledOnce.insert(model)
                        try await Task.sleep(for: .seconds(24 * 3600))
                        throw CancellationError()
                    }
                    try await Task.sleep(for: .milliseconds(300))
                }
                try Task.checkCancellation()
                guard started == generation else { throw Failure.stopped }
                try FileManager.default.createDirectory(at: try weightsRoot(model), withIntermediateDirectories: true)
                try markInstalled(model)
                return
            }
            let simulatesReadingWait = ProcessInfo.processInfo.arguments.contains("-APUITestManagedDownloadReadingWait")
            for percent in 1...(simulatesReadingWait ? 6 : 50) {
                report(Double(percent) / 100)
                try await Task.sleep(for: .seconds(1))
            }
            if simulatesReadingWait {
                reportFinishing(.waitingForReading)
                releaseInstallSlot()
            }
            try await Task.sleep(for: .seconds(24 * 3600))
            throw CancellationError()
        }
#endif
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        let uv = root.appending(path: "uv-aarch64-apple-darwin/uv")
        if !FileManager.default.isExecutableFile(atPath: uv.path) {
            let archive = root.appending(path: "uv.tar.gz")
            let (data, response) = try await URLSession.shared.data(from: Self.uvURL)
            try Task.checkCancellation()
            guard started == generation else { throw Failure.stopped }
            guard (response as? HTTPURLResponse)?.statusCode == 200,
                  SHA256.hash(data: data).map({ String(format: "%02x", $0) }).joined() == Self.uvDigest else {
                throw Failure.installer
            }
            try data.write(to: archive, options: .atomic)
            try await run(URL(fileURLWithPath: "/usr/bin/tar"), ["-xzf", archive.path, "uv-aarch64-apple-darwin/uv"],
                          model: model, timeout: 30, failure: .installer)
        }

        step(.software)
        let preparingCompact = model.requiresCompactRuntime && !Self.compactRuntimeInstalled(at: root)
        let environment = preparingCompact ? Self.compactEnvironment(root) : pythonEnvironment
        let installerPython = preparingCompact ? environment.appending(path: "bin/python") : python
        let standardReadyFile = environment.path == Self.standardEnvironment(root).path
            ? environment.appending(path: "ready") : nil
        let needsEnvironment = !FileManager.default.isExecutableFile(atPath: installerPython.path)
        let needsPackages = preparingCompact || !Self.compactRuntimeInstalled(at: root)
        if needsEnvironment || needsPackages {
            while convertingEnvironment == environment.path || servingEnvironment == environment.path {
                guard started == generation else { throw Failure.stopped }
                try await wait()
            }
            try Task.checkCancellation()
            guard started == generation else { throw Failure.stopped }
            settingUpEnvironment = environment.path
            defer {
                settingUpEnvironment = nil
                wakeAll()
            }
            if needsEnvironment {
                if let standardReadyFile, FileManager.default.fileExists(atPath: standardReadyFile.path) {
                    try FileManager.default.removeItem(at: standardReadyFile)
                }
                try await run(uv, ["venv", "--no-config", "--no-project", "--managed-python", "--python", "3.12.13",
                                   environment.path], model: model, timeout: 600, failure: .software)
            }
            if needsPackages {
                let version = preparingCompact ? "mlx-vlm==0.8.5" : "mlx-vlm==0.7.4"
                let cutoff = preparingCompact ? "2026-12-21T23:00:00Z" : "2026-11-22T17:00:00Z"
                try await run(uv, ["pip", "install", "--no-config", "--default-index", "https://pypi.org/simple",
                                   "--python", installerPython.path, "--only-binary", ":all:",
                                   "--exclude-newer", cutoff, version], model: model, timeout: 1200, failure: .software)
                try Task.checkCancellation()
                guard started == generation else { throw Failure.stopped }
                // uv creates Python before pip runs. Only successful setup makes the standard environment ready.
                if let standardReadyFile { try Data().write(to: standardReadyFile, options: .atomic) }
            }
        }
        // A recognised portable store already has these pinned weights.
        if !preparingCompact, Self.hasDownloadedWeights(model, storage: storage) {
            if storage === LocalModelStorage.shared { LocalAIStorageStatus.shared.refresh() }
            return
        }
        report(0)
        let share = { [weak self] in
            min(0.99, Double(self?.downloadedBytes(model) ?? 0) / max(1, model.downloadGB * 1_000_000_000))
        }
        let progress = Task { @MainActor in
            while !Task.isCancelled {
                report(share())
                try? await Task.sleep(for: .milliseconds(500))
            }
        }
        defer { progress.cancel() }
        let finishDownload: @MainActor @Sendable (Failure) async throws -> Void = { failure in
            try await self.run(installerPython, ["-I", script.path, "download"],
                               model: model, timeout: 7200, failure: failure)
        }
        if let bits = model.quantizeBits, bits > 0 {
            // The network phase can overlap reads. Conversion and validation load weights, so both need the
            // exclusive model turn after any active stage or request, even when resuming published weights.
            try await run(installerPython, ["-I", script.path, "stage"], model: model, timeout: 7200, failure: .model)
            report(share())
            progress.cancel()
            // Free the download slot before waiting for a long reading stage so non-quantized downloads can proceed.
            reportFinishing(busy || removing || stage != nil ? .waitingForReading : .preparing)
            releaseInstallSlot()
            try await withExclusiveInstallTurn(started: started, converting: environment.path) {
                if finishingInstalls[model] != .preparing { reportFinishing(.preparing) }
                try await finishDownload(.conversion)
            }
        } else {
            try await finishDownload(.model)
        }
        progress.cancel()
        try Task.checkCancellation()
        guard started == generation else { throw Failure.stopped }
        if preparingCompact {
            if busy || removing || stage != nil {
                downloadFraction = nil
                reportFinishing(.waitingForReading)
            }
            try await activateCompactRuntime(environment, model: model, started: started)
        } else {
            try markInstalled(model)
        }
        if storage === LocalModelStorage.shared, storage.externalPath != nil { LocalAIStorageStatus.shared.refresh() }
    }

    private func markInstalled(_ model: Model) throws {
        let marker = Self.marker(model, root: try weightsRoot(model))
        let installed = marker.deletingLastPathComponent()
        if !FileManager.default.fileExists(atPath: installed.path) {
            try FileManager.default.createDirectory(at: installed, withIntermediateDirectories: false)
        }
        try Data().write(to: marker, options: .atomic)
    }

    /// Prepare the new environment without modifying the running worker's libraries.
    /// Switch only after a validated install and after an active reading stage ends.
    private func activateCompactRuntime(_ environment: URL, model: Model, started: Int) async throws {
        try await withExclusiveInstallTurn(started: started) {
            try markInstalled(model)
            try Data().write(to: environment.appending(path: "ready"), options: .atomic)
        }
    }

    private func withExclusiveInstallTurn(started: Int, converting environment: String? = nil,
                                          _ work: @MainActor () async throws -> Void) async throws {
        while busy || removing || stage != nil || (environment != nil && settingUpEnvironment == environment) {
            guard started == generation else { throw Failure.stopped }
            try await wait()
        }
        try Task.checkCancellation()
        guard started == generation else { throw Failure.stopped }
        busy = true
        convertingEnvironment = environment
        defer {
            convertingEnvironment = nil
            release()
        }
        try await unload()
        try Task.checkCancellation()
        guard started == generation else { throw Failure.stopped }
        try await work()
    }

    /// Removes only this store's weights and marker, stopping the model first if loaded.
    /// Keep the shared runtime if weights in another folder could still need it.
    /// Refused while this model is being installed.
    /// It takes the supervisor's turn first: no read or stage runs while it deletes, no install starts, and a read
    /// waiting for the model afterwards finds it not installed. Another model's install may go on meanwhile.
    func remove(_ model: Model) async throws {
        guard !changingFolder else { throw LocalModelStorage.Failure.busy }
        storageUsers += 1
        defer { storageUsers -= 1 }
        guard !activeInstallModels.contains(model), !model.requiresCompactRuntime || activeInstallModels.isEmpty else { throw Failure.installing }
        evict(model)
        while busy || removing || stage != nil { try await wait() }
        guard !activeInstallModels.contains(model), !model.requiresCompactRuntime || activeInstallModels.isEmpty else { throw Failure.installing }
        busy = true
        removing = true
        defer {
            removing = false
            release()
        }
        // A read queued before the removal may have loaded it again meanwhile.
        evict(model)
        try await drainRetiring()
        let fm = FileManager.default
        let weights = try weightsRoot(model)
        let marker = Self.marker(model, root: weights)
        let store = Self.store(model, root: weights)
        if fm.fileExists(atPath: marker.path) { try fm.removeItem(at: marker) }
        if fm.fileExists(atPath: store.path) { try fm.removeItem(at: store) }
        if model.requiresCompactRuntime, let unfinished = unfinishedCompactEnvironment {
            try fm.removeItem(at: unfinished)
        }
        guard !storage.keepRuntime, weights == root else { return }
        // An upgrade keeps the previous environment available for rollback.
        // When removing its compact reader, restore that environment only after
        // any worker using the new libraries has exited.
        let compact = Self.compactEnvironment(root)
        if model.requiresCompactRuntime, Self.compactRuntimeInstalled(at: root),
           Self.environmentReady(Self.standardEnvironment(root)),
           !LocalModelStorage.isLink(compact) {
            try await unload()
            try fm.removeItem(at: compact.appending(path: "ready"))
            try fm.removeItem(at: compact)
        }
        let others = (try? fm.contentsOfDirectory(atPath: root.appending(path: "installed").path)) ?? []
        if others.isEmpty, activeInstallModels.isEmpty, resident == nil, fm.fileExists(atPath: root.path) {
            try fm.removeItem(at: root)
        }
    }

    private var activeInstallCancellers: [UUID: LocalAgentClient.ProcessCanceller] = [:]
    private var activeExternalCancel: (() -> Void)?

    private func run(_ binary: URL, _ arguments: [String], model: Model, timeout: TimeInterval,
                     failure: Failure) async throws {
        try Task.checkCancellation()
        let cancellerID = UUID()
        let canceller = LocalAgentClient.ProcessCanceller()
        activeInstallCancellers[cancellerID] = canceller
        defer { activeInstallCancellers.removeValue(forKey: cancellerID) }
        let result = await LocalAgentClient.runAsync(binaryPath: binary.path, args: arguments, stdinText: "",
                                                     timeout: timeout, currentDirectory: root,
                                                     environment: try environment(model), preserveEnvironment: true,
                                                     canceller: canceller)
        try Task.checkCancellation()
        _ = try weightsRoot(model)
        guard result.exitCode == 0, !result.timedOut else { throw failure }
    }

    // MARK: - Reading

    /// One image and prompt through `model`, loading it first (and stopping another) if needed. The reply's text,
    /// empty when the reply reached `maxTokens`. `proceed` is asked again once the read has its turn and once the model
    /// is loaded (the caller's reader may have been turned off meanwhile); false fails the read as `stopped`.
    func read(_ model: Model, image: Data, prompt: String, maxTokens: Int, timeout: TimeInterval,
              proceed: @escaping () -> Bool = { true }) async throws -> String {
        try await withWorker(model, proceed: proceed) { child, wanted in
            guard let port = child.port else { throw Failure.reader }
            var request = URLRequest(url: URL(string: "http://127.0.0.1:\(port)/read")!, timeoutInterval: timeout)
            request.httpMethod = "POST"
            request.setValue(child.secret, forHTTPHeaderField: "Authorization")
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
            request.httpBody = try JSONSerialization.data(withJSONObject: [
                "image": image.base64EncodedString(), "prompt": prompt, "max_tokens": maxTokens,
            ])
            let (data, response) = try await session.data(for: request)
            guard wanted() else { throw Failure.stopped }
            guard (response as? HTTPURLResponse)?.statusCode == 200, resident === child,
                  let text = (try JSONSerialization.jsonObject(with: data) as? [String: String])?["text"] else {
                throw Failure.reader
            }
            return text
        }
    }

    /// The model's worker as an OpenAI-compatible chat-completions server (W49.proc-managed-local-ocr), for the clients
    /// that already speak that API to a model on this Mac: `body` gets the endpoint and the per-launch secret to send as
    /// the Authorization header, and runs with the model loaded and the supervisor's turn held, so no other read starts
    /// beside it. A transport failure (the worker died, or the request timed out with the worker still writing) stops
    /// the worker, so the next request starts a fresh one.
    func withEndpoint<T: Sendable>(_ model: Model, proceed: @escaping () -> Bool = { true },
                                   _ body: @Sendable (URL, String) async throws -> T) async throws -> T {
        // A model removed (or never installed) is not started: there is nothing on disk for it to load.
        guard isInstalled(model) else { throw Failure.runtime }
        return try await withWorker(model, proceed: { self.isInstalled(model) && proceed() }) { child, wanted in
            guard let port = child.port else { throw Failure.reader }
            let value = try await body(URL(string: "http://127.0.0.1:\(port)/v1/chat/completions")!, child.secret)
            guard wanted() else { throw Failure.stopped }
            return value
        }
    }

    func observeResident(in metrics: StageMetrics) {
        if let resident { metrics.observe(resident.process, loaded: false) }
    }

    /// Takes the turn for `model`, loading it first (and stopping another) if needed, then runs `body` with its worker.
    /// `wanted` is false once the read is no longer wanted (stopped, turned off, or `proceed` says so).
    private func withWorker<T>(_ model: Model, proceed: @escaping () -> Bool,
                               _ body: @MainActor (Worker, () -> Bool) async throws -> T) async throws -> T {
        guard !changingFolder else { throw LocalModelStorage.Failure.busy }
        storageUsers += 1
        defer { storageUsers -= 1 }
        let started = generation
        let evicted = evictions[model, default: 0]
        let wanted = { started == self.generation && evicted == self.evictions[model, default: 0] && proceed() }
        try await acquire(model)
        defer {
            servingEnvironment = nil
            release()
        }
        guard wanted() else { throw Failure.stopped }
        if storage.externalPath != nil, interpreterOverride == nil, !Self.runtimeInstalled(at: root) {
            throw Failure.runtime
        }
        if let current = stage, current.model == model, current.loadFailed { throw Failure.start }
        let child: Worker
        do { child = try await worker(for: model, wanted: wanted) } catch Failure.tooLarge {
            throw Failure.tooLarge
        } catch {
            try? await unload()
            throw wanted() ? error : Failure.stopped
        }
        do {
            try Task.checkCancellation()
            guard wanted() else { throw Failure.stopped }
            let metrics = StageMetrics.current
            metrics?.observe(child.process, loaded: false)
            metrics?.call(model.name)
            defer { metrics?.sample() }
            return try await StageMetrics.$managedRequest.withValue(true) { try await body(child, wanted) }
        } catch {
            if resident === child { try? await unload() }
            throw wanted() ? error : Failure.stopped
        }
    }

    /// Keeps `model` loaded once a read in `body` has run and makes other models wait for the stage to end.
    /// An external server call from inside the stage still unloads the worker before sending. A stage that takes
    /// neither kind of turn leaves any resident worker to its keep-alive.
    func withStage<T>(_ model: Model, _ body: () async throws -> T) async throws -> T {
        guard !changingFolder else { throw LocalModelStorage.Failure.busy }
        storageUsers += 1
        defer { storageUsers -= 1 }
        while let pinned = stage, pinned.model != model { try await wait() }
        let scope = UUID()
        if stage == nil { stage = (model, [], false, false) }
        stage?.scopes.insert(scope)
        note("stage \(model.name)")
        defer { endStage(scope) }
        return try await Self.$stageScope.withValue(scope) { try await body() }
    }

    /// Keep an installed worker resident between requests without changing how each request handles an
    /// unavailable model or storage transition. A cancelled wait never starts the pass.
    func withInstalledStage(_ model: Model?, _ body: () async -> Void) async {
        guard !Task.isCancelled else { return }
        if let model, isInstalled(model) {
            do {
                try await withStage(model, body)
                return
            } catch {
                guard !Task.isCancelled else { return }
            }
        }
        await body()
    }

    /// Runs an external large-memory process (such as VisionOCRKit's `HandPlacer`, ~4.6–6.8 GB PyTorch) alone against
    /// the supervisor's MLX worker (W49.proc-s059-verify / S-059): waits for any active read or stage to finish, stops
    /// any resident MLX worker and waits for its process to exit, holds the supervisor's turn while `body` runs on a
    /// background queue so no MLX worker loads beside it, and releases the turn only after `body` returns.
    func withExternalModel<T: Sendable>(
        named name: String,
        _ body: @escaping @Sendable (@escaping @Sendable () -> Bool) throws -> T
    ) async throws -> T {
        let started = generation
        while busy || removing || stage != nil {
            guard started == generation else { throw Failure.stopped }
            try await wait()
        }
        guard started == generation else { throw Failure.stopped }
        busy = true
        idle?.cancel()
        idle = nil
        defer { release() }
        try await unload()
        try Task.checkCancellation()
        guard started == generation else { throw Failure.stopped }
        note("external \(name)")
        let cancelled = OSAllocatedUnfairLock(initialState: false)
        let cancel: @Sendable () -> Void = { cancelled.withLock { $0 = true } }
        let isCancelled: @Sendable () -> Bool = { cancelled.withLock { $0 } }
        activeExternalCancel = cancel
        defer {
            activeExternalCancel = nil
            note("external end \(name)")
        }
        return try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { (cont: CheckedContinuation<T, Error>) in
                DispatchQueue.global(qos: .userInitiated).async {
                    do {
                        cont.resume(returning: try body(isCancelled))
                    } catch {
                        cont.resume(throwing: error)
                    }
                }
            }
        } onCancel: {
            cancel()
        }
    }

    /// Waits for active work and any other stage, then lets a loopback server request run after the managed worker
    /// exits. A caller inside the active stage can borrow its turn for an external request, such as a Gemma label read
    /// before the stage decides whether it needs its managed fallback. The next managed read loads its worker lazily.
    func withExternalServerTurn<T: Sendable>(
        named name: String,
        _ body: @escaping @Sendable () async throws -> T
    ) async throws -> T {
        let started = generation
        while busy || removing || !stageAllowsExternalServer {
            guard started == generation else { throw ExternalServerFailure.stopped }
            try await wait()
        }
        try Task.checkCancellation()
        guard started == generation else { throw ExternalServerFailure.stopped }
        busy = true
        defer { release() }
        do { try await unload() }
        catch Failure.unload { throw ExternalServerFailure.unload }
        try Task.checkCancellation()
        guard started == generation else { throw ExternalServerFailure.stopped }
        note("external server \(name)")
        let request = Task {
            try Task.checkCancellation()
            return try await body()
        }
        activeExternalCancel = { request.cancel() }
        defer {
            activeExternalCancel = nil
            note("external server end \(name)")
        }
        let result = await withTaskCancellationHandler {
            await request.result
        } onCancel: {
            request.cancel()
        }
        try Task.checkCancellation()
        guard started == generation else { throw ExternalServerFailure.stopped }
        return try result.get()
    }

    private var stageAllowsExternalServer: Bool {
        guard let stage else { return true }
        return Self.stageScope.map { stage.scopes.contains($0) } ?? false
    }

    /// Synchronous off-main bridge for `withExternalModel` (used by `PDFGenerator.handPlacement`, S-059).
    /// Must never be called on the main thread (the supervisor is `@MainActor`).
    nonisolated static func runExternalModelSync<T: Sendable>(
        named name: String,
        supervisor: LocalModelSupervisor? = nil,
        isCancelled: @escaping @Sendable () -> Bool = { false },
        _ body: @escaping @Sendable (@escaping @Sendable () -> Bool) throws -> T
    ) throws -> T {
        guard !Thread.isMainThread else { throw Failure.stopped }
        if isCancelled() { throw CancellationError() }
        let sema = DispatchSemaphore(value: 0)
        let box = OSAllocatedUnfairLock<Result<T, Error>?>(initialState: nil)
        let task = Task { @MainActor in
            let result: Result<T, Error>
            do {
                let target = supervisor ?? LocalModelSupervisor.serving
                let value = try await target.withExternalModel(named: name, body)
                result = .success(value)
            } catch {
                result = .failure(error)
            }
            box.withLock { $0 = result }
            sema.signal()
        }
        while sema.wait(timeout: .now() + .milliseconds(50)) == .timedOut {
            if isCancelled() { task.cancel() }
        }
        let outcome = box.withLock { $0 } ?? .failure(CancellationError())
        return try outcome.get()
    }

    private func endStage(_ scope: UUID) {
        stage?.scopes.remove(scope)
        guard let pinned = stage, pinned.scopes.isEmpty else { return }
        stage = nil
        note("stage end \(pinned.model.name)")
        wakeAll()
        scheduleIdle()
        applyPendingPressure()
    }

    // MARK: - Live Capture and stopping

    /// A Live Capture session started receiving: a loaded model stays longer between labels.
    func liveCaptureBegan(_ owner: AnyObject) {
        liveCaptures.insert(ObjectIdentifier(owner))
        scheduleIdle()
    }

    func liveCaptureEnded(_ owner: AnyObject) {
        liveCaptures.remove(ObjectIdentifier(owner))
        scheduleIdle()
    }

    /// Stops `model` if it is loaded (its reader was turned off); reads waiting for it fail as `stopped`.
    func evict(_ model: Model) {
        evictions[model, default: 0] += 1
        guard let child = resident, child.model == model else { return }
        resident = nil
        retire(child)
    }

    /// A detached weights volume affects managed work only. The user's separate
    /// server and other local tools can finish their turn.
    func weightsUnavailable() {
        for canceller in activeInstallCancellers.values { canceller.cancel() }
        if let child = resident { evict(child.model) }
    }

    /// Stops everything at once (the app is quitting). Active downloads and reads in flight are stopped synchronously.
    func stopAll() {
        generation += 1
        for canceller in activeInstallCancellers.values { canceller.cancel() }
        activeInstallCancellers.removeAll()
        activeExternalCancel?()
        activeExternalCancel = nil
        idle?.cancel()
        idle = nil
        if let child = resident {
            resident = nil
            retire(child)
        }
        wakeAll()
    }

    /// A warning stops an idle model unless a stage is holding it; critical pressure stops it either way. Pressure that
    /// comes during a read (or a warning during a stage) waits for it to finish: the source fires once per change.
    private func memoryPressure(critical: Bool) {
        guard let child = resident else { pendingPressure = nil; return }
        if busy || (!critical && holds(child)) {
            pendingPressure = critical || pendingPressure == true
            return
        }
        pendingPressure = nil
        note("pressure \(child.model.name)")
        resident = nil
        retire(child)
    }

    private func applyPendingPressure() {
        guard let critical = pendingPressure else { return }
        pendingPressure = nil
        memoryPressure(critical: critical)
    }

    /// A stage that has read with this worker's model keeps it.
    private func holds(_ child: Worker) -> Bool {
        guard let stage else { return false }
        return stage.used && stage.model == child.model
    }

    // MARK: - Arbitration

    private func acquire(_ model: Model) async throws {
        while busy || settingUpEnvironment == pythonEnvironment.path || (stage.map { $0.model != model } ?? false) {
            try await wait()
        }
        try Task.checkCancellation()
        busy = true
        servingEnvironment = pythonEnvironment.path
        if stage?.model == model { stage?.used = true }
        idle?.cancel()
        idle = nil
    }

    private func release() {
        busy = false
        wakeAll()
        scheduleIdle()
        applyPendingPressure()
    }

    private func wait() async throws {
        let id = UUID()
        try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { (cont: CheckedContinuation<Void, Error>) in
                if Task.isCancelled { cont.resume(throwing: CancellationError()) } else { waiters.append((id, cont)) }
            }
        } onCancel: {
            Task { @MainActor in self.cancelWaiter(id) }
        }
    }

    private func cancelWaiter(_ id: UUID) {
        guard let i = waiters.firstIndex(where: { $0.id == id }) else { return }
        waiters.remove(at: i).cont.resume(throwing: CancellationError())
    }

    /// Each waiter checks again in turn; the first that can go takes the turn and the rest wait again, in order.
    private func wakeAll() {
        let woken = waiters
        waiters = []
        for waiter in woken { waiter.cont.resume() }
    }

    private func scheduleIdle() {
        idle?.cancel()
        idle = nil
        guard let child = resident, !busy, !holds(child) else { return }
        let wait = liveCaptures.isEmpty ? keepAliveIdle : keepAliveLiveCapture
        let started = generation
        idle = Task { [weak self] in
            try? await Task.sleep(for: wait)
            guard !Task.isCancelled, let self, !self.busy, started == self.generation,
                  let child = self.resident, !self.holds(child) else { return }
            self.note("idle \(child.model.name)")
            self.resident = nil
            self.retire(child)
        }
    }

    // MARK: - Workers

    private func worker(for model: Model, wanted: () -> Bool) async throws -> Worker {
        let weights = try weightsRoot(model)
        if let resident, resident.model == model, resident.process.isRunning, resident.port != nil { return resident }
        guard model.peakGB <= memoryCeilingGB else { throw Failure.tooLarge }
        try await unload()
        // Stopped or turned off while the old worker exited: load nothing.
        guard wanted() else { throw Failure.stopped }
        guard let script else { throw Failure.runtime }
        // Return free image arenas before allocating the next model's wired pages.
        malloc_zone_pressure_relief(nil, 0)
        let child = Worker(model: model)
        child.process.executableURL = python
        child.process.arguments = ["-I", script.path, "serve"]
        child.process.currentDirectoryURL = root
        child.process.environment = try environment(model).merging([
            "ARCHIVE_MODEL_SECRET": child.secret, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
        ]) { _, new in new }
        child.process.standardInput = child.parent
        child.process.standardOutput = child.output
        child.process.standardError = FileHandle.nullDevice
        let secret = child.secret
        child.output.fileHandleForReading.readabilityHandler = { [weak self] handle in
            let data = handle.availableData
            if data.isEmpty { handle.readabilityHandler = nil; return }
            Task { @MainActor [weak self] in self?.acceptAnnouncement(data, secret: secret) }
        }
        do { try child.process.run() } catch {
            child.output.fileHandleForReading.readabilityHandler = nil
            if wanted(), stage?.model == model { stage?.loadFailed = true }
            throw Failure.start
        }
        resident = child
        StageMetrics.current?.observe(child.process, loaded: true)
        note("load \(model.name)")
        let deadline = ContinuousClock.now + effectiveLoadTimeout(for: weights)
        while child.port == nil, resident === child, child.process.isRunning, ContinuousClock.now < deadline {
            try await Task.sleep(for: .milliseconds(100))
        }
        guard resident === child, child.process.isRunning, child.port != nil else {
            // Only poison the stage on a genuine load failure (timeout or crash), not an external unload/pressure.
            if resident === child, wanted(), stage?.model == model { stage?.loadFailed = true }
            throw Failure.start
        }
        return child
    }

    private func acceptAnnouncement(_ data: Data, secret: String) {
        guard let worker = resident, worker.secret == secret, worker.port == nil else { return }
        worker.line += String(decoding: data, as: UTF8.self)
        // Only complete lines count. Keep at most an incomplete trailing line.
        if let newline = worker.line.lastIndex(of: "\n") {
            for line in worker.line[...newline].split(separator: "\n") where line.hasPrefix("ARCHIVE_MODEL_PORT ") {
                if let port = UInt16(line.dropFirst("ARCHIVE_MODEL_PORT ".count)), port != 0 { worker.port = port }
            }
            worker.line.removeSubrange(...newline)
        }
        if worker.line.count > 4096 { worker.line = "" }
    }

    /// Stops the loaded worker and waits until no stopped worker's process is left.
    private func unload() async throws {
        idle?.cancel()
        idle = nil
        if let child = resident {
            resident = nil
            retire(child)
        }
        try await drainRetiring()
    }

    /// Waits until no stopped worker's process is left.
    private func drainRetiring() async throws {
        let deadline = ContinuousClock.now + .seconds(6)
        while retiring.contains(where: { $0.process.isRunning }), ContinuousClock.now < deadline {
            await Self.pause(milliseconds: 50)
        }
        retiring.removeAll { !$0.process.isRunning }
        // A process that outlived SIGKILL still holds its memory: load nothing beside it.
        guard retiring.isEmpty else { throw Failure.unload }
    }

    /// SIGTERM now, SIGKILL after 3 s; closing stdin also ends an idle worker by itself.
    private func retire(_ child: Worker) {
        if let peak = Self.lifetimePeak(child.process) { lastPeakBytes = peak }
        child.output.fileHandleForReading.readabilityHandler = nil
        try? child.parent.fileHandleForWriting.close()
        LocalAgentClient.ProcessCanceller.stop(child.process)
        retiring.removeAll { !$0.process.isRunning }
        retiring.append(child)
        note("unload \(child.model.name)")
    }

    /// Not cut short by cancellation, so a cancelled read still waits for the process it stopped.
    private static func pause(milliseconds: Int) async {
        await withCheckedContinuation { (cont: CheckedContinuation<Void, Never>) in
            DispatchQueue.global().asyncAfter(deadline: .now() + .milliseconds(milliseconds)) { cont.resume() }
        }
    }

    /// The most memory the worker's process has held (its lifetime peak physical footprint, GPU memory included).
    private static func lifetimePeak(_ process: Process) -> UInt64? {
        guard process.isRunning else { return nil }
        var info = rusage_info_v4()
        let status = withUnsafeMutablePointer(to: &info) { pointer in
            pointer.withMemoryRebound(to: rusage_info_t?.self, capacity: 1) {
                proc_pid_rusage(process.processIdentifier, RUSAGE_INFO_V4, $0)
            }
        }
        return status == 0 ? info.ri_lifetime_max_phys_footprint : nil
    }

    /// The lifetime peak of the last worker stopped, in bytes.
    private(set) var lastPeakBytes: UInt64 = 0

#if DEBUG
    /// What the supervisor did, in order, for the contract.
    private(set) var events: [String] = []
    private func note(_ event: String) {
        events.append(event)
        ProcessorLog.localModels.notice("\(event, privacy: .public)")
    }

    /// A supervisor of its own for a contract: a scratch root, and a stand-in interpreter and worker if given.
    static func forTest(root: URL, interpreter: URL? = nil, script: URL? = nil,
                        storage: LocalModelStorage? = nil, memoryGB: Double? = nil) -> LocalModelSupervisor {
        let profile = memoryGB.map(MacLocalModelProfile.forMemoryGB) ?? LocalModelSupervisor.currentProfile
        return LocalModelSupervisor(root: root, interpreter: interpreter, script: script,
                                    storage: storage ?? LocalModelStorage(defaults: nil, runtime: root),
                                    profile: profile)
    }

    var residentModel: Model? { resident?.model }
    var waitingTurnCount: Int { waiters.count }
    func simulateMemoryPressure(critical: Bool) { memoryPressure(critical: critical) }
#else
    private func note(_ event: String) {
        ProcessorLog.localModels.notice("\(event, privacy: .public)")
    }
#endif
}
