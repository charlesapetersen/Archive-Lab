import CoreGraphics
import Foundation
import ProcessorCore
import VisionOCRKit

/// W52.proc-local-cpu-shadow-evidence — Bounded in-memory cache of fast CPU line/layout/reading-order geometry
/// populated by `IndraTinyClient` and `VisionClient`, keyed by `PageVisionCache.FileIdentity` + clockwise rotation.
///
/// Consumed as shadow evidence by `WindowSegmenter` and as cached line geometry by `PrintedNoteLinks` /
/// `PDFNoteLinkWriter` so downstream stages reuse already-computed CPU passes without duplicate OCR.
final class CPUPageGeometryCache: @unchecked Sendable {
    static let shared = CPUPageGeometryCache()

    private struct Key: Hashable, Sendable {
        let file: PageVisionCache.FileIdentity
        let rotation: Int
    }

    let capacity: Int
    private let lock = NSLock()
    private var entries: [Key: CPUPageGeometry] = [:]
    private var order: [Key] = []

    init(capacity: Int = 512) {
        self.capacity = max(1, capacity)
    }

    func store(_ geometry: CPUPageGeometry, for url: URL, rotation: Int = 0) {
        guard let file = PageVisionCache.FileIdentity(url) else { return }
        let key = Key(file: file, rotation: Self.normalizedRotation(rotation))
        lock.withLock {
            if entries[key] == nil {
                order.append(key)
            }
            entries[key] = geometry
            while order.count > capacity {
                let evicted = order.removeFirst()
                entries.removeValue(forKey: evicted)
            }
        }
    }

    func geometry(for url: URL, rotation: Int = 0) -> CPUPageGeometry? {
        guard let file = PageVisionCache.FileIdentity(url) else { return nil }
        let key = Key(file: file, rotation: Self.normalizedRotation(rotation))
        return lock.withLock { entries[key] }
    }

    func noteLines(for url: URL, rotation: Int = 0) -> [PrintedNoteLinks.Line]? {
        guard let geom = geometry(for: url, rotation: rotation) else { return nil }
        let lines = geom.printedNoteLines
        return lines.isEmpty ? nil : lines
    }

    func removeAll() {
        lock.withLock {
            entries.removeAll()
            order.removeAll()
        }
    }

    private static func normalizedRotation(_ degrees: Int) -> Int {
        ((degrees % 360) + 360) % 360
    }
}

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

    /// Converts a `PageVisionSnapshot` (normalized bottom-left Vision coordinates) into normalized top-left `CPUPageGeometry`.
    static func from(_ snapshot: PageVisionSnapshot) -> CPUPageGeometry {
        let lines = snapshot.lines.compactMap { ln -> Line? in
            let trimmed = ln.text.trimmingCharacters(in: .whitespacesAndNewlines)
            let b = ln.boundingBox
            guard !trimmed.isEmpty, b.width > 0, b.height > 0 else { return nil }
            let topLeft = CGRect(x: b.minX, y: 1.0 - b.maxY, width: b.width, height: b.height)
            return Line(text: trimmed, box: topLeft, confidence: ln.confidence)
        }.sorted { a, b in
            a.box.minY != b.box.minY ? a.box.minY < b.box.minY : a.box.minX < b.box.minX
        }
        return CPUPageGeometry(
            source: .appleVision,
            pageSize: CGSize(width: snapshot.width, height: snapshot.height),
            lines: lines
        )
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
