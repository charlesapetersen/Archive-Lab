import AppKit
import CoreGraphics
import Foundation
import ImageIO
import PDFKit
import ProcessorCore
import UniformTypeIdentifiers
import VisionOCRKit

/// App-side wiring for `ScannedPDFProcessor`: resolves a `ReaderChoice` tag through `PageReaders.reader`, keeps a
/// downloaded local model resident through `LocalModelSupervisor.serving.withInstalledStage`, runs optional
/// `PDFNoteLinkWriter.linkedCandidate`, and reveals outputs in Finder.
extension ScannedPDFProcessor {
    convenience init(
        defaults: UserDefaults = .standard,
        store: SettingsLayerStore = .shared,
        apiKeyLookup: @escaping @MainActor (LLMProvider) -> String? = { KeychainHelper.load(account: $0.rawValue) },
        classifyPage: @escaping PageClassifier = { image in
            guard let kind = await PageKindClassifier.classify(image),
                  kind.confidence >= PageKindRouting.minimumConfidence else { return nil }
            return kind.routingKind
        },
        pageKindClassificationAvailable: @escaping () -> Bool = { PageKindClassifier.isAvailable },
        pageKindUnavailableMessage: @escaping () -> String = {
            let reason = PageKindClassifier.unavailabilityReason ?? "Page-kind classification requires macOS 26 or later."
            return "\(reason) Reset Reader by page kind in Options to use the main reader."
        },
        checkpoints: ScannedPDFCheckpointStore? = .standard
    ) {
#if DEBUG
        let checkpoints = MoneyJourneyFixture.isActive
            ? ScannedPDFCheckpointStore(root: MoneyJourneyFixture.directory.appendingPathComponent("scanned-pdf-checkpoints"))
            : checkpoints
#endif
        self.init(
            resolveRoute: { tag in
#if DEBUG
                if let route = ProcessorUITestConfiguration.scannedPDFTestReaderRoute { return route }
#endif
                return try ScannedPDFReaderRoute.resolve(tag, defaults: defaults,
                                                         apiKeyLookup: apiKeyLookup).asRunRoute()
            },
            classifyPage: classifyPage,
            pageKindVersion: "\(PageKindModel.bundled?.measured ?? "none")|\(PageKindRouting.minimumConfidence)",
            pageKindClassificationAvailable: pageKindClassificationAvailable,
            pageKindUnavailableMessage: pageKindUnavailableMessage,
            makeLinker: { settings, control in
                { staged in
                    let pages = PDFDocument(url: staged)?.pageCount ?? 1
                    let budget = PDFChildBudget(seconds: PDFChildBudget.secondsPerPage * Double(max(pages, 1)),
                                                isCancelled: { control.isCancelled })
                    let linked = try PDFNoteLinkWriter.linkedCandidate(staged, budget: budget,
                                                                       notes: settings.linkPrintedNotes,
                                                                       navigation: settings.linkPrintedNavigation)
                    return (linked.url, linked.report.details().map { ["Printed links: " + $0] } ?? [])
                }
            },
            reveal: { NSWorkspace.shared.activateFileViewerSelecting($0) },
            checkpoints: checkpoints,
            splitWorkRoot: FileManager.default.temporaryDirectory,
            checkSpending: ScannedPDFReaderRoute.spendingCheck(defaults: defaults, store: store),
            withPaidScope: ScannedPDFReaderRoute.paidScope(store: store)
        )
    }
}

/// The run's reader, resolved from a `ReaderChoice` tag against what the Mac has now.
struct ScannedPDFReaderRoute: Sendable {
    enum Failure: LocalizedError {
        case unavailable(String)
        var errorDescription: String? {
            switch self { case .unavailable(let why): return why }
        }
    }

    /// The reader's name, heading a handwritten page's text page.
    let name: String
    /// Vision OCR's own recognition inside the engine; `pageReader` is nil.
    let builtIn: Bool
    /// A downloaded model to keep loaded for the run.
    let worker: LocalModelSupervisor.Model?
    let pageReader: ScannedPDFEngine.PageReader?
    /// The resolved model and prompt that determine which saved page readings can be reused.
    var identity = ""

    func asRunRoute() -> ScannedPDFRunRoute {
        let model = worker
        return ScannedPDFRunRoute(
            name: name, builtIn: builtIn, pageReader: pageReader, identity: identity.isEmpty ? name : identity,
            withStage: { body in
                await LocalModelSupervisor.serving.withInstalledStage(model) { await body() }
            }
        )
    }

    private static let staysOnMacMessage =
        "Keep pages on this Mac is on in Settings › General, so a reader that sends pages "
        + "away cannot read them. Choose a reader on this Mac in Setup, or turn it off."

    /// `pagesStayOnMac`: Settings › General › "Keep pages on this Mac" refuses a reader that sends pages away, the main
    /// reader or one for a page kind, as the Setup menu grays it (S-343).
    @MainActor static func resolve(
        _ tag: String,
        defaults d: UserDefaults = .standard,
        pagesStayOnMac: Bool = ScannedPDFReaderSection.pagesStayOnMac(),
        checkPagesStayOnMac: @escaping @MainActor @Sendable () -> Bool = { ScannedPDFReaderSection.pagesStayOnMac() },
        apiKeyLookup: (LLMProvider) -> String? = { KeychainHelper.load(account: $0.rawValue) }
    ) throws -> ScannedPDFReaderRoute {
        guard let choice = ReaderChoice(tag: tag) else {
            throw Failure.unavailable("The reader chosen in Setup is no longer offered. Choose another in Setup.")
        }
        let gatewayLocal = GatewayConfig.customReadsOnThisMac(localModel: d.bool(forKey: DefaultsKeys.gatewayLocalModel),
                                                              baseURL: d.string(forKey: DefaultsKeys.gatewayBaseURL) ?? "")
        let sendsOffMac = !choice.readsOnThisMac(gatewayLocal: gatewayLocal)
        if pagesStayOnMac && sendsOffMac {
            throw Failure.unavailable(staysOnMacMessage)
        }
        let remoteGuard: (@Sendable () async throws -> Void)? = sendsOffMac ? { @Sendable in
            if await checkPagesStayOnMac() {
                throw Failure.unavailable(staysOnMacMessage)
            }
        } : nil
        let vision = LLMProvider.appleVision.models[0]
        let prompt = languagePrompt(defaults: d)
        switch choice {
        case .appleVision:
            return ScannedPDFReaderRoute(name: "Apple Vision", builtIn: true, worker: nil, pageReader: nil)
        case .indraTiny:
            // The async page reader loads Core ML on first use, outside this main-actor route lookup.
            guard let model = LLMProvider.appleVision.models.first(where: { $0.id == IndraTinyClient.modelID }) else {
                throw Failure.unavailable("Bundled Indra Tiny is not available in this build.")
            }
            return try route(model.displayName, provider: .appleVision, model: model, apiKey: "", worker: nil,
                             identity: IndraTinyClient.modelID)
        case .onDevice:
            // Offered in Setup only with experimental readers on (`ScannedPDFReaderSection.available`).
            guard d.bool(forKey: DefaultsKeys.offerExperimentalRoutes) else {
                throw Failure.unavailable("The macOS on-device model is an experimental reader, and experimental readers "
                                          + "are off in Settings › Advanced. Choose another reader in Setup.")
            }
            guard let model = LLMProvider.appleVision.models.first(where: { $0.id == OnDeviceModelClient.modelID }) else {
                throw Failure.unavailable("The macOS on-device model is not available on this Mac.")
            }
            return try route(model.displayName, provider: .appleVision, model: model, apiKey: "", worker: nil,
                             customPrompt: prompt, identity: "on-device|\(model.id)")
        case .localAgent:
            // Scanned PDFs mode is independent of Archival Photos' active backend flag (`DefaultsKeys.useLocalAgent`),
            // so read the configured subscription CLI directly, just as `.gateway` reads `customFromDefaults`.
            let agent = LocalAgentConfig.configured(d)
            return try route(agent.tool.displayName, provider: .appleVision, model: vision, apiKey: "", worker: nil,
                             localAgent: agent, customPrompt: prompt, remoteGuard: remoteGuard,
                             identity: "cli|\(agent.tool.binaryName)|\(agent.binaryPath)|\(agent.modelOverride ?? "")")
        case .gateway:
            guard let gateway = GatewayConfig.customFromDefaults(d) else {
                throw Failure.unavailable("The gateway is not set up. Set it up in Settings › Advanced.")
            }
            return try route(gateway.displayName, provider: .appleVision, model: vision,
                             apiKey: "", worker: nil, gateway: gateway,
                             customPrompt: prompt, remoteGuard: remoteGuard,
                             identity: "gateway|\(gateway.baseURL)|\(gateway.modelID)")
        case .managed(let m):
            guard m.canBeDefaultReader else {
                throw Failure.unavailable("\(m.pick.displayName) is not offered as a page reader. Choose another reader in Setup.")
            }
            guard let gateway = GatewayConfig.managed(m, d) else {
                throw Failure.unavailable("\(m.pick.displayName) is not downloaded. Download it in Settings › Models, "
                                          + "or choose another reader in Setup.")
            }
            return try route(m.pick.displayName, provider: .appleVision, model: vision,
                             apiKey: "", worker: gateway.managedWorkerModel, gateway: gateway,
                             customPrompt: prompt, identity: "managed|\(gateway.managedModel ?? "")|\(gateway.modelID)")
        case .direct(let provider, let id):
            guard provider != .appleVision, let model = provider.models.first(where: { $0.id == id }) else {
                throw Failure.unavailable("The reader chosen in Setup is no longer offered. Choose another in Setup.")
            }
            guard let key = apiKeyLookup(provider), !key.isEmpty else {
                throw Failure.unavailable("No \(provider.rawValue) key is saved. Add it in Settings › APIs.")
            }
            return try route("\(provider.rawValue) · \(model.displayName)", provider: provider, model: model,
                             apiKey: key, worker: nil, customPrompt: prompt, remoteGuard: remoteGuard,
                             identity: "direct|\(provider.rawValue)|\(model.id)")
        }
    }

    /// S-384: pre-run monthly spending check covering both the default reader and active paid page-kind overrides.
    /// Free/offline routes never prompt; a paid route whose estimated run total does not fit within the remaining
    /// monthly budget (or whose price is unknown while a limit is set) returns a prompt for approval before any POST.
    @MainActor static func spendingCheck(
        defaults d: UserDefaults = .standard,
        store: SettingsLayerStore = .shared
    ) -> ScannedPDFProcessor.SpendingCheck {
        { settings, jobs, outputFolder, control in
            guard let limit = store.resolver(at: outputFolder).monthlyLimitUSD else { return nil }
            let defaultCost = perPageCost(for: settings.readerTag, defaults: d)
            let overrideCosts = settings.activePageKindReaderTags.values.map { perPageCost(for: $0, defaults: d) }
            let allCosts = [defaultCost] + overrideCosts
            guard allCosts.contains(where: { $0.isPaid }) else { return nil }
            let hasPaidOverride = overrideCosts.contains(where: { $0.isPaid })
            let sources = jobs.map(\.source)
            let rawPages = (try? await ScannedPDFEngine.blocking {
                var sum = 0
                for url in sources {
                    if control.isCancelled { break }
                    sum += max(1, PDFDocument(url: url)?.pageCount ?? 1)
                }
                return sum
            }) ?? max(1, sources.count)
            guard !control.isCancelled, !Task.isCancelled else { return nil }
            let totalPages = max(1, rawPages) * (settings.splitFacingSpreads ? 2 : 1)
            let remaining = ProcessFilesMonthlySpend.remaining(limit: limit, spent: store.spentThisMonthUSD())
            let estimatedUSD: Double?
            if allCosts.contains(where: { $0 == .unpricedPaid }) {
                estimatedUSD = nil
            } else {
                let maxPerPage = allCosts.compactMap(\.perPageUSD).max() ?? 0
                estimatedUSD = max(0, maxPerPage * Double(totalPages))
            }
            if let estimatedUSD, ProcessFilesMonthlySpend.fits(estimatedUSD, remaining: remaining) {
                return nil
            }
            return ScannedPDFProcessor.SpendingLimitPrompt(
                estimatedUSD: estimatedUSD,
                remainingUSD: remaining,
                limitUSD: limit,
                pageCount: totalPages,
                hasPaidOverride: hasPaidOverride,
                isUpperBound: hasPaidOverride || settings.splitFacingSpreads
            )
        }
    }

    /// S-384: establishes `PaidRequests.context` and `OpenRouterDataPolicy.denyDataCollection` for a Scanned PDFs run
    /// so every paid API/gateway request is admitted against the monthly limit (unless explicitly approved over-limit)
    /// and settled into the shared paid-request ledger.
    @MainActor static func paidScope(store: SettingsLayerStore = .shared) -> ScannedPDFProcessor.PaidScope {
        { outputDirectory, allowOverLimit, onDeclined, body in
            let resolver = store.resolver(at: outputDirectory)
            let monthlyLimit = resolver.monthlyLimitUSD
            let enforcedLimit = allowOverLimit ? nil : monthlyLimit
            let denyDataCollection = resolver.resolve(.noTraining).value.bool ?? false
            let scope = PaidRequests(
                runID: UUID(),
                outputDirectory: outputDirectory,
                limit: enforcedLimit,
                store: store
            ) { estimate in
                let remaining = ProcessFilesMonthlySpend.remaining(
                    limit: monthlyLimit ?? 0,
                    spent: store.spentThisMonthUSD()
                )
                let message: String
                if let estimate, estimate.isFinite {
                    message = "Stopped at the monthly spending limit. There is about \(CostEstimate.money(remaining)) left, and the next page needs about \(CostEstimate.money(estimate))."
                } else {
                    message = "Stopped at the monthly spending limit. The price of the next page is unknown."
                }
                onDeclined(message)
            }
            await scope.run(denyDataCollection: denyDataCollection, operation: body)
        }
    }

    private enum RouteCost: Equatable {
        case free
        case priced(Double)
        case unpricedPaid

        var isPaid: Bool { self != .free }
        var perPageUSD: Double? {
            if case .priced(let usd) = self { return usd }
            return nil
        }
    }

    @MainActor private static func perPageCost(for tag: String, defaults d: UserDefaults) -> RouteCost {
        guard let choice = ReaderChoice(tag: tag) else { return .free }
        switch choice {
        case .appleVision, .indraTiny, .onDevice, .managed:
            return .free
        case .localAgent:
            let agent = LocalAgentConfig.configured(d)
            if agent.tool != .claude { return .free }
            let billing = ClaudeCLIUsage.shared.billing(for: agent.binaryPath)
            return billing == .subscription ? .free : .unpricedPaid
        case .gateway:
            guard let gateway = GatewayConfig.customFromDefaults(d) else { return .free }
            if gateway.isLocalModel { return .free }
            guard ProcessFilesMonthlySpend.hasPrice(model: gateway.asLLMModel(), gateway: gateway, localAgent: nil) else {
                return .unpricedPaid
            }
            let est = CostEstimator.estimate(
                fileCount: 1, model: gateway.asLLMModel(), enableTagging: false,
                sendPreviousImage: false, contextCharCount: 0, imageScale: 1.0,
                useGateway: true, imageTokenProvider: OCRProcessor.gatewayUpstreamProviderFromDefaults()
            )
            return .priced(max(0, est.ocrCost))
        case .direct(let provider, let id):
            guard provider != .appleVision,
                  let model = provider.models.first(where: { $0.id == id }) else { return .free }
            if OpenRouterRoute.isUnpriced(model) { return .unpricedPaid }
            let est = CostEstimator.estimate(
                fileCount: 1, model: model, enableTagging: false,
                sendPreviousImage: false, contextCharCount: 0, imageScale: 1.0
            )
            return .priced(max(0, est.ocrCost))
        }
    }

    /// S-351: a prompt-based reader is told the languages the reader setting expects, as in Process Files; nil when
    /// none are set. Scanned PDFs keeps the reader's own prompt otherwise.
    @MainActor static func languagePrompt(defaults d: UserDefaults = .standard) -> String? {
        ReaderLanguageSettings.effectiveCustomPrompt(
            userPrompt: nil,
            languages: ReaderLanguageSettings.generalRunLanguages(defaults: d))
    }

    private static func route(_ name: String, provider: LLMProvider, model: LLMModel, apiKey: String,
                              worker: LocalModelSupervisor.Model?, gateway: GatewayConfig? = nil,
                              localAgent: LocalAgentConfig? = nil, customPrompt: String? = nil,
                              remoteGuard: (@Sendable () async throws -> Void)? = nil,
                              identity: String) throws -> ScannedPDFReaderRoute {
        // Scanned PDFs never shows the read-poorly flag, so its Vision comparison passes are skipped (S-344).
        let reader = try ReadQualityDisagreement.$enabled.withValue(false) {
            try PageReaders.reader(provider: provider, model: model, apiKey: apiKey, thinkingLevel: nil,
                                   gateway: gateway, localAgent: localAgent)
        }
        let readsWithIndraTiny = provider == .appleVision && model.id == IndraTinyClient.modelID
        return ScannedPDFReaderRoute(name: name, builtIn: false, worker: worker,
                                     pageReader: { image, number in
                                         if let remoteGuard { try await remoteGuard() }
                                         return try await read(image, page: number, with: reader, customPrompt: customPrompt,
                                                               acceptsIndraNoText: readsWithIndraTiny)
                                     },
                                     // Include an empty marker as well: older identities did not record whether a
                                     // language hint was used, so they cannot establish a match even for nil.
                                     identity: readsWithIndraTiny ? identity : identity + "|language-prompt:" + (customPrompt ?? ""))
    }

    /// One page through the reader: the render handed over as a JPEG in a private scratch folder (removed after), and
    /// the reply's page kind (or, when the reader names none, the page-kind check) deciding whether it is handwriting.
    static func read(_ image: CGImage, page: Int, with reader: any PageReader<OCRResult>,
                     customPrompt: String? = nil, acceptsIndraNoText: Bool = false) async throws -> ScannedPDFPageReading {
        let fm = FileManager.default
        let dir = fm.temporaryDirectory.appendingPathComponent("ap-scannedpdf-" + UUID().uuidString, isDirectory: true)
        try fm.createDirectory(at: dir, withIntermediateDirectories: true)
        ProcessorScratch.excludeFromBackup(dir)
        defer { try? fm.removeItem(at: dir) }
        let url = dir.appendingPathComponent("page-\(page).jpg")
        guard let dest = CGImageDestinationCreateWithURL(url as CFURL, UTType.jpeg.identifier as CFString, 1, nil)
        else { throw Failure.unavailable("the page could not be prepared for the reader") }
        CGImageDestinationAddImage(dest, image, [kCGImageDestinationLossyCompressionQuality: 0.92] as CFDictionary)
        guard CGImageDestinationFinalize(dest) else { throw Failure.unavailable("the page could not be prepared for the reader") }
        let result = try await ReadQualityDisagreement.$enabled.withValue(false) {
            try await reader.read(PageReaderInput(imageURL: url, customPrompt: customPrompt)).detail
        }
        if acceptsIndraNoText, result.errorCode == IndraTinyClient.noTextCode {
            let hasInk = Self.pageHasInk(image)
            return ScannedPDFPageReading(text: "", handwritten: false, noPrintedLatinText: hasInk)
        }
        guard let text = result.text else {
            return ScannedPDFPageReading(text: nil, failure: result.errorMessage ?? "the reader returned no text")
        }
        let kind = TextLayerRule.placementKind(TextLayerRule.kind(explicit: nil, result: result), result: result)
        let handwritten: Bool
        if let kind {
            handwritten = TextLayerRule.isHand(kind)
        } else {
            handwritten = try await ScannedPDFEngine.blocking {
                PageKindClassifier.handwritingForPlacement(image) == true
            }
        }
        return ScannedPDFPageReading(text: text, handwritten: handwritten)
    }

    /// Lightweight ink test on a rendered page (S-422): distinguishes a genuinely blank flyleaf from an inked
    /// handwritten, non-Latin, or illustrated page that Indra Tiny could not read as printed Latin.
    /// Preserves aspect ratio up to 1024 px on the long side so faint pencil and thin strokes survive downscaling.
    static func pageHasInk(_ image: CGImage) -> Bool {
        let srcW = max(1, image.width)
        let srcH = max(1, image.height)
        let maxSide = 1024
        let scale = min(1.0, Double(maxSide) / Double(max(srcW, srcH)))
        let width = max(1, Int((Double(srcW) * scale).rounded()))
        let height = max(1, Int((Double(srcH) * scale).rounded()))
        let total = width * height
        var pixels = [UInt8](repeating: 255, count: total)
        guard let context = CGContext(
            data: &pixels, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width,
            space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue
        ) else {
            return true
        }
        context.interpolationQuality = .medium
        context.draw(image, in: CGRect(x: 0, y: 0, width: width, height: height))
        var hist = [Int](repeating: 0, count: 256)
        for p in pixels { hist[Int(p)] += 1 }
        // 90th-percentile luminance estimates the paper background; ink is visibly darker than paper.
        let target = (total * 9) / 10
        var acc = 0
        var bg = 255
        for level in 0..<256 {
            acc += hist[level]
            if acc >= target { bg = level; break }
        }
        // No level is darker than a black frame's background by that much, so there any ink is lighter: the white
        // writing of a negative photostat (S-437).
        let inked = bg >= 18 ? hist[...(bg - 18)] : hist[(bg + 18)...]
        return inked.reduce(0, +) * 1000 >= total
    }
}
