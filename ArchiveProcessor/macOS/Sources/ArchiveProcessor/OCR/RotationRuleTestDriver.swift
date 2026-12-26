#if DEBUG // W40.a5: a test driver/contract, compiled out of Release
import AppKit
import CoreText
import Foundation
import PDFKit
import ProcessorCore
import VisionOCRKit

/// Key-free, no-network contract for W46.rotation-default: the agreement rule's verdicts, which backends escalate to
/// the gateway's model and with what request, the bundled PP-LCNet loading in the app, the unsure page reaching the
/// run's summary and history, and the estimates pricing the gateway's rotation calls. The gateway is answered by the
/// injected HTTP transport; nothing leaves the Mac.
///
/// Run via `scripts/test-rotation-rule.sh`.
@MainActor
enum RotationRuleTestDriver {
    nonisolated static let envKey = "ROTATIONRULE_TEST"
    private static var didRun = false

    static func runIfRequested() {
        guard !didRun, ProcessInfo.processInfo.environment[envKey] == "1" else { return }
        didRun = true
        Task { await run() }
    }

    /// The requests the fake gateway saw, and the status and letter it answers with.
    private actor Wire {
        var requests: [URLRequest] = []
        var status = 200
        var letter = "C"
        var finish = "stop"
        func set(status: Int, letter: String, finish: String = "stop") {
            self.status = status
            self.letter = letter
            self.finish = finish
            requests = []
        }
        func answer(_ request: URLRequest) -> (Int, String) {
            requests.append(request)
            return (status, #"{"choices":[{"finish_reason":"\#(finish)","message":{"content":"\#(letter)"}}]}"#)
        }
        func seen() -> [URLRequest] { requests }
    }

    static func run() async {
        let fm = FileManager.default
        let root = fm.temporaryDirectory.appendingPathComponent("APRotationRule-\(UUID().uuidString)", isDirectory: true)
        try? fm.createDirectory(at: root, withIntermediateDirectories: true)
        defer { try? fm.removeItem(at: root) }

        var results: [String] = []
        func check(_ name: String, _ condition: Bool) {
            results.append("\(condition ? "PASS" : "FAIL"): \(name)")
        }

        // 1. The rule's verdicts: ArchiveProcessorTests/RotationAgreementTests (W49.proc-unit-test-target).
        typealias V = OCRProcessor.RotationVerdict

        // 2. Which backends have a comparative call, and which escalate under the rule.
        let remote = GatewayConfig(baseURL: "https://gateway.invalid/v1", modelID: "gpt-x", displayName: "G")
        var local = remote; local.localModel = true
        check("2 a remote gateway has a rotation route",
              LLMRotationDetector.hasRoute(provider: .anthropic, usesGateway: true, usesLocalAgent: false))
        check("2 a model on this Mac behind the gateway field has none",
              !LLMRotationDetector.hasRoute(provider: .anthropic, usesGateway: true, usesLocalAgent: false, gatewayIsLocal: true))
        check("2 the Local Agent has none",
              !LLMRotationDetector.hasRoute(provider: .gemini, usesGateway: false, usesLocalAgent: true))
        check("2 a direct Gemini key has a route but not a measured one",
              LLMRotationDetector.hasRoute(provider: .gemini, usesGateway: false, usesLocalAgent: false)
                && !LLMRotationDetector.hasMeasuredRoute(provider: .gemini, usesGateway: false, usesLocalAgent: false, gatewayIsLocal: false))
        check("2 OpenRouter offers the measured model outside the gateway and Local Agent routes",
              LLMRotationDetector.hasRoute(provider: .openrouter, usesGateway: false, usesLocalAgent: false)
                && LLMRotationDetector.hasMeasuredRoute(provider: .openrouter, usesGateway: false,
                                                        usesLocalAgent: false, gatewayIsLocal: false)
                && !LLMRotationDetector.hasMeasuredRoute(provider: .openrouter, usesGateway: true,
                                                         usesLocalAgent: false, gatewayIsLocal: true)
                && !LLMRotationDetector.hasMeasuredRoute(provider: .openrouter, usesGateway: false,
                                                         usesLocalAgent: true, gatewayIsLocal: false))
        check("2 the estimates price gateway calls only where the run makes them",
              LLMRotationDetector.callsGateway(mode: .agreement, gateway: remote, usesLocalAgent: false)
                && LLMRotationDetector.callsGateway(mode: .llmSingle, gateway: remote, usesLocalAgent: false)
                && !LLMRotationDetector.callsGateway(mode: .localVision, gateway: remote, usesLocalAgent: false)
                && !LLMRotationDetector.callsGateway(mode: .agreement, gateway: local, usesLocalAgent: false)
                && !LLMRotationDetector.callsGateway(mode: .agreement, gateway: nil, usesLocalAgent: false))

        // 3. The gateway request, through the injected transport.
        guard let page = makePage(at: root.appendingPathComponent("page.jpg")) else {
            finish(results + ["FAIL: fixture JPEG could not be created"]); return
        }
        let wire = Wire()
        check("3 the HTTP seam is dormant before the contract installs it", !NetworkSession.testTransportIsActive)
        NetworkSession.testTransport = { request in
            let (status, body) = await wire.answer(request)
            let response = HTTPURLResponse(url: request.url ?? URL(string: "https://x.invalid")!, statusCode: status,
                                           httpVersion: "HTTP/1.1", headerFields: nil)!
            return (Data(body.utf8), response)
        }
        defer { NetworkSession.testTransport = nil }

        await wire.set(status: 200, letter: "C")
        let asked = await LLMRotationDetector.detectCorrection(
            imageURL: page, provider: .openrouter, apiKey: "unused", orderings: 1, gatewayConfig: remote)
        let sent = await wire.seen()
        let body = sent.first?.httpBody.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] }
        let content = ((body?["messages"] as? [[String: Any]])?.first?["content"] as? [[String: Any]]) ?? []
        check("3 the active gateway takes precedence over a stored OpenRouter provider",
              sent.count == 1 && sent.first?.url?.absoluteString == "https://gateway.invalid/v1/chat/completions")
        check("3 it asks the measured model with the measured settings, whatever the OCR model",
              body?["model"] as? String == "gemini-3.7-flash" && (body?["temperature"] as? Int) == 0
                && body?["reasoning_effort"] as? String == "minimal" && (body?["max_tokens"] as? Int) == 2048)
        check("3 it sends the four candidates", content.filter { $0["type"] as? String == "image_url" }.count == 4)
        check("3 the gateway's key goes as a bearer token",
              sent.first?.value(forHTTPHeaderField: "Authorization")?.hasPrefix("Bearer ") == true)
        check("3 the letter maps to its candidate (C in the first ordering = 180)", asked == 180)

        check("3 only a reply that is one label is read",
              LLMRotationDetector.parseLabel("b") == "B" && LLMRotationDetector.parseLabel(" **C**\n") == "C"
                && LLMRotationDetector.parseLabel("Image D.") == "D"
                && LLMRotationDetector.parseLabel("A close look shows D") == nil && LLMRotationDetector.parseLabel("") == nil)

        await wire.set(status: 404, letter: "A")
        let refused = await LLMRotationDetector.detectCorrection(
            imageURL: page, provider: .anthropic, apiKey: "unused", orderings: 1, gatewayConfig: remote)
        check("3 a gateway without the model answers nothing, so the page falls back", refused == nil)

        await wire.set(status: 200, letter: "B")
        _ = await OCRProcessor.detectRotation(imageURL: page, provider: .gemini, apiKey: "k", mode: .agreement,
                                              gatewayConfig: local)
        _ = await OCRProcessor.detectRotation(imageURL: page, provider: .gemini, apiKey: "k", mode: .agreement,
                                              gatewayConfig: nil)
        check("3 the rule never calls out from a model on this Mac, or a direct key with no OCR model", await wire.seen().isEmpty)
        _ = await OCRProcessor.detectRotation(imageURL: page, provider: .gemini, apiKey: "k", mode: .agreement,
                                              gatewayConfig: remote)
        let escalated = await wire.seen().count
        check("3 on a remote gateway the rule calls at most once a page", escalated <= 1)

        // Use an image without text so Vision abstains and the real agreement path has to ask OpenRouter.
        guard let blankPage = makePage(at: root.appendingPathComponent("blank.jpg"), withText: false) else {
            finish(results + ["FAIL: blank fixture could not be created"]); return
        }
        await wire.set(status: 200, letter: "D")
        let openRouterVerdict = await OpenRouterDataPolicy.$denyDataCollection.withValue(true) {
            await OCRProcessor.detectRotation(imageURL: blankPage, provider: .openrouter, apiKey: "rotation-test",
                                              mode: .agreement, gatewayConfig: nil)
        }
        let openRouterRequests = await wire.seen()
        let request = openRouterRequests.first
        let openRouterBody = request?.httpBody.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] }
        let routing = openRouterBody?["provider"] as? [String: Any]
        let reasoning = openRouterBody?["reasoning"] as? [String: Any]
        let parts = (openRouterBody?["messages"] as? [[String: Any]])?.first?["content"] as? [[String: Any]]
        check("3 disagreement sends one authenticated OpenRouter call and uses its correction",
              openRouterRequests.count == 1 && openRouterVerdict == V(correction: 270)
                && request?.url?.absoluteString == "https://openrouter.ai/api/v1/chat/completions"
                && request?.value(forHTTPHeaderField: "Authorization") == "Bearer rotation-test")
        check("3 OpenRouter sends four candidates to the same Gemini model at the benchmark settings",
              openRouterBody?["model"] as? String == "google/gemini-3.7-flash"
                && openRouterBody?["temperature"] as? Int == 0 && openRouterBody?["max_tokens"] as? Int == 2048
                && reasoning?["effort"] as? String == "minimal"
                && parts?.filter { $0["type"] as? String == "image_url" }.count == 4)
        check("3 OpenRouter denies data collection and caps the model's price",
              routing?["data_collection"] as? String == "deny" && routing?["require_parameters"] as? Bool == true
                && routing?["max_price"] as? [String: Double] == ["prompt": 0.75, "completion": 3.75])
        await wire.set(status: 200, letter: "D")
        let majority = await OCRProcessor.detectRotation(imageURL: page, provider: .openrouter, apiKey: "rotation-test",
                                                          mode: .llmMajority, gatewayConfig: nil)
        let majorityRequests = await wire.seen()
        let majorityBody = majorityRequests.first?.httpBody.flatMap {
            try? JSONSerialization.jsonObject(with: $0) as? [String: Any]
        }
        check("3 OpenRouter majority sends three orderings and also denies data collection",
              majorityRequests.count == 3 && majority == V(correction: 270)
                && (majorityBody?["provider"] as? [String: Any])?["data_collection"] as? String == "deny")
        // Owner, 2026-11-24 (W49.proc-pipeline-prune-ok 6): a direct key asks the run's own OCR model, never a
        // separate rotation model.
        let geminiOCR = LLMModel.geminiModels.first { $0.id == "gemini-3.8-flash" }!
        await wire.set(status: 200, letter: "D")
        _ = await OCRProcessor.detectRotation(imageURL: blankPage, provider: .gemini, apiKey: "k", mode: .agreement,
                                              gatewayConfig: nil, ocrModel: geminiOCR)
        let direct = await wire.seen()
        check("3 a direct Gemini key's disagreement asks the run's OCR model once",
              direct.count == 1 && direct.first?.url?.absoluteString.contains("/models/\(geminiOCR.id):generateContent") == true)
        // A Gemini 3 model the catalog marks not thinking thinks anyway: it gets the lowest level it accepts and the
        // output ceiling, never an unbounded call (W49.proc-rotation-thinking-price).
        func geminiConfig(_ model: LLMModel) async -> [String: Any]? {
            await wire.set(status: 200, letter: "D")
            _ = await OCRProcessor.detectRotation(imageURL: page, provider: .gemini, apiKey: "k", mode: .llmSingle,
                                                  gatewayConfig: nil, ocrModel: model)
            let body = await wire.seen().first?.httpBody.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] }
            return body?["generationConfig"] as? [String: Any]
        }
        func catalogGemini(_ id: String) -> LLMModel? { LLMModel.geminiModels.first { $0.id == id } }
        func level(_ config: [String: Any]?) -> String? { (config?["thinkingConfig"] as? [String: Any])?["thinkingLevel"] as? String }
        let ceiling = LLMRotationDetector.geminiUnbudgetedCeiling
        if let pro = catalogGemini("gemini-3.1-pro"), let preview = catalogGemini("gemini-3-flash-preview") {
            let proConfig = await geminiConfig(pro), previewConfig = await geminiConfig(preview)
            check("3 a direct key's Gemini 3.1 Pro comparison thinks at low under the output ceiling",
                  !pro.supportsThinking && level(proConfig) == "low" && proConfig?["maxOutputTokens"] as? Int == ceiling)
            check("3 a direct key's Gemini 3 Flash Preview comparison thinks at minimal under the output ceiling",
                  !preview.supportsThinking && level(previewConfig) == "minimal"
                    && previewConfig?["maxOutputTokens"] as? Int == ceiling)
        } else {
            results.append("SKIP: 3 unbudgeted Gemini thinking: 3.1 Pro or 3 Flash Preview not in the catalog")
        }
        let hydrogenConfig = await geminiConfig(LLMModel.geminiModels[0])
        check("3 Hydrogen comparison uses Low under the output ceiling",
              level(hydrogenConfig) == "low" && hydrogenConfig?["maxOutputTokens"] as? Int == ceiling)
        let budgeted = await geminiConfig(geminiOCR)
        check("3 a thinking Gemini model keeps its Low budget and no ceiling",
              !geminiOCR.supportsThinking || ((budgeted?["thinkingConfig"] as? [String: Any])?["thinkingBudget"] as? Int
                == LLMRotationDetector.directThinkingTokens && budgeted?["maxOutputTokens"] == nil))
        let older = LLMModel(id: "gemini-2.5-flash-lite", displayName: "", provider: .gemini, supportsThinking: false,
                             returnsMd: false, inputCostPer1M: 0.1, outputCostPer1M: 0.4, batchDiscount: 0.5)
        check("3 a Gemini 2.5 model marked not thinking gets no thinking settings",
              LLMRotationDetector.geminiGenerationConfig(for: older).keys.sorted() == ["temperature"])
        let claudeOCR = LLMModel.anthropicModels[0]
        await wire.set(status: 200, letter: "D")   // each check reads only its own requests
        _ = await OCRProcessor.detectRotation(imageURL: page, provider: .anthropic, apiKey: "k", mode: .llmSingle,
                                              gatewayConfig: nil, ocrModel: claudeOCR)
        let claudeBody = await wire.seen().first?.httpBody.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] }
        check("3 a direct Claude key's comparison asks the run's OCR model", claudeBody?["model"] as? String == claudeOCR.id)
        let openAIOCR = LLMModel.openaiModels[0]
        await wire.set(status: 200, letter: "D")
        _ = await OCRProcessor.detectRotation(imageURL: page, provider: .openai, apiKey: "k", mode: .llmSingle,
                                              gatewayConfig: nil, ocrModel: openAIOCR)
        let openAIBody = await wire.seen().first?.httpBody.flatMap { try? JSONSerialization.jsonObject(with: $0) as? [String: Any] }
        check("3 a direct OpenAI key's comparison asks the run's OCR model with its family's parameters",
              openAIBody?["model"] as? String == openAIOCR.id
                && (openAIOCR.supportsThinking ? openAIBody?["max_completion_tokens"] as? Int == LLMRotationDetector.openAIReasoningCeiling
                    : openAIBody?["max_tokens"] as? Int == 8))
        await wire.set(status: 200, letter: "D")
        _ = await OCRProcessor.detectRotation(imageURL: page, provider: .openai, apiKey: "k", mode: .llmSingle,
                                              gatewayConfig: nil, ocrModel: geminiOCR)
        check("3 another provider's model is never sent to a direct key", await wire.seen().isEmpty)

        await wire.set(status: 404, letter: "D")
        let fallback = await OCRProcessor.detectRotation(imageURL: blankPage, provider: .openrouter, apiKey: "rotation-test",
                                                         mode: .agreement, gatewayConfig: nil)
        check("3 an unavailable OpenRouter model leaves a Vision abstention unturned and marked unsure",
              fallback == V(correction: 0, unsure: true))

        await wire.set(status: 200, letter: "D", finish: "error")
        let providerError = await OCRProcessor.detectRotation(
            imageURL: blankPage, provider: .openrouter, apiKey: "rotation-test", mode: .agreement, gatewayConfig: nil)
        check("3 a failed OpenRouter choice cannot vote even if it contains a letter",
              providerError == V(correction: 0, unsure: true))

        let incompleteGatewaySuite = ThrowawayDefaults.name("APRotationGateway")
        let incompleteGateway = UserDefaults(suiteName: incompleteGatewaySuite)!
        defer { ThrowawayDefaults.discard(incompleteGatewaySuite) }
        incompleteGateway.set(true, forKey: DefaultsKeys.useGateway)
        incompleteGateway.set(true, forKey: DefaultsKeys.gatewayLocalModel)
        incompleteGateway.set(LLMProvider.openrouter.rawValue, forKey: DefaultsKeys.selectedProvider)
        let live = SessionProcessingConfig.fromDefaults(incompleteGateway)
        await wire.set(status: 200, letter: "D")
        _ = await OCRProcessor.detectRotation(imageURL: blankPage, provider: live.provider, apiKey: live.apiKey,
                                              mode: .agreement, gatewayConfig: live.gateway)
        check("3 incomplete gateway settings cannot send a gateway credential via Live Capture's rotation",
              await wire.seen().isEmpty && live.apiKey.isEmpty)

        // 4. The bundled model.
        check("4 the bundled PP-LCNet loads", RotationLCNet.isAvailable)
        let lcnet = await RotationLCNet.detectCorrection(imageURL: page)
        check("4 it answers a correction", lcnet.map { [0, 90, 180, 270].contains($0) } ?? false)
        let indraURL = Bundle.main.url(forResource: "IndraTinyOrientation", withExtension: "mlmodelc")
        let indra = await VisionQueue(name: "ArchiveProcessor.RotationRuleTest", width: 1).run {
            indraURL.flatMap { RotationIndraTiny.loadModel(at: $0) }
                .flatMap { RotationIndraTiny.probabilities(imageURL: page, model: $0) }
        }
        check("4 the bundled Indra Tiny model produces orientation probabilities", indra?.count == 5)

        do {
            try await checkIndraTiny(in: root, check: check)
            try await checkExplicitTurn(in: root, check: check)
            try await checkCachedGeometry(in: root, check: check)
        } catch {
            check("S-406/S-407 Indra Tiny integration: \(error.localizedDescription)", false)
        }

        // 5. The unsure page in the result, the summary and the history.
        let read = OCRResult(text: "t", classification: .documentStart, rotationDegrees: 90, errorMessage: nil, errorCode: nil)
        let unsure = OCRProcessor.mergeRotation(into: read, verdict: V(correction: 0, unsure: true))
        let settled = OCRProcessor.mergeRotation(into: unsure, verdict: V(correction: 270))
        check("5 an unsure verdict leaves the page as it is and marks it",
              unsure.rotationDegrees == 0 && unsure.rotationUnsure == true)
        check("5 the mark survives a reclassification",
              unsure.with(classification: .documentContinuation, rotationDegrees: 0).rotationUnsure == true)
        check("5 a settled verdict clears it", settled.rotationDegrees == 270 && settled.rotationUnsure == nil)
        let failed = OCRResult(text: nil, classification: nil, errorMessage: "x", errorCode: "500")
        check("5 a failed read is not marked", OCRProcessor.mergeRotation(into: failed, verdict: V(correction: 0, unsure: true)).rotationUnsure == nil)
        let coded = try? JSONDecoder().decode(OCRResult.self, from: JSONEncoder().encode(unsure))
        check("5 the mark persists with the run's results", coded?.rotationUnsure == true)

        let abstained = OCRProcessor.mergeRotation(into: read, verdict: V(correction: nil, unsure: true, comparativeVoteFailed: true))
        check("5 a failed vote and Vision abstention preserve the OCR rotation and mark it",
              abstained.rotationDegrees == 90 && abstained.rotationUnsure == true && abstained.comparativeRotationFailed == true)
        let turned = OCRProcessor.mergeRotation(into: read, verdict: V(correction: 270, unsure: true, comparativeVoteFailed: true))
        check("5 a failed vote uses Vision's correction and records the failure",
              turned.rotationDegrees == 270 && turned.rotationUnsure == true && turned.comparativeRotationFailed == true)
        let reclassified = turned.with(classification: .documentContinuation, rotationDegrees: turned.rotationDegrees)
        let saved = try? JSONDecoder().decode(OCRResult.self, from: JSONEncoder().encode(reclassified))
        check("5 the failed vote survives reclassification and saved run results", saved?.comparativeRotationFailed == true)
        await wire.set(status: 500, letter: "")
        let localOnly = await OCRProcessor.detectRotation(imageURL: blankPage, provider: .mistral, apiKey: "",
                                                          mode: .llmSingle, gatewayConfig: nil)
        let localOnlyRequests = await wire.seen()
        check("5 a backend without comparative rotation uses Vision without reporting a failed vote",
              localOnly == V(correction: nil) && localOnlyRequests.isEmpty)

        let model = remote.asLLMModel()
        let snapshot = RunHistorySnapshot(
            startedAt: Date(), provider: .anthropic, gatewayConfig: nil, localAgent: nil, imageTokenProvider: nil,
            model: model, visionTextProvider: nil, visionTextModel: nil, batchMode: false, enableTagging: false,
            enableCollectionSegmentation: false, preOCRedInput: false, reOCRMultiPagePDF: false, mixedReOCR: false,
            sendPreviousImage: false, contextCharCount: 0, imageScale: 1, rotationMode: .agreement, fileCount: 3)
        check("5 the run's history counts the unsure pages", snapshot.makeRun(succeeded: 3, rotationUnsure: 2).rotationUnsurePages == 2)
        check("5 a run with none records none", snapshot.makeRun(succeeded: 3).rotationUnsurePages == nil)

        // 6. Defaults and estimates.
        let blankSuite = ThrowawayDefaults.name("APRotationRule")
        let blank = UserDefaults(suiteName: blankSuite)!
        defer { ThrowawayDefaults.discard(blankSuite) }
        check("6 a fresh install runs the agreement rule",
              RotationMode.standard == .agreement && SessionProcessingConfig.defaultRotationMode(blank) == .agreement)
        func cost(_ mode: RotationMode, gateway: Bool) -> Double {
            CostEstimator.estimate(fileCount: 1000, model: model, enableTagging: false, sendPreviousImage: false,
                                   contextCharCount: 0, rotationMode: mode, useGateway: gateway,
                                   gatewayRotation: gateway).rotationCost
        }
        check("6 the rule on the gateway costs the escalated share of a call",
              abs(cost(.agreement, gateway: true) - 1000 * 45.0 / 476.0 * 0.0037) < 1e-9)
        check("6 llmSingle on the gateway costs one call a page", abs(cost(.llmSingle, gateway: true) - 3.7) < 1e-9)
        check("6 the rule costs nothing off the gateway with an unpriced model", cost(.agreement, gateway: false) == 0)
        let geminiModel = LLMModel.geminiModels.first { $0.id == "gemini-3.8-flash" }!
        let perCall = (4 * CostEstimator.estimatedRotationCandidateTokens(for: .gemini) + CostEstimator.estimatedRotationPromptTokens)
            / 1_000_000 * geminiModel.inputCostPer1M
            + (CostEstimator.estimatedRotationOutputTokens
               + (geminiModel.supportsThinking ? Double(LLMRotationDetector.directThinkingTokens) : 0))
              / 1_000_000 * geminiModel.outputCostPer1M
        let directAgreement = CostEstimator.estimate(fileCount: 1000, model: geminiModel, enableTagging: false,
                                                     sendPreviousImage: false, contextCharCount: 0,
                                                     rotationMode: .agreement).rotationCost
        check("6 a direct key's rule prices the escalated share at its OCR model's rates",
              perCall > 0 && abs(directAgreement - 1000 * 45.0 / 476.0 * perCall) < 1e-9)
        let time = TimeEstimator.estimate(fileCount: 100, model: model, rotationMode: .llmSingle, enableTagging: false,
                                          useGateway: true, gatewayRotation: true)
        check("6 the time estimate counts the gateway's calls", time.rotationSeconds > 0)
        // A Gemini 3 model marked not thinking is priced at its whole output ceiling on every call (three under ×3).
        if let pro = LLMModel.geminiModels.first(where: { $0.id == "gemini-3.1-pro" }) {
            let proCall = (4 * CostEstimator.estimatedRotationCandidateTokens(for: .gemini) + CostEstimator.estimatedRotationPromptTokens)
                / 1_000_000 * pro.inputCostPer1M
                + (CostEstimator.estimatedRotationOutputTokens + Double(LLMRotationDetector.geminiUnbudgetedCeiling))
                  / 1_000_000 * pro.outputCostPer1M
            let majority = CostEstimator.estimate(fileCount: 1000, model: pro, enableTagging: false, sendPreviousImage: false,
                                                  contextCharCount: 0, rotationMode: .llmMajority).rotationCost
            check("6 a direct Gemini 3.1 Pro comparison is priced at its output ceiling, three calls under ×3",
                  abs(majority - 1000 * 3 * proCall) < 1e-9)
        } else {
            results.append("SKIP: 6 Gemini 3.1 Pro pricing: not in the catalog")
        }
        // A direct OpenAI reasoning model is priced at its whole completion ceiling (no thinking budget to hold it to).
        if let reasoning = LLMModel.openaiModels.first(where: \.supportsThinking) {
            let openAICall = (4 * CostEstimator.estimatedRotationCandidateTokens(for: .openai) + CostEstimator.estimatedRotationPromptTokens)
                / 1_000_000 * reasoning.inputCostPer1M
                + (CostEstimator.estimatedRotationOutputTokens + Double(LLMRotationDetector.openAIReasoningCeiling))
                  / 1_000_000 * reasoning.outputCostPer1M
            let single = CostEstimator.estimate(fileCount: 1000, model: reasoning, enableTagging: false, sendPreviousImage: false,
                                                contextCharCount: 0, rotationMode: .llmSingle).rotationCost
            check("6 a direct OpenAI reasoning model's comparison is priced at its completion ceiling",
                  abs(single - 1000 * openAICall) < 1e-9)
        } else {
            results.append("SKIP: 6 OpenAI reasoning pricing: no OpenAI model supports thinking")
        }
        let agent = TimeEstimator.estimate(fileCount: 100, model: geminiModel, rotationMode: .agreement, enableTagging: false,
                                           usesLocalAgent: true)
        let directTime = TimeEstimator.estimate(fileCount: 100, model: geminiModel, rotationMode: .agreement, enableTagging: false)
        check("6 the Local Agent makes no rotation call, so its time adds none; a direct key's rule does",
              agent.rotationSeconds == 0 && directTime.rotationSeconds > 0)

        let routerModel = OpenRouterRoute.catalog[0].model
        func openRouterCost(_ mode: RotationMode, preOCRed: Bool = false, useGateway: Bool = false) -> Double {
            CostEstimator.estimate(fileCount: 1000, model: routerModel, enableTagging: false, preOCRedInput: preOCRed,
                                   sendPreviousImage: false, contextCharCount: 0, rotationMode: mode,
                                   useGateway: useGateway).rotationCost
        }
        check("6 OpenRouter prices the estimated agreement calls and one or three comparisons per page",
              abs(openRouterCost(.agreement) - 3.7 * 45.0 / 476.0) < 1e-9
                && abs(openRouterCost(.llmSingle) - 3.7) < 1e-9
                && abs(openRouterCost(.llmMajority) - 11.1) < 1e-9)
        check("6 local, off, pre-OCRed and local gateway paths incur no OpenRouter rotation cost",
              openRouterCost(.localVision) == 0 && openRouterCost(.off) == 0
                && openRouterCost(.agreement, preOCRed: true) == 0 && openRouterCost(.agreement, useGateway: true) == 0)
        let pdfEstimate = CostEstimator.estimateDirectPDFPages(pageCount: 1000, model: routerModel,
                                                               rotationMode: .llmSingle)
        check("6 directly read PDF pages also include OpenRouter rotation", abs(pdfEstimate.rotationCost - 3.7) < 1e-9)
        let routerTime = TimeEstimator.estimate(fileCount: 100, model: routerModel, rotationMode: .llmSingle,
                                                enableTagging: false)
        check("6 the time estimate counts the OpenRouter calls", routerTime.rotationSeconds == time.rotationSeconds)
        check("6 OpenRouter still does not use the app's Batch mode", !routerModel.provider.supportsBatch)

        finish(results)
    }

    /// A blank page or one with upright dark text, big enough for both local detectors to read.
    private static func makePage(at url: URL, withText: Bool = true) -> URL? {
        let size = NSSize(width: 850, height: 1100)
        let image = NSImage(size: size)
        image.lockFocus()
        NSColor.white.setFill(); NSRect(origin: .zero, size: size).fill()
        if withText {
            let attrs: [NSAttributedString.Key: Any] = [.font: NSFont.systemFont(ofSize: 22), .foregroundColor: NSColor.black]
            for line in 0..<30 {
                ("The committee met on the fourth of March to consider the report, line \(line)." as NSString)
                    .draw(at: NSPoint(x: 60, y: 1040 - CGFloat(line) * 33), withAttributes: attrs)
            }
        }
        image.unlockFocus()
        guard let tiff = image.tiffRepresentation, let rep = NSBitmapImageRep(data: tiff),
              let data = rep.representation(using: .jpeg, properties: [.compressionFactor: 0.9]) else { return nil }
        try? data.write(to: url)
        return FileManager.default.fileExists(atPath: url.path) ? url : nil
    }

    /// App-only contract: the bundled reader through both production entry points, with generated files.
    private static func checkIndraTiny(in scratch: URL, check: (String, Bool) -> Void) async throws {
        let page = try printedPage()
        let photo = scratch.appendingPathComponent("upright.png")
        let bitmap = NSBitmapImageRep(cgImage: page)
        guard let png = bitmap.representation(using: .png, properties: [:]),
              let model = LLMProvider.appleVision.models.first(where: { $0.id == IndraTinyClient.modelID }) else {
            throw CocoaError(.fileWriteUnknown)
        }
        try png.write(to: photo)
        for turn in [90, 180, 270] {
            guard let rotated = OCRProcessor.writeUprightCopy(of: photo, degrees: turn) else {
                throw CocoaError(.fileWriteUnknown)
            }
            defer { try? FileManager.default.removeItem(at: rotated) }
            guard let identity = PageVisionCache.FileIdentity(rotated) else { throw CocoaError(.fileReadUnknown) }
            let correction = 360 - turn
            let result = await OCRProcessor.performOCRCall(
                imageURL: rotated, provider: .appleVision, model: model, thinkingLevel: nil, apiKey: "",
                previousText: nil, previousImageURL: nil, rotationMode: .localVision,
                preparedRotation: .init(file: identity, verdict: .init(correction: correction)),
                standardImageMB: 4, cascade: .off, refusalFallback: false, checksReading: false
            )
            let reading = (result.text ?? result.errorMessage ?? "no reading").replacingOccurrences(of: "\n", with: " / ")
            check("S-406 Indra Tiny Process Files \(turn)° (correction \(result.rotationDegrees)): \(reading)",
                  result.rotationDegrees == correction && result.text?.contains("UNIVERSITY ARCHIVES") == true)
        }

        let source = scratch.appendingPathComponent("source.pdf")
        var box = CGRect(x: 0, y: 0, width: 432, height: 288)
        guard let context = CGContext(source as CFURL, mediaBox: &box, nil) else { throw CocoaError(.fileWriteUnknown) }
        context.beginPDFPage(nil)
        context.draw(page, in: box)
        context.endPDFPage()
        context.beginPDFPage(nil)
        context.setFillColor(gray: 1, alpha: 1)
        context.fill(box)
        context.endPDFPage()
        context.closePDF()

        let tag = ReaderChoice.indraTiny.tag
        let scratchDefaults = ThrowawayDefaults.make("indra-tiny-reader")
        defer { ThrowawayDefaults.discard(scratchDefaults.name) }
        let route = try ScannedPDFReaderRoute.resolve(tag, defaults: scratchDefaults.defaults, pagesStayOnMac: true)
        scratchDefaults.defaults.set(["fr"], forKey: DefaultsKeys.readerLanguages)
        let withLanguage = try ScannedPDFReaderRoute.resolve(tag, defaults: scratchDefaults.defaults, pagesStayOnMac: true)
        check("S-407 Indra Tiny Scanned PDFs can reuse the checkpoint after a language change", route.identity == withLanguage.identity)
        var settings = ScannedPDFSettings(readerTag: tag)
        settings.rebuildImages = false
        settings.useJBIG2 = false
        let destination = scratch.appendingPathComponent("searchable.pdf")
        let outcome = await ScannedPDFEngine.run(
            .init(source: source, destination: destination, password: nil, settings: settings),
            control: RunControl(), reader: route.pageReader
        )
        let output = PDFDocument(url: destination)
        let firstPage = output?.page(at: 0)?.string ?? ""
        let secondPage = output?.page(at: 1)?.string ?? ""
        check("S-407 Indra Tiny Scanned PDFs publishes printed and blank pages: \(outcome.message)",
              outcome.status == .succeeded && output?.pageCount == 2 && firstPage.contains("UNIVERSITY ARCHIVES")
                  && secondPage.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
                  && !outcome.message.contains("no printed Latin text"))

        // S-418: Rotate & re-run hands the user's chosen turn to Indra Tiny even when rotationMode is .off.
        if let rotated90 = OCRProcessor.writeUprightCopy(of: photo, degrees: 90) {
            defer { try? FileManager.default.removeItem(at: rotated90) }
            let retryOut = scratch.appendingPathComponent("s418-retry-out", isDirectory: true)
            try FileManager.default.createDirectory(at: retryOut, withIntermediateDirectories: true)
            let proc = OCRProcessor()
            proc.jobs = [OCRJob(sourceURL: rotated90)]
            proc.activeRunConfig = SessionProcessingConfig(
                provider: .appleVision, model: model, thinkingLevel: .low, apiKey: "",
                taggingMode: .none, rotationMode: .off, mergeDocuments: false, outputDirectory: retryOut,
                customOCRPrompt: "", imageScale: 1, tagVocabulary: [], gateway: nil,
                outputImageFile: false, pdfImageMB: 1, exportedImageMB: 1, textColumns: 1, localAgent: nil
            )
            _ = await proc.retryOne(index: 0, outputDirectory: retryOut, rotation: 270)
            let retryReading = proc.jobs.first?.result
            let summary = (retryReading?.text ?? retryReading?.errorMessage ?? "no reading")
                .replacingOccurrences(of: "\n", with: " / ")
            check("S-418 Rotate & re-run turns 90° page for Indra Tiny with rotation off: \(summary)",
                  retryReading?.rotationDegrees == 270 && retryReading?.text?.contains("UNIVERSITY ARCHIVES") == true)
        } else {
            check("S-418 create 90° fixture photo", false)
        }

        // S-422: Scanned PDFs with Indra Tiny reports inked pages that had no printed Latin text (e.g. handwritten/non-Latin).
        let nonLatin = try nonLatinInkedPage()
        let nonLatinPDF = scratch.appendingPathComponent("non-latin.pdf")
        var nlBox = CGRect(x: 0, y: 0, width: 432, height: 288)
        guard let nlCtx = CGContext(nonLatinPDF as CFURL, mediaBox: &nlBox, nil) else {
            throw CocoaError(.fileWriteUnknown)
        }
        for _ in 0..<2 {
            nlCtx.beginPDFPage(nil)
            nlCtx.draw(nonLatin, in: nlBox)
            nlCtx.endPDFPage()
        }
        nlCtx.closePDF()
        let nlDest = scratch.appendingPathComponent("non-latin-searchable.pdf")
        let nlOutcome = await ScannedPDFEngine.run(
            .init(source: nonLatinPDF, destination: nlDest, password: nil, settings: settings),
            control: RunControl(), reader: route.pageReader
        )
        check("S-422 Scanned PDFs with Indra Tiny counts inked non-Latin pages: \(nlOutcome.message) | \(nlOutcome.notes)",
              nlOutcome.status == .succeeded
                  && nlOutcome.message.contains("2 pages had no printed Latin text")
                  && nlOutcome.notes.contains { $0.contains("no printed Latin text") })
        let faintPencil = try faintPencilPage()
        let agedBlank = try agedBlankPaperPage()
        check("S-422 pageHasInk detects faint thin pencil strokes and ignores aged blank paper",
              ScannedPDFReaderRoute.pageHasInk(faintPencil) && !ScannedPDFReaderRoute.pageHasInk(agedBlank))

        // S-425: In an Indra Tiny run, a failed local MLX read keeps the first error and names both readers when
        // Indra Tiny also returns no printed Latin text.
        let nlPhoto = scratch.appendingPathComponent("non-latin.png")
        let nlBitmap = NSBitmapImageRep(cgImage: nonLatin)
        guard let nlPNG = nlBitmap.representation(using: .png, properties: [:]) else {
            throw CocoaError(.fileWriteUnknown)
        }
        try nlPNG.write(to: nlPhoto)
        let localModelID = ManagedOCRModel.qwen3VL8B.rawValue
        let localGW = GatewayConfig(baseURL: "http://s425-local.invalid/v1", modelID: localModelID,
                                    displayName: ManagedOCRModel.qwen3VL8B.pick.displayName,
                                    inputCostPer1M: nil, outputCostPer1M: nil, localModel: true)
        let savedManagedOverride = PageKindRouting.managedGatewayOverride
        let savedExternalOverride = PageKindRouting.externalLocalGatewayOverride
        let savedTransport = NetworkSession.testTransport
        defer {
            PageKindRouting.managedGatewayOverride = savedManagedOverride
            PageKindRouting.externalLocalGatewayOverride = savedExternalOverride
            NetworkSession.testTransport = savedTransport
        }
        PageKindRouting.managedGatewayOverride = { $0 == .qwen3VL8B ? localGW : nil }
        PageKindRouting.externalLocalGatewayOverride = { nil }
        NetworkSession.testTransport = { request in
            let url = request.url ?? URL(string: "http://s425-local.invalid/v1/chat/completions")!
            let body = #"{"error":{"message":"local MLX worker crashed"}}"#
            let response = HTTPURLResponse(url: url, statusCode: 400, httpVersion: "HTTP/1.1", headerFields: nil)!
            return (Data(body.utf8), response)
        }
        var plan = PageReaderPlan()
        plan.pages[PageReaderPlan.key(nlPhoto)] = .init(
            kind: PageKind(kind: .handwritten, confidence: 0.95),
            choice: .init(provider: .appleVision, modelID: localModelID, reason: .kind)
        )
        let fallbackResult = await OCRProcessor.performOCRCall(
            imageURL: nlPhoto, provider: .appleVision, model: model, thinkingLevel: nil, apiKey: "",
            previousText: nil, previousImageURL: nil, rotationMode: .off,
            standardImageMB: 4, cascade: .off, refusalFallback: false, readers: plan, checksReading: false
        )
        let fbMsg = fallbackResult.errorMessage ?? "nil"
        check("S-425 Indra Tiny local fallback keeps the first error and names both readers: \(fbMsg)",
              fallbackResult.text == nil
                  && fbMsg.contains(localGW.displayName)
                  && fbMsg.contains("Indra Tiny")
                  && (fbMsg.contains("400") || fbMsg.contains("local MLX worker crashed")))

        // S-419: Indra Tiny's per-page reading pace matches the bundled route table, and its full-batch estimate
        // includes serial orientation + PDF/catalogue output (shared between Process Files and Settings footer).
        let tablePace = SettingsRouteTable.bundled?.stage("reading")?.route(IndraTinyClient.modelID)?.secondsPerUnit
        let est1000 = SetupProcessEstimate().indraTinySeconds(pages: 1000)
        let footer1000 = SettingsEstimateFooter.indraTinySeconds(pages: 1000)
        check("S-419 Indra Tiny uses one per-page figure and the full-batch formula (\(String(format: "%.3f", IndraTinyClient.secondsPerPage)) s/p, \(Int(est1000)) s / 1000p)",
              tablePace.map { abs($0 - IndraTinyClient.secondsPerPage) < 1e-6 } == true
                  && abs(est1000 - footer1000) < 1e-6
                  && est1000 > 1000 * IndraTinyClient.secondsPerPage * 10)
    }

    /// The host and image size of every request the injected transport answered.
    private actor ImageWire {
        struct Sent { let host: String; let size: CGSize? }
        var sent: [Sent] = []
        func note(_ request: URLRequest) {
            sent.append(Sent(host: request.url?.host ?? "", size: Self.imageSize(request.httpBody)))
        }
        func take() -> [Sent] { defer { sent = [] }; return sent }

        /// The first base64 image in a chat or Gemini request.
        static func imageSize(_ body: Data?) -> CGSize? {
            guard let body, let root = try? JSONSerialization.jsonObject(with: body) else { return nil }
            func find(_ value: Any) -> Data? {
                if let text = value as? String, text.count > 1000 {
                    let encoded = text.hasPrefix("data:") ? String(text.drop { $0 != "," }.dropFirst()) : text
                    return Data(base64Encoded: encoded)
                }
                let children: [Any] = (value as? [Any]) ?? (value as? [String: Any]).map { Array($0.values) } ?? []
                return children.lazy.compactMap { find($0) }.first
            }
            guard let data = find(root), let source = CGImageSourceCreateWithData(data as CFData, nil),
                  let image = CGImageSourceCreateImageAtIndex(source, 0, nil) else { return nil }
            return CGSize(width: image.width, height: image.height)
        }
    }

    /// Rotate & re-run's explicit turn on every reader and in Live Capture, both errors on a page two readers fail,
    /// and a black frame in Scanned PDFs (W49.proc-s434-verify: S-434 to S-437).
    private static func checkExplicitTurn(in scratch: URL, check: (String, Bool) -> Void) async throws {
        let fm = FileManager.default
        let photo = scratch.appendingPathComponent("explicit-upright.png")
        guard let png = NSBitmapImageRep(cgImage: try printedPage()).representation(using: .png, properties: [:]),
              let indraTiny = LLMProvider.appleVision.models.first(where: { $0.id == IndraTinyClient.modelID }) else {
            throw CocoaError(.fileWriteUnknown)
        }
        try png.write(to: photo)
        // 600 x 900 as photographed; 900 x 600 once turned 270 degrees clockwise.
        guard let sideways = OCRProcessor.writeUprightCopy(of: photo, degrees: 90) else { throw CocoaError(.fileWriteUnknown) }
        defer { try? fm.removeItem(at: sideways) }
        func summary(_ result: OCRResult?) -> String {
            (result?.text ?? result?.errorMessage ?? "no reading").replacingOccurrences(of: "\n", with: " / ")
        }
        func config(_ model: LLMModel, gateway: GatewayConfig? = nil, output: URL) -> SessionProcessingConfig {
            SessionProcessingConfig(
                provider: .appleVision, model: model, thinkingLevel: .low, apiKey: "",
                taggingMode: .human, rotationMode: .off, mergeDocuments: false, outputDirectory: output,
                customOCRPrompt: "", imageScale: 1, tagVocabulary: [], gateway: gateway,
                outputImageFile: false, pdfImageMB: 1, exportedImageMB: 1, textColumns: 1, localAgent: nil)
        }
        let savedTransport = NetworkSession.testTransport
        let savedKey = GatewayConfig.testKeyOverride
        let savedManaged = PageKindRouting.managedGatewayOverride
        let savedExternal = PageKindRouting.externalLocalGatewayOverride
        let savedStub = LiveCaptureProcessor._recoveryTestOCRStub
        defer {
            NetworkSession.testTransport = savedTransport
            GatewayConfig.testKeyOverride = savedKey
            PageKindRouting.managedGatewayOverride = savedManaged
            PageKindRouting.externalLocalGatewayOverride = savedExternal
            LiveCaptureProcessor._recoveryTestOCRStub = savedStub
        }
        GatewayConfig.testKeyOverride = "scratch-rotation"

        // S-434: Live Capture's Rotate & re-run hands the turn to the reader.
        LiveCaptureProcessor._recoveryTestOCRStub = nil
        let staging = scratch.appendingPathComponent("s434-staging", isDirectory: true)
        try fm.createDirectory(at: staging, withIntermediateDirectories: true)
        let session = CaptureSession()
        session._recoveryTestBeginLive(
            config: config(indraTiny, output: scratch.appendingPathComponent("s434-out", isDirectory: true)),
            stagingDir: staging)
        let live = session.liveProcessor
        func settle(_ group: String) async {
            for _ in 0..<1200 {
                if let phase = live.statuses.first(where: { $0.id == group })?.phase, phase != .ocr, phase != .tagging { return }
                try? await Task.sleep(nanoseconds: 25_000_000)
            }
        }
        _ = session.ingest(jpeg: try Data(contentsOf: sideways), groupId: "R1", seq: 1, type: .document,
                           quality: nil, year: nil, month: nil, deviceName: "TestPhone")
        live.segmentResolved(groupId: "R1")
        await settle("R1")
        let before = live.retainedText(for: "R1") ?? ""
        live.retryFailed(groupIds: ["R1"], rotation: 270)
        await settle("R1")
        let after = live.retainedText(for: "R1") ?? ""
        check("S-434 Live Capture Rotate & re-run turns the page for Indra Tiny with rotation off: "
                + "\(before.replacingOccurrences(of: "\n", with: " / ")) -> \(after.replacingOccurrences(of: "\n", with: " / "))",
              !before.contains("UNIVERSITY ARCHIVES") && after.contains("UNIVERSITY ARCHIVES"))

        // S-435: Process Files' Rotate & re-run reads at the chosen turn on Apple Vision and on a remote gateway.
        let retryOut = scratch.appendingPathComponent("s435-out", isDirectory: true)
        try fm.createDirectory(at: retryOut, withIntermediateDirectories: true)
        let vision = LLMProvider.appleVision.models[0]
        let first = await OCRProcessor.performOCRCall(
            imageURL: sideways, provider: .appleVision, model: vision, thinkingLevel: nil, apiKey: "",
            previousText: nil, previousImageURL: nil, rotationMode: .off, standardImageMB: 4, cascade: .off,
            refusalFallback: false, checksReading: false)
        let visionRun = OCRProcessor()
        visionRun.jobs = [OCRJob(sourceURL: sideways)]
        visionRun.activeRunConfig = config(vision, output: retryOut)
        let computed = PageVisionCache.shared.statistics
        _ = await visionRun.retryOne(index: 0, outputDirectory: retryOut, rotation: 270)
        let recomputed = PageVisionCache.shared.statistics
        let turned = visionRun.jobs.first?.result
        check("S-435 Rotate & re-run on Apple Vision reads the turned page, not the cached reading "
                + "(\(computed) -> \(recomputed)): \(summary(first)) -> \(summary(turned))",
              recomputed.computed > computed.computed && turned?.rotationDegrees == 270
                && turned?.text?.contains("UNIVERSITY ARCHIVES") == true)

        let wire = ImageWire()
        NetworkSession.testTransport = { request in
            await wire.note(request)
            let body = #"{"choices":[{"finish_reason":"stop","message":{"content":"[ROTATION: 0]\nSTANFORD UNIVERSITY ARCHIVES"}}]}"#
            return (Data(body.utf8), HTTPURLResponse(url: request.url!, statusCode: 200, httpVersion: "HTTP/1.1", headerFields: nil)!)
        }
        let remote = GatewayConfig(baseURL: "http://s435-remote.invalid/v1", modelID: "remote-reader", displayName: "Remote reader",
                                   inputCostPer1M: nil, outputCostPer1M: nil)
        let gatewayRun = OCRProcessor()
        gatewayRun.jobs = [OCRJob(sourceURL: sideways)]
        gatewayRun.activeRunConfig = config(vision, gateway: remote, output: retryOut)
        _ = await gatewayRun.retryOne(index: 0, outputDirectory: retryOut, rotation: 270)
        let sizes = await wire.take().map(\.size)
        check("S-435 Rotate & re-run sends a remote gateway the turned page: \(sizes)",
              sizes.count == 1 && sizes.first == CGSize(width: 900, height: 600)
                && gatewayRun.jobs.first?.result?.rotationDegrees == 270)

        // S-436: a remote gateway run whose local pick and own route both fail keeps the first failure.
        let localGW = GatewayConfig(baseURL: "http://s436-local.invalid/v1", modelID: ManagedOCRModel.qwen3VL8B.rawValue,
                                    displayName: ManagedOCRModel.qwen3VL8B.pick.displayName,
                                    inputCostPer1M: nil, outputCostPer1M: nil, localModel: true)
        PageKindRouting.managedGatewayOverride = { $0 == .qwen3VL8B ? localGW : nil }
        PageKindRouting.externalLocalGatewayOverride = { nil }
        NetworkSession.testTransport = { request in
            let isLocal = request.url?.host == "s436-local.invalid"
            let body = #"{"error":{"message":"\#(isLocal ? "local MLX worker crashed" : "remote reader refused")"}}"#
            return (Data(body.utf8), HTTPURLResponse(url: request.url!, statusCode: isLocal ? 400 : 403,
                                                     httpVersion: "HTTP/1.1", headerFields: nil)!)
        }
        var plan = PageReaderPlan()
        plan.pages[PageReaderPlan.key(photo)] = .init(
            kind: PageKind(kind: .handwritten, confidence: 0.95),
            choice: .init(provider: .appleVision, modelID: localGW.modelID, reason: .kind))
        let failed = await OCRProcessor.performOCRCall(
            imageURL: photo, provider: .appleVision, model: vision, thinkingLevel: nil, apiKey: "",
            previousText: nil, previousImageURL: nil, gatewayConfig: remote, rotationMode: .off,
            standardImageMB: 4, cascade: .off, refusalFallback: false, readers: plan, checksReading: false)
        let message = failed.errorMessage ?? "nil"
        check("S-436 a page both readers of a gateway run fail keeps the first failure (\(failed.errorCode ?? "nil")): \(message)",
              failed.text == nil && failed.errorCode == "400" && failed.pageReader?.reason == .pickFailed
                && message.contains("local MLX worker crashed") && message.contains("remote reader refused")
                && message.contains(localGW.displayName) && message.contains("Remote reader"))
        NetworkSession.testTransport = { request in
            let isLocal = request.url?.host == "s436-local.invalid"
            let body = #"{"error":{"message":"\#(isLocal ? "local MLX worker crashed" : "slow down")"}}"#
            return (Data(body.utf8), HTTPURLResponse(url: request.url!, statusCode: isLocal ? 400 : 408,
                                                     httpVersion: "HTTP/1.1", headerFields: nil)!)
        }
        let busy = await OCRProcessor.performOCRCall(
            imageURL: photo, provider: .appleVision, model: vision, thinkingLevel: nil, apiKey: "",
            previousText: nil, previousImageURL: nil, gatewayConfig: remote, rotationMode: .off,
            standardImageMB: 4, cascade: .off, refusalFallback: false, readers: plan, checksReading: false)
        check("S-436 a second reader that only timed out leaves the page to be tried again (\(busy.errorCode ?? "nil")): \(busy.errorMessage ?? "nil")",
              busy.text == nil && OCRRetryBackend.isTransient(busy)
                && busy.errorMessage?.contains("local MLX worker crashed") == true)

        // S-454: a second reader that throws is a failed second reader, not one that never ran.
        @Sendable nonisolated func localCrash(_ request: URLRequest) -> (Data, URLResponse) {
            (Data(#"{"error":{"message":"local MLX worker crashed"}}"#.utf8),
             HTTPURLResponse(url: request.url!, statusCode: 400, httpVersion: "HTTP/1.1", headerFields: nil)!)
        }
        func bothFail(_ page: URL, gateway: GatewayConfig?) async -> OCRResult {
            await OCRProcessor.performOCRCall(
                imageURL: page, provider: .appleVision, model: vision, thinkingLevel: nil, apiKey: "",
                previousText: nil, previousImageURL: nil, gatewayConfig: gateway, rotationMode: .off,
                standardImageMB: 4, cascade: .off, refusalFallback: false, readers: plan, checksReading: false)
        }
        NetworkSession.testTransport = { request in
            guard request.url?.host == "s436-local.invalid" else { throw URLError(.timedOut) }
            return localCrash(request)
        }
        let timedOut = await bothFail(photo, gateway: remote)
        check("S-454 a second reader whose request times out is named and leaves the page to be tried again (\(timedOut.errorCode ?? "nil")): \(timedOut.errorMessage ?? "nil")",
              timedOut.text == nil && OCRRetryBackend.isTransient(timedOut) && timedOut.pageReader?.reason == .pickFailed
                && timedOut.errorMessage?.contains("local MLX worker crashed") == true
                && timedOut.errorMessage?.contains("Remote reader fallback") == true)

        // The page's file goes while the first reader has it, so Apple Vision throws.
        let vanishing = scratch.appendingPathComponent("s454.jpg")
        try FileManager.default.copyItem(at: photo, to: vanishing)
        plan.pages[PageReaderPlan.key(vanishing)] = plan.pages[PageReaderPlan.key(photo)]
        NetworkSession.testTransport = { request in
            try? FileManager.default.removeItem(at: vanishing)
            return localCrash(request)
        }
        let freeRun = await bothFail(vanishing, gateway: nil)
        check("S-454 a free run's page names both readers when the built-in one throws (\(freeRun.errorCode ?? "nil")): \(freeRun.errorMessage ?? "nil")",
              freeRun.text == nil && freeRun.errorCode == "400" && freeRun.pageReader?.reason == .localFailed
                && freeRun.errorMessage?.contains("local MLX worker crashed") == true
                && freeRun.errorMessage?.contains("\(vision.displayName) fallback") == true)

        NetworkSession.testTransport = { request in
            guard request.url?.host == "s436-local.invalid" else { throw URLError(.cancelled) }
            return localCrash(request)
        }
        let stopped = await bothFail(photo, gateway: remote)
        check("S-454 a second try the run stopped is not reported as a failed reader: \(stopped.errorMessage ?? "nil")",
              stopped.text == nil && stopped.errorCode == "400" && stopped.errorMessage?.contains("fallback") == false)

        // S-437: a black frame has no ink, white writing on black has; Extract text writes no text layer to speak of.
        let blackFrame = try blackPage(writing: false)
        let whiteOnBlack = try blackPage(writing: true)
        check("S-437 a solid black frame has no ink and white writing on black has",
              !ScannedPDFReaderRoute.pageHasInk(blackFrame) && ScannedPDFReaderRoute.pageHasInk(whiteOnBlack))
        let source = scratch.appendingPathComponent("s437.pdf")
        var box = CGRect(x: 0, y: 0, width: 432, height: 288)
        guard let context = CGContext(source as CFURL, mediaBox: &box, nil) else { throw CocoaError(.fileWriteUnknown) }
        context.beginPDFPage(nil)
        context.draw(try nonLatinInkedPage(), in: box)
        context.endPDFPage()
        context.closePDF()
        let scratchDefaults = ThrowawayDefaults.make("indra-tiny-extract")
        defer { ThrowawayDefaults.discard(scratchDefaults.name) }
        let tag = ReaderChoice.indraTiny.tag
        let route = try ScannedPDFReaderRoute.resolve(tag, defaults: scratchDefaults.defaults, pagesStayOnMac: true)
        var settings = ScannedPDFSettings(readerTag: tag)
        settings.outputMode = .extractText
        let outcome = await ScannedPDFEngine.run(
            .init(source: source, destination: scratch.appendingPathComponent("s437.txt"), password: nil, settings: settings),
            control: RunControl(), reader: route.pageReader)
        check("S-437 Extract text does not mention a text layer: \(outcome.message) | \(outcome.notes)",
              outcome.status == .succeeded && outcome.notes.contains { $0.contains("no printed Latin text") }
                && !outcome.notes.contains { $0.contains("text layer") })
    }

    /// S-451: the lines a CPU pass found on a page are there, upright, when segmentation asks for them at the page's
    /// recorded turn: whichever reader read it, whether it read a turned copy, and after the page-kind pass alone.
    private static func checkCachedGeometry(in scratch: URL, check: (String, Bool) -> Void) async throws {
        guard let png = NSBitmapImageRep(cgImage: try printedPage()).representation(using: .png, properties: [:]),
              let indraTiny = LLMProvider.appleVision.models.first(where: { $0.id == IndraTinyClient.modelID }) else {
            throw CocoaError(.fileWriteUnknown)
        }
        let photo = scratch.appendingPathComponent("s451-upright.png")
        try png.write(to: photo)
        let output = scratch.appendingPathComponent("s451-sideways.jpg")
        let cache = CPUPageGeometryCache.shared
        func photograph(turned turn: Int) throws {
            guard let copy = OCRProcessor.writeUprightCopy(of: photo, degrees: turn) else { throw CocoaError(.fileWriteUnknown) }
            try? FileManager.default.removeItem(at: output)
            try FileManager.default.moveItem(at: copy, to: output)
        }
        /// The heading at the top left, wide rather than tall, and every line inside the page.
        func upright(_ geometry: CPUPageGeometry?) -> Bool {
            guard let geometry, let first = geometry.lines.first else { return false }
            let page = CGRect(x: 0, y: 0, width: 1, height: 1).insetBy(dx: -0.01, dy: -0.01)
            guard geometry.lines.allSatisfy({ page.contains($0.box) }) else { return false }
            guard first.text.contains("UNIVERSITY ARCHIVES"), first.box.minY < 0.3, first.box.minX < 0.2 else { return false }
            return first.box.width > first.box.height * 3 && geometry.pageSize.width > geometry.pageSize.height
        }
        func shown(_ geometry: CPUPageGeometry?) -> String {
            guard let geometry else { return "none" }
            let first = geometry.lines.first.map { "\($0.text) \($0.box)" } ?? "no lines"
            return "\(geometry.source.rawValue) \(geometry.pageSize) \(first)"
        }
        for (name, model) in [("Indra Tiny", indraTiny), ("Apple Vision", LLMProvider.appleVision.models[0])] {
            for photographed in [90, 180, 270] {
                try photograph(turned: photographed)
                guard let file = PageVisionCache.FileIdentity(output) else { throw CocoaError(.fileReadUnknown) }
                let turn = 360 - photographed
                for chosen in [false, true] {
                    cache.removeAll()
                    let result = await OCRProcessor.performOCRCall(
                        imageURL: output, provider: .appleVision, model: model, thinkingLevel: nil, apiKey: "",
                        previousText: nil, previousImageURL: nil, rotationMode: .agreement,
                        preparedRotation: .init(file: file, verdict: .init(correction: turn), isUserChoice: chosen),
                        standardImageMB: 4, cascade: .off, refusalFallback: false, checksReading: false)
                    let found = cache.geometry(for: output, rotation: result.rotationDegrees)
                    check("S-451 \(name) lines for a page turned \(turn)°\(chosen ? " by the user" : ""): \(shown(found))",
                          result.rotationDegrees == turn && upright(found))
                }
            }
        }
        cache.removeAll()
        _ = await VisionClient.pageKindSnapshot(imageURL: photo)
        let kind = cache.geometry(for: photo)
        check("S-451 the page-kind pass leaves its lines for segmentation: \(shown(kind))", upright(kind))

        // A box longer than 512 pages keeps the lines of the pages read first.
        cache.removeAll()
        let line = CPUPageGeometry.Line(text: "Minutes of the meeting", box: CGRect(x: 0.1, y: 0.1, width: 0.5, height: 0.02))
        let box = scratch.appendingPathComponent("s451-box", isDirectory: true)
        try FileManager.default.createDirectory(at: box, withIntermediateDirectories: true)
        let files = try (0..<700).map { n in
            let file = box.appendingPathComponent("\(n).jpg")
            try Data([UInt8(n % 251)]).write(to: file)
            return file
        }
        for file in files {
            cache.store(CPUPageGeometry(source: .indraTiny, pageSize: CGSize(width: 9, height: 6), lines: [line]), for: file)
        }
        let kept = files.filter { cache.geometry(for: $0) != nil }.count
        check("S-451 a 700-page box keeps every page's lines: \(kept)", kept == 700)
        cache.removeAll()
    }

    /// A black scanner frame, or a negative photostat's white strokes on black.
    private static func blackPage(writing: Bool) throws -> CGImage {
        guard let context = CGContext(data: nil, width: 900, height: 600, bitsPerComponent: 8, bytesPerRow: 0,
                                      space: CGColorSpaceCreateDeviceGray(),
                                      bitmapInfo: CGImageAlphaInfo.none.rawValue) else { throw CocoaError(.fileWriteUnknown) }
        context.setFillColor(gray: 0, alpha: 1)
        context.fill(CGRect(x: 0, y: 0, width: 900, height: 600))
        if writing {
            context.setFillColor(gray: 0.9, alpha: 1)
            for row in 0..<5 { context.fill(CGRect(x: 90, y: 100 + row * 85, width: 700, height: 4)) }
        }
        guard let image = context.makeImage() else { throw CocoaError(.fileWriteUnknown) }
        return image
    }

    private static func nonLatinInkedPage() throws -> CGImage {
        let width = 900, height = 600
        guard let context = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8,
                                      bytesPerRow: 0, space: CGColorSpaceCreateDeviceGray(),
                                      bitmapInfo: CGImageAlphaInfo.none.rawValue) else { throw CocoaError(.fileWriteUnknown) }
        context.setFillColor(gray: 1, alpha: 1)
        context.fill(CGRect(x: 0, y: 0, width: width, height: height))
        // Flowing cursive/handwritten ink strokes (non-printed-Latin): visible ink, no printed Latin lines.
        context.setStrokeColor(gray: 0.1, alpha: 1)
        context.setLineWidth(5)
        context.setLineCap(.round)
        context.setLineJoin(.round)
        for row in 0..<5 {
            let y = CGFloat(460 - row * 85)
            context.move(to: CGPoint(x: 90, y: y))
            for seg in 0..<6 {
                let x0 = CGFloat(90 + seg * 120)
                context.addCurve(
                    to: CGPoint(x: x0 + 120, y: y + (seg.isMultiple(of: 2) ? 14 : -14)),
                    control1: CGPoint(x: x0 + 40, y: y + 36),
                    control2: CGPoint(x: x0 + 80, y: y - 36)
                )
            }
            context.strokePath()
        }
        guard let image = context.makeImage() else { throw CocoaError(.fileWriteUnknown) }
        return image
    }

    private static func faintPencilPage() throws -> CGImage {
        let width = 1800, height = 2400
        guard let context = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8,
                                      bytesPerRow: 0, space: CGColorSpaceCreateDeviceGray(),
                                      bitmapInfo: CGImageAlphaInfo.none.rawValue) else { throw CocoaError(.fileWriteUnknown) }
        context.setFillColor(gray: 0.92, alpha: 1)
        context.fill(CGRect(x: 0, y: 0, width: width, height: height))
        // Faint thin pencil strokes (about 25% darker than aged paper, 2 px wide at 300 dpi).
        context.setStrokeColor(gray: 0.68, alpha: 1)
        context.setLineWidth(2)
        for row in 0..<18 {
            let y = CGFloat(2100 - row * 105)
            context.move(to: CGPoint(x: 180, y: y))
            for seg in 0..<10 {
                let x0 = CGFloat(180 + seg * 140)
                context.addCurve(
                    to: CGPoint(x: x0 + 140, y: y + (seg.isMultiple(of: 2) ? 10 : -10)),
                    control1: CGPoint(x: x0 + 45, y: y + 22),
                    control2: CGPoint(x: x0 + 95, y: y - 22)
                )
            }
            context.strokePath()
        }
        guard let image = context.makeImage() else { throw CocoaError(.fileWriteUnknown) }
        return image
    }

    private static func agedBlankPaperPage() throws -> CGImage {
        let width = 1200, height = 1600
        var pixels = [UInt8](repeating: 235, count: width * height)
        for y in 0..<height {
            let grad = (y * 8) / height  // gentle 8-level scanner lighting gradient across aged paper
            for x in 0..<width {
                let jitter = ((x &* 31 &+ y &* 17) & 7) - 3  // mild ±3-level paper grain
                pixels[y * width + x] = UInt8(clamping: 238 - grad + jitter)
            }
        }
        guard let provider = CGDataProvider(data: Data(pixels) as CFData),
              let image = CGImage(width: width, height: height, bitsPerComponent: 8, bitsPerPixel: 8,
                                  bytesPerRow: width, space: CGColorSpaceCreateDeviceGray(),
                                  bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.none.rawValue),
                                  provider: provider, decode: nil, shouldInterpolate: true,
                                  intent: .defaultIntent) else { throw CocoaError(.fileWriteUnknown) }
        return image
    }

    private static func printedPage() throws -> CGImage {
        let width = 900, height = 600
        guard let context = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8,
                                      bytesPerRow: 0, space: CGColorSpaceCreateDeviceGray(),
                                      bitmapInfo: CGImageAlphaInfo.none.rawValue) else { throw CocoaError(.fileWriteUnknown) }
        context.setFillColor(gray: 1, alpha: 1)
        context.fill(CGRect(x: 0, y: 0, width: width, height: height))
        let font = CTFontCreateWithName("Times New Roman" as CFString, 30, nil)
        for (index, line) in ["STANFORD UNIVERSITY ARCHIVES", "October 14, 1968",
                              "Enclosed please find the printed minutes."].enumerated() {
            let text = NSAttributedString(string: line, attributes: [
                NSAttributedString.Key(kCTFontAttributeName as String): font,
                NSAttributedString.Key(kCTForegroundColorAttributeName as String): CGColor(gray: 0, alpha: 1)
            ])
            context.textPosition = CGPoint(x: 85, y: 475 - index * 65)
            CTLineDraw(CTLineCreateWithAttributedString(text), context)
        }
        guard let image = context.makeImage() else { throw CocoaError(.fileWriteUnknown) }
        return image
    }

    private static func finish(_ results: [String]) {
        let passed = !results.contains { $0.hasPrefix("FAIL") }
        let report = (passed ? "ALL PASS\n" : "SOME FAILED\n") + results.joined(separator: "\n") + "\n"
        let output = ProcessInfo.processInfo.environment["ROTATIONRULE_TEST_OUT"].map { URL(fileURLWithPath: $0) }
            ?? FileManager.default.temporaryDirectory.appendingPathComponent("archiveprocessor-rotation-rule.txt")
        try? Data(report.utf8).write(to: output, options: .atomic)
        NSLog("%@", report)
        exit(passed ? 0 : 1)
    }
}
#endif
