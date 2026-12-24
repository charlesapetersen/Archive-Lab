import Combine
import Foundation
import ProcessorCore

/// W49.proc-managed-local-ocr — the page readers the app downloads and runs itself, with no server to install. The
/// curated set is the local route's measured picks (`LocalModelRoute.picks`), each pinned to the revision the bench
/// read: Qwen3.5 9B (91.95 NES on the owner's 96, the best reader measured on a Mac) and Qwen3-VL 8B (89.68), against
/// Apple Vision's 83.07. Gemma 3 12B is not offered: it read the 96 at 52.5 (`segbench-results/ocr-gemma3-12b.md`).
/// The raw value is stored in `DefaultsKeys.gatewayManagedModel`.
/// License and research-use disclosure for opt-in downloadable local models (owner, 2026-12-22).
/// Models with non-commercial or research-only terms stay out of silent/default installs and bundled
/// archives, and require an explicit in-app click-through before user-initiated direct download.
struct ManagedModelLicense: Equatable, Sendable {
    enum Category: String, Sendable {
        case apache2 = "Apache 2.0"
        case qwenResearch = "Qwen Research License"
        case ccByNC = "CC BY-NC"
        case ccByNCSA = "CC BY-NC-SA"
        case modifiedOpenRAILM = "Modified OpenRAIL-M"

        var requiresNonCommercialClickThrough: Bool { self != .apache2 }
    }

    let category: Category
    let termsURL: URL
    let notice: String
    /// Training-overlap, unverified-transfer, or wrong-script caveat disclosed in UI and Advisor.
    let caveat: String?

    var requiresClickThrough: Bool { category.requiresNonCommercialClickThrough }
}

enum ManagedOCRModel: String, CaseIterable, Identifiable, Sendable {
    case qwen35_9B = "mlx-community/Qwen3.5-9B-4bit"
    case qwen3VL8B = "mlx-community/Qwen3-VL-8B-Instruct-4bit"
    case lightOnOCR3_4B = "prithivMLmods/LightOnOCR-3-4B-MLX/8bit"
    case ovisOCR3 = "ATH-MaaS/OvisOCR3"
    case miniCPMOCR = "nativ-community/MiniCPM-OCR-1.0-bf16"
    case churro3B = "stanford-oval/churro-3B"
    case ememIndic = "ememdev/emem-indic-ocr-v1"

    var id: String { rawValue }
    var canBeDefaultReader: Bool { LocalModelRoute.automaticPicks.contains(pick) }
    var isOptInOnly: Bool { !canBeDefaultReader }
    /// For accessibility identifiers.
    var shortID: String {
        switch self {
        case .qwen35_9B: "qwen35-9b"
        case .qwen3VL8B: "qwen3vl-8b"
        case .lightOnOCR3_4B: "lightonocr3-4b"
        case .ovisOCR3: "ovisocr3"
        case .miniCPMOCR: "minicpm-ocr"
        case .churro3B: "churro-3b"
        case .ememIndic: "emem-indic"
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
        case .churro3B: "churro-3b-mlx8"
        case .ememIndic: "emem-indic-ocr-v1-mlx-bf16"
        }
    }

    var pick: LocalModelRoute.Pick {
        switch self {
        case .qwen35_9B: LocalModelRoute.qwen35_9B4
        case .qwen3VL8B: LocalModelRoute.qwen3VL8B4
        case .lightOnOCR3_4B: LocalModelRoute.lightOnOCR3_4B8
        case .ovisOCR3: LocalModelRoute.ovisOCR3
        case .miniCPMOCR: LocalModelRoute.miniCPMOCR
        case .churro3B: LocalModelRoute.churro3B8
        case .ememIndic: LocalModelRoute.ememIndic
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
        case .churro3B:
            // On-device 8-bit conversion + validation load (`LocalModelWorker.py download`) measured at 5.11 GiB
            // lifetime peak (`ri_lifetime_max_phys_footprint`, 12.9 s, mlx-vlm 0.7.4) on an 18 GB Mac — below both
            // the 10.0 GiB 16–18 GB ceiling and the 5.8 GiB serving `peakGB` (W49.proc-s420-verify / S-421).
            LocalModelSupervisor.Model(name: "CHURRO-3B", repo: rawValue,
                                       revision: "ca2150ea465d5a3d67818c50e234b9422619c75d",
                                       peakGB: pick.memoryGiB, downloadGB: 7.525292232,
                                       quantizeBits: 8, installedGB: 4.630904456, stagingGB: 12.2,
                                       files: Self.churro3BFiles)
        case .ememIndic:
            LocalModelSupervisor.Model(name: pick.name, repo: rawValue,
                                       revision: "9d5592ce6e4abfd0537504f4caa942824fe08e3f",
                                       peakGB: pick.memoryGiB, downloadGB: 1.930277314,
                                       subpath: "merged", files: Self.ememIndicFiles)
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

    /// Pinned runtime files at `stanford-oval/churro-3B@ca2150ea465d5a3d67818c50e234b9422619c75d`.
    private static let churro3BFiles: [String: LocalModelSupervisor.PinnedFile] = [
        "LICENSE": .init(bytes: 7_387, sha256: "b5c0e5cf74cf51af1ecbc4af597cfcd13fd9925611838884a681070838a14a50"),
        "added_tokens.json": .init(bytes: 605, sha256: "58b54bbe36fc752f79a24a271ef66a0a0830054b4dfad94bde757d851968060b"),
        "chat_template.json": .init(bytes: 1_049, sha256: "94174d7176c52a7192f96fc34eb2cf23c7c2059d63cdbfadca1586ba89731fb7"),
        "config.json": .init(bytes: 1_489, sha256: "01013e158ab7f6b1edb02783dabcec35739085e653a4601886b83f6c8f0e03dd"),
        "generation_config.json": .init(bytes: 260, sha256: "90e92cbc8634d6f5b1cb1ae58a3c48724a1ce1f11f8b7aecb5b9b3fd5d5a06bf"),
        "merges.txt": .init(bytes: 1_671_853, sha256: "8831e4f1a044471340f7c0a83d7bd71306a5b867e95fd870f74d0c5308a904d5"),
        "model-00001-of-00002.safetensors": .init(bytes: 4_997_750_760, sha256: "e2841a6d79d847b123e125c3128cbfcf8cb9ed95ff9398e23361f6299482ec2a"),
        "model-00002-of-00002.safetensors": .init(bytes: 2_511_587_184, sha256: "03129b299615ba7beecbe6e352f17d53bd2ad2e428e1b8fbd08031af07bbef35"),
        "model.safetensors.index.json": .init(bytes: 65_448, sha256: "eafcf7eb80f0e63f73ef902b792726372d9a5ac90f7c724898006882705360da"),
        "preprocessor_config.json": .init(bytes: 793, sha256: "20a94dc2abc27a53422220b7c951892f3bf3e73ebcff56fb75080820b3836367"),
        "special_tokens_map.json": .init(bytes: 613, sha256: "76862e765266b85aa9459767e33cbaf13970f327a0e88d1c65846c2ddd3a1ecd"),
        "tokenizer.json": .init(bytes: 11_422_064, sha256: "ba0c439f7be467bf47d12a7e6f9adc6116201056fc60c67f431c679b7c16afc8"),
        "tokenizer_config.json": .init(bytes: 4_904, sha256: "6af9d7650bd290792021b04092c3e0321b9681f35c844ca2c2452a39d046af9d"),
        "video_preprocessor_config.json": .init(bytes: 990, sha256: "992ac059269fd032c197ea295c9cf987f27c26eb4418231f206204ce939f932c"),
        "vocab.json": .init(bytes: 2_776_833, sha256: "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910"),
    ]

    /// The native MLX reader needs only these pinned data files from the upstream merged checkpoint.
    private static let ememIndicFiles: [String: LocalModelSupervisor.PinnedFile] = [
        "added_tokens.json": .init(bytes: 25_381, sha256: "f59f889088e0fe21c523e7cf121bb6dca3b0bb148cb7159fbb4572c74dfc5644"),
        "chat_template.jinja": .init(bytes: 1_474, sha256: "2f27812dab7f333e471884e0c803d807f11953d5453140dfb1aaba234f872bc8"),
        "config.json": .init(bytes: 2_059, sha256: "ce7f4565f8b1db78532ad5d1b9ebe55c2139d49bd4cb04778b580a08a598f171"),
        "generation_config.json": .init(bytes: 133, sha256: "a6701d78ab3b4d972307cdec3b69d4c13f46e0d5140514f50ab7d84259324b94"),
        "model.safetensors": .init(bytes: 1_917_255_968, sha256: "9bf4776a55b4f2d7fc2f5c1fd0721ad6c6101dc40c253dfdb21a06b8cfe3a0ad"),
        "preprocessor_config.json": .init(bytes: 641, sha256: "111872ab1e8bb7fd040ac5087bfced7ab8f011f02139b088cba294964c3b1d0e"),
        "processor_config.json": .init(bytes: 137, sha256: "1568858960a9760c54431dae693a6152e601ff55cdf6d2eab97a4a99958faea0"),
        "special_tokens_map.json": .init(bytes: 1_151, sha256: "d3a125c03103deb2acaf7730791bdbbf196f620e5a2213b664511ff9b4b25bab"),
        "tokenizer.json": .init(bytes: 11_189_060, sha256: "c8a215a59183d0d0781adc33bacd3ce6162716f7fd568fb30234a74d69803a7d"),
        "tokenizer.model": .init(bytes: 1_614_363, sha256: "34ef7db83df785924fb83d7b887b6e822a031c56e15cff40aaf9b982988180df"),
        "tokenizer_config.json": .init(bytes: 186_947, sha256: "1f979337347cc0cb72a6282d8a23ed183539aa81a87a906f022aee2bab83c7c5"),
    ]

    static let miniCPMTermsURL = URL(string: "https://huggingface.co/openbmb/MiniCPM-OCR-1.0#license")!
    static let churro3BTermsURL = URL(string: "https://huggingface.co/stanford-oval/churro-3B/blob/ca2150ea465d5a3d67818c50e234b9422619c75d/LICENSE")!

    var license: ManagedModelLicense {
        switch self {
        case .churro3B:
            ManagedModelLicense(
                category: .qwenResearch,
                termsURL: Self.churro3BTermsURL,
                notice: "CHURRO-3B is licensed under the Qwen Research License for non-commercial and research use only. "
                    + "Weights download directly from stanford-oval/churro-3B on Hugging Face (7.53 GB) and convert on this Mac to 4.63 GB 8-bit MLX.",
                caveat: "Trained on CHURRO-DS across many historical archives; strong scores on overlapping sources may reflect training exposure rather than verified out-of-distribution transfer. Best for historical print and manuscripts."
            )
        case .ememIndic:
            ManagedModelLicense(
                category: .apache2,
                termsURL: URL(string: "https://huggingface.co/ememdev/emem-indic-ocr-v1/tree/9d5592ce6e4abfd0537504f4caa942824fe08e3f")!,
                notice: "Apache 2.0 weights from Vortx AI Private Limited (emem.dev), derived from altslate Indic OCR and PaddleOCR-VL.",
                caveat: "Try on Kannada and Gurmukhi-script print. Exact training overlap is unknown. Transfer to other collections is unverified. Tamil–English and Odia performed poorly."
            )
        case .miniCPMOCR:
            ManagedModelLicense(
                category: .apache2,
                termsURL: Self.miniCPMTermsURL,
                notice: "OpenBMB Apache 2.0 weights. MLX conversion by Nativ.",
                caveat: "Manual choice for printed or typed pages. Primarily reads English and Chinese."
            )
        default:
            ManagedModelLicense(
                category: .apache2,
                termsURL: URL(string: "https://huggingface.co/\(model.repo)")!,
                notice: "From Hugging Face (Apache 2.0).",
                caveat: nil
            )
        }
    }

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
        if self == .churro3B {
            let software = LocalModelSupervisor.runtimeInstalled ? "" : " Allow \(Self.gb(Self.softwareGB)) GB more on this Mac for shared software."
            return "7.53 GB download (converts locally to 4.63 GB 8-bit MLX; needs 12.2 GB temporary space) · \(Self.gb(model.peakGB)) GB memory in use. "
                + license.notice + software
        }
        return sizeNote + " From Hugging Face (Apache 2.0)."
    }

    private static func gb(_ value: Double) -> String {
        value.rounded() == value ? String(Int(value)) : String(format: "%.1f", value)
    }

    /// The models this Mac can run, recommended first. CHURRO-3B (8-bit MLX, ~5.8 GB peak) is an opt-in specialist on 16 GB+ Macs;
    /// OvisOCR3 and MiniCPM-OCR are opt-in page choices on the measured 18 GB class and up.
    static func offered(memoryGB: Double? = nil) -> [ManagedOCRModel] {
        guard ManagedGemma.supportedArchitecture else { return [] }
#if DEBUG
        let memoryGB = memoryGB ?? ProcessorUITestConfiguration.managedOCRMemoryGB ?? LocalModelRoute.thisMacMemoryGB
#else
        let memoryGB = memoryGB ?? LocalModelRoute.thisMacMemoryGB
#endif
        let suggested = LocalModelRoute.picks(memoryGB: memoryGB).compactMap { p in allCases.first { $0.pick == p } }
        var extras: [ManagedOCRModel] = []
        if memoryGB >= 18 { extras.append(contentsOf: [.ovisOCR3, .miniCPMOCR, .ememIndic]) }
        if memoryGB >= 16 { extras.append(.churro3B) }
        return suggested + extras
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
                    case .waitingForReading: .installing("Waiting for the current reading run to finish…", nil)
                    case .preparing: .installing("Preparing \(self.model.name) for this Mac…", nil)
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
                } else if error as? LocalModelSupervisor.Failure == .conversion {
                    state = .failed("The downloaded model could not be prepared for this Mac. Check free disk space and try again. If it fails again, remove the model and download it again.")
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
                    case .waitingForReading: .installing("Waiting for the current reading run to finish…", nil)
                    case .preparing: .installing("Preparing \(m.model.name) for this Mac…", nil)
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

    static func failure(_ error: Error) -> String {
        if case LocalModelSupervisor.Failure.insufficientSpace(let message) = error {
            return message
        }
        if (error as? URLError)?.code == .notConnectedToInternet {
            return "You’re offline. Reconnect to the internet and try the download again."
        }
        if error as? LocalModelSupervisor.Failure == .conversion {
            return "The downloaded model could not be prepared for this Mac. Check free disk space and try again. If it fails again, remove the model and download it again."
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
