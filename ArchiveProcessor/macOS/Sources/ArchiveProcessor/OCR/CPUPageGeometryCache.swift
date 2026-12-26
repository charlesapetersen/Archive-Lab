import CoreGraphics
import Foundation
import ProcessorCore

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

    /// Segmentation asks for a whole run's pages after the last is read, so the bound is on what they hold rather than
    /// on how many there are: about 60 MB of lines, some 9,000 typed pages. The oldest page goes first (S-451).
    let lineBudget: Int
    private let lock = NSLock()
    private var entries: [Key: CPUPageGeometry] = [:]
    private var order: [Key] = []
    private var heldLines = 0
    /// The turned temporary copies handed to readers, each with the page it was made from and its turn. A copy lives for
    /// one page's reading, so only the newest are kept.
    private var copies: [PageVisionCache.FileIdentity: Key] = [:]
    private var copyOrder: [PageVisionCache.FileIdentity] = []
    private static let copyLimit = 256

    init(lineBudget: Int = 400_000) {
        self.lineBudget = max(1, lineBudget)
    }

    /// Reads of `copy` are reads of `page` turned `degrees` clockwise: what is stored for the copy outlives it (S-451).
    func noteCopy(_ copy: URL, of page: URL, turned degrees: Int) {
        guard let file = PageVisionCache.FileIdentity(copy), let original = PageVisionCache.FileIdentity(page) else { return }
        lock.withLock {
            if copies.updateValue(Key(file: original, rotation: Self.normalizedRotation(degrees)), forKey: file) == nil {
                copyOrder.append(file)
            }
            while copyOrder.count > Self.copyLimit { copies.removeValue(forKey: copyOrder.removeFirst()) }
        }
    }

    /// `replacing` off keeps lines already stored for the page, for a pass that is not the page's reading.
    func store(_ geometry: CPUPageGeometry, for url: URL, rotation: Int = 0, replacing: Bool = true) {
        guard let file = PageVisionCache.FileIdentity(url) else { return }
        lock.withLock {
            let key = key(file, rotation)
            if let old = entries[key] {
                guard replacing else { return }
                heldLines -= Self.cost(old)
                order.removeAll { $0 == key }  // the newest again, so its own lines cannot push it out
            }
            order.append(key)
            entries[key] = geometry
            heldLines += Self.cost(geometry)
            var evicted = 0
            while heldLines > lineBudget, evicted < order.count - 1 {
                if let old = entries.removeValue(forKey: order[evicted]) { heldLines -= Self.cost(old) }
                evicted += 1
            }
            if evicted > 0 { order.removeFirst(evicted) }
        }
    }

    /// The page's lines as they lie once it is turned `rotation` degrees clockwise. Vision reads a sideways page as
    /// photographed, so its lines are turned here; Indra Tiny makes nothing of a page that is not upright, so its lines
    /// answer only for the turn they were read at.
    func geometry(for url: URL, rotation: Int = 0) -> CPUPageGeometry? {
        guard let file = PageVisionCache.FileIdentity(url) else { return nil }
        let (found, turn) = lock.withLock { () -> (CPUPageGeometry?, Int) in
            let wanted = key(file, rotation)
            if let exact = entries[wanted] { return (exact, 0) }
            let photographed = entries[Key(file: wanted.file, rotation: 0)]
            return (photographed?.source == .appleVision ? photographed : nil, wanted.rotation)
        }
        return found?.turned(clockwise: turn)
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
            heldLines = 0
            copies.removeAll()
            copyOrder.removeAll()
        }
    }

    /// Call with the lock held.
    private func key(_ file: PageVisionCache.FileIdentity, _ rotation: Int) -> Key {
        guard let source = copies[file] else { return Key(file: file, rotation: Self.normalizedRotation(rotation)) }
        return Key(file: source.file, rotation: Self.normalizedRotation(source.rotation + rotation))
    }

    private static func cost(_ geometry: CPUPageGeometry) -> Int { max(1, geometry.lines.count) }

    private static func normalizedRotation(_ degrees: Int) -> Int {
        ((degrees % 360) + 360) % 360
    }
}

extension CPUPageGeometry {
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
}
