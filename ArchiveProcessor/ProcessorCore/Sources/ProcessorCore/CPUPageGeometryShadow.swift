import CoreGraphics
import Foundation

/// W52.proc-local-cpu-shadow-evidence — Cached fast CPU line/layout/reading-order geometry supplied as shadow
/// evidence ahead of VLM segmentation and printed-note linking.
///
/// Pure value types with zero file writes, network calls, or AppKit dependencies. Populated from whichever fast CPU
/// pass already ran (`IndraTinyPage`, `PageVisionSnapshot`, `TextLayer.Lines`, or plain OCR text fallback).
public struct CPUPageGeometry: Equatable, Sendable, Codable {
    public enum Source: String, Equatable, Sendable, Codable {
        case indraTiny
        case appleVision
        case textLayer
        case plainText
    }

    /// One recognized text line in normalized top-left reading-order coordinates (`[0, 1] x [0, 1]`).
    public struct Line: Equatable, Sendable, Codable {
        public let text: String
        public let box: CGRect
        public let confidence: Float

        public init(text: String, box: CGRect, confidence: Float = 1.0) {
            self.text = text
            self.box = box
            self.confidence = confidence
        }
    }

    public let source: Source
    public let pageSize: CGSize
    public let lines: [Line]

    public init(source: Source, pageSize: CGSize, lines: [Line]) {
        self.source = source
        self.pageSize = pageSize
        self.lines = lines
    }

    /// Synthesizes reading-order line geometry from plain OCR text when no bounding-box pass is cached.
    /// Lines are distributed uniformly in vertical reading order so top/bottom folio and running-header
    /// extractors operate identically on text-only inputs.
    public init(plainText: String) {
        let raw = plainText
            .split(whereSeparator: \.isNewline)
            .map { $0.trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { !$0.isEmpty }
        self.source = .plainText
        self.pageSize = CGSize(width: 1, height: 1)
        guard !raw.isEmpty else {
            self.lines = []
            return
        }
        let step = 1.0 / CGFloat(raw.count)
        self.lines = raw.enumerated().map { idx, text in
            Line(
                text: text,
                box: CGRect(x: 0.05, y: CGFloat(idx) * step, width: 0.90, height: max(0.01, step * 0.8)),
                confidence: 1.0
            )
        }
    }

    public var isBlank: Bool { lines.isEmpty }

    /// The same lines on the page turned a multiple of 90 degrees clockwise, top line first.
    public func turned(clockwise degrees: Int) -> CPUPageGeometry {
        let quarters = ((degrees / 90) % 4 + 4) % 4
        guard quarters != 0 else { return self }
        var turnedLines = lines.map { line in
            Line(text: line.text, box: Self.turned(line.box, quarters: quarters), confidence: line.confidence)
        }
        turnedLines.sort { a, b in
            a.box.minY != b.box.minY ? a.box.minY < b.box.minY : a.box.minX < b.box.minX
        }
        return CPUPageGeometry(
            source: source,
            pageSize: quarters == 2 ? pageSize : CGSize(width: pageSize.height, height: pageSize.width),
            lines: turnedLines
        )
    }

    private static func turned(_ box: CGRect, quarters: Int) -> CGRect {
        switch quarters {
        case 1: CGRect(x: 1 - box.maxY, y: box.minX, width: box.height, height: box.width)
        case 2: CGRect(x: 1 - box.maxX, y: 1 - box.maxY, width: box.width, height: box.height)
        default: CGRect(x: box.minY, y: 1 - box.maxX, width: box.height, height: box.width)
        }
    }

    /// Converts positive-area non-empty lines into `PrintedNoteLinks.Line`s in reading order so
    /// `PrintedNoteLinks` can reuse cached Indra Tiny or Vision CPU geometry without a duplicate OCR pass.
    public var printedNoteLines: [PrintedNoteLinks.Line] {
        lines.compactMap { ln -> PrintedNoteLinks.Line? in
            let trimmed = ln.text.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !trimmed.isEmpty, ln.box.width > 0, ln.box.height > 0 else { return nil }
            return PrintedNoteLinks.Line(text: trimmed, box: ln.box)
        }.sorted { a, b in
            a.box.minY != b.box.minY ? a.box.minY < b.box.minY : a.box.minX < b.box.minX
        }
    }

    public var isSingleColumn: Bool {
        PrintedNoteLinks.Page(
            index: 0,
            lines: printedNoteLines,
            markers: [],
            raisedLabels: [],
            toPDF: .identity
        ).isSingleColumn
    }

    /// Returns whether any cached CPU line overlaps `rect` (normalized top-left coordinates) within `padding`.
    public func hasLineIntersecting(_ rect: CGRect, padding: CGFloat = 0.005) -> Bool {
        let padded = rect.insetBy(dx: -padding, dy: -padding)
        return lines.contains { ln in
            ln.box.width > 0 && ln.box.height > 0 && ln.box.intersects(padded)
        }
    }

    /// Margin-zone printed page numbers `(isTop, number)` extracted from the top-2 / bottom-2 lines
    /// (and, when real geometry is present, constrained to top `y < 0.16` or bottom `maxY > 0.84`).
    public var marginFolios: [(isTop: Bool, number: Int)] {
        guard !lines.isEmpty else { return [] }
        let n = lines.count
        var indices = Set<Int>()
        for i in 0..<min(2, n) { indices.insert(i) }
        for i in max(0, n - 2)..<n { indices.insert(i) }

        var out: [(isTop: Bool, number: Int)] = []
        for idx in indices.sorted() {
            let line = lines[idx]
            let isTop = idx < 2 && (source == .plainText || line.box.minY < 0.16)
            let isBottom = idx >= max(0, n - 2) && (source == .plainText || line.box.maxY > 0.84)
            guard isTop || isBottom else { continue }
            let trimmed = line.text.trimmingCharacters(in: .whitespacesAndNewlines)
            if let num = Self.parseIsolatedFolio(trimmed) {
                out.append((isTop: isTop, number: num))
            } else if isTop, let num = Self.parseHeaderFolio(trimmed) {
                out.append((isTop: true, number: num))
            }
        }
        return out
    }

    /// Normalized top running header (digits and punctuation removed, lowercase, >= 8 letters).
    public var runningHeader: String? {
        guard let first = lines.first else { return nil }
        if source != .plainText, first.box.minY >= 0.16 { return nil }
        let normalized = Self.normalizeHeader(first.text)
        return normalized.count >= 8 ? normalized : nil
    }

    /// Substantial body lines (`>= 15` trimmed characters), skipping top/bottom margin furniture when
    /// line geometry is available, used for mid-sentence continuation checks.
    private var bodyLines: [String] {
        let filtered: [Line]
        if source == .plainText {
            filtered = lines
        } else {
            let interior = lines.filter { $0.box.minY >= 0.08 && $0.box.maxY <= 0.92 }
            filtered = interior.count >= 3 ? interior : lines
        }
        return filtered
            .map { $0.text.trimmingCharacters(in: .whitespacesAndNewlines) }
            .filter { $0.count >= 15 }
    }

    public var firstBodyLine: String? {
        let body = bodyLines
        return body.count >= 3 ? body.first : nil
    }

    public var lastBodyLine: String? {
        let body = bodyLines
        return body.count >= 3 ? body.last : nil
    }

    private static func parseIsolatedFolio(_ text: String) -> Int? {
        // Isolated Arabic numeral with optional surrounding dashes: "42", "- 42 -", "—42—"
        let stripped = text
            .trimmingCharacters(in: CharacterSet(charactersIn: "-–— \t"))
        if !stripped.isEmpty, stripped.allSatisfy(\.isASCII), stripped.allSatisfy(\.isNumber),
           stripped.count <= 4, let n = Int(stripped), (1...2000).contains(n) {
            return n
        }
        // "Page 42" / "p. 42" / "p 42"
        let lower = text.lowercased()
        for prefix in ["page ", "p. ", "p "] where lower.hasPrefix(prefix) {
            let rest = lower.dropFirst(prefix.count).trimmingCharacters(in: .whitespaces)
            if !rest.isEmpty, rest.allSatisfy(\.isASCII), rest.allSatisfy(\.isNumber),
               rest.count <= 4, let n = Int(rest), (1...2000).contains(n) {
                return n
            }
        }
        return nil
    }

    private static func parseHeaderFolio(_ text: String) -> Int? {
        // Running header with multi-space separated leading or trailing folio: "42  TITLE" or "TITLE  42"
        let parts = text.components(separatedBy: "  ").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
        guard parts.count >= 2 else { return nil }
        if let first = parts.first, first.allSatisfy(\.isASCII), first.allSatisfy(\.isNumber),
           first.count <= 4, let n = Int(first), (1...2000).contains(n),
           parts.dropFirst().joined(separator: " ").count >= 4 {
            return n
        }
        if let last = parts.last, last.allSatisfy(\.isASCII), last.allSatisfy(\.isNumber),
           last.count <= 4, let n = Int(last), (1...2000).contains(n),
           parts.dropLast().joined(separator: " ").count >= 4 {
            return n
        }
        return nil
    }

    private static func normalizeHeader(_ text: String) -> String {
        var words: [String] = []
        var current = ""
        for scalar in text.lowercased().unicodeScalars {
            if CharacterSet.lowercaseLetters.contains(scalar) {
                current.unicodeScalars.append(scalar)
            } else if !current.isEmpty {
                words.append(current)
                current.removeAll(keepingCapacity: true)
            }
        }
        if !current.isEmpty { words.append(current) }
        return words.joined(separator: " ")
    }
}

/// W52.proc-local-cpu-shadow-evidence — Per-gap CPU continuation shadow evidence and dynamic redundant-window
/// deferral for `WindowSegmenter`.
public enum SegmentationShadowEvidence {
    public struct GapEvidence: Equatable, Sendable, Codable {
        public let gap: Int
        public let fixed: Bool
        public let consecutiveFolio: Bool
        public let matchingRunningHeader: Bool
        public let midSentenceContinuation: Bool

        public init(
            gap: Int,
            fixed: Bool,
            consecutiveFolio: Bool,
            matchingRunningHeader: Bool,
            midSentenceContinuation: Bool
        ) {
            self.gap = gap
            self.fixed = fixed
            self.consecutiveFolio = consecutiveFolio
            self.matchingRunningHeader = matchingRunningHeader
            self.midSentenceContinuation = midSentenceContinuation
        }

        public var supportsContinuation: Bool {
            consecutiveFolio || matchingRunningHeader || midSentenceContinuation
        }

        public var canDeferRedundantWindow: Bool {
            fixed || supportsContinuation
        }
    }

    public struct WindowSchedule: Equatable, Sendable {
        public let primary: [Range<Int>]
        public let deferred: [Range<Int>]
        public let skippedFixed: [Range<Int>]
        public let gapEvidence: [GapEvidence]

        public init(
            primary: [Range<Int>],
            deferred: [Range<Int>],
            skippedFixed: [Range<Int>],
            gapEvidence: [GapEvidence]
        ) {
            self.primary = primary
            self.deferred = deferred
            self.skippedFixed = skippedFixed
            self.gapEvidence = gapEvidence
        }
    }

    public struct Telemetry: Equatable, Sendable, Codable {
        public let totalWindows: Int
        public let skippedFixedWindows: Int
        public let deferredWindows: Int
        public let promotedWindows: Int
        public let skippedShadowWindows: Int

        public init(
            totalWindows: Int,
            skippedFixedWindows: Int,
            deferredWindows: Int,
            promotedWindows: Int,
            skippedShadowWindows: Int
        ) {
            self.totalWindows = totalWindows
            self.skippedFixedWindows = skippedFixedWindows
            self.deferredWindows = deferredWindows
            self.promotedWindows = promotedWindows
            self.skippedShadowWindows = skippedShadowWindows
        }

        public var windowsSaved: Int { skippedFixedWindows + skippedShadowWindows }
    }

    private static let terminalPunctuation: Set<Character> = Set(".!?:;\"'”’)]")
    private static let continuationPunctuation: Set<Character> = Set(",-–—")

    public static func gapEvidence(pages: [CPUPageGeometry], fixedGaps: [Bool]) -> [GapEvidence] {
        guard pages.count >= 2 else { return [] }
        let gapCount = pages.count - 1
        return (0..<gapCount).map { i in
            let isFixed = i < fixedGaps.count ? fixedGaps[i] : false
            if isFixed {
                return GapEvidence(
                    gap: i,
                    fixed: true,
                    consecutiveFolio: false,
                    matchingRunningHeader: false,
                    midSentenceContinuation: false
                )
            }
            let left = pages[i]
            let right = pages[i + 1]

            let leftFolios = left.marginFolios
            let rightFolios = right.marginFolios
            let consecFolio = leftFolios.contains { lf in
                rightFolios.contains { rf in lf.isTop == rf.isTop && rf.number == lf.number + 1 }
            }

            let sameHeader: Bool
            if let lh = left.runningHeader, let rh = right.runningHeader, lh == rh {
                sameHeader = true
            } else {
                sameHeader = false
            }

            let midSentence: Bool
            if let lastA = left.lastBodyLine, let firstB = right.firstBodyLine,
               let endChar = lastA.last, let startChar = firstB.first {
                let endsOpen = !terminalPunctuation.contains(endChar)
                    && (endChar.isLetter || continuationPunctuation.contains(endChar))
                midSentence = endsOpen && startChar.isLowercase
            } else {
                midSentence = false
            }

            return GapEvidence(
                gap: i,
                fixed: false,
                consecutiveFolio: consecFolio,
                matchingRunningHeader: sameHeader,
                midSentenceContinuation: midSentence
            )
        }
    }

    /// Partition `windows` into:
    /// - `skippedFixed`: windows where every gap is beside a confirmed box/folder label (never need VLM).
    /// - `deferred`: redundant overlapping windows where every gap is still covered by >=1 `primary` window
    ///   AND every non-fixed gap has CPU continuation shadow evidence.
    /// - `primary`: all remaining windows.
    public static func planWindows(windows: [Range<Int>], evidence: [GapEvidence]) -> WindowSchedule {
        var skippedFixed: [Range<Int>] = []
        var active: [Range<Int>] = []
        for w in windows {
            let gaps = w.lowerBound..<(w.upperBound - 1)
            let allFixed = !gaps.isEmpty && gaps.allSatisfy { $0 < evidence.count && evidence[$0].fixed }
            if allFixed {
                skippedFixed.append(w)
            } else {
                active.append(w)
            }
        }

        var primary = active
        var deferred: [Range<Int>] = []
        for w in active {
            let gaps = Array(w.lowerBound..<(w.upperBound - 1))
            guard !gaps.isEmpty, gaps.allSatisfy({ $0 < evidence.count && evidence[$0].canDeferRedundantWindow }) else {
                continue
            }
            let nonFixedGaps = gaps.filter { !evidence[$0].fixed }
            let stillCovered = nonFixedGaps.allSatisfy { g in
                primary.contains { other in other != w && other.lowerBound <= g && g < other.upperBound - 1 }
            }
            if stillCovered {
                primary.removeAll { $0 == w }
                deferred.append(w)
            }
        }

        return WindowSchedule(primary: primary, deferred: deferred, skippedFixed: skippedFixed, gapEvidence: evidence)
    }

    /// Safety gate: promote any deferred window whose non-fixed gaps lack a unanimous high-confidence
    /// `.continue` (`> confidenceLevel`) vote from the primary wave (including when a primary window failed
    /// or voted `.new`).
    public static func windowsToPromote(
        deferred: [Range<Int>],
        evidence: [GapEvidence],
        primaryVotes: (Int) -> [(isNew: Bool, confidence: Double)],
        confidenceLevel: Double
    ) -> [Range<Int>] {
        deferred.filter { w in
            for g in w.lowerBound..<(w.upperBound - 1) {
                guard g < evidence.count, !evidence[g].fixed else { continue }
                let votes = primaryVotes(g)
                if votes.isEmpty || votes.contains(where: { $0.isNew || $0.confidence <= confidenceLevel }) {
                    return true
                }
            }
            return false
        }
    }
}

/// W52.proc-local-cpu-shadow-evidence — Target-gated page routing + empty-tile CPU line-box pruning ahead of
/// the VLM printed-note marker pass.
public enum PrintedNoteLinkShadowRouter {
    public struct Tile: Equatable, Sendable {
        public let id: Int
        public let ownerBox: CGRect

        public init(id: Int, ownerBox: CGRect) {
            self.id = id
            self.ownerBox = ownerBox
        }
    }

    public struct PagePlan: Equatable, Sendable {
        public let pageIndex: Int
        public let unlinkedLabels: Set<PrintedNoteLinks.Label>
        public let keptTileIDs: [Int]
        public let skippedEmptyTileIDs: [Int]

        public init(
            pageIndex: Int,
            unlinkedLabels: Set<PrintedNoteLinks.Label>,
            keptTileIDs: [Int],
            skippedEmptyTileIDs: [Int]
        ) {
            self.pageIndex = pageIndex
            self.unlinkedLabels = unlinkedLabels
            self.keptTileIDs = keptTileIDs
            self.skippedEmptyTileIDs = skippedEmptyTileIDs
        }
    }

    public struct BookPlan: Equatable, Sendable {
        public let totalPages: Int
        public let targetPages: Int
        public let skippedBlankTargetPages: Int
        public let routedPages: [PagePlan]

        public init(
            totalPages: Int,
            targetPages: Int,
            skippedBlankTargetPages: Int,
            routedPages: [PagePlan]
        ) {
            self.totalPages = totalPages
            self.targetPages = targetPages
            self.skippedBlankTargetPages = skippedBlankTargetPages
            self.routedPages = routedPages
        }

        public var keptTiles: Int { routedPages.reduce(0) { $0 + $1.keptTileIDs.count } }
        public var skippedEmptyTiles: Int { routedPages.reduce(0) { $0 + $1.skippedEmptyTileIDs.count } }
    }

    public static func plan(
        pages: [PrintedNoteLinks.Page],
        unread: Set<Int> = [],
        tilesByPage: [Int: [Tile]] = [:],
        tilePadding: CGFloat = 0.005
    ) -> BookPlan {
        let targets = PrintedNoteLinks.unlinkedTargets(in: pages, unread: unread)
        let byIndex = Dictionary(pages.map { ($0.index, $0) }, uniquingKeysWith: { first, _ in first })
        var skippedBlank = 0
        var routed: [PagePlan] = []

        for pageIndex in targets.keys.sorted() {
            guard let page = byIndex[pageIndex], !page.lines.isEmpty else {
                skippedBlank += 1
                continue
            }
            let tiles = tilesByPage[pageIndex] ?? []
            var kept: [Int] = []
            var skipped: [Int] = []
            for tile in tiles {
                let padded = tile.ownerBox.insetBy(dx: -tilePadding, dy: -tilePadding)
                let overlaps = page.lines.contains { ln in
                    ln.box.width > 0 && ln.box.height > 0 && ln.box.intersects(padded)
                }
                if overlaps {
                    kept.append(tile.id)
                } else {
                    skipped.append(tile.id)
                }
            }
            routed.append(
                PagePlan(
                    pageIndex: pageIndex,
                    unlinkedLabels: targets[pageIndex] ?? [],
                    keptTileIDs: kept,
                    skippedEmptyTileIDs: skipped
                )
            )
        }

        return BookPlan(
            totalPages: pages.count,
            targetPages: targets.count,
            skippedBlankTargetPages: skippedBlank,
            routedPages: routed
        )
    }
}
