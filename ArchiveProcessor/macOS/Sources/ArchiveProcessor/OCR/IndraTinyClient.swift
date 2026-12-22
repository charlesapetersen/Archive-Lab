import Foundation

/// W52.proc-local-indra-tiny-baseline — bundled Datalab Indra Tiny (`datalab-to/indra-tiny`, Apache-2.0)
/// as a zero-download, completely offline printed-Latin page reader running on CPU via Core ML.
///
/// Benchmarked on the owner panel (82.16% NES on printed vs Vision 27.2's 80.75%; 90.83% on typewritten;
/// 39.80% on handwriting — printed Latin only), public L8 early print (77.03% NES vs Vision's 72.8%),
/// and 0/24 blank-page false positives. Runs in ~30–190 ms/page with ~475 MB peak footprint (safe on 8 GB Macs).
struct IndraTinyClient: Sendable {
    static let modelID = "indra-tiny"

    /// Whether the bundled Core ML models and vocabulary loaded cleanly from `Bundle.main`.
    static var isAvailable: Bool { unavailableReason == nil }

    /// Why bundled Indra Tiny cannot run in this build, preserving the underlying load error; nil when ready.
    static var unavailableReason: String? {
        switch IndraTinyOCR.sharedResult {
        case .success: return nil
        case .failure(let error):
            return "Bundled Indra Tiny OCR models could not be loaded: \(error.localizedDescription)"
        }
    }

    func ocr(imageURL: URL) async throws -> OCRResult {
        let engine: IndraTinyOCR
        switch IndraTinyOCR.sharedResult {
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
            let trimmed = page.text.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !trimmed.isEmpty else {
                return OCRResult(
                    text: nil,
                    classification: nil,
                    errorMessage: "Indra Tiny found no readable printed Latin text on this page.",
                    errorCode: "indra_no_text"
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
