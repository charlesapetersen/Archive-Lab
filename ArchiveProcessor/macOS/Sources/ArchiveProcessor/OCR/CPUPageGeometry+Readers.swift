import CoreGraphics
import Foundation
import ProcessorCore
import VisionOCRKit

// The adapters whose readers need more than Apple Vision, apart from `CPUPageGeometryCache` so the headless harnesses
// that compile `VisionClient` alone (`scripts/vision-client-sources.sh`) need neither Core ML nor VisionOCRKit (S-450).
extension CPUPageGeometry {
    /// Converts a bundled `IndraTinyPage` (pixel coordinates, top-left origin) into normalized `CPUPageGeometry`.
    static func from(_ page: IndraTinyPage) -> CPUPageGeometry {
        let w = max(1.0, page.pageSize.width)
        let h = max(1.0, page.pageSize.height)
        let lines = page.lines.compactMap { ln -> Line? in
            let trimmed = ln.text.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !trimmed.isEmpty, ln.box.width > 0, ln.box.height > 0 else { return nil }
            let norm = CGRect(
                x: max(0, min(1, ln.box.minX / w)),
                y: max(0, min(1, ln.box.minY / h)),
                width: max(0, min(1, ln.box.width / w)),
                height: max(0, min(1, ln.box.height / h))
            )
            guard norm.width > 0, norm.height > 0 else { return nil }
            return Line(text: trimmed, box: norm, confidence: ln.confidence)
        }
        return CPUPageGeometry(source: .indraTiny, pageSize: page.pageSize, lines: lines)
    }

    /// Converts `TextLayer.Lines` (already normalized top-left coordinates) into `CPUPageGeometry`.
    static func from(_ textLayer: TextLayer.Lines, pageSize: CGSize = CGSize(width: 1, height: 1)) -> CPUPageGeometry {
        let lines = textLayer.lines.compactMap { ln -> Line? in
            let trimmed = ln.text.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !trimmed.isEmpty, ln.box.width > 0, ln.box.height > 0 else { return nil }
            return Line(text: trimmed, box: ln.box, confidence: 1.0)
        }
        return CPUPageGeometry(source: .textLayer, pageSize: pageSize, lines: lines)
    }
}
