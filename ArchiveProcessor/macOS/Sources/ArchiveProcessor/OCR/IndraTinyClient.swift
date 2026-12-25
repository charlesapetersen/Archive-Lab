import Foundation
import ProcessorCore

/// W52.proc-local-indra-tiny-baseline — bundled Datalab Indra Tiny (`datalab-to/indra-tiny`, Apache-2.0)
/// as a zero-download, completely offline printed-Latin page reader running on CPU via Core ML.
///
/// Benchmarked with shipped Swift Core ML (`IndraTinyOCR`, Accelerate deskew + `gutterCuts` + `tidyLines`) on
/// Owner 96 (78.43% overall NES, 81.45% printed vs Vision 27.2's 80.75%, 90.24% typewritten, 45.89% mixed,
/// 40.28% handwritten — printed Latin only), public L8 early print (75.80% strict NES vs Vision's 72.8%),
/// public L9 whole-page newspapers (35.58% NES / 91.04% Word F1), and 0/24 blank-page false positives.
/// Runs in ~0.15–0.19 s/page on books/typed pages (~1.16 s/page on dense whole-page newspapers) with
/// 473.4 MB peak footprint (safe on 8 GB Macs). See `segbench-results/indra-tiny-baseline-20261221.{md,json}`.
struct IndraTinyClient: Sendable {
    static let modelID = "indra-tiny"
    static let noTextCode = "indra_no_text"
    // Measured median per-page reading time from the bundled route table (`indra-tiny-baseline-20261221.json`).
    // Single source of truth shared by the Advisor, Settings footer, and Process Files (S-419).
    static let secondsPerPage: Double =
        SettingsRouteTable.bundled?.stage("reading")?.route(modelID)?.secondsPerUnit ?? 0.149
    static let workerCount = 1
    static let checkingMessage = "Checking the bundled Indra Tiny reader…"

    /// Start the shared load off the main actor, whichever screen or run asks for it first.
    private static let engineLoad = Task.detached(priority: .userInitiated) { IndraTinyOCR.sharedResult }

    /// Why bundled Indra Tiny cannot run in this build, preserving the underlying load error; nil when ready.
    static func unavailableReason() async -> String? {
        switch await engineLoad.value {
        case .success: return nil
        case .failure(let error):
            return "Bundled Indra Tiny OCR models could not be loaded: \(error.localizedDescription)"
        }
    }

    func ocr(imageURL: URL) async throws -> OCRResult {
        let engine: IndraTinyOCR
        switch await Self.engineLoad.value {
        case .success(let loaded):
            engine = loaded
        case .failure(let error):
            return OCRResult(
                text: nil,
                classification: nil,
                errorMessage: "Bundled Indra Tiny OCR models could not be loaded: \(error.localizedDescription)",
                errorCode: "indra_unavailable"
            )
        }
        do {
            let page = try await engine.recognize(imageURL: imageURL)
            if !page.lines.isEmpty {
                CPUPageGeometryCache.shared.store(.from(page), for: imageURL, rotation: 0)
            }
            let trimmed = page.text.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !trimmed.isEmpty else {
                return OCRResult(
                    text: nil,
                    classification: nil,
                    errorMessage: "Indra Tiny found no readable printed Latin text on this page.",
                    errorCode: Self.noTextCode
                )
            }
            return OCRResult(text: trimmed, classification: nil, errorMessage: nil, errorCode: nil)
        } catch is CancellationError {
            throw CancellationError()
        } catch let error as CocoaError where error.code == .fileReadCorruptFile {
            throw OCRError.imageLoadFailed
        } catch {
            return OCRResult(
                text: nil,
                classification: nil,
                errorMessage: "Indra Tiny could not read this page: \(error.localizedDescription)",
                errorCode: "indra_failed"
            )
        }
    }
}
