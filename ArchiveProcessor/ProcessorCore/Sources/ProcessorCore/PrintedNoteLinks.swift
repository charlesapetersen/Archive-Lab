import CoreGraphics
import Foundation

/// Local evidence for printed note references. Rectangles are normalized in reading orientation, with a top-left origin.
public enum PrintedNoteLinks {
    public struct Label: Hashable, Sendable {
        public let value: String

        public init?(_ text: Substring) {
            let s = String(text).precomposedStringWithCompatibilityMapping
            if let n = Int(s), (1...999).contains(n), String(n) == s {
                value = s
            } else if ["*", "†", "‡", "§"].contains(s) {
                value = s
            } else {
                return nil
            }
        }

        public var number: Int? { Int(value) }
    }

    public struct Site: Equatable, Sendable {
        public let label: Label
        public let box: CGRect

        public init(label: Label, box: CGRect) {
            self.label = label
            self.box = box
        }
    }

    public struct Line: Equatable, Sendable {
        public let text: String
        public let box: CGRect

        public init(text: String, box: CGRect) {
            self.text = text
            self.box = box
        }
    }

    public struct Page: Equatable, Sendable {
        public let index: Int
        public let lines: [Line]
        public let markers: [Site]
        public let raisedLabels: [Site]
        public let toPDF: CGAffineTransform
        public var rules: [CGFloat]
        /// Original scan position when replaying a sparse sample of a book.
        public let scanSlot: Int?

        public init(index: Int, lines: [Line], markers: [Site], raisedLabels: [Site],
                    toPDF: CGAffineTransform, rules: [CGFloat] = [], scanSlot: Int? = nil) {
            self.index = index
            self.lines = lines
            self.markers = markers
            self.raisedLabels = raisedLabels
            self.toPDF = toPDF
            self.rules = rules
            self.scanSlot = scanSlot
        }

        public var isSingleColumn: Bool {
            // Two independently numbered columns cannot safely share a reading order.
            var splitRows = 0
            for (i, line) in lines.enumerated() where line.box.width >= 0.18 {
                for next in lines.dropFirst(i + 1) {
                    if next.box.minY > line.box.midY { break }
                    let gap = max(line.box.minX - next.box.maxX, next.box.minX - line.box.maxX)
                    if next.box.width >= 0.18, gap >= 0.035 {
                        splitRows += 1
                        if splitRows == 3 { return false }
                        break
                    }
                }
            }
            // Academic 2-column layouts and 2-column Notes sections often have narrow gutters (0.012-0.035).
            // A table's cells or a line OCR broke in two can sit as close, so these need more rows and one
            // shared gutter near the middle of the page.
            var narrowGutters: [CGFloat] = []
            for (i, line) in lines.enumerated() where line.box.width >= 0.16 {
                for next in lines.dropFirst(i + 1) {
                    if next.box.minY > line.box.midY { break }
                    let (left, right) = line.box.minX < next.box.minX ? (line.box, next.box) : (next.box, line.box)
                    let middle = (left.maxX + right.minX) / 2
                    if next.box.width >= 0.16, (0.012..<0.035).contains(right.minX - left.maxX),
                       (0.36...0.64).contains(middle) {
                        narrowGutters.append(middle)
                        if narrowGutters.filter({ abs($0 - middle) <= 0.03 }).count == 5 { return false }
                        break
                    }
                }
            }
            return true
        }
    }

    public struct Link: Equatable, Sendable {
        public let source: Int
        public let marker: CGRect
        public let target: Int
        public let note: CGRect

        public init(source: Int, marker: CGRect, target: Int, note: CGRect) {
            self.source = source
            self.marker = marker
            self.target = target
            self.note = note
        }
    }

    public static func eligible(pageKind: PageKindName?) -> Bool {
        // W49.note-link-processing-cost: skip handwritten pages (no printed footnote/endnote links).
        pageKind != .handwritten
    }

    public static func find(in pages: [Page], unread: Set<Int> = []) -> [Link] {
        let ordered = pages.sorted { $0.index < $1.index }
        let notes = bookNotes(in: ordered, unread: unread)
        return links(in: ordered, notes: notes)
    }

    private static func links(in ordered: [Page], notes: Endnotes?) -> [Link] {
        let local = footnoteBody(ordered, notes).flatMap { page in
            footnotes(in: page).compactMap { marker, note -> Link? in
                guard notes?.labelsByBodyPage[page.index]?.contains(marker.label) != true else { return nil }
                return link(marker, page, note, page)
            }
        }
        return local + (notes?.links ?? [])
    }

    /// W52.proc-note-link-def-and-router: the note numbers each page's parsed note definitions leave unlinked,
    /// for a marker pass (the optional local model) that should only look where a definition is waiting.
    /// A footnote page offers the note starts it parsed; an endnote section offers each of its unlinked numbers
    /// to the body pages between the links on either side of that number. A page with no parsed definition
    /// offers nothing, so a book without notes is never sent to the marker pass. A page whose footnote block has
    /// note starts but no readable label is offered with an empty set.
    public static func unlinkedTargets(in pages: [Page], unread: Set<Int> = []) -> [Int: Set<Label>] {
        let ordered = pages.sorted { $0.index < $1.index }
        let notes = bookNotes(in: ordered, unread: unread)
        let links = links(in: ordered, notes: notes)
        let byIndex = Dictionary(ordered.map { ($0.index, $0) }, uniquingKeysWith: { first, _ in first })
        var linked: [Int: Set<Label>] = [:]
        for link in links {
            guard let page = byIndex[link.source],
                  let marker = page.markers.first(where: { $0.box.applying(page.toPDF) == link.marker }) else { continue }
            linked[link.source, default: []].insert(marker.label)
        }
        var targets: [Int: Set<Label>] = [:]
        for page in footnoteBody(ordered, notes) {
            for col in splitColumns(in: page) where col.isSingleColumn {
                let parsed: Set<Label>
                if !col.markers.isEmpty, let i = footnoteStart(in: col) {
                    let above = Set(col.markers.filter { $0.box.maxY < col.lines[i].box.minY }.map(\.label))
                    parsed = Set(localAnchors(in: col, from: i, matchingBody: above).map(\.label))
                } else {
                    // OCR found no marker to anchor the footnote block: its labelled note starts still count, and
                    // a block whose labels OCR lost entirely is offered with no labels (an empty set).
                    parsed = Set(lowerNoteStarts(in: col).map(\.label))
                    if parsed.isEmpty, linked[page.index] == nil, labelLessNoteStarts(in: col) != nil {
                        targets[page.index, default: []].formUnion([])
                    }
                }
                let open = parsed
                    .subtracting(notes?.labelsByBodyPage[page.index] ?? [])
                    .subtracting(linked[page.index] ?? [])
                if !open.isEmpty { targets[page.index, default: []].formUnion(open) }
            }
        }
        if let notes, notes.backmatterOpener != nil || !notes.backmatterScopes.isEmpty {
            for (index, labels) in backmatterTargets(notes) {
                targets[index, default: []].formUnion(labels)
            }
            return targets
        }
        // Unscoped layouts still use the existing page-run fallback.
        let sectionPages = ordered.map(\.index).filter { notes?.labelsByBodyPage[$0]?.isEmpty == false }
        var runs: [[Int]] = []
        for index in sectionPages {
            if let last = runs.last?.last, notes?.labelsByBodyPage[last] == notes?.labelsByBodyPage[index] {
                runs[runs.count - 1].append(index)
            } else {
                runs.append([index])
            }
        }
        for run in runs {
            guard let offered = notes?.labelsByBodyPage[run[0]] else { continue }
            let found = run.flatMap { index in (linked[index] ?? []).compactMap { n in n.number.map { (index, $0) } } }
            for label in offered.subtracting(run.reduce(into: Set<Label>()) { $0.formUnion(linked[$1] ?? []) }) {
                guard let n = label.number else { continue }
                let low = found.filter { $0.1 < n }.map(\.0).max() ?? run[0]
                let high = found.filter { $0.1 > n }.map(\.0).min() ?? run[run.count - 1]
                for index in run where low...max(low, high) ~= index { targets[index, default: []].insert(label) }
            }
        }
        return targets
    }

    public struct BackmatterRouting: Sendable {
        public let startsAtPage: Int?
        public let mappedDefinitions: Int
        public let unlinkedTargets: [Int: Set<Label>]
    }

    /// Route numbered endnotes from a back-of-book Notes section. Chapter restarts each have their own scope,
    /// so a link to note 2 in one chapter cannot satisfy note 2 in another.
    public static func backmatterRouting(in pages: [Page], unread: Set<Int> = []) -> BackmatterRouting {
        let notes = bookNotes(in: pages.sorted { $0.index < $1.index }, unread: unread)
        let scopes = notes?.backmatterScopes ?? []
        return BackmatterRouting(startsAtPage: notes?.backmatterOpener,
                                 mappedDefinitions: scopes.reduce(0) { $0 + $1.definitions.count },
                                 unlinkedTargets: notes.map(backmatterTargets) ?? [:])
    }

    private static func backmatterTargets(_ notes: Endnotes) -> [Int: Set<Label>] {
        var targets = scopedTargets(notes.backmatterScopes)
        for (index, labels) in notes.unresolvedBackmatterTargets {
            targets[index, default: []].formUnion(labels)
        }
        return targets
    }

    private static func scopedTargets(_ scopes: [BackmatterScope]) -> [Int: Set<Label>] {
        var targets: [Int: Set<Label>] = [:]
        for scope in scopes {
            guard let first = scope.bodyPages.first, let last = scope.bodyPages.last else { continue }
            let linkedLabels = Set(scope.linked.map(\.label))
            for label in scope.definitions.subtracting(linkedLabels) {
                guard let n = label.number else { continue }
                let low = scope.linked.filter { ($0.label.number ?? n) < n }.map(\.source).max() ?? first
                let high = scope.linked.filter { ($0.label.number ?? n) > n }.map(\.source).min() ?? last
                for index in scope.bodyPages where low...max(low, high) ~= index {
                    targets[index, default: []].insert(label)
                }
            }
        }
        return targets
    }

    /// Labelled note starts in footnote-sized type in the lower part of a column, in increasing order.
    private static func lowerNoteStarts(in col: Page) -> [Site] {
        guard let height = medianHeight(col.lines.filter { $0.box.midY > 0.1 && $0.box.midY < 0.55 }) else { return [] }
        let starts = col.lines.filter { $0.box.minY >= 0.55 && $0.box.midY <= 0.96 && $0.box.height <= height * 0.92 }
            .compactMap { anchor($0, in: col, allowRaised: true, allowBare: false) }
        return orderedUnique(starts) ? starts : []
    }

    private static func bookNotes(in ordered: [Page], unread: Set<Int>) -> Endnotes? {
        guard !unread.isEmpty else { return endnotes(in: ordered) }
        // W49.proc-endnote-neon-fixes (G1): an unread frontmatter/cover page before the first
        // body/content page must not nuke the entire book; only unread pages inside or after
        // body/backmatter trigger conservative competingNotes abstention.
        let firstReadable = ordered.first(where: { !$0.markers.isEmpty || !$0.lines.isEmpty })?.index ?? Int.max
        let relevantUnread = unread.filter { $0 >= firstReadable }
        return relevantUnread.isEmpty ? endnotes(in: ordered) : competingNotes(in: ordered, unread: relevantUnread)
    }

    /// The pages whose own footnotes may link: before any backmatter, outside per-article Notes sections.
    private static func footnoteBody(_ ordered: [Page], _ notes: Endnotes?) -> [Page] {
        guard notes?.unknownBackmatter != true else { return [] }
        return ordered.prefix { $0.index < (notes?.startsAtPage ?? Int.max) }
            .filter { notes?.notesPages.contains($0.index) != true }
    }

    /// The complete read's opener rule, applied to the pages that were read. Chapter scopes cannot be trusted
    /// across a gap, so every visible backmatter number competes with every body page, and an unread page
    /// inside the backmatter could hold any number.
    private static func competingNotes(in pages: [Page], unread: Set<Int>) -> Endnotes? {
        let all = Set(pages.map(\.index)).union(unread).sorted()
        let first = max(1, all.count / 2)
        guard all.count > first else { return nil }
        let openers = pages.filter { page in
            page.index >= all[first] && page.lines.indices.filter {
                let line = page.lines[$0]
                return (0.08...0.55).contains(line.box.minY) &&
                    isOpenerHeading(line.text) && isolated($0, in: page.lines)
            }.count == 1
        }
        // Two visible openers make the complete read abstain too. With none visible, an unread page in the
        // second half could still be the opener; that case keeps lower-page links (W49.proc-fix-s074).
        guard openers.count == 1, let start = openers.first?.index else { return nil }
        var result = Endnotes(startsAtPage: start)
        result.unknownBackmatter = unread.contains { $0 >= start }
        let labels = Set(pages.filter { $0.index >= start }.flatMap { page in
            page.lines.compactMap { anchor($0, in: page, allowRaised: false)?.label }
        })
        for page in pages where page.index < start { result.labelsByBodyPage[page.index] = labels }
        return result
    }

    /// Finds the vertical gutter x-coordinate separating a 2-column or 2-up page, centered in the
    /// actual empty band between left and right columns so markers near column edges stay on their side.
    private static func gutterSplitX(in page: Page) -> CGFloat? {
        let body = page.lines.filter { $0.box.width >= 0.10 }
        guard body.count >= 6 else { return nil }
        let tol: CGFloat = 0.008
        // Short headings may straddle the gutter. The heading test runs regexes, so test each line once,
        // not once per candidate position (that took minutes on a facing-page book).
        let mayCross = body.map { line in
            line.box.width < 0.35 && line.box.minX < 0.64 && line.box.maxX > 0.36
                && (isOpenerHeading(line.text) || isStopSectionHeading(line.text) || sectionHeading(line.text) != nil)
        }
        var bestX: CGFloat?
        var bestCrossing = Int.max
        var bestGap: CGFloat = -1
        var bestDist = CGFloat.greatestFiniteMagnitude
        for step in 72...128 {
            let x = CGFloat(step) / 200.0
            var left = 0, right = 0, crossing = 0
            var leftEdges: [CGFloat] = []
            var rightEdges: [CGFloat] = []
            for (i, line) in body.enumerated() {
                if line.box.maxX <= x + tol {
                    left += 1
                    leftEdges.append(line.box.maxX)
                } else if line.box.minX >= x - tol {
                    right += 1
                    rightEdges.append(line.box.minX)
                } else if !mayCross[i] {
                    crossing += 1
                }
            }
            guard left >= 3, right >= 3, crossing * 5 <= body.count else { continue }
            leftEdges.sort()
            rightEdges.sort()
            let leftEdge = leftEdges[(leftEdges.count * 9) / 10]
            let rightEdge = rightEdges[rightEdges.count / 10]
            let gap = rightEdge - leftEdge
            let centered = gap > 0 ? (leftEdge + rightEdge) / 2.0 : x
            let dist = abs(centered - 0.5)
            if crossing < bestCrossing
                || (crossing == bestCrossing && gap > bestGap + 0.004)
                || (crossing == bestCrossing && abs(gap - bestGap) <= 0.004 && dist < bestDist)
            {
                bestCrossing = crossing
                bestGap = gap
                bestDist = dist
                bestX = centered
            }
        }
        return bestX
    }

    /// Splits a 2-column or 2-up facing-page scan along its vertical gutter so each column can be
    /// linked independently (W49.proc-footnote-links-recovery, W52.note-link-endnote-layouts).
    /// Returns `[page]` when single-column, or `[]` when a multi-column page has no clean 2-column gutter.
    public static func splitColumns(in page: Page) -> [Page] {
        if page.isSingleColumn { return [page] }
        guard let splitX = gutterSplitX(in: page) else { return [] }
        func half(_ isLeft: Bool) -> Page {
            let keep: (CGRect) -> Bool = { box in
                // Drop full-width spanning lines (e.g. centered page headers) from column-local matching.
                if box.minX < splitX - 0.02 && box.maxX > splitX + 0.02 && box.width > 0.55 { return false }
                return isLeft ? box.midX < splitX : box.midX >= splitX
            }
            return Page(
                index: page.index,
                lines: page.lines.filter { keep($0.box) },
                markers: page.markers.filter { keep($0.box) },
                raisedLabels: page.raisedLabels.filter { keep($0.box) },
                toPDF: page.toPDF,
                rules: page.rules
            )
        }
        let halves = [half(true), half(false)].filter(\.isSingleColumn)
        return halves.count == 2 ? halves : []
    }

    /// True when `line` sits centered over or straddling `splitX` with no sibling line on the same row.
    private static func isSpanningHeadingLine(_ line: Line, at index: Int, in lines: [Line], splitX: CGFloat) -> Bool {
        let straddles = line.box.minX < splitX - 0.01 && line.box.maxX > splitX + 0.01
        let centered = abs(line.box.midX - splitX) <= 0.05
        guard straddles || centered else { return false }
        // A folio printed level with the heading is not a sibling column.
        let isFolio: (Line) -> Bool = { other in
            let text = other.text.trimmingCharacters(in: .whitespaces)
            return other.box.width < 0.08 && (other.box.minY < 0.12 || other.box.maxY > 0.90)
                && (1...4).contains(text.count) && Int(text) != nil
        }
        if lines.indices.contains(where: { $0 != index && isFolio(lines[$0]) }) {
            let kept = lines.indices.filter { $0 == index || !isFolio(lines[$0]) }
            guard let position = kept.firstIndex(of: index) else { return false }
            return isSpanningHeadingLine(line, at: position, in: kept.map { lines[$0] }, splitX: splitX)
        }
        let hasRowSibling = lines.indices.contains { j in
            guard j != index else { return false }
            let other = lines[j]
            return abs(other.box.midY - line.box.midY) < max(line.box.height, other.box.height) * 0.9
        }
        return !hasRowSibling && isolatedOpener(index, in: lines)
    }

    /// The regions of `page` below the section heading at `index`, in reading order (S-439). A heading across the
    /// gutter starts both columns below it; one inside a column leaves everything before it to the previous section.
    static func regions(in page: Page, belowHeading index: Int) -> [Page] {
        let heading = page.lines[index]
        func below(_ region: Page) -> Page {
            let keep: (CGRect) -> Bool = { $0.midY > heading.box.maxY }
            return Page(index: region.index, lines: region.lines.filter { $0 != heading && keep($0.box) },
                        markers: region.markers.filter { keep($0.box) },
                        raisedLabels: region.raisedLabels.filter { keep($0.box) }, toPDF: region.toPDF, rules: region.rules)
        }
        let cols = splitColumns(in: page)
        guard cols.count == 2, let splitX = gutterSplitX(in: page) else { return [below(page)] }
        let crossesGutter = heading.box.minX < splitX - 0.01 && heading.box.maxX > splitX + 0.01
        if crossesGutter, !page.lines.contains(where: { other in
            other != heading && other.box.width >= 0.08
                && abs(other.box.midY - heading.box.midY) < max(other.box.height, heading.box.height) * 0.9
        }) {
            return cols.map(below)
        }
        return heading.box.midX < splitX ? [below(cols[0]), cols[1]] : [below(cols[1])]
    }

    /// Partitions a 2-column Notes page around spanning headings (e.g. centered "NOTES" or "Chapter 2")
    /// so each horizontal band reads left column then right column without dropping or misassigning headings.
    private static func splitNotesColumns(
        in page: Page,
        isTwoUp: Bool,
        isSpanning: (Line) -> Bool
    ) -> [Page] {
        if isTwoUp { return [page] }
        let cols = splitColumns(in: page)
        guard cols.count == 2, let splitX = gutterSplitX(in: page) else {
            return cols.isEmpty ? [page] : cols
        }
        let spanningIndices = page.lines.indices.filter { j in
            let line = page.lines[j]
            return isSpanning(line) && isSpanningHeadingLine(line, at: j, in: page.lines, splitX: splitX)
        }
        guard !spanningIndices.isEmpty else { return cols }

        func sliceBand(from minY: CGFloat, to maxY: CGFloat) -> [Page] {
            let inBand: (CGRect) -> Bool = { $0.midY > minY && $0.midY < maxY }
            func half(_ isLeft: Bool) -> Page {
                let keep: (CGRect) -> Bool = { box in
                    guard inBand(box) else { return false }
                    if box.minX < splitX - 0.02 && box.maxX > splitX + 0.02 && box.width > 0.55 { return false }
                    return isLeft ? box.midX < splitX : box.midX >= splitX
                }
                return Page(
                    index: page.index,
                    lines: page.lines.filter { keep($0.box) },
                    markers: page.markers.filter { keep($0.box) },
                    raisedLabels: page.raisedLabels.filter { keep($0.box) },
                    toPDF: page.toPDF,
                    rules: page.rules
                )
            }
            return [half(true), half(false)].filter { !$0.lines.isEmpty || !$0.markers.isEmpty }
        }

        var result: [Page] = []
        var cursorY: CGFloat = -1
        for idx in spanningIndices {
            let hdr = page.lines[idx]
            result += sliceBand(from: cursorY, to: hdr.box.minY)
            result.append(Page(index: page.index, lines: [hdr], markers: [], raisedLabels: [],
                               toPDF: page.toPDF, rules: []))
            cursorY = hdr.box.maxY
        }
        result += sliceBand(from: cursorY, to: 2)
        return result.isEmpty ? cols : result
    }

    private static func footnotes(in page: Page) -> [(Site, Site)] {
        guard !page.markers.isEmpty else { return [] }
        return splitColumns(in: page).flatMap { footnotesInColumn(in: $0) }
    }

    private static func footnotesInColumn(in page: Page) -> [(Site, Site)] {
        guard page.isSingleColumn, !page.markers.isEmpty else { return [] }
        guard let i = footnoteStart(in: page) else { return ordinalFootnotes(in: page) }
        let body = page.markers.filter { $0.box.maxY < page.lines[i].box.minY }
        let notes = localAnchors(in: page, from: i, matchingBody: Set(body.map(\.label)))
        guard orderedUnique(notes), !body.isEmpty else { return [] }
        let anchors = Dictionary(uniqueKeysWithValues: notes.map { ($0.label, $0) })
        let matched = body.compactMap { marker -> (Site, Site)? in
            anchors[marker.label].map { (marker, $0) }
        }
        // Accept a partial page only when at least half the recovered candidates have a unique note. A candidate
        // far outside the page's note numbers is OCR noise (a stray "4" or "41" read off a dirty scan), not a
        // missed note, so it does not count against the page (W52.proc-note-link-def-and-router).
        let numbers = notes.compactMap(\.label.number)
        let plausible = body.filter { marker in
            guard let n = marker.label.number else { return notes.contains { $0.label.number == nil } }
            guard let lo = numbers.min(), let hi = numbers.max() else { return true }
            return (lo - 2)...(hi + 2) ~= n
        }
        let enough = matched.count * 2 >= body.count ||
            (matched.count * 2 >= plausible.count && (matched.count >= 2 || plausible.count == 1))
        return !matched.isEmpty && enough && orderedUnique(matched.map(\.0)) ? matched : []
    }

    /// W52.proc-note-link-def-and-router: footnotes whose printed numbers OCR lost altogether (a worn superscript
    /// read as "#" or dropped). A separated block of footnote-sized lines whose first-line indents give exactly as
    /// many note starts as there are body markers above it, numbered consecutively, pairs them in reading order.
    /// Any readable label in the block leaves it to the labelled path, which already refused it.
    private static func ordinalFootnotes(in page: Page) -> [(Site, Site)] {
        guard let (top, starts) = labelLessNoteStarts(in: page) else { return [] }
        let body = sortMarkersInReadingOrder(page.markers.filter { $0.box.maxY < top })
        guard body.count >= 2, body.count == starts.count, let first = body.first?.label.number,
              body.enumerated().allSatisfy({ $0.element.label.number == first + $0.offset }) else { return [] }
        return zip(body, starts).map { ($0, Site(label: $0.label, box: $1.box)) }
    }

    /// The top of a separated block of footnote-sized type with no readable note label, and its indented
    /// note starts; nil when the page has no such block.
    private static func labelLessNoteStarts(in page: Page) -> (top: CGFloat, starts: [Line])? {
        guard let height = medianHeight(page.lines.filter { $0.box.midY > 0.1 && $0.box.midY < 0.55 }) else { return nil }
        let small = height * 0.92
        let lines = page.lines.filter { $0.box.midY < 0.94 }
        guard let start = lines.indices.dropFirst().first(where: { i in
            let line = lines[i], above = lines[i - 1]
            guard line.box.minY >= 0.5, line.box.height <= small, above.box.height > small,
                  lines[i...].allSatisfy({ $0.box.height <= small }) else { return false }
            let ruled = page.rules.contains { $0 <= line.box.minY + height * 0.5 && line.box.minY - $0 < height * 2.0 }
            // Without a rule, a block quote or a caption could look the same: ask for clearly smaller type.
            return ruled || (line.box.minY - above.box.maxY >= height * 0.45 &&
                             lines[i...].allSatisfy { $0.box.height <= height * 0.85 })
        }) else { return nil }
        let zone = Array(lines[start...])
        guard !zone.contains(where: { anchor($0, in: page, allowRaised: true, allowBare: true) != nil }),
              !page.raisedLabels.contains(where: { $0.box.minY >= lines[start].box.minY - height }) else { return nil }
        let bodyX = lines[..<start].filter { $0.text.count > 14 }.map(\.box.minX).sorted()
        guard !bodyX.isEmpty else { return nil }
        let margin = bodyX[bodyX.count / 2]
        let starts = zone.filter { $0.box.minX >= margin + 0.02 }
        return starts.isEmpty ? nil : (lines[start].box.minY, starts)
    }

    private static func localAnchors(in page: Page, from index: Int, matchingBody: Set<Label>? = nil) -> [Site] {
        let strict = page.lines[index...].filter { $0.box.minY < 0.96 }.compactMap {
            anchor($0, in: page, allowRaised: true, allowBare: false, preferring: matchingBody)
        }
        if !strict.isEmpty && orderedUnique(strict) {
            if let matchingBody, !strict.contains(where: { matchingBody.contains($0.label) }) {
                // Fall through to bare-anchor check only if strict/raised anchors didn't match any body marker.
            } else {
                return strict
            }
        }
        // Fallback for bare footnote anchors ("4 Text") while preventing wrapped numeric lines ("2 vols.")
        // from poisoning orderedUnique: keep only bare anchors whose label appears in the body markers above.
        let bare = page.lines[index...].filter { $0.box.minY < 0.96 }.compactMap {
            anchor($0, in: page, allowRaised: true, allowBare: true, preferring: matchingBody)
        }
        if let matchingBody {
            let filtered = bare.filter { matchingBody.contains($0.label) }
            if !filtered.isEmpty && orderedUnique(filtered) { return filtered }
        }
        return !strict.isEmpty ? strict : bare
    }

    private static func footnoteStart(in page: Page) -> Int? {
        guard let height = medianHeight(page.lines.filter { $0.box.midY > 0.1 && $0.box.midY < 0.55 })
                ?? medianHeight(page.lines.filter { $0.box.midY > 0.05 && $0.box.midY < 0.75 }) else { return nil }
        let ruled = page.rules.compactMap { y -> (index: Int, matches: Int)? in
            guard let i = page.lines.firstIndex(where: { $0.box.midY > y }), i > 0,
                  abs(page.lines[i].box.minY - y) < height * 2.0 else { return nil }
            let aboveLabels = Set(page.markers.filter { $0.box.maxY < y }.map(\.label))
            guard !aboveLabels.isEmpty else { return nil }
            let labels = localAnchors(in: page, from: i, matchingBody: aboveLabels)
            let matches = labels.filter { aboveLabels.contains($0.label) }.count
            return !labels.isEmpty && orderedUnique(labels) && matches > 0 ? (i, matches) : nil
        }
        if !ruled.isEmpty {
            if Set(ruled.map(\.index)).count == 1 { return ruled.first?.index }
            // W52.proc-note-link-def-and-router: a 2-up spread carries both pages' footnote rules, and the rules have
            // no horizontal extent. In one half its own rule is the one whose notes answer the most markers above,
            // or, when two answer as many, the one that sits above footnote-sized type.
            let best = ruled.map(\.matches).max() ?? 0
            let top = Set(ruled.filter { $0.matches == best }.map(\.index))
            if top.count == 1 { return top.first }
            let small = top.filter { page.lines[$0].box.height <= height * 0.92 }
            return small.count == 1 ? small.first : nil
        }
        return page.lines.indices.dropFirst().first { i in
            let line = page.lines[i]
            let gap = line.box.minY - page.lines[i - 1].box.maxY
            guard line.box.minY >= 0.30, line.box.minY < 0.95 else { return false }
            let bodyHeight = medianHeight(Array(page.lines[..<i])) ?? height
            let hasDirectAnchor = anchor(line, in: page, allowRaised: true, allowBare: true) != nil
            let hasContinuedAnchor = !hasDirectAnchor && gap >= bodyHeight * 0.45 && line.box.height <= bodyHeight * 0.92 &&
                page.lines[i..<min(page.lines.count, i + 6)].contains {
                    anchor($0, in: page, allowRaised: true, allowBare: true) != nil
                }
            guard hasDirectAnchor || hasContinuedAnchor else { return false }
            // A gap alone also precedes an ordinary numbered list.
            let separated = (gap >= bodyHeight * 0.3 && raisedLabel(for: line, in: page) != nil) ||
                (gap >= bodyHeight * 0.45 && line.box.height <= bodyHeight * 0.92)
            guard separated else { return false }
            let aboveLabels = Set(page.markers.filter { $0.box.maxY < line.box.minY }.map(\.label))
            let notes = localAnchors(in: page, from: i, matchingBody: aboveLabels)
            return !aboveLabels.isEmpty && !notes.isEmpty && orderedUnique(notes) &&
                notes.contains(where: { aboveLabels.contains($0.label) })
        }
    }

    private enum SectionKey: Hashable {
        case numbered(Int)
        case named(String)
        case appendix(String)
        case titled(String)
    }

    private struct Chapter {
        let key: SectionKey
        let title: String
        let startLogical: Int
        let isBareNumberOpener: Bool
    }

    private struct NoteBlock {
        let key: SectionKey?
        let title: String
        var sites: [(Page, Site)] = []
    }

    private struct BackmatterScope {
        let bodyPages: [Int]
        let definitions: Set<Label>
        let linked: [(source: Int, label: Label)]
    }

    private struct Endnotes {
        let startsAtPage: Int
        var links: [Link] = []
        var labelsByBodyPage: [Int: Set<Label>] = [:]
        var unknownBackmatter = false
        var backmatterOpener: Int?
        var backmatterScopes: [BackmatterScope] = []
        var unresolvedBackmatterTargets: [Int: Set<Label>] = [:]
        /// Pages holding a per-article Notes section; their own numbers are note starts, not footnote markers.
        var notesPages: Set<Int> = []
    }

    private struct LogicalPage {
        let slot: Int
        let page: Page
    }

    /// W49.proc-endnote-neon-fixes (P0.2): uniform logical-page splitter for 1-up and 2-up books,
    /// sorting markers per logical page in stable reading order.
    private static func splitLogicalPages(in pages: [Page]) -> (isTwoUp: Bool, logical: [LogicalPage]) {
        let columns = pages.map { splitColumns(in: $0) }
        let isTwoUp = isFacingPageBook(pages, columns: columns)
        // Production counts scans in reading order because the PDF may contain OCR companions.
        // Sparse replay can supply the original positions of scans in the sampled book.
        let logical: [LogicalPage] = pages.enumerated().flatMap { position, page -> [LogicalPage] in
            let scanSlot = page.scanSlot ?? position
            guard isTwoUp else {
                return [LogicalPage(slot: scanSlot, page: withSortedMarkers(page))]
            }
            let leftSlot = scanSlot * 2
            let cols = columns[position]
            if cols.count == 2 {
                return [
                    LogicalPage(slot: leftSlot, page: withSortedMarkers(cols[0])),
                    LogicalPage(slot: leftSlot + 1, page: withSortedMarkers(cols[1])),
                ]
            }
            let left = Page(
                index: page.index,
                lines: page.lines.filter { $0.box.midX < 0.5 },
                markers: sortMarkersInReadingOrder(page.markers.filter { $0.box.midX < 0.5 }),
                raisedLabels: page.raisedLabels.filter { $0.box.midX < 0.5 },
                toPDF: page.toPDF,
                rules: page.rules
            )
            let right = Page(
                index: page.index,
                lines: page.lines.filter { $0.box.midX >= 0.5 },
                markers: sortMarkersInReadingOrder(page.markers.filter { $0.box.midX >= 0.5 }),
                raisedLabels: page.raisedLabels.filter { $0.box.midX >= 0.5 },
                toPDF: page.toPDF,
                rules: page.rules
            )
            return [
                LogicalPage(slot: leftSlot, page: left),
                LogicalPage(slot: leftSlot + 1, page: right),
            ]
        }
        return (isTwoUp, logical)
    }

    /// Whether most scans show two facing pages rather than one page set in two columns (S-438). Both split at a
    /// central gutter, so the evidence is the folios (each facing page prints its own) and then the scan's shape.
    /// A scan of unknown shape counts as one page: its columns still read in order, while a page wrongly halved
    /// loses its centered headings and shifts every folio.
    private static func isFacingPageBook(_ pages: [Page], columns: [[Page]]) -> Bool {
        let split = pages.indices.filter { columns[$0].count == 2 }
        guard pages.count >= 4, split.count * 2 >= max(4, pages.count) else { return false }
        var pairs = 0
        // `slot` is where the lone folio sits if every scan is two pages.
        var single: [(scan: Int, slot: Int, folio: Int)] = []
        for i in split {
            let folios = columns[i].map { pageFolio(in: $0) }
            if let left = folios[0], let right = folios[1] {
                if right == left + 1 { pairs += 1 }
            } else if let folio = folios[0] ?? folios[1] {
                let scan = pages[i].scanSlot ?? i
                single.append((scan, scan * 2 + (folios[0] == nil ? 1 : 0), folio))
            }
        }
        if pairs >= 2, pairs * 2 >= single.count { return true }
        // The transform's axes are the scan's displayed width and height, whatever the PDF rotation.
        let wide = split.filter { i in
            let t = pages[i].toPDF
            return hypot(t.a, t.b) > hypot(t.c, t.d) * 1.1
        }
        guard wide.count * 2 > split.count else { return false }
        // A wide sheet can still be one page: its lone folio then rises by one a scan, not by two.
        let steps = zip(single, single.dropFirst())
        // A right-hand folio followed by a left-hand one rises by one either way, so it says nothing.
        let telling = steps.filter { $1.slot - $0.slot != $1.scan - $0.scan }
        let facing = telling.filter { $1.folio - $0.folio == $1.slot - $0.slot }.count
        let onePage = telling.filter { $1.folio - $0.folio == $1.scan - $0.scan }.count
        return !(onePage >= 2 && onePage > facing)
    }

    private static func withSortedMarkers(_ page: Page) -> Page {
        guard page.markers.count >= 2 else { return page }
        return Page(
            index: page.index,
            lines: page.lines,
            markers: sortMarkersInReadingOrder(page.markers),
            raisedLabels: page.raisedLabels,
            toPDF: page.toPDF,
            rules: page.rules
        )
    }

    private static func sortMarkersInReadingOrder(_ markers: [Site]) -> [Site] {
        markers.sorted { a, b in
            if abs(a.box.midY - b.box.midY) <= 0.008 {
                return a.box.minX < b.box.minX
            }
            return a.box.midY < b.box.midY
        }
    }

    private static func endnotes(in pages: [Page]) -> Endnotes? {
        let (isTwoUp, logical) = splitLogicalPages(in: pages)
        let ranged = pageRangeEndnotes(in: pages, isTwoUp: isTwoUp, logical: logical)
        if let ranged, !ranged.links.isEmpty {
            return ranged
        }
        let articles = articleEndnotes(in: pages)
        if let articles, !articles.links.isEmpty { return articles }
        let backmatter = backmatterEndnotes(isTwoUp: isTwoUp, logical: logical, ranged: ranged)
        // Per-essay sections that linked nothing still say where to look for markers, but never displace a
        // backmatter that did link: one stray "Notes" heading in the body looks like a second section.
        if backmatter?.links.isEmpty ?? true, let articles, !articles.backmatterScopes.isEmpty { return articles }
        return backmatter
    }

    private static func backmatterEndnotes(isTwoUp: Bool, logical: [LogicalPage], ranged: Endnotes?) -> Endnotes? {
        guard let opener = findBackmatterOpener(in: logical, isTwoUp: isTwoUp) else { return ranged }
        let startLogical = opener.logicalIdx
        let openerY = opener.openerY
        let openerColumn = opener.openerColumn
        let startPageIndex = logical[startLogical].page.index
        let bodyLogical = Array(logical[..<startLogical])

        var chapters = detectBodyChapters(in: bodyLogical)
        if chapters.isEmpty {
            chapters = detectRunningHeaderChapters(in: bodyLogical)
        }

        var result = Endnotes(startsAtPage: startPageIndex)
        result.backmatterOpener = startPageIndex

        // Collect flat backmatter sites and chaptered blocks from logical[startLogical...].
        let backLogical = Array(logical[startLogical...])
        let preferBare = sectionPrefersBareAnchors(in: backLogical, openerY: openerY,
                                                   openerColumn: openerColumn, isTwoUp: isTwoUp)
        let flatSites = flatNoteSites(in: backLogical, openerY: openerY,
                                      openerColumn: openerColumn, isTwoUp: isTwoUp, preferBare: preferBare)

        // Recognizing note starts gives the marker pass something to look for even when the
        // document has too little evidence to assign those starts to a chapter or emit links.
        func routeUnresolved(_ sites: [(Page, Site)], through body: [LogicalPage], in result: inout Endnotes) {
            let labels = Set(sites.map(\.1.label).filter { $0.number != nil })
            guard !labels.isEmpty else { return }
            for lp in body {
                result.labelsByBodyPage[lp.page.index, default: []].formUnion(labels)
                result.unresolvedBackmatterTargets[lp.page.index, default: []].formUnion(labels)
            }
        }

        // Helper for single-sequence / article-wide / continuous-book-wide endnote linking.
        func linkSingleSequence() -> Endnotes {
            var singleResult = result
            let possible = Set(flatSites.map(\.1.label))
            for lp in bodyLogical { singleResult.labelsByBodyPage[lp.page.index, default: []].formUnion(possible) }
            let openerPage = logical[startLogical].page
            let openerMarkers: [Site]
            let openerHasBody: Bool
            if let openerColumn, !isTwoUp {
                let cols = splitColumnsSafe(in: openerPage)
                var preMarkers: [Site] = []
                var preBody = false
                for (ci, col) in cols.enumerated() where ci <= openerColumn {
                    let maxY: CGFloat = ci == openerColumn ? openerY : 1.0
                    preMarkers += bodyMarkers(in: col, on: openerPage, above: maxY)
                    if !preBody {
                        preBody = col.lines.contains {
                            $0.box.minY >= 0.12 && $0.box.maxY < maxY && $0.box.width >= 0.16
                        }
                    }
                }
                openerMarkers = preMarkers
                openerHasBody = !preMarkers.isEmpty || preBody
            } else {
                openerMarkers = bodyMarkers(in: openerPage, on: openerPage, above: openerY)
                openerHasBody = !openerMarkers.isEmpty || openerPage.lines.contains {
                    $0.box.minY >= 0.12 && $0.box.maxY < openerY && $0.box.width >= 0.25
                }
            }
            // LIS on backmatter anchors so 1 stray wrapped number ("15 May") never aborts the whole article.
            var singleNotes = longestIncreasingSites(flatSites)
            guard singleNotes.count >= 2,
                  let firstNum = singleNotes.first?.1.label.number, firstNum <= 3,
                  singleNotes.last?.1.label.number != nil else {
                routeUnresolved(flatSites, through: bodyLogical, in: &singleResult)
                if openerHasBody {
                    routeUnresolved(flatSites, through: [logical[startLogical]], in: &singleResult)
                }
                return singleResult
            }
            var markers: [(Page, Site)] = bodyLogical.flatMap { lp -> [(Page, Site)] in
                let cols = isTwoUp ? [lp.page] : splitColumnsSafe(in: lp.page)
                return cols.flatMap { col -> [(Page, Site)] in
                    let cutoff = footnoteStart(in: col).map { col.lines[$0].box.minY } ?? 1
                    return bodyMarkers(in: col, on: lp.page, above: cutoff).map { (lp.page, $0) }
                }
            }
            // Include markers above the opener heading on the opener logical page itself.
            markers += openerMarkers.map { (openerPage, $0) }

            let bodyNums = Set(markers.compactMap(\.1.label.number))
            singleNotes = interpolateMissingAnchors(in: singleNotes, bodyLabels: bodyNums)
            let targets = Dictionary(singleNotes.map { ($0.1.label, $0) }, uniquingKeysWith: { first, _ in first })
            let inRange = markers.filter { targets[$0.1.label] != nil }
            let matched = resolveBodyMarkersLIS(inRange)
            let accepted = matched.count >= 2 && matched.count * 2 >= inRange.count ? matched : []
            singleResult.links += accepted.compactMap { page, marker -> Link? in
                targets[marker.label].map { link(marker, page, $0.1, $0.0) }
            }
            let bodyPages = bodyLogical.map(\.page.index) + (openerHasBody ? [openerPage.index] : [])
            let scope = BackmatterScope(bodyPages: Set(bodyPages).sorted(),
                                        definitions: Set(targets.keys),
                                        linked: accepted.map { ($0.0.index, $0.1.label) })
            singleResult.backmatterScopes = [scope]
            return singleResult
        }

        // Inline "(pp. lo-hi)" Notes section headings (edited volumes / monographs where each chapter's
        // Notes block is headed by its title and printed page span, e.g. "The Labour Party (pp. 17-26)").
        // Only preempt chapter matching when inline-range matching actually produces marker-backed links.
        let inlineRanged = inlineRangeEndnotes(
            backLogical: backLogical,
            openerY: openerY,
            openerColumn: openerColumn,
            isTwoUp: isTwoUp,
            bodyLogical: bodyLogical,
            preferBare: preferBare,
            startPageIndex: startPageIndex
        )
        if let inlineRanged, !inlineRanged.links.isEmpty {
            return inlineRanged
        }

        if chapters.isEmpty {
            let single = linkSingleSequence()
            return single.links.isEmpty ? (inlineRanged ?? ranged ?? single) : single
        }

        var blocks = noteBlocks(in: backLogical, openerY: openerY, openerColumn: openerColumn,
                                isTwoUp: isTwoUp, chapters: chapters, preferBare: preferBare)

        // Check for continuous book-wide numbering across chapters (no chapter headings in Notes,
        // or chapter blocks whose numbers continue monotonically instead of restarting at 1).
        if blocks.isEmpty || isContinuousAcrossBlocks(blocks) {
            let singleAttempt = linkSingleSequence()
            if !singleAttempt.links.isEmpty { return singleAttempt }
            if blocks.isEmpty { return inlineRanged ?? ranged ?? singleAttempt }
        }

        // Clean each backmatter block with LIS so 1 OCR glitch never nukes an 80-note chapter.
        for bi in blocks.indices {
            blocks[bi].sites = longestIncreasingSites(blocks[bi].sites)
        }

        chapters = chapters.filter { chapter in
            guard chapter.isBareNumberOpener else { return true }
            // A conflicting bare number can be a folio or a section break. Require positive
            // evidence for a different opener against the very same Notes heading.
            return !blocks.contains { block in
                block.key == chapter.key && !block.title.isEmpty &&
                    titleTokenSimilarity(chapter.title, block.title) == 0 &&
                    chapters.contains { other in
                        other.key == chapter.key && titleTokenSimilarity(other.title, block.title) > 0
                    }
            }
        }

        // Extract body markers per chapter after removing false slice boundaries.
        var bodyMarkersByChapter: [[(Page, Site)]] = []
        var chapterPageSlices: [[LogicalPage]] = []
        for (i, chapter) in chapters.enumerated() {
            let end = i + 1 == chapters.count ? bodyLogical.count : chapters[i + 1].startLogical
            let slice = Array(bodyLogical[chapter.startLogical..<end])
            chapterPageSlices.append(slice)
            let ms = slice.flatMap { lp -> [(Page, Site)] in
                guard !isPlateCaptionPage(lp.page) else { return [] }
                let cols = isTwoUp ? [lp.page] : splitColumnsSafe(in: lp.page)
                return cols.flatMap { col -> [(Page, Site)] in
                    let cutoff = footnoteStart(in: col).map { col.lines[$0].box.minY } ?? 1
                    let medH = medianHeight(col.lines)
                    return col.markers.filter {
                        $0.label.number != nil && $0.box.maxY < cutoff && isPlausibleBodyMarker($0, medianLineHeight: medH)
                    }.map { (lp.page, $0) }
                }
            }
            bodyMarkersByChapter.append(ms)
        }

        // W49.proc-endnote-neon-fixes (P1.5): Needleman-Wunsch Run-DP alignment between body chapters
        // and backmatter blocks (handles skipped 0-note chapters, missed headings, Intro/Appendix/titled).
        // Preserve contrary-chapter-title safety rail: if a backmatter block explicitly names the same
        // section key as a body chapter with a contradicting non-empty title, refuse the whole Notes map.
        let hasContraryTitle = blocks.contains { blk in
            guard let bk = blk.key, !blk.title.isEmpty else { return false }
            return chapters.contains { ch in
                ch.key == bk && !ch.title.isEmpty && titleTokenSimilarity(ch.title, blk.title) == 0
            }
        }
        let aligned = hasContraryTitle ? [] : alignChaptersAndBlocks(
            chapters: chapters,
            blocks: blocks,
            bodyMarkersByChapter: bodyMarkersByChapter
        )

        if aligned.isEmpty {
            routeUnresolved(flatSites + blocks.flatMap(\.sites), through: bodyLogical, in: &result)
            return inlineRanged ?? ranged ?? result
        }

        for (ci, bi) in aligned {
            let slice = chapterPageSlices[ci]
            let markers = bodyMarkersByChapter[ci]
            let bodyNums = Set(markers.compactMap(\.1.label.number))
            let notes = interpolateMissingAnchors(in: blocks[bi].sites, bodyLabels: bodyNums)
            let possible = Set(notes.map(\.1.label))
            for lp in slice { result.labelsByBodyPage[lp.page.index, default: []].formUnion(possible) }
            guard !notes.isEmpty,
                  let firstNum = notes.first?.1.label.number, firstNum <= 3 else {
                routeUnresolved(notes, through: slice, in: &result)
                continue
            }
            let targets = Dictionary(notes.map { ($0.1.label, $0) }, uniquingKeysWith: { first, _ in first })
            let inRange = markers.filter { targets[$0.1.label] != nil }
            let matched = resolveBodyMarkersLIS(inRange)
            let minNeeded = notes.count == 1 ? 1 : 2
            var accepted: [(Page, Site)] = []
            // W49.proc-endnote-neon-fixes (C7): relax 85% -> 55% alignment gate while keeping monotonic LIS.
            // When both the chapter key and title agree strongly with the Notes heading, stray out-of-range
            // markers in a sparse chapter should not veto valid in-range monotonic matches.
            let titleCorroborated = blocks[bi].key == chapters[ci].key
                && !chapters[ci].title.isEmpty && !blocks[bi].title.isEmpty
                && titleTokenSimilarity(chapters[ci].title, blocks[bi].title) >= 0.5
            let ratioDenom = titleCorroborated ? inRange.count : markers.count
            if matched.count >= minNeeded, matched.count * 20 >= ratioDenom * 11 {
                let local = slice.reduce(into: [Int: Set<Label>]()) { byPage, lp in
                    if let index = footnoteStart(in: lp.page) {
                        byPage[lp.page.index, default: []].formUnion(localAnchors(in: lp.page, from: index).map(\.label))
                    }
                }
                accepted = matched.filter { local[$0.0.index]?.contains($0.1.label) != true }
            }
            result.links += accepted.compactMap { page, marker in
                targets[marker.label].map { link(marker, page, $0.1, $0.0) }
            }
            result.backmatterScopes.append(BackmatterScope(bodyPages: Set(slice.map(\.page.index)).sorted(),
                                                          definitions: Set(targets.keys),
                                                          linked: accepted.map { ($0.0.index, $0.1.label) }))
        }
        let alignedChapters = Set(aligned.map(\.0))
        let alignedBlocks = Set(aligned.map(\.1))
        let unmatchedSites = blocks.indices.filter { !alignedBlocks.contains($0) }.flatMap { blocks[$0].sites }
        let unmatchedBody = chapterPageSlices.indices.filter { !alignedChapters.contains($0) }
            .flatMap { chapterPageSlices[$0] }
        routeUnresolved(unmatchedSites, through: unmatchedBody, in: &result)
        return result.links.isEmpty ? (inlineRanged ?? ranged ?? result) : result
    }

    /// W52.proc-note-link-def-and-router + W52.note-link-endnote-layouts: a journal issue or an edited volume
    /// in which each essay or chapter ends with its own Notes heading (single-column, 2-column, or part-way down
    /// one column of a 2-column page). Each section's notes link to the markers between the previous section's
    /// last note and its heading, and populate per-section `BackmatterScope`s for target-gated routing.
    private static func articleEndnotes(in pages: [Page]) -> Endnotes? {
        let pagePosition = Dictionary(pages.enumerated().map { ($0.element.index, $0.offset) },
                                      uniquingKeysWith: { first, _ in first })
        let columns: [(page: Page, col: Page)] = pages.flatMap { page in
            splitNotesColumns(in: page, isTwoUp: false) {
                isArticleNotesOpener($0.text) || isStopSectionHeading($0.text)
            }.map { (page, $0) }
        }
        var headerCounts: [String: Int] = [:]
        // Pages carrying a Notes heading anywhere, the real one included: a repeated "NOTES" line at the head of
        // the page after one of these continues that section.
        var openerPagePositions: Set<Int> = []
        for c in columns {
            let topLines = c.col.lines.filter { $0.box.minY < 0.12 }
            for key in Set(topLines.map { stripFolioFromHeading($0.text) }) where !key.isEmpty {
                headerCounts[key, default: 0] += 1
            }
            if c.col.lines.contains(where: { isArticleNotesOpener($0.text) }),
               let pos = pagePosition[c.page.index] {
                openerPagePositions.insert(pos)
            }
        }
        var openers: [(column: Int, line: Int)] = []
        for (ci, c) in columns.enumerated() {
            let pos = pagePosition[c.page.index] ?? -10
            for j in c.col.lines.indices {
                let line = c.col.lines[j]
                let key = stripFolioFromHeading(line.text)
                // A contents line ("Notes 245") is not a heading: the heading itself carries no page number.
                let headingIsolated = c.col.lines.count == 1 || isolated(j, in: c.col.lines)
                let isContinuationRH = line.box.minY < 0.12
                    && headerCounts[key, default: 0] >= 3
                    && openerPagePositions.contains(pos - 1)
                guard (0.05...0.92).contains(line.box.minY), isArticleNotesOpener(line.text),
                      !hasTrailingFolio(line.text), headingIsolated, !isContinuationRH
                else { continue }
                openers.append((ci, j))
                break
            }
        }
        guard openers.count >= 2 else { return nil }

        func leftMargin(_ col: Page) -> CGFloat {
            let xs = col.lines.map(\.box.minX).sorted()
            return xs.isEmpty ? 0 : xs[xs.count / 10]
        }
        func isChapterBoundary(_ line: Line, at j: Int, in lines: [Line]) -> Bool {
            guard line.box.minY < 0.45 else { return false }
            let trimmed = line.text.trimmingCharacters(in: .whitespaces)
            guard !trimmed.hasSuffix("."), !trimmed.hasSuffix(","), !trimmed.hasSuffix(";") else { return false }
            guard lines.count == 1 || isolated(j, in: lines) else { return false }
            guard let (key, title) = sectionHeading(line.text) else { return false }
            if case .numbered = key { return true }
            return title.split(separator: " ").count <= 4
        }
        func columnHasContinuationAnchor(_ col: Page, after prev: Int) -> Bool {
            let margin = leftMargin(col)
            for j in col.lines.indices {
                let line = col.lines[j]
                guard line.box.midY <= 0.96 else { continue }
                let headingIsolated = col.lines.count == 1 || isolated(j, in: col.lines)
                if (headingIsolated && isStopSectionHeading(line.text)) || isChapterBoundary(line, at: j, in: col.lines) {
                    return false
                }
                let site = anchor(line, in: col, allowRaised: true,
                                  allowBare: line.box.minX <= margin + 0.045)
                    ?? hangingNumberAnchor(at: j, in: col.lines, leftMargin: margin)
                if let n = site?.label.number, (prev + 1)...(prev + 4) ~= n {
                    return true
                }
            }
            return false
        }
        // Each section's notes run from its heading until a column with no further note start
        // (allowing 1 continuation column when a long note spans a column break), a stop/chapter heading,
        // or the next Notes heading.
        struct Section {
            let opener: (column: Int, line: Int)
            let sites: [(Page, Site)]
            let lastColumn: Int
        }
        var sections: [Section] = []
        for (k, opener) in openers.enumerated() {
            let limit = k + 1 < openers.count ? openers[k + 1].column : columns.count
            var sites: [(Page, Site)] = []
            var last = opener.column
            scan: for ci in opener.column..<limit {
                let col = columns[ci].col
                let margin = leftMargin(col)
                var found = 0
                for j in col.lines.indices where ci > opener.column || j > opener.line {
                    let line = col.lines[j]
                    guard line.box.midY <= 0.96 else { continue }
                    let headingIsolated = col.lines.count == 1 || isolated(j, in: col.lines)
                    if headingIsolated && isStopSectionHeading(line.text) { last = ci; break scan }
                    if ci > opener.column && isChapterBoundary(line, at: j, in: col.lines) { break scan }
                    guard let site = anchor(line, in: col, allowRaised: true,
                                            allowBare: line.box.minX <= margin + 0.045)
                            ?? hangingNumberAnchor(at: j, in: col.lines, leftMargin: margin) else { continue }
                    if let prev = sites.last?.1.label.number, let n = site.label.number, n <= prev, found == 0,
                       ci > opener.column { break scan }
                    sites.append((columns[ci].page, site))
                    found += 1
                }
                if found == 0 && ci > opener.column {
                    if let prev = sites.last?.1.label.number,
                       ci + 1 < limit,
                       columnHasContinuationAnchor(columns[ci + 1].col, after: prev) {
                        last = ci
                        continue
                    }
                    break
                }
                last = ci
            }
            // A genuine restart reuses labels. A folio between notes 1 and 2 is only an outlier.
            // Keep the boundary of an ambiguous section so its body cannot leak into the next essay.
            let numbers = sites.compactMap(\.1.label.number)
            let restarted = numbers.indices.dropFirst().contains { i in
                numbers[i] <= 3 && numbers[i] < numbers[i - 1] &&
                    numbers.dropFirst(i + 1).prefix(3).contains { $0 == numbers[i] + 1 || $0 == numbers[i] + 2 } &&
                    Set(numbers[..<i]).intersection(numbers[i...]).count >= 2
            }
            sections.append(Section(opener: opener, sites: restarted ? [] : longestIncreasingSites(sites),
                                    lastColumn: last))
        }

        var result = Endnotes(startsAtPage: Int.max)
        for section in sections {
            for ci in section.opener.column...section.lastColumn { result.notesPages.insert(columns[ci].page.index) }
        }
        var bodyStart = 0
        for (k, section) in sections.enumerated() {
            defer { bodyStart = section.lastColumn + 1 }
            let openerColumn = section.opener.column
            let openerY = columns[openerColumn].col.lines[section.opener.line].box.minY
            guard bodyStart <= openerColumn, !section.sites.isEmpty else { continue }
            var markers: [(Page, Site)] = []
            var bodyPageSet = Set<Int>()
            for ci in bodyStart...openerColumn {
                let (page, col) = columns[ci]
                let cutoff = ci == openerColumn ? openerY : (footnoteStart(in: col).map { col.lines[$0].box.minY } ?? 1)
                let colMarkers = sortMarkersInReadingOrder(bodyMarkers(in: col, on: page, above: cutoff))
                markers += colMarkers.map { (page, $0) }
                if ci < openerColumn || !colMarkers.isEmpty
                    || col.lines.contains(where: { $0.box.minY >= 0.12 && $0.box.maxY < cutoff && $0.box.width >= 0.16 }) {
                    bodyPageSet.insert(page.index)
                }
            }
            // A later heading straight after the previous notes, with no marked body column between, is a chapter
            // heading inside one backmatter.
            if k > 0, bodyStart == openerColumn, markers.count < 2 { continue }
            // Keep the body after the last restart of the numbering (a piece whose own heading was not read): a
            // drop of four or more (or back to 1 or 2 from a short piece) that the next markers continue from, after
            // which at least two numbers already used come round again. A return to the old run before
            // any low successor makes the drop an outlier, as when OCR reads 130, 31, 132, 33, 134.
            var runningMax = 0
            var restart = 0
            for (i, item) in markers.enumerated() {
                guard let n = item.1.label.number else { continue }
                if i > restart, n + 4 <= runningMax || (n <= 2 && n + 2 <= runningMax),
                   markers.dropFirst(i + 1).prefix(3).map({ $0.1.label.number ?? 0 })
                    .prefix(while: { $0 < runningMax }).contains(where: { (n + 1...n + 3).contains($0) }),
                   Set(markers[restart..<i].map(\.1.label)).intersection(markers[i...].map(\.1.label)).count >= 2 {
                    restart = i
                    runningMax = 0
                }
                runningMax = max(runningMax, n)
            }
            if restart > 0, let restartPage = markers[restart].0.index as Int? {
                bodyPageSet = bodyPageSet.filter { $0 >= restartPage }
            }
            markers = Array(markers[restart...])
            let notes = interpolateMissingAnchors(in: section.sites, bodyLabels: Set(markers.compactMap(\.1.label.number)))
            let possible = Set(notes.map(\.1.label))
            let bodyPages = bodyPageSet.sorted()
            for pg in bodyPages { result.labelsByBodyPage[pg, default: []].formUnion(possible) }
            guard notes.count >= 2, let firstNum = notes.first?.1.label.number, firstNum <= 3 else { continue }
            let targets = Dictionary(notes.map { ($0.1.label, $0) }, uniquingKeysWith: { first, _ in first })
            let inRange = markers.filter { targets[$0.1.label] != nil }
            let matched = resolveBodyMarkersLIS(inRange)
            let accepted = matched.count >= 2 && matched.count * 2 >= inRange.count ? matched : []
            result.links += accepted.compactMap { page, marker -> Link? in
                targets[marker.label].map { link(marker, page, $0.1, $0.0) }
            }
            result.backmatterScopes.append(BackmatterScope(bodyPages: bodyPages,
                                                          definitions: Set(targets.keys),
                                                          linked: accepted.map { ($0.0.index, $0.1.label) }))
        }
        return result.backmatterScopes.count >= 2 ? result : nil
    }

    private static func isArticleNotesOpener(_ text: String) -> Bool {
        if isOpenerHeading(text) { return true }
        let key = titleKey(text)
        if key.hasPrefix("notes "),
           key.wholeMatch(of: #/notes\s+(?:to|for|on)\s+(?:chapter|chap|ch|essay|part)\s+(?:[a-z]+|[1-9][0-9]?)/#) != nil {
            return true
        }
        if key.hasSuffix(" notes"),
           key.wholeMatch(of: #/(?:chapter|chap|ch|essay|part)\s+(?:[a-z]+|[1-9][0-9]?)\s+notes/#) != nil {
            return true
        }
        return false
    }

    private static func hasTrailingFolio(_ text: String) -> Bool {
        if isOpenerHeading(text) {
            return stripFolioFromHeading(text) != titleKey(text)
        }
        // Per-chapter openers ("Notes to Chapter 1") legitimately end in their chapter number.
        return false
    }

    private static func splitColumnsSafe(in page: Page) -> [Page] {
        let cols = splitColumns(in: page)
        return cols.isEmpty ? [page] : cols
    }

    /// W49.proc-endnote-neon-fixes (P0.3): extract longest strictly increasing body markers.
    /// Drops duplicate labels when the duplicate pool is tiny (<= 2 unique labels, preserving
    /// strict ambiguity refusal on tiny 2-note chapters), otherwise lets LIS resolve stray duplicates.
    private static func resolveBodyMarkersLIS(_ inRange: [(Page, Site)]) -> [(Page, Site)] {
        guard !inRange.isEmpty else { return [] }
        var counts: [Label: Int] = [:]
        for (_, site) in inRange { counts[site.label, default: 0] += 1 }
        let uniqueInRange = inRange.filter { counts[$0.1.label] == 1 }
        if uniqueInRange.count == inRange.count {
            return longestIncreasingSites(inRange)
        }
        // If there are <= 2 distinct labels total (e.g. [1, 2, 2] in a 2-note chapter), keep the
        // strict duplicate drop so ambiguous tiny chapters refuse cleanly.
        if counts.count <= 2 {
            return longestIncreasingSites(uniqueInRange)
        }
        let lisAll = longestIncreasingSites(inRange)
        let lisUnique = longestIncreasingSites(uniqueInRange)
        return lisAll.count >= lisUnique.count + 1 ? lisAll : lisUnique
    }

    private static func isContinuousAcrossBlocks(_ blocks: [NoteBlock]) -> Bool {
        let nonEmpty = blocks.filter { !$0.sites.isEmpty }
        guard nonEmpty.count >= 2 else { return false }
        var prevMax = 0
        for b in nonEmpty {
            guard let first = b.sites.first?.1.label.number,
                  let last = b.sites.last?.1.label.number else { return false }
            if prevMax > 0, first <= 2 { return false }
            if prevMax > 0, first < prevMax { return false }
            prevMax = last
        }
        return true
    }

    /// W49.proc-endnote-neon-fixes (P1.4) + W52.note-link-endnote-layouts: multi-candidate opener ranker on split
    /// logical pages, starting at 25% of the PDF, filtering repeating running headers ("NOTES" at y < 0.12), and
    /// locating openers that sit inside one column of a 2-column Notes page (`openerColumn = 0` or `1`).
    private static func findBackmatterOpener(
        in logical: [LogicalPage],
        isTwoUp: Bool = false
    ) -> (logicalIdx: Int, openerY: CGFloat, openerColumn: Int?)? {
        guard logical.count >= 2 else { return nil }
        let startScan = max(1, logical.count / 4)

        // Identify repeating running headers at y < 0.12 across >= 3 logical pages.
        var headerCounts: [String: Int] = [:]
        for lp in logical[startScan...] {
            let keys = Set(lp.page.lines.filter { $0.box.minY < 0.12 }.map { stripFolioFromHeading($0.text) })
            for k in keys where !k.isEmpty { headerCounts[k, default: 0] += 1 }
        }
        let runningHeaders = Set(headerCounts.filter { $0.value >= 3 }.keys)

        func hasAnchor(in page: Page, fromY: CGFloat = 0) -> Bool {
            let xs = page.lines.map(\.box.minX).sorted()
            let margin = xs.isEmpty ? 0.0 : xs[xs.count / 10]
            return page.lines.indices.contains { j in
                let ln = page.lines[j]
                guard ln.box.minY >= fromY else { return false }
                return anchor(ln, in: page, allowRaised: true, allowBare: true) != nil
                    || hangingNumberAnchor(at: j, in: page.lines, leftMargin: margin) != nil
            }
        }

        struct Candidate {
            let logicalIdx: Int
            let openerY: CGFloat
            let openerColumn: Int?
            let isRunningHeader: Bool
            let hasFollowingAnchors: Bool
        }
        // Only a page with a Notes heading asks about the pages after it, so scan those on demand and once.
        var pageHasAnchor: [Int: Bool] = [:]
        func nextPagesHaveAnchor(after idx: Int) -> Bool {
            (idx + 1..<max(idx + 1, min(logical.count, idx + 3))).contains { ni in
                if let known = pageHasAnchor[ni] { return known }
                let np = logical[ni].page
                let found = (isTwoUp ? [np] : splitColumnsSafe(in: np)).contains { hasAnchor(in: $0) }
                pageHasAnchor[ni] = found
                return found
            }
        }
        var candidates: [Candidate] = []
        for idx in startScan..<logical.count {
            let page = logical[idx].page
            guard page.lines.contains(where: { isOpenerHeading($0.text) }) else { continue }
            let cols = isTwoUp ? [] : splitColumns(in: page)

            if cols.count == 2, let splitX = gutterSplitX(in: page) {
                // First check for a spanning/centered opener across both columns.
                let spanningHit = page.lines.indices.first { j in
                    let line = page.lines[j]
                    return (0.03...0.65).contains(line.box.minY)
                        && isOpenerHeading(line.text)
                        && isSpanningHeadingLine(line, at: j, in: page.lines, splitX: splitX)
                }
                if let hitIdx = spanningHit {
                    let line = page.lines[hitIdx]
                    let key = stripFolioFromHeading(line.text)
                    let isRH = line.box.minY < 0.12 && runningHeaders.contains(key)
                    let samePageHasAnchor = cols.contains { hasAnchor(in: $0, fromY: line.box.maxY) }
                    candidates.append(Candidate(
                        logicalIdx: idx,
                        openerY: line.box.minY,
                        openerColumn: nil,
                        isRunningHeader: isRH,
                        hasFollowingAnchors: samePageHasAnchor || nextPagesHaveAnchor(after: idx)
                    ))
                    continue
                }
                // Otherwise check each column independently (e.g. NOTES starting mid-column on a 2-column page).
                var foundInColumn = false
                for (ci, col) in cols.enumerated() {
                    guard let hitIdx = col.lines.indices.first(where: { j in
                        let line = col.lines[j]
                        return (0.03...0.75).contains(line.box.minY)
                            && isOpenerHeading(line.text)
                            && isolatedOpener(j, in: col.lines)
                    }) else { continue }
                    let line = col.lines[hitIdx]
                    let key = stripFolioFromHeading(line.text)
                    let isRH = line.box.minY < 0.12 && runningHeaders.contains(key)
                    let sameColAnchor = hasAnchor(in: col, fromY: line.box.maxY)
                    let nextColAnchor = ci == 0 && hasAnchor(in: cols[1])
                    candidates.append(Candidate(
                        logicalIdx: idx,
                        openerY: line.box.minY,
                        openerColumn: ci,
                        isRunningHeader: isRH,
                        hasFollowingAnchors: sameColAnchor || nextColAnchor || nextPagesHaveAnchor(after: idx)
                    ))
                    foundInColumn = true
                    break
                }
                if foundInColumn { continue }
            }

            let lines = page.lines
            let hits = lines.indices.filter { j in
                let line = lines[j]
                guard (0.03...0.65).contains(line.box.minY), isOpenerHeading(line.text) else { return false }
                return isolatedOpener(j, in: lines)
            }
            guard let hitIdx = hits.first else { continue }
            let line = lines[hitIdx]
            let key = stripFolioFromHeading(line.text)
            let isRH = line.box.minY < 0.12 && runningHeaders.contains(key)
            let samePageHasAnchor = hasAnchor(in: page, fromY: line.box.maxY)
            candidates.append(Candidate(
                logicalIdx: idx,
                openerY: line.box.minY,
                openerColumn: nil,
                isRunningHeader: isRH,
                hasFollowingAnchors: samePageHasAnchor || nextPagesHaveAnchor(after: idx)
            ))
        }
        guard !candidates.isEmpty else { return nil }
        // Prefer non-running-header candidates with following anchors; if multiple exist (e.g. half-title
        // "NOTES" page followed by "NOTES" on the first note page), take the earliest one with anchors
        // (or earliest non-running-header if none have anchors yet).
        let nonRH = candidates.filter { !$0.isRunningHeader }
        if let best = nonRH.first(where: \.hasFollowingAnchors) {
            return (best.logicalIdx, best.openerY, best.openerColumn)
        }
        if nonRH.count == 1, let only = nonRH.first {
            return (only.logicalIdx, only.openerY, only.openerColumn)
        }
        if let bestRH = candidates.first(where: \.hasFollowingAnchors) {
            return (bestRH.logicalIdx, bestRH.openerY, bestRH.openerColumn)
        }
        return nil
    }

    private static func isolatedOpener(_ i: Int, in lines: [Line]) -> Bool {
        let box = lines[i].box
        let before = i == 0 ? box.minY : box.minY - lines[i - 1].box.maxY
        let after = i + 1 == lines.count ? 1 - box.maxY : lines[i + 1].box.minY - box.maxY
        return before >= box.height * 0.45 && after >= box.height * 0.30
    }

    private static func isFolioToken(_ word: Substring) -> Bool {
        (1...4).contains(word.utf8.count) && word.utf8.allSatisfy { (48...57).contains($0) }
    }

    private static func stripFolioFromHeading(_ text: String, preservingSectionNumber: Bool = false) -> String {
        // Runs on every line of a book, so use plain word checks for leading and trailing folios.
        var words = titleKey(text).split(separator: " ")
        if words.count > 1, isFolioToken(words[0]) { words.removeFirst() }
        if words.count > 1, isFolioToken(words[words.count - 1]) {
            if preservingSectionNumber,
               let (_, title) = sectionHeading(words.joined(separator: " ")), title.isEmpty {
                return words.joined(separator: " ")
            }
            words.removeLast()
        }
        return words.joined(separator: " ")
    }

    private static func isOpenerHeading(_ text: String) -> Bool {
        let key = stripFolioFromHeading(text)
        let allowed: Set<String> = [
            "notes", "endnotes", "end notes", "chapter notes", "notes to the text",
            "notes and references", "reference notes", "notes to chapters",
            "annotations", "anmerkungen",
        ]
        return allowed.contains(key)
    }

    private static func isStopSectionHeading(_ text: String) -> Bool {
        let key = stripFolioFromHeading(text)
        let exact: Set<String> = [
            "bibliography", "selected bibliography", "select bibliography",
            "references", "works cited", "works consulted", "index",
            "subject index", "name index", "author index", "general index",
            "glossary", "copyright and use",
        ]
        if exact.contains(key) { return true }
        return key.hasPrefix("index of ") || key.hasPrefix("bibliography of ")
    }

    private static func detectBodyChapters(in bodyLogical: [LogicalPage]) -> [Chapter] {
        var headerCounts: [String: Int] = [:]
        for lp in bodyLogical {
            let keys = Set(lp.page.lines.filter { $0.box.minY < 0.12 }
                .map { stripFolioFromHeading($0.text, preservingSectionNumber: true) })
            for k in keys where !k.isEmpty { headerCounts[k, default: 0] += 1 }
        }
        let runningHeaders = Set(headerCounts.filter { $0.value >= 3 }.keys)

        var detected: [Chapter] = []
        pages: for (offset, lp) in bodyLogical.enumerated() {
            let lines = lp.page.lines
            let medH = medianHeight(lines)
            for i in lines.indices {
                let line = lines[i]
                guard (0.03...0.52).contains(line.box.minY) else { continue }
                let before = i == 0 ? line.box.minY : line.box.minY - lines[i - 1].box.maxY
                let hasLargeTitleBelow = medH.map { h in
                    lines.indices.contains(i + 1) && lines[i + 1].box.height > h * 1.35
                } ?? false
                let isIso = isolated(i, in: lines) || (before >= line.box.height * 0.45 && hasLargeTitleBelow)
                guard isIso else { continue }
                let section = sectionHeading(line.text)
                if line.box.minY < 0.11, !hasLargeTitleBelow {
                    let stripped = stripFolioFromHeading(line.text, preservingSectionNumber: true)
                    let hasFolio = stripped != titleKey(line.text)
                    if let (key, title) = section, let last = detected.last, key == last.key,
                       hasFolio || titlesAgreeForRunningHeader(title, last.title) {
                        continue
                    }
                    if runningHeaders.contains(stripped) {
                        // A bare cropped opener can share its text with later running headers.
                        // A recurring book title like "Introduction to Modern Europe" cannot.
                        guard !hasFolio, let (key, title) = section, title.isEmpty,
                              !detected.contains(where: { $0.key == key }) else { continue }
                    }
                    if hasFolio, let (key, _) = section, case .named = key {
                        continue
                    }
                }
                if let (key, title) = section, !insideProse(i, in: lines) {
                    let trimmed = line.text.trimmingCharacters(in: .whitespaces)
                    let startsUpper = trimmed.first?.isUppercase == true
                    let looksLikeProseSentence = line.box.width >= 0.50
                        && !hasLargeTitleBelow
                        && (medH.map { line.box.height <= $0 * 1.15 } ?? true)
                        && !isAllCapsTitle(trimmed)
                        && title.split(separator: " ").count > 6
                    if startsUpper && !looksLikeProseSentence {
                        let fullTitle = title.isEmpty ? nextTitleLines(after: i, in: lines, medianHeight: medH) : title
                        detected.append(Chapter(key: key, title: fullTitle, startLogical: offset, isBareNumberOpener: false))
                        continue pages
                    }
                }
                // Bare numeral / Roman / word opener ("1", "I", "ONE", "Eight") directly above a
                // larger-font title line or an isolated ALL-CAPS title block.
                if line.box.minY >= 0.06,
                   isolated(i, in: lines),
                   let bareNum = bareChapterOpener(line.text),
                   let medH,
                   lines.indices.contains(i + 1),
                   lines[i + 1].box.minY - line.box.maxY < line.box.height * 3.5 {
                    let nextIsLarge = lines[i + 1].box.height > medH * 1.15
                    let nextIsAllCapsBlock: Bool
                    if !nextIsLarge, line.box.minY <= 0.35, isAllCapsTitle(lines[i + 1].text) {
                        var endIdx = i + 1
                        while endIdx + 1 < min(lines.count, i + 4),
                              isAllCapsTitle(lines[endIdx + 1].text),
                              lines[endIdx + 1].box.minY - lines[endIdx].box.maxY < medH * 1.8 {
                            endIdx += 1
                        }
                        let afterGap = endIdx + 1 < lines.count
                            ? lines[endIdx + 1].box.minY - lines[endIdx].box.maxY
                            : 1 - lines[endIdx].box.maxY
                        nextIsAllCapsBlock = afterGap >= medH * 1.5
                    } else {
                        nextIsAllCapsBlock = false
                    }
                    if nextIsLarge || nextIsAllCapsBlock {
                        let fullTitle = nextTitleLines(after: i, in: lines, medianHeight: medH,
                                                       allowAllCapsSameHeight: nextIsAllCapsBlock)
                        if !fullTitle.isEmpty {
                            detected.append(Chapter(key: .numbered(bareNum), title: fullTitle, startLogical: offset,
                                                    isBareNumberOpener: true))
                            continue pages
                        }
                    }
                }
            }
        }
        return fillMissingNumberedChapters(detected, in: bodyLogical)
    }

    /// On worn scans OCR can drop a lone decorative chapter numeral while preserving the large display title
    /// and its matching running header on subsequent pages. When detected numbered chapters leave an exact
    /// gap (e.g. missing 1..3 before 4, or 6..9 between 5 and 10), recover those openers only if the count
    /// of display-title pages corroborated by following running headers matches the missing count exactly.
    private static func fillMissingNumberedChapters(
        _ detected: [Chapter],
        in bodyLogical: [LogicalPage]
    ) -> [Chapter] {
        let numbered: [(num: Int, start: Int)] = detected.compactMap { ch in
            if case .numbered(let n) = ch.key { return (n, ch.startLogical) }
            return nil
        }
        guard numbered.count >= 2 else { return detected }
        // Require strictly increasing chapter numbers so we only fill clean gaps.
        guard zip(numbered, numbered.dropFirst()).allSatisfy({ $0.num < $1.num && $0.start < $1.start }) else {
            return detected
        }
        let occupied = Set(detected.map(\.startLogical))
        func displayTitleOpener(at offset: Int, before limit: Int) -> String? {
            guard !occupied.contains(offset) else { return nil }
            let lines = bodyLogical[offset].page.lines
            guard let first = lines.first, let medH = medianHeight(lines) else { return nil }
            guard (0.12...0.38).contains(first.box.minY),
                  first.box.height >= medH * 1.30 else { return nil }
            // Title must be separated from body text below (1..3 display lines, at least one >= 1.75x body height).
            var lastTitleIdx = 0
            while lastTitleIdx + 1 < min(lines.count, 3),
                  lines[lastTitleIdx + 1].box.height >= medH * 1.30,
                  lines[lastTitleIdx + 1].box.minY - lines[lastTitleIdx].box.maxY < medH * 1.5 {
                lastTitleIdx += 1
            }
            guard (0...lastTitleIdx).contains(where: { lines[$0].box.height >= medH * 1.75 }) else { return nil }
            let rawTitle = lines[0...lastTitleIdx].map(\.text).joined(separator: " ")
            let title = titleKey(rawTitle)
            let titleWords = title.split(separator: " ")
            if let label = titleWords.first, ["part", "book", "volume", "section"].contains(label),
               titleWords.count == 1 || chapterNumber(String(titleWords[1])) != nil {
                return nil
            }
            guard !title.isEmpty,
                  !isOpenerHeading(rawTitle),
                  !isStopSectionHeading(rawTitle),
                  sectionHeading(rawTitle) == nil,
                  bareChapterOpener(rawTitle) == nil else { return nil }
            let afterGap = lastTitleIdx + 1 < lines.count
                ? lines[lastTitleIdx + 1].box.minY - lines[lastTitleIdx].box.maxY
                : 1 - lines[lastTitleIdx].box.maxY
            guard afterGap >= first.box.height * 0.9 else { return nil }
            // Corroborate against running headers on the next 1..2 pages strictly before the next detected chapter.
            let nextRange = (offset + 1)..<min(limit, offset + 3)
            let corroborated = nextRange.contains { ni in
                bodyLogical[ni].page.lines.contains { ln in
                    guard ln.box.minY < 0.10 else { return false }
                    let hdr = stripFolioFromHeading(ln.text)
                    return hdr == title || titleTokenSimilarity(hdr, title) >= 0.75
                }
            }
            return corroborated ? title : nil
        }

        var additions: [Chapter] = []
        // Leading gap (1..<firstNum), starting after any preceding named front-matter chapter (e.g. Preface).
        if let first = numbered.first, first.num > 1 {
            let afterNamed = detected.filter { $0.startLogical < first.start }.map(\.startLogical).max().map { $0 + 1 } ?? 0
            let cands = (afterNamed..<first.start).compactMap { idx in
                displayTitleOpener(at: idx, before: first.start).map { (idx, $0) }
            }
            if cands.count == first.num - 1 {
                for (k, (idx, title)) in cands.enumerated() {
                    additions.append(Chapter(key: .numbered(k + 1), title: title, startLogical: idx, isBareNumberOpener: false))
                }
            }
        }
        // Interior gaps between consecutive detected numbered chapters.
        for (a, b) in zip(numbered, numbered.dropFirst()) where b.num - a.num > 1 {
            let needed = b.num - a.num - 1
            let cands = ((a.start + 1)..<b.start).compactMap { idx in
                displayTitleOpener(at: idx, before: b.start).map { (idx, $0) }
            }
            if cands.count == needed {
                for (k, (idx, title)) in cands.enumerated() {
                    additions.append(Chapter(key: .numbered(a.num + k + 1), title: title, startLogical: idx, isBareNumberOpener: false))
                }
            }
        }
        guard !additions.isEmpty else { return detected }
        return (detected + additions).sorted { $0.startLogical < $1.startLogical }
    }

    /// Loose line spacing can make every line of a paragraph pass the isolation test.
    /// A full-width line on the same baseline grid as the prose above and below it
    /// can start with "Chapter Four" while continuing the surrounding paragraph.
    private static func insideProse(_ index: Int, in lines: [Line]) -> Bool {
        guard index >= 2, index + 2 < lines.count else { return false }
        let row = lines[index].box
        let neighbors = [lines[index - 2].box, lines[index - 1].box,
                         lines[index + 1].box, lines[index + 2].box]
        guard row.width >= 0.45,
              neighbors.allSatisfy({ abs($0.minX - row.minX) <= 0.025 }),
              neighbors[1...2].allSatisfy({ abs($0.maxX - row.maxX) <= 0.05 })
        else { return false }
        let step = (neighbors[3].midY - neighbors[0].midY) / 4
        return step > 0 && neighbors.enumerated().allSatisfy { i, box in
            let offset = CGFloat(i < 2 ? i - 2 : i - 1)
            return abs(box.midY - row.midY - offset * step) <= step * 0.22
        }
    }

    private static func nextTitleLines(
        after i: Int,
        in lines: [Line],
        medianHeight: CGFloat?,
        allowAllCapsSameHeight: Bool = false
    ) -> String {
        guard let h = medianHeight else { return "" }
        var parts: [String] = []
        var j = i + 1
        while j < min(lines.count, i + 4) {
            let ln = lines[j]
            let matchesLarge = ln.box.height > h * 1.15
            let matchesAllCaps = allowAllCapsSameHeight && isAllCapsTitle(ln.text)
                && (j == i + 1 || ln.box.minY - lines[j - 1].box.maxY < h * 1.8)
            if matchesLarge || matchesAllCaps {
                let k = titleKey(ln.text)
                if !k.isEmpty { parts.append(k) }
                j += 1
            } else {
                break
            }
        }
        return parts.joined(separator: " ")
    }

    private static func isAllCapsTitle(_ text: String) -> Bool {
        let letters = text.filter(\.isLetter)
        return letters.count >= 4 && !letters.contains(where: \.isLowercase)
    }

    /// Reject microscopic scan-dust / punctuation specks misclassified as superscript markers
    /// relative to the page's median line height (e.g. a 0.21x × 0.16x medH dust speck on U7XRGIGZ p96),
    /// while preserving real small-print superscripts (~0.35x+ medH).
    private static func isPlausibleBodyMarker(_ site: Site, medianLineHeight: CGFloat?) -> Bool {
        if let medH = medianLineHeight, medH > 0 {
            return !(site.box.height < medH * 0.25 && site.box.width < medH * 0.22)
        }
        return !(site.box.width < 0.0045 && site.box.height < 0.0055)
    }

    /// Reject standalone photo-plate / figure caption pages with no body prose: requires
    /// caption punctuation ("Plate 6.", "Figure 2:") and a compact caption layout band so a
    /// short prose page opening with "Figure 2 shows the distribution..." is never suppressed.
    private static func bodyMarkers(in col: Page, on page: Page, above cutoff: CGFloat) -> [Site] {
        guard !isPlateCaptionPage(page) else { return [] }
        let medH = medianHeight(col.lines)
        return col.markers.filter {
            $0.label.number != nil && $0.box.maxY < cutoff && isPlausibleBodyMarker($0, medianLineHeight: medH)
        }
    }

    private static func isPlateCaptionPage(_ page: Page) -> Bool {
        guard (1...6).contains(page.lines.count), let first = page.lines.first, let last = page.lines.last else {
            return false
        }
        let inCaptionBand = first.box.minY >= 0.55 || (last.box.maxY - first.box.minY) <= 0.16
        guard inCaptionBand else { return false }
        let trimmed = first.text.trimmingCharacters(in: .whitespaces).lowercased()
        return trimmed.prefixMatch(of: #/(?:plate|fig(?:ure)?|illustration|photo(?:graph)?|map)\s+[0-9ivxlc]+\s*[.:–—]/#) != nil
    }

    /// W49.proc-endnote-neon-fixes (P1.5) + W52.note-link-endnote-layouts: detect title-only chapters/essays
    /// from runs of consecutive body pages sharing the same running header (y < 0.12), falling back to
    /// alternating verso/recto parity runs (common in edited volumes where verso carries book title or author
    /// and recto carries the essay title).
    private static func detectRunningHeaderChapters(in bodyLogical: [LogicalPage]) -> [Chapter] {
        guard bodyLogical.count >= 6 else { return [] }
        let headers: [String?] = bodyLogical.map { lp in
            lp.page.lines
                .filter { $0.box.minY < 0.12 && $0.box.width >= 0.10 }
                .map { stripFolioFromHeading($0.text) }
                .first { $0.split(separator: " ").count >= 2 && !isOpenerHeading($0) }
        }
        func collectRuns(indices: [Int], minCount: Int, leadBack: Int) -> [Chapter] {
            var runs: [(title: String, start: Int, count: Int)] = []
            for idx in indices {
                guard let hdr = headers[idx] else { continue }
                if let last = runs.last, last.title == hdr {
                    runs[runs.count - 1].count += 1
                } else {
                    runs.append((hdr, max(0, idx - leadBack), 1))
                }
            }
            let valid = runs.filter { $0.count >= minCount }
            // Ignore a single book-title running header repeating on all pages.
            let distinctTitles = Set(valid.map(\.title))
            guard distinctTitles.count >= 2 else { return [] }
            return valid.map {
                Chapter(key: .titled($0.title), title: $0.title, startLogical: $0.start, isBareNumberOpener: false)
            }
        }
        let consecutive = collectRuns(indices: Array(bodyLogical.indices), minCount: 3, leadBack: 1)
        if !consecutive.isEmpty { return consecutive }
        let odd = collectRuns(indices: bodyLogical.indices.filter { $0 % 2 == 1 }, minCount: 2, leadBack: 1)
        let even = collectRuns(indices: bodyLogical.indices.filter { $0 % 2 == 0 }, minCount: 2, leadBack: 1)
        if !odd.isEmpty && even.isEmpty { return odd }
        if !even.isEmpty && odd.isEmpty { return even }
        // Both parities vary (e.g. verso = author, recto = essay title); recto is standard for essay titles.
        // Recto pages carry odd folios, whichever position the scan starts at.
        let folioVotes = bodyLogical.enumerated().compactMap { index, lp in
            pageFolio(in: lp.page).map { $0 % 2 == index % 2 }
        }
        return folioVotes.filter { $0 }.count * 2 >= folioVotes.count ? odd : even
    }

    /// W49.proc-endnote-neon-fixes (P1.5): O(M*K) Needleman-Wunsch Run-DP chapter aligner.
    private static func alignChaptersAndBlocks(
        chapters: [Chapter],
        blocks: [NoteBlock],
        bodyMarkersByChapter: [[(Page, Site)]]
    ) -> [(Int, Int)] {
        let m = chapters.count
        let k = blocks.count
        guard m > 0, k > 0 else { return [] }
        let negInf = -1e9
        var dp = Array(repeating: Array(repeating: negInf, count: k + 1), count: m + 1)
        var trace = Array(repeating: Array(repeating: 0, count: k + 1), count: m + 1) // 1=diag, 2=skipCh, 3=skipBlk
        dp[0][0] = 0
        for i in 1...m { dp[i][0] = Double(i) * -1.0; trace[i][0] = 2 }
        for j in 1...k { dp[0][j] = Double(j) * -1.0; trace[0][j] = 3 }

        for i in 1...m {
            for j in 1...k {
                let ch = chapters[i - 1]
                let blk = blocks[j - 1]
                let pairScore = chapterBlockScore(ch, blk, bodyMarkers: bodyMarkersByChapter[i - 1])
                var best = dp[i - 1][j] - 1.0
                var dir = 2
                if dp[i][j - 1] - 1.0 > best {
                    best = dp[i][j - 1] - 1.0
                    dir = 3
                }
                if pairScore > negInf / 2, dp[i - 1][j - 1] + pairScore > best {
                    best = dp[i - 1][j - 1] + pairScore
                    dir = 1
                }
                dp[i][j] = best
                trace[i][j] = dir
            }
        }
        var pairs: [(Int, Int)] = []
        var i = m, j = k
        while i > 0 || j > 0 {
            let dir = trace[i][j]
            if dir == 1 {
                pairs.append((i - 1, j - 1))
                i -= 1; j -= 1
            } else if dir == 2 {
                i -= 1
            } else {
                j -= 1
            }
        }
        return pairs.reversed()
    }

    private static func chapterBlockScore(_ ch: Chapter, _ blk: NoteBlock, bodyMarkers: [(Page, Site)]) -> Double {
        let negInf = -1e9
        // Hard conflict: both have explicit numbered keys that disagree.
        if case .numbered(let cn) = ch.key, case .numbered(let bn) = blk.key, cn != bn {
            return negInf
        }
        if case .named(let cn) = ch.key, case .named(let bn) = blk.key, cn != bn {
            return negInf
        }
        if case .appendix(let ca) = ch.key, case .appendix(let ba) = blk.key, ca != ba {
            return negInf
        }
        // Hard conflict: both supply explicit non-empty titles with zero token overlap
        // (preserves contrary-chapter-title safety rail).
        let sim = titleTokenSimilarity(ch.title, blk.title)
        if !ch.title.isEmpty, !blk.title.isEmpty, sim == 0 {
            return negInf
        }
        var score = 0.0
        if let bk = blk.key, bk == ch.key {
            score += 10.0
        } else if sim >= 0.45 {
            score += 6.0 * sim
        } else if blk.key != nil {
            // Incompatible explicit key types (e.g. .numbered vs .appendix) without strong title match.
            return negInf
        }
        let backSet = Set(blk.sites.compactMap(\.1.label.number))
        let bodyNums = bodyMarkers.compactMap(\.1.label.number)
        if !bodyNums.isEmpty, !backSet.isEmpty {
            let hits = bodyNums.filter { backSet.contains($0) }.count
            let ratio = Double(hits) / Double(bodyNums.count)
            score += 4.0 * ratio
            if let nMax = backSet.max() {
                let overshootNums = bodyNums.filter { $0 > nMax + 3 }
                let overshoot = overshootNums.count
                if overshoot > 0 {
                    // Allow an isolated OCR outlier, or sparse noise in a long sequence, when
                    // other markers support the alignment. When both the explicit section key and
                    // non-empty title corroborate the match, non-consecutive stray markers in a
                    // sparse chapter penalize without vetoing, while a competing consecutive run
                    // (3+ distinct numbers above nMax + 3) still vetoes the alignment.
                    let keyAndTitleConfirmed = blk.key == ch.key && !ch.title.isEmpty && !blk.title.isEmpty && sim >= 0.5
                    let sortedOver = Set(overshootNums).sorted()
                    var maxRun = 1
                    var curRun = 1
                    for pair in zip(sortedOver, sortedOver.dropFirst()) {
                        if pair.1 - pair.0 <= 2 {
                            curRun += 1
                            maxRun = max(maxRun, curRun)
                        } else {
                            curRun = 1
                        }
                    }
                    let hasCompetingRun = sortedOver.count >= 3 && maxRun >= 3
                    if !(keyAndTitleConfirmed && hits > 0 && !hasCompetingRun) {
                        guard hits > 0, overshoot == 1 || overshoot <= bodyNums.count / 10 else { return negInf }
                    }
                    score -= 4.0 * Double(overshoot) / Double(bodyNums.count)
                }
            }
        }
        return score > 0 ? score : negInf
    }

    private static func titleTokenSimilarity(_ a: String, _ b: String) -> Double {
        let stop: Set<String> = ["the", "a", "an", "of", "and", "in", "to", "for", "on", "with", "at", "by", "from"]
        let ta = Set(a.split(separator: " ").map(String.init)).subtracting(stop)
        let tb = Set(b.split(separator: " ").map(String.init)).subtracting(stop)
        guard !ta.isEmpty, !tb.isEmpty else { return 0 }
        let inter = Double(ta.intersection(tb).count)
        let denom = Double(min(ta.count, tb.count))
        return inter / denom
    }

    /// Used only after the explicit section keys agree. A running header can omit or shorten the title.
    private static func titlesAgreeForRunningHeader(_ a: String, _ b: String) -> Bool {
        a.isEmpty || b.isEmpty || a == b || titleTokenSimilarity(a, b) >= 0.6
    }

    /// W49.proc-endnote-neon-fixes (P2.7): synthesize a single missing anchor k between k-1 and k+1
    /// in the same column when body explicitly carries marker k in sequence.
    private static func interpolateMissingAnchors(
        in sites: [(Page, Site)],
        bodyLabels: Set<Int>
    ) -> [(Page, Site)] {
        guard sites.count >= 2, !bodyLabels.isEmpty else { return sites }
        var out: [(Page, Site)] = []
        out.reserveCapacity(sites.count + 4)
        for idx in sites.indices {
            let cur = sites[idx]
            out.append(cur)
            guard idx + 1 < sites.count else { continue }
            let next = sites[idx + 1]
            guard cur.0.index == next.0.index,
                  let n1 = cur.1.label.number,
                  let n2 = next.1.label.number,
                  n2 == n1 + 2 else { continue }
            let missing = n1 + 1
            guard bodyLabels.contains(missing),
                  let missingLabel = Label(String(missing)[...]) else { continue }
            let b1 = cur.1.box
            let b2 = next.1.box
            guard abs(b1.minX - b2.minX) < 0.08, b2.minY > b1.maxY else { continue }
            // A unique line at both numbered starts' indent can identify the missing note (S-091).
            // With no OCR lines in the gap, keep the geometric fallback.
            let gap = cur.0.lines.filter { ln in
                ln.box.midY > b1.maxY && ln.box.midY < b2.minY && abs(ln.box.minX - b1.minX) < 0.08
            }
            let midLine: Line?
            if gap.isEmpty {
                midLine = nil
            } else {
                let indentTolerance: CGFloat = 0.01
                let starts = gap.filter {
                    abs($0.box.minX - b1.minX) < indentTolerance && abs($0.box.minX - b2.minX) < indentTolerance
                }
                guard starts.count == 1, let start = starts.first else { continue }
                // A later line shifted right may be the missing start after OCR dropped its number.
                // The aligned line could be another paragraph of the preceding note.
                let rightEdgeOfStartIndent = min(b1.minX, b2.minX) + indentTolerance
                guard !gap.contains(where: {
                    $0.box.midY > start.box.midY && $0.box.minX >= rightEdgeOfStartIndent
                }) else { continue }
                midLine = start
            }
            let synthBox: CGRect
            if let midLine {
                synthBox = midLine.box
            } else {
                let midY = (b1.maxY + b2.minY) / 2.0
                let h = max(0.012, min(b1.height, (b2.minY - b1.maxY) * 0.8))
                synthBox = CGRect(x: b1.minX, y: max(b1.maxY, midY - h / 2.0),
                                  width: max(b1.width, 0.25), height: h)
            }
            out.append((cur.0, Site(label: missingLabel, box: synthBox)))
        }
        return out
    }

    /// W49.proc-endnote-links-recovery + W49.proc-endnote-neon-fixes: align backmatter endnotes
    /// organized by running page-range headers ("Notes to pp. 8–11") using per-page folios,
    /// interpolated garbled headers, 2-col backmatter splitting, ±1 folio slack, and gap interpolation.
    private struct RangedNote {
        let logicalIndex: Int
        let range: ClosedRange<Int>
        let page: Page
        let site: Site
        let observed: Bool
    }

    private static func pageRangeEndnotes(
        in pages: [Page],
        isTwoUp: Bool,
        logical: [LogicalPage]
    ) -> Endnotes? {
        guard pages.count >= 6 else { return nil }

        // P0.1: scan from logical.count / 5 (not / 2) so notes starting before 50% are never sliced off.
        let scanStart = max(1, logical.count / 5)
        var rangeByIndex: [Int: ClosedRange<Int>] = [:]
        for idx in scanStart..<logical.count {
            let p = logical[idx].page
            let topLines = p.lines.filter { $0.box.minY < 0.14 }
            if let rng = topLines.compactMap({ notesPageRange($0.text) }).first {
                rangeByIndex[idx] = rng
            }
        }
        let rangedIndices = rangeByIndex.keys.sorted()
        guard rangedIndices.count >= 3, let firstRanged = rangedIndices.first else { return nil }

        func notesHeadingIndex(beforeOrAt first: Int) -> Int? {
            (max(scanStart, first - 2)...first).reversed().first { index in
                let lines = logical[index].page.lines
                return lines.indices.contains { i in
                    let line = lines[i]
                    return line.box.minY >= 0.10 && isOpenerHeading(line.text) && isolatedOpener(i, in: lines)
                }
            }
        }
        let backStart = notesHeadingIndex(beforeOrAt: firstRanged) ?? firstRanged
        let bodyLogical = Array(logical[..<backStart])

        // R1: collect per-page known folios and global fallback offset.
        let printedFolios: [(slot: Int, folio: Int)] = bodyLogical.compactMap { lp in
            pageFolio(in: lp.page).map { (lp.slot, $0) }
        }
        let diffs = printedFolios.map { $0.folio - $0.slot }.sorted()
        guard diffs.count >= 5 else { return nil }
        let globalOffset = diffs[diffs.count / 2]
        let agreeing = diffs.filter { abs($0 - globalOffset) <= 1 }.count
        guard agreeing * 5 >= diffs.count * 2 else { return nil }

        // A misread folio cannot corroborate its own offset. Outside the dominant run,
        // require neighbouring folios to support a local change (for example after a plate).
        let knownFolios = printedFolios.filter { candidate in
            let offset = candidate.folio - candidate.slot
            if abs(offset - globalOffset) <= 2 { return true }
            return printedFolios.filter { other in
                other.slot != candidate.slot && abs(other.slot - candidate.slot) <= 8 &&
                    abs(other.folio - other.slot - offset) <= 1
            }.count >= 2
        }
        // Roman front matter forms a separate folio run. Require three agreeing printed folios
        // before projecting it onto nearby unread or misread headings.
        let romanFolios = bodyLogical.compactMap { lp in
            romanPageFolio(in: lp.page).map { (slot: lp.slot, offset: $0 - lp.slot) }
        }
        let romanRun = Dictionary(grouping: romanFolios, by: \.offset).values.first {
            $0.count >= 3 && $0.count * 2 > romanFolios.count
        } ?? []
        func resolvedFolio(for lp: LogicalPage) -> Int? {
            let nearest = knownFolios.min { abs($0.slot - lp.slot) < abs($1.slot - lp.slot) }
            let arabic = lp.slot + (nearest.map { $0.folio - $0.slot } ?? globalOffset)
            if arabic >= 1 { return arabic }
            guard let roman = romanRun.min(by: { abs($0.slot - lp.slot) < abs($1.slot - lp.slot) }),
                  abs(roman.slot - lp.slot) <= 4 else { return nil }
            let folio = lp.slot + roman.offset
            return (romanFolioBase + 1 ..< 0).contains(folio) ? folio : nil
        }

        // Collect all body marker numbers for gap interpolation.
        let allBodyMarkerNums = Set(bodyLogical.flatMap { $0.page.markers.compactMap(\.label.number) })

        func section(start: Int) -> Range<Int> {
            let end = logical.indices.dropFirst(start + 1).first { idx in
                let lines = logical[idx].page.lines
                return lines.indices.contains { i in
                    let line = lines[i]
                    return line.box.minY < 0.35 && isStopSectionHeading(line.text) && isolated(i, in: lines)
                } || (rangeByIndex[idx] == nil && notesHeadingIndex(beforeOrAt: idx) == idx)
            } ?? logical.count
            return start..<end
        }

        func anchors(in section: Range<Int>) -> [RangedNote] {
            let indices = rangedIndices.filter { section.contains($0) }
            guard let first = indices.first, let firstRange = rangeByIndex[first] else { return [] }
            let preferBare = sectionPrefersBareAnchors(in: Array(logical[section]), openerY: 0, isTwoUp: isTwoUp)
            return section.flatMap { idx -> [RangedNote] in
                let p = logical[idx].page
                let rng: ClosedRange<Int>
                if let explicit = rangeByIndex[idx] {
                    rng = explicit
                } else if idx < first {
                    let firstFolio = firstRange.lowerBound < 0 ? romanFolioBase + 1 : 1
                    rng = firstFolio...firstRange.upperBound
                } else if let prev = indices.last(where: { $0 < idx }).flatMap({ rangeByIndex[$0] }),
                          let next = indices.first(where: { $0 > idx }).flatMap({ rangeByIndex[$0] }),
                          prev.upperBound <= next.lowerBound + 2 {
                    // Interpolate only inside this copy of the section.
                    rng = min(prev.upperBound, next.lowerBound)...max(prev.upperBound, next.lowerBound)
                } else {
                    return []
                }
                let cols = isTwoUp ? [p] : splitColumnsSafe(in: p)
                return cols.flatMap { col in
                    let header = col.lines.first { $0.box.minY < 0.14 && notesPageRange($0.text) != nil }
                    let raw = backmatterAnchors(in: col, fromY: header?.box.maxY ?? 0.08, preferBare: preferBare)
                        .filter { $0.label.number != nil }.map { (p, $0) }
                    let cleaned = dropSingleOutOfOrderGlitch(raw)
                    return interpolateMissingAnchors(in: cleaned, bodyLabels: allBodyMarkerNums).map { _, site in
                        RangedNote(logicalIndex: idx, range: rng, page: p, site: site,
                                   observed: raw.contains { $0.1 == site })
                    }
                }
            }
        }

        let original = section(start: backStart)
        let originalRanged = rangedIndices.filter { original.contains($0) }
        guard originalRanged.count >= 3 else { return nil }
        var backAnchors = anchors(in: original)
        // A repeated range alone can be a range shared by adjacent note pages. Require a
        // separate Notes opener, aligned ranges, and matching OCR across the whole copy.
        for index in rangedIndices where index >= original.upperBound && rangeByIndex[index] == rangeByIndex[firstRanged] {
            guard let start = notesHeadingIndex(beforeOrAt: index), start >= original.upperBound,
                  start < index else { continue }
            let copy = section(start: start)
            let offset = start - original.lowerBound
            guard originalRanged.filter({ copy.contains($0 + offset) &&
                      rangeByIndex[$0] == rangeByIndex[$0 + offset] }).count * 5 >= originalRanged.count * 4,
                  equivalentNotesCopies(original, copy, in: logical) else { continue }
            let candidate = anchors(in: copy)
            // Keep one complete reading order. Prefer the copy with more observed note starts.
            func visibleStarts(_ notes: [RangedNote]) -> Int {
                Set(notes.filter(\.observed).map { [$0.logicalIndex, $0.site.label.number ?? 0] }).count
            }
            if visibleStarts(candidate) > visibleStarts(backAnchors) { backAnchors = candidate }
        }
        guard !backAnchors.isEmpty else { return nil }

        var result = Endnotes(startsAtPage: logical[backStart].page.index)
        result.backmatterOpener = result.startsAtPage
        var candidatePages = Array(repeating: Set<Int>(), count: backAnchors.count)
        var pairedPages = Array(repeating: Set<Int>(), count: backAnchors.count)
        var lastPageMaxOrdinal = -1
        for lp in bodyLogical {
            guard !isPlateCaptionPage(lp.page) else { continue }
            guard let folio = resolvedFolio(for: lp) else { continue }
            var covering = backAnchors.indices.filter { backAnchors[$0].range.contains(folio) }
            if covering.isEmpty {
                // R3: ±1 folio slack when a publisher running-head has a 1-page gap.
                covering = backAnchors.indices.filter {
                    let range = backAnchors[$0].range
                    return (range.lowerBound - 1)...(range.upperBound + 1) ~= folio
                }
            }
            guard !covering.isEmpty else { continue }
            result.labelsByBodyPage[lp.page.index, default: []].formUnion(covering.map { backAnchors[$0].site.label })
            for ordinal in covering { candidatePages[ordinal].insert(lp.page.index) }
            let bodyMarkers = (isTwoUp ? [lp.page] : splitColumnsSafe(in: lp.page)).flatMap { col -> [Site] in
                let cutoff = footnoteStart(in: col).map { col.lines[$0].box.minY } ?? 1
                let medH = medianHeight(col.lines)
                return col.markers.filter {
                    $0.label.number != nil && $0.box.maxY < cutoff && isPlausibleBodyMarker($0, medianLineHeight: medH)
                }
            }
            guard !bodyMarkers.isEmpty else { continue }
            let markersByLabel = Dictionary(grouping: bodyMarkers, by: \.label)
            let definitionsByLabel = Dictionary(grouping: covering) { backAnchors[$0].site.label }

            var candidates: [(marker: Site, page: Page, site: Site, ordinal: Int)] = []
            var runningMinOrd = lastPageMaxOrdinal
            for m in bodyMarkers {
                guard let hits = definitionsByLabel[m.label] else { continue }
                let ordinal: Int?
                if hits.count == 1 {
                    // A single printed definition cannot choose between two plausible glyphs.
                    guard markersByLabel[m.label]?.count == 1 else { continue }
                    ordinal = hits.first
                } else {
                    // R3: disambiguate boundary-folio overlap / mid-page chapter restart by ordinal monotonicity.
                    ordinal = hits.first { $0 > runningMinOrd }
                }
                guard let ordinal else { continue }
                let hit = backAnchors[ordinal]
                candidates.append((m, hit.page, hit.site, ordinal))
                runningMinOrd = max(runningMinOrd, ordinal)
            }
            guard !candidates.isEmpty else { continue }
            // R4: LIS over backmatter ordinal so 1 skewed/misread marker never nukes the whole half-page.
            let kept = longestIncreasingByOrdinal(candidates)
            for item in kept {
                result.links.append(link(item.marker, lp.page, item.site, item.page))
                pairedPages[item.ordinal].insert(lp.page.index)
            }
            if let mx = kept.map(\.ordinal).max() {
                lastPageMaxOrdinal = max(lastPageMaxOrdinal, mx)
            }
        }
        // A range identifies candidate folios, so a click on one folio cannot rule out a
        // missing glyph on the other folios. Keep those candidates available to the router.
        result.backmatterScopes = backAnchors.indices.map { ordinal in
            BackmatterScope(bodyPages: candidatePages[ordinal].subtracting(pairedPages[ordinal]).sorted(),
                            definitions: [backAnchors[ordinal].site.label], linked: [])
        }
        return result
    }

    private static func equivalentNotesCopies(_ original: Range<Int>, _ copy: Range<Int>,
                                              in logical: [LogicalPage]) -> Bool {
        guard abs(original.count - copy.count) <= 1 else { return false }
        func words(in index: Int) -> Set<String> {
            Set(logical[index].page.lines.flatMap { titleKey($0.text).split(separator: " ") }
                .filter { $0.count >= 3 }.map(String.init))
        }
        let pairs = zip(original, copy)
        let corroborated = pairs.filter { first, second in
            let a = words(in: first)
            let b = words(in: second)
            let inCommon = a.intersection(b).count
            return inCommon >= 12 && inCommon * 5 >= max(a.count, b.count) * 3
        }.count
        return corroborated * 5 >= original.count * 4
    }

    private static func longestIncreasingByOrdinal(
        _ items: [(marker: Site, page: Page, site: Site, ordinal: Int)]
    ) -> [(marker: Site, page: Page, site: Site, ordinal: Int)] {
        guard items.count >= 2 else { return items }
        var dp = Array(repeating: 1, count: items.count)
        var prev = Array(repeating: -1, count: items.count)
        var bestIdx = 0
        for i in 0..<items.count {
            for j in 0..<i where items[j].ordinal < items[i].ordinal {
                if dp[j] + 1 > dp[i] {
                    dp[i] = dp[j] + 1
                    prev[i] = j
                }
            }
            if dp[i] > dp[bestIdx] { bestIdx = i }
        }
        var out: [(marker: Site, page: Page, site: Site, ordinal: Int)] = []
        var cur = bestIdx
        while cur >= 0 {
            out.append(items[cur])
            cur = prev[cur]
        }
        return out.reversed()
    }

    /// Drop a lone out-of-order OCR-misread note number sandwiched between consecutive neighbors
    /// (e.g. "25, 16, 27" where Vision read "26." as "16.") so `interpolateMissingAnchors` can
    /// recover the true label on that line without discarding legitimate chapter restarts ("41, 1, 2").
    private static func dropSingleOutOfOrderGlitch(_ sites: [(Page, Site)]) -> [(Page, Site)] {
        guard sites.count >= 3 else { return sites }
        var out: [(Page, Site)] = []
        out.reserveCapacity(sites.count)
        for i in sites.indices {
            if i > 0, i + 1 < sites.count,
               let prev = sites[i - 1].1.label.number,
               let cur = sites[i].1.label.number,
               let next = sites[i + 1].1.label.number,
               next == prev + 2, cur != prev + 1 {
                continue
            }
            out.append(sites[i])
        }
        return out
    }

    /// Parse a trailing parenthesized page range on a Notes section heading, e.g.
    /// `"The Labour Party as Crucible (pp. 17-26)"` or `"（pp.205-13）"`.
    private static func inlinePageRange(_ text: String) -> ClosedRange<Int>? {
        var s = text.lowercased().trimmingCharacters(in: .whitespaces)
        s = s.replacingOccurrences(of: "（", with: "(").replacingOccurrences(of: "）", with: ")")
        s = s.replacing(#/([0-9])o/#, with: { "\($0.1)0" })
        s = s.replacing(#/o([0-9])/#, with: { "0\($0.1)" })
        guard let match = s.firstMatch(of: #/\(\s*p{1,2}\.?\s*([1-9][0-9]{0,3})(?:\s*[-–—~]\s*([0-9]{1,4}))?\s*\)\s*$/#),
              let lo = Int(match.1) else { return nil }
        guard let hiSub = match.2 else { return lo...lo }
        guard var hi = Int(hiSub) else { return nil }
        if hi < lo {
            let loStr = String(lo)
            let hiStr = String(hiSub)
            if hiStr.count < loStr.count,
               let expanded = Int(loStr.prefix(loStr.count - hiStr.count) + hiStr) {
                hi = expanded
            }
        }
        guard hi >= lo, hi - lo <= 80 else { return nil }
        return lo...hi
    }

    private typealias RangedBlock = (range: ClosedRange<Int>, sites: [(Page, Site)])

    /// Keeps the longest run of sections whose page ranges do not go backwards, so one misread heading cannot
    /// lock out the chapters after it. Notes under a dropped heading go to the section before it, unless they restart.
    private static func rangesInPageOrder(_ blocks: [RangedBlock]) -> [RangedBlock] {
        var best: [(count: Int, sites: Int, previous: Int?)] = []
        for (i, block) in blocks.enumerated() {
            let previous = blocks[..<i].indices.filter { blocks[$0].range.lowerBound <= block.range.lowerBound }
                .max { (best[$0].count, best[$0].sites) < (best[$1].count, best[$1].sites) }
            best.append(((previous.map { best[$0].count } ?? 0) + 1,
                         (previous.map { best[$0].sites } ?? 0) + block.sites.count, previous))
        }
        var kept = Set<Int>()
        var next = best.indices.max { (best[$0].count, best[$0].sites) < (best[$1].count, best[$1].sites) }
        while let i = next {
            kept.insert(i)
            next = best[i].previous
        }
        var result: [RangedBlock] = []
        for (i, block) in blocks.enumerated() {
            if kept.contains(i) {
                result.append(block)
            } else if !result.isEmpty, let first = block.sites.first?.1.label.number,
                      first > result[result.count - 1].sites.last?.1.label.number ?? 0 {
                result[result.count - 1].sites += block.sites
            }
        }
        return result
    }

    /// A page number in the running header of a Notes page, "242 Book Title" or "242" beside the title, reads like
    /// a note number. A note at the top of the page follows on from the note before it.
    private static func isRunningHeaderFolio(at index: Int, in lines: [Line], after previous: Int?) -> Bool {
        let line = lines[index]
        guard line.box.minY < 0.09 else { return false }
        let text = line.text.trimmingCharacters(in: .whitespaces)
        guard let match = text.prefixMatch(of: #/([1-9][0-9]{0,3})(?=$|\s+\p{L})/#),
              let number = Int(match.1), number > 1 else { return false }
        if match.0.count == text.count {
            let beside = lines.indices.filter {
                $0 != index && abs(lines[$0].box.midY - line.box.midY) <= line.box.height * 0.85
            }
            if beside.contains(where: { isOpenerHeading(lines[$0].text) }) { return true }
            guard !beside.isEmpty else { return false }
        }
        if let previous {
            if number > previous, number <= previous + 3 { return false }
            if number >= previous + 20 { return true }
        }
        let below = lines[(index + 1)...].filter { $0.box.minY >= line.box.maxY }
        guard let next = below.first else { return false }
        let gaps = zip(below, below.dropFirst()).map { $1.box.minY - $0.box.maxY }.filter { $0 > 0 }.sorted()
        return next.box.minY - line.box.maxY >= (gaps.isEmpty ? 0 : gaps[gaps.count / 2]) + line.box.height * 0.5
    }

    /// Backmatter Notes organized into essay/chapter sections headed with inline printed page spans
    /// such as `"Introduction: Reviewing Meritocracy (pp. 1-14)"`. Maps each Notes block directly
    /// to body pages whose verified printed folios fall inside its span.
    private static func inlineRangeEndnotes(
        backLogical: [LogicalPage],
        openerY: CGFloat,
        openerColumn: Int?,
        isTwoUp: Bool,
        bodyLogical: [LogicalPage],
        preferBare: Bool,
        startPageIndex: Int
    ) -> Endnotes? {
        guard bodyLogical.count >= 6 else { return nil }

        // Verify a consistent printed folio sequence on body pages (same gate as pageRangeEndnotes).
        let printedFolios: [(slot: Int, folio: Int)] = bodyLogical.compactMap { lp in
            pageFolio(in: lp.page).map { (lp.slot, $0) }
        }
        let diffs = printedFolios.map { $0.folio - $0.slot }.sorted()
        guard diffs.count >= 5 else { return nil }
        let globalOffset = diffs[diffs.count / 2]
        let agreeing = diffs.filter { abs($0 - globalOffset) <= 1 }.count
        guard agreeing * 5 >= diffs.count * 2 else { return nil }
        let knownFolios = printedFolios.filter { candidate in
            let offset = candidate.folio - candidate.slot
            if abs(offset - globalOffset) <= 2 { return true }
            return printedFolios.filter { other in
                other.slot != candidate.slot && abs(other.slot - candidate.slot) <= 8 &&
                    abs(other.folio - other.slot - offset) <= 1
            }.count >= 2
        }
        func resolvedFolio(for lp: LogicalPage) -> Int? {
            let nearest = knownFolios.min { abs($0.slot - lp.slot) < abs($1.slot - lp.slot) }
            let arabic = lp.slot + (nearest.map { $0.folio - $0.slot } ?? globalOffset)
            return arabic >= 1 ? arabic : nil
        }

        // Scan backmatter for inline "(pp. lo-hi)" section headings and their following note anchors.
        var blocks: [RangedBlock] = []
        var numbers: [Int] = []  // Notes read since the last heading.
        var lastNumber: Int?  // Not reset by a heading: numbering can run through the book.
        let bodyFolios = Set(bodyLogical.compactMap(resolvedFolio))

        // A wrapped citation, "University Press (pp. 15-20)", reads like a heading. A heading restarts the
        // numbering or has more space above it than the lines of a note have between them.
        func opensSection(_ range: ClosedRange<Int>, at j: Int, in col: Page, continuation: Bool,
                          leftMargin: CGFloat) -> Bool {
            if blocks.isEmpty && numbers.isEmpty { return true }
            let lines = col.lines
            func noteNumber(at index: Int) -> Int? {
                let line = lines[index]
                let site = anchor(line, in: col, allowRaised: true,
                                  allowBare: preferBare || line.box.minX <= leftMargin + 0.045,
                                  allowOCRDigitConfusions: true)
                    ?? hangingNumberAnchor(at: index, in: lines, leftMargin: leftMargin)
                    ?? ocrLeadingOneAnchor(line)
                return site?.label.number
            }
            if j + 1 < lines.count {
                var next = noteNumber(at: j + 1)
                if next == nil, j + 2 < lines.count,
                   abs(lines[j + 2].box.midY - lines[j + 1].box.midY) < lines[j + 1].box.height * 0.5 {
                    next = noteNumber(at: j + 2)
                }
                if let next, next == 1 || (next <= 3 && numbers.contains(next) && numbers.last != next - 1) { return true }
            }
            guard range.contains(where: bodyFolios.contains) else { return false }
            let atTop = continuation && lines[..<j].allSatisfy { $0.box.minY < 0.09 }
            if atTop, range.lowerBound > blocks.last?.range.upperBound ?? 0 { return true }

            let gaps = zip(lines, lines.dropFirst()).filter { $1.box.midY - $0.box.midY > $0.box.height * 0.5 }
                .map { $1.box.minY - $0.box.maxY }.sorted()
            guard !gaps.isEmpty else { return false }
            let lineGap = gaps[gaps.count / 4]
            // The title can wrap, so look for the space above its first line.
            for k in stride(from: j, through: max(1, j - 2), by: -1) where k > 0 {
                if k < j, noteNumber(at: k) != nil { return false }
                if lines[k].box.minY - lines[k - 1].box.maxY >= lineGap + lines[k].box.height * 0.5 { return true }
            }
            return false
        }
        outer: for (i, lp) in backLogical.enumerated() {
            let cols: [Page]
            if i == 0 && openerColumn != nil {
                cols = isTwoUp ? [lp.page] : splitColumnsSafe(in: lp.page)
            } else {
                cols = splitNotesColumns(in: lp.page, isTwoUp: isTwoUp) {
                    isOpenerHeading($0.text) || isStopSectionHeading($0.text) || inlinePageRange($0.text) != nil
                }
            }
            for (ci, col) in cols.enumerated() {
                if i == 0, let openerColumn, ci < openerColumn { continue }
                let minY: CGFloat
                if i == 0 {
                    if let openerColumn {
                        minY = (ci == openerColumn) ? openerY + 0.005 : 0.065
                    } else {
                        minY = openerY + 0.005
                    }
                } else {
                    minY = 0.065
                }
                let xs = col.lines.map(\.box.minX).sorted()
                let leftMargin = xs.isEmpty ? 0.0 : xs[xs.count / 10]
                for j in col.lines.indices {
                    let line = col.lines[j]
                    guard line.box.midY >= minY, line.box.midY <= 0.96 else { continue }
                    if line.box.minY < 0.09, isOpenerHeading(line.text) { continue }
                    let headingIsolated = col.lines.count == 1 || isolated(j, in: col.lines)
                    if isStopSectionHeading(line.text), headingIsolated { break outer }

                    let allowBare = preferBare || line.box.minX <= leftMargin + 0.045
                    let site = anchor(line, in: col, allowRaised: true, allowBare: allowBare,
                                      allowOCRDigitConfusions: true)
                        ?? hangingNumberAnchor(at: j, in: col.lines, leftMargin: leftMargin)
                    let trimmed = line.text.trimmingCharacters(in: .whitespaces)
                    let startsLikeHeading = trimmed.first.map { $0.isUppercase || $0 == "(" || $0 == "（" } ?? false
                    if site == nil,
                       let rng = inlinePageRange(trimmed),
                       headingIsolated || (startsLikeHeading && line.box.minX <= leftMargin + 0.03),
                       opensSection(rng, at: j, in: col, continuation: i > 0, leftMargin: leftMargin) {
                        blocks.append((range: rng, sites: []))
                        numbers = []
                    } else if let site, !(i > 0 && isRunningHeaderFolio(at: j, in: col.lines, after: lastNumber)) {
                        if let number = site.label.number {
                            numbers.append(number)
                            lastNumber = number
                        }
                        if !blocks.isEmpty { blocks[blocks.count - 1].sites.append((lp.page, site)) }
                    }
                }
            }
        }
        let populatedBlocks = rangesInPageOrder(blocks.filter { !$0.sites.isEmpty })
        guard populatedBlocks.count >= 3 else { return nil }

        struct CandidateLink {
            let blockIndex: Int
            let sourcePage: Page
            let marker: Site
            let targetPage: Page
            let note: Site
        }
        struct MarkerKey: Hashable {
            let pageIndex: Int
            let label: String
            let x: Int
            let y: Int
            init(_ pageIndex: Int, _ site: Site) {
                self.pageIndex = pageIndex
                self.label = site.label.value
                self.x = Int((site.box.minX * 10_000).rounded())
                self.y = Int((site.box.minY * 10_000).rounded())
            }
        }

        var result = Endnotes(startsAtPage: startPageIndex)
        result.backmatterOpener = startPageIndex
        var pendingLinks: [CandidateLink] = []
        var blockScopes: [(bodyPages: [Int], definitions: Set<Label>)] = []
        var prevMaxNoteNum = 0

        for block in populatedBlocks {
            let slice = bodyLogical.filter { lp in
                guard let f = resolvedFolio(for: lp) else { return false }
                return block.range.contains(f)
            }
            guard !slice.isEmpty else { continue }
            let markers = slice.flatMap { lp -> [(Page, Site)] in
                guard !isPlateCaptionPage(lp.page) else { return [] }
                let cols = isTwoUp ? [lp.page] : splitColumnsSafe(in: lp.page)
                return cols.flatMap { col -> [(Page, Site)] in
                    let cutoff = footnoteStart(in: col).map { col.lines[$0].box.minY } ?? 1
                    let medH = medianHeight(col.lines)
                    return col.markers.filter {
                        $0.label.number != nil && $0.box.maxY < cutoff && isPlausibleBodyMarker($0, medianLineHeight: medH)
                    }.map { (lp.page, $0) }
                }
            }
            let bodyNums = Set(markers.compactMap(\.1.label.number))
            let cleanedSites = longestIncreasingSites(block.sites)
            let notes = interpolateMissingAnchors(in: cleanedSites, bodyLabels: bodyNums)
            let possible = Set(notes.map(\.1.label))
            for lp in slice { result.labelsByBodyPage[lp.page.index, default: []].formUnion(possible) }
            guard !notes.isEmpty, let firstNum = notes.first?.1.label.number else { continue }
            let continuesPrevious = prevMaxNoteNum > 0 && firstNum >= prevMaxNoteNum + 1 && firstNum <= prevMaxNoteNum + 3
            guard firstNum <= 3 || continuesPrevious else { continue }
            if let maxN = notes.compactMap(\.1.label.number).max() {
                prevMaxNoteNum = maxN
            }
            let targets = Dictionary(notes.map { ($0.1.label, $0) }, uniquingKeysWith: { first, _ in first })
            let inRange = markers.filter { targets[$0.1.label] != nil }
            let matched = resolveBodyMarkersLIS(inRange)
            let minNeeded = notes.count == 1 ? 1 : 2
            var accepted: [(Page, Site)] = []
            if matched.count >= minNeeded, matched.count * 2 >= inRange.count {
                let local = slice.reduce(into: [Int: Set<Label>]()) { byPage, lp in
                    if let index = footnoteStart(in: lp.page) {
                        byPage[lp.page.index, default: []].formUnion(localAnchors(in: lp.page, from: index).map(\.label))
                    }
                }
                accepted = matched.filter { local[$0.0.index]?.contains($0.1.label) != true }
            }
            // Skipped blocks have no scope, so links refer to the scope's own position.
            let scopeIndex = blockScopes.count
            for (page, marker) in accepted {
                if let target = targets[marker.label] {
                    pendingLinks.append(CandidateLink(
                        blockIndex: scopeIndex,
                        sourcePage: page,
                        marker: marker,
                        targetPage: target.0,
                        note: target.1
                    ))
                }
            }
            blockScopes.append((bodyPages: Set(slice.map(\.page.index)).sorted(), definitions: Set(targets.keys)))
        }

        // Drop any body marker claimed by more than one overlapping printed-range block.
        var claimsByMarker: [MarkerKey: Int] = [:]
        for cand in pendingLinks {
            claimsByMarker[MarkerKey(cand.sourcePage.index, cand.marker), default: 0] += 1
        }
        let unambiguous = pendingLinks.filter { claimsByMarker[MarkerKey($0.sourcePage.index, $0.marker)] == 1 }
        result.links = unambiguous.map { link($0.marker, $0.sourcePage, $0.note, $0.targetPage) }
        var linkedByBlock: [Int: [(Int, Label)]] = [:]
        for cand in unambiguous {
            linkedByBlock[cand.blockIndex, default: []].append((cand.sourcePage.index, cand.marker.label))
        }
        result.backmatterScopes = blockScopes.enumerated().map { idx, info in
            BackmatterScope(bodyPages: info.bodyPages, definitions: info.definitions, linked: linkedByBlock[idx] ?? [])
        }
        return result.backmatterScopes.isEmpty ? nil : result
    }

    private static func notesPageRange(_ text: String) -> ClosedRange<Int>? {
        // R2: substring match tolerating merged folios ("358 Notes to pp. 52-60") and OCR O->0 / ~->-.
        var s = text.lowercased().trimmingCharacters(in: .whitespaces)
        // Normalize digit-adjacent OCR "o" -> "0" (e.g. "52-6o" -> "52-60") without regex lookbehind.
        s = s.replacing(#/([0-9])o/#, with: { "\($0.1)0" })
        s = s.replacing(#/o([0-9])/#, with: { "0\($0.1)" })
        s = normalizeRomanFolio(s)
        if let match = s.firstMatch(of: #/notes\s+(?:to|for|on)\s+(?:pages?\s+|pp?\.\s*)([ivxlc]+)(?:\s*[-–—~]\s*([ivxlc]+|[1-9][0-9]{0,3}))?\b(?!\s*[-–—~])/#),
           let lo = romanFolio(match.1) {
            guard let end = match.2 else { return lo...lo }
            guard let hi = romanFolio(end) ?? Int(end), hi >= lo,
                  hi < 0 || (1...80).contains(hi) else { return nil }
            return lo...hi
        }
        let match = s.firstMatch(of: #/notes\s+(?:to|for|on)\s*p{1,2}\.?\s*([1-9][0-9]{0,3})(?:\s*[-–—~]\s*([0-9]{1,4}))?/#)
            ?? s.firstMatch(of: #/notes\s+(?:to|for|on)\s+pages?\s+([1-9][0-9]{0,3})(?:\s*[-–—~]\s*([0-9]{1,4}))?/#)
        guard let match, let lo = Int(match.1) else { return nil }
        guard let hiSub = match.2 else { return lo...lo }
        guard var hi = Int(hiSub) else { return nil }
        if hi < lo {
            let loStr = String(lo)
            let hiStr = String(hiSub)
            if hiStr.count < loStr.count,
               let expanded = Int(loStr.prefix(loStr.count - hiStr.count) + hiStr) {
                hi = expanded
            }
        }
        guard hi >= lo, hi - lo <= 80 else { return nil }
        return lo...hi
    }

    // Negative ordinals keep Roman i...xcix before Arabic 1, including a running heading
    // such as "Notes to Pages xxvii–4" at the transition between the two sequences.
    private static let romanFolioBase = -100

    private static func normalizeRomanFolio(_ text: String) -> String {
        text.replacingOccurrences(of: "х", with: "x").replacingOccurrences(of: "і", with: "i")
    }

    private static func romanFolio(_ text: Substring) -> Int? {
        guard !text.isEmpty, text.wholeMatch(of: #/(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})/#) != nil else { return nil }
        let values = text.compactMap { ["i": 1, "v": 5, "x": 10, "l": 50, "c": 100][$0] }
        let subtract = zip(values, values.dropFirst()).filter { $0 < $1 }.reduce(0) { $0 + $1.0 }
        return romanFolioBase + values.reduce(0, +) - 2 * subtract
    }

    private static func romanPageFolio(in page: Page) -> Int? {
        for line in page.lines.prefix(while: { $0.box.minY < 0.12 }) {
            let parts = normalizeRomanFolio(line.text.lowercased()).split(separator: ":", maxSplits: 1)
            guard parts.count == 2 || line.box.width < 0.12 else { continue }
            let candidates = parts.compactMap { romanFolio($0.trimmingCharacters(in: .whitespaces)[...]) }
            if candidates.count == 1 { return candidates.first }
        }
        return nil
    }

    private static func pageFolio(in page: Page) -> Int? {
        let bottomEdge = page.lines.map(\.box.maxY).max() ?? 1.0
        let candidates = page.lines.compactMap { line -> Int? in
            let atBottomEdge = line.box.maxY > 0.90 || (line.box.maxY > 0.82 && line.box.maxY >= bottomEdge - 0.025)
            guard (line.box.minY < 0.12 || atBottomEdge), line.box.width < 0.12 else { return nil }
            let trimmed = line.text.trimmingCharacters(in: .whitespaces)
            guard let n = Int(trimmed), (1...9999).contains(n), String(n) == trimmed else { return nil }
            return n
        }
        if candidates.count == 1 { return candidates.first }
        guard candidates.isEmpty else { return nil }
        // Vision may keep the folio and the running title in one line. Use only a
        // number at a line edge high on the page, and validate it against the folio run.
        for line in page.lines.prefix(while: { $0.box.minY < 0.14 }) {
            let text = line.text.trimmingCharacters(in: .whitespaces)
            let match = text.wholeMatch(of: #/([1-9][0-9]{0,3})\s+\p{L}[^0-9]*/#)
                ?? text.wholeMatch(of: #/([1-9][0-9]{0,3})\s*[:/|]\s*\p{L}[^0-9]*/#)
            if let match, let folio = Int(match.1) { return folio }
            if let match = text.wholeMatch(of: #/[^0-9]*\p{L}(?:\s+|\s*[:/|]\s*)([1-9][0-9]{0,3})/#),
               let folio = Int(match.1) { return folio }
        }
        return nil
    }

    /// W49.proc-endnote-neon-fixes (A1): section-level style voting between strict ("1. Text")
    /// and bare ("1 Text") anchors so 1-2 wrapped lines never wipe out a bare-anchor Notes section.
    private static func sectionPrefersBareAnchors(
        in backLogical: [LogicalPage],
        openerY: CGFloat,
        openerColumn: Int? = nil,
        isTwoUp: Bool
    ) -> Bool {
        var strictTotal = 0
        var bareOnlyTotal = 0
        for (i, lp) in backLogical.prefix(12).enumerated() {
            let cols = isTwoUp ? [lp.page] : splitColumnsSafe(in: lp.page)
            for (ci, col) in cols.enumerated() {
                if i == 0, let openerColumn, ci < openerColumn { continue }
                let minY: CGFloat
                if i == 0 && openerY > 0 {
                    if let openerColumn {
                        minY = (ci == openerColumn) ? openerY + 0.005 : 0.08
                    } else {
                        minY = openerY + 0.005
                    }
                } else {
                    minY = 0.08
                }
                let slice = col.lines.filter { $0.box.midY >= minY && $0.box.midY <= 0.96 }
                guard !slice.isEmpty else { continue }
                let xs = slice.map(\.box.minX).sorted()
                let leftMargin = xs[xs.count / 10]
                for ln in slice {
                    let s = anchor(ln, in: col, allowRaised: true, allowBare: false)
                    if s != nil {
                        strictTotal += 1
                    } else if ln.box.minX <= leftMargin + 0.045,
                              anchor(ln, in: col, allowRaised: true, allowBare: true) != nil {
                        bareOnlyTotal += 1
                    }
                }
            }
        }
        return bareOnlyTotal > strictTotal
    }

    /// W52.note-link-endnote-layouts: in hanging-indent Notes columns, Vision often splits the
    /// note number ("16") into its own narrow left-margin line beside the note's first text line.
    private static func hangingNumberAnchor(at index: Int, in lines: [Line], leftMargin: CGFloat) -> Site? {
        let line = lines[index]
        guard line.box.minX <= leftMargin + 0.045, line.box.width <= 0.06 else { return nil }
        let trimmed = line.text.trimmingCharacters(in: .whitespaces)
        guard let match = trimmed.wholeMatch(of: #/([1-9][0-9]{0,2})[.):]?/#),
              let label = Label(match.1) else { return nil }
        let siblings = lines.indices.compactMap { j -> Line? in
            guard j != index else { return nil }
            let other = lines[j]
            guard other.box.minX >= line.box.maxX - 0.01,
                  other.box.minX <= line.box.maxX + 0.06,
                  abs(other.box.midY - line.box.midY) <= max(line.box.height, other.box.height) * 0.85
            else { return nil }
            let t = other.text.trimmingCharacters(in: .whitespaces)
            guard t.prefixMatch(of: #/[\p{L}"'“‘(\[]/#) != nil else { return nil }
            return other
        }
        guard let textLine = siblings.min(by: { $0.box.minX < $1.box.minX }) else { return nil }
        return Site(label: label, box: line.box.union(textLine.box))
    }

    private static func backmatterAnchors(in page: Page, fromY: CGFloat, preferBare: Bool) -> [Site] {
        let slice = page.lines.filter { $0.box.midY >= fromY && $0.box.midY <= 0.96 }
        guard !slice.isEmpty else { return [] }
        let xs = slice.map(\.box.minX).sorted()
        let leftMargin = xs[xs.count / 10]
        let strict = slice.indices.compactMap { j -> Site? in
            anchor(slice[j], in: page, allowRaised: true, allowBare: false)
                ?? hangingNumberAnchor(at: j, in: slice, leftMargin: leftMargin)
        }
        if !preferBare && strict.count >= 2 { return strict }
        let bare = slice.indices.compactMap { j -> Site? in
            let line = slice[j]
            if line.box.minX <= leftMargin + 0.045,
               let site = anchor(line, in: page, allowRaised: true, allowBare: true)
                    ?? hangingNumberAnchor(at: j, in: slice, leftMargin: leftMargin) {
                return site
            }
            return anchor(line, in: page, allowRaised: true, allowBare: false)
        }
        if preferBare { return bare.isEmpty ? strict : bare }
        return bare.count > strict.count ? bare : strict
    }

    private static func flatNoteSites(
        in backLogical: [LogicalPage],
        openerY: CGFloat,
        openerColumn: Int? = nil,
        isTwoUp: Bool,
        preferBare: Bool
    ) -> [(Page, Site)] {
        var sites: [(Page, Site)] = []
        for (i, lp) in backLogical.enumerated() {
            let cols: [Page]
            if i == 0 && openerColumn != nil {
                cols = isTwoUp ? [lp.page] : splitColumnsSafe(in: lp.page)
            } else {
                cols = splitNotesColumns(in: lp.page, isTwoUp: isTwoUp) {
                    isOpenerHeading($0.text) || isStopSectionHeading($0.text)
                }
            }
            for (ci, col) in cols.enumerated() {
                if i == 0, let openerColumn, ci < openerColumn { continue }
                let minY: CGFloat
                if i == 0 {
                    if let openerColumn {
                        minY = (ci == openerColumn) ? openerY + 0.005 : 0.08
                    } else {
                        minY = openerY + 0.005
                    }
                } else {
                    minY = 0.08
                }
                let xs = col.lines.map(\.box.minX).sorted()
                let leftMargin = xs.isEmpty ? 0.0 : xs[xs.count / 10]
                var stopped = false
                for j in col.lines.indices {
                    let line = col.lines[j]
                    guard line.box.midY >= minY, line.box.midY <= 0.96 else { continue }
                    if isStopSectionHeading(line.text),
                       col.lines.count == 1 || isolated(j, in: col.lines) {
                        stopped = true
                        break
                    }
                    let allowBare = preferBare && line.box.minX <= leftMargin + 0.045
                    if let site = anchor(line, in: col, allowRaised: true, allowBare: allowBare,
                                         allowOCRDigitConfusions: true)
                        ?? hangingNumberAnchor(at: j, in: col.lines, leftMargin: leftMargin) {
                        sites.append((lp.page, site))
                    }
                }
                if stopped { return sites }
            }
        }
        return sites
    }

    private static func noteBlocks(
        in backLogical: [LogicalPage],
        openerY: CGFloat,
        openerColumn: Int? = nil,
        isTwoUp: Bool,
        chapters: [Chapter],
        preferBare: Bool
    ) -> [NoteBlock] {
        var blocks: [NoteBlock] = []
        var pendingLeadingOne: (Page, Site)?
        var lastNumber: Int? { blocks.last { !$0.sites.isEmpty }?.sites.last?.1.label.number }
        // "242 Notes to Chapter 2" at the top of a page is the heading merged with the page number.
        func headingText(at index: Int, in lines: [Line], atTop: Bool) -> String {
            let text = lines[index].text.trimmingCharacters(in: .whitespaces)
            guard atTop else { return text }
            if let match = text.wholeMatch(of: #/[1-9][0-9]{0,3}\s+(\p{L}.*)/#),
               isRunningHeaderFolio(at: index, in: lines, after: lastNumber) {
                let rest = String(match.1)
                if rest.lowercased().hasPrefix("notes ") || sectionHeading(rest) != nil { return rest }
            }
            if let match = text.wholeMatch(of: #/(.*\S)\s+[1-9][0-9]{1,3}/#),
               let (key, _) = notesHeading(String(match.1), chapters: chapters) {
                // The number can be the section's own: "Appendix 12".
                let whole = notesHeading(text, chapters: chapters)
                if whole == nil || whole?.0 == key { return String(match.1) }
            }
            return text
        }
        for (i, lp) in backLogical.enumerated() {
            let cols: [Page]
            if i == 0 && openerColumn != nil {
                cols = isTwoUp ? [lp.page] : splitColumnsSafe(in: lp.page)
            } else {
                cols = splitNotesColumns(in: lp.page, isTwoUp: isTwoUp) { line in
                    let index = lp.page.lines.firstIndex { $0.box == line.box }
                    let text = index.map { headingText(at: $0, in: lp.page.lines, atTop: line.box.minY < 0.10) } ?? line.text
                    return isOpenerHeading(line.text) || isStopSectionHeading(line.text)
                        || notesHeading(text, chapters: chapters) != nil
                }
            }
            for (ci, col) in cols.enumerated() {
                if i == 0, let openerColumn, ci < openerColumn { continue }
                let minY: CGFloat
                if i == 0 {
                    if let openerColumn {
                        minY = (ci == openerColumn) ? openerY + 0.005 : 0.065
                    } else {
                        minY = openerY + 0.005
                    }
                } else {
                    minY = 0.065
                }
                let xs = col.lines.map(\.box.minX).sorted()
                let leftMargin = xs.isEmpty ? 0.0 : xs[xs.count / 10]
                func isFolio(_ line: Line, beside heading: Line) -> Bool {
                    i > 0 && line.box.minY < 0.09
                        && abs(heading.box.midY - line.box.midY) <= line.box.height * 0.85
                        && (line.box.maxX <= heading.box.minX || heading.box.maxX <= line.box.minX)
                        && isFolioToken(line.text.trimmingCharacters(in: .whitespaces)[...])
                }
                func noteAnchor(at index: Int) -> Site? {
                    let line = col.lines[index]
                    // A folio beside a running heading looks like a detached hanging note number.
                    for neighbor in [index - 1, index + 1] where col.lines.indices.contains(neighbor) {
                        let heading = col.lines[neighbor]
                        if isFolio(line, beside: heading),
                           isOpenerHeading(heading.text) || notesHeading(heading.text, chapters: chapters) != nil {
                            return nil
                        }
                    }
                    if i > 0, isRunningHeaderFolio(at: index, in: col.lines, after: lastNumber) {
                        return nil
                    }
                    let allowBare = preferBare || line.box.minX <= leftMargin + 0.045
                    return anchor(line, in: col, allowRaised: true, allowBare: allowBare,
                                  allowOCRDigitConfusions: true)
                        ?? hangingNumberAnchor(at: index, in: col.lines, leftMargin: leftMargin)
                }
                for j in col.lines.indices {
                    let line = col.lines[j]
                    guard line.box.midY >= minY, line.box.midY <= 0.96 else { continue }
                    if line.box.minY < 0.09, isOpenerHeading(line.text) { continue }
                    let headingIsolated = col.lines.count == 1 || isolated(j, in: col.lines)
                    if isStopSectionHeading(line.text), headingIsolated { return blocks }
                    let beforeGap = j == 0 ? line.box.minY : line.box.minY - col.lines[j - 1].box.maxY
                    let atContinuationTop = i > 0 && line.box.minY < 0.10 && col.lines[..<j].allSatisfy {
                        $0.box.midY < minY || ($0.box.minY < 0.09
                            && (isOpenerHeading($0.text)
                                || isFolioToken($0.text.trimmingCharacters(in: .whitespaces)[...])))
                    }
                    var nextIndex = j + 1
                    if atContinuationTop, col.lines.indices.contains(nextIndex),
                       isFolio(col.lines[nextIndex], beside: line) {
                        nextIndex += 1
                    }
                    let tightNotesHeading = (line.box.width < 0.45 || atContinuationTop)
                        && (beforeGap >= line.box.height * 0.95 || atContinuationTop)
                        && (nextIndex == col.lines.count
                            || col.lines[nextIndex].box.minY >= line.box.maxY - line.box.height * 0.15)
                    let wrappedAllCapsHeading: Bool
                    if !headingIsolated && !tightNotesHeading,
                       beforeGap >= line.box.height * 0.65,
                       col.lines.indices.contains(j + 1),
                       isAllCapsTitle(col.lines[j + 1].text),
                       noteAnchor(at: j + 1) == nil {
                        let nextLine = col.lines[j + 1]
                        let afterNext = j + 2 < col.lines.count
                            ? col.lines[j + 2].box.minY - nextLine.box.maxY
                            : 1 - nextLine.box.maxY
                        wrappedAllCapsHeading = afterNext >= nextLine.box.height * 0.25
                    } else {
                        wrappedAllCapsHeading = false
                    }
                    let explicitHeadingBeforeNoteOne = !headingIsolated && !tightNotesHeading && !wrappedAllCapsHeading
                        && beforeGap >= line.box.height * 0.40
                        && col.lines.indices.contains(nextIndex)
                        && col.lines[nextIndex].box.minY >= line.box.maxY - line.box.height * 0.15
                        && noteAnchor(at: nextIndex)?.label.number == 1
                        && sectionHeading(line.text, allowOCRDigitConfusions: true) != nil
                    if headingIsolated || tightNotesHeading || wrappedAllCapsHeading || explicitHeadingBeforeNoteOne,
                       let (secKey, secTitle) = notesHeading(headingText(at: j, in: col.lines, atTop: atContinuationTop), chapters: chapters) {
                        if atContinuationTop, let last = blocks.last, last.key == secKey,
                           titlesAgreeForRunningHeader(secTitle, last.title) {
                            // A repeated running header continues the current block unless the
                            // next note restarts a low number already seen in that block.
                            let nextNumber = col.lines.indices.contains(nextIndex) ? noteAnchor(at: nextIndex)?.label.number : nil
                            let restarts = nextNumber.map { number in
                                number <= 2 && last.sites.contains { $0.1.label.number == number }
                            } ?? false
                            if !restarts { continue }
                        }
                        blocks.append(NoteBlock(key: secKey, title: secTitle))
                        pendingLeadingOne = nil
                    } else if !blocks.isEmpty {
                        if let site = noteAnchor(at: j) {
                            if let pending = pendingLeadingOne {
                                if blocks[blocks.count - 1].sites.isEmpty, site.label.number == 2 {
                                    blocks[blocks.count - 1].sites.append(pending)
                                }
                                pendingLeadingOne = nil
                            }
                            blocks[blocks.count - 1].sites.append((lp.page, site))
                        } else if blocks[blocks.count - 1].sites.isEmpty,
                                  pendingLeadingOne == nil,
                                  let firstOne = ocrLeadingOneAnchor(line) {
                            // On worn/1-bit scans Vision often reads leading "1." as "I." or "l." at the
                            // start of a chapter's Notes block; keep pending and confirm only if note 2 follows.
                            pendingLeadingOne = (lp.page, firstOne)
                        }
                    }
                }
            }
        }
        return blocks
    }

    private static func isolated(_ i: Int, in lines: [Line]) -> Bool {
        let box = lines[i].box
        let before = i == 0 ? box.minY : box.minY - lines[i - 1].box.maxY
        let after = i + 1 == lines.count ? 1 - box.maxY : lines[i + 1].box.minY - box.maxY
        return before >= box.height * 0.65 && after >= box.height * 0.45
    }

    private static func notesHeading(_ text: String, chapters: [Chapter]) -> (SectionKey, String)? {
        var cleaned = text.lowercased().trimmingCharacters(in: .whitespaces)
        // Strip leading "Notes to/for/on [the] " and trailing "(pp. 12-45)" page spans.
        cleaned = cleaned.replacing(#/^notes\s+(?:to|for|on)\s+(?:the\s+)?/#, with: "")
        cleaned = cleaned.replacing(#/\s*\(?\s*p{1,2}\.?\s*[0-9]+(?:\s*[-–—]\s*[0-9]+)?\s*\)?$/#, with: "")
        if let (key, title) = sectionHeading(cleaned, allowOCRDigitConfusions: true) {
            return (key, title)
        }
        // Bare numbered heading ("1. Early History" or "1 THE PATHOS OF SCIENCE") matching a body chapter title.
        if let match = cleaned.wholeMatch(of: #/([1-9][0-9]?)\.?\s+(.+)/#), let number = Int(match.1) {
            let title = titleKey(String(match.2))
            if title.split(separator: " ").count >= 2,
               chapters.contains(where: { $0.key == .numbered(number) && titleTokenSimilarity($0.title, title) >= 0.5 }) {
                return (.numbered(number), title)
            }
        }
        // Title-only backmatter heading matching a detected body chapter title.
        let keyTitle = titleKey(cleaned)
        if keyTitle.split(separator: " ").count >= 2,
           let matched = chapters.first(where: { !$0.title.isEmpty && titleTokenSimilarity($0.title, keyTitle) >= 0.6 }) {
            return (matched.key, keyTitle)
        }
        return nil
    }

    private static func sectionHeading(_ text: String, allowOCRDigitConfusions: Bool = false) -> (SectionKey, String)? {
        let key = titleKey(text)
        // Numbered chapters: Chapter / Ch. / Chap. / Chapitre / Kapitel
        if key.hasPrefix("ch") || key.hasPrefix("kapitel"),
           let match = key.wholeMatch(of: #/(?:chapter|chap|ch|chapitre|kapitel)\s+([a-z0-9]+)(?:\s+(.+))?/#),
           let number = chapterNumber(String(match.1), allowOCRDigitConfusions: allowOCRDigitConfusions) {
            return (.numbered(number), match.2.map(String.init) ?? "")
        }
        // Named front/back sections
        let namedKeys = ["introduction", "prologue", "preface", "conclusion", "epilogue", "afterword", "postscript"]
        for name in namedKeys {
            if key == name { return (.named(name), "") }
            if key.hasPrefix(name + " ") {
                return (.named(name), String(key.dropFirst(name.count + 1)))
            }
        }
        // Appendix [A-Z / 1-9]
        if key.hasPrefix("appendix"),
           let match = key.wholeMatch(of: #/appendix(?:\s+([a-z]|[1-9][0-9]?))?(?:\s+(.+))?/#) {
            let id = match.1.map(String.init) ?? ""
            return (.appendix(id), match.2.map(String.init) ?? "")
        }
        return nil
    }

    private static func bareChapterOpener(_ text: String) -> Int? {
        let key = titleKey(text)
        guard !key.contains(" ") else { return nil }
        return chapterNumber(key)
    }

    private static func chapterNumber(_ s: String, allowOCRDigitConfusions: Bool = false) -> Int? {
        if let n = Int(s), (1...99).contains(n) { return n }
        let words = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
                     "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen",
                     "eighteen", "nineteen", "twenty"]
        let romans = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii",
                      "xiii", "xiv", "xv", "xvi", "xvii", "xviii", "xix", "xx"]
        if let idx = words.firstIndex(of: s) ?? romans.firstIndex(of: s) {
            return idx + 1
        }
        guard allowOCRDigitConfusions else { return nil }
        // Single-character OCR digit confusions after an explicit "Chapter " prefix (e.g. "CHAPTER S" -> 5).
        if s == "s" { return 5 }
        if s == "l" { return 1 }
        if s.count == 2, s.contains(where: \.isNumber) {
            let mapped = String(s.map { ch -> Character in
                switch ch {
                case "i", "l": return "1"
                case "o": return "0"
                case "s": return "5"
                default: return ch
                }
            })
            if let n = Int(mapped), (1...99).contains(n) { return n }
        }
        return nil
    }

    private static func titleKey(_ text: String) -> String {
        let key = text.lowercased().split { !$0.isLetter && !$0.isNumber }.joined(separator: " ")
        return key.replacingOccurrences(of: "c h a p t e r ", with: "chapter ")
    }

    private static func medianHeight(_ lines: [Line]) -> CGFloat? {
        let heights = lines.filter { $0.text.count > 14 }.map(\.box.height).sorted()
        return heights.isEmpty ? nil : heights[heights.count / 2]
    }

    private static func raisedLabel(for line: Line, in page: Page) -> Site? {
        let set = page.raisedLabels.filter { candidate in
            abs(candidate.box.minY - line.box.minY) < line.box.height * 0.5 &&
                abs(candidate.box.minX - line.box.minX) < 0.035
        }
        return set.count == 1 ? set.first : nil
    }

    /// Recover a leading "1." misread as "I." or "l." at the very start of a Notes chapter block on worn scans.
    private static func ocrLeadingOneAnchor(_ line: Line) -> Site? {
        let text = line.text.trimmingCharacters(in: .whitespaces)
        guard text.prefixMatch(of: #/[Il][.)]\s+\S/#) != nil,
              let label = Label("1") else { return nil }
        return Site(label: label, box: line.box)
    }

    /// `preferring` settles a disagreement between the line's text label and a raised label at its start: when
    /// exactly one of the two is a body marker above (W52.proc-note-link-def-and-router: Vision drops a leading
    /// digit, "6 Mathematically" under a raised 26, or misreads the raised one, 24 over "28 With"), that one wins.
    private static func anchor(_ line: Line, in page: Page, allowRaised: Bool, allowBare: Bool = false,
                               allowOCRDigitConfusions: Bool = false,
                               preferring: Set<Label>? = nil) -> Site? {
        let text = line.text.trimmingCharacters(in: .whitespaces)
        func resolved(_ label: Label) -> Site? {
            guard allowRaised, let raised = raisedLabel(for: line, in: page), raised.label != label else {
                return Site(label: label, box: line.box)
            }
            guard let preferring else { return nil }
            // One reading cut short of the other ("2" raised over "25 Derek"): the longer one, if it is marked above.
            let (a, b) = (label.value, raised.label.value)
            if label.number != nil, raised.label.number != nil, a.hasPrefix(b) || a.hasSuffix(b) || b.hasPrefix(a) || b.hasSuffix(a) {
                let longer = a.count > b.count ? label : raised.label
                guard preferring.contains(longer) else { return nil }
                return longer == label ? Site(label: label, box: line.box) : Site(label: raised.label, box: line.box.union(raised.box))
            }
            guard preferring.contains(label) != preferring.contains(raised.label) else { return nil }
            return preferring.contains(label) ? Site(label: label, box: line.box)
                : Site(label: raised.label, box: line.box.union(raised.box))
        }
        // W49.proc-endnote-neon-fixes (A3): tolerate missing space after "."/")" ("18.SE") and ":" separator ("18: Smith").
        if let match = text.prefixMatch(of: #/([1-9][0-9]{0,2})[.)]\s*\S|([1-9][0-9]{0,2}):\s+\S|([*†‡§])\s*\S/#),
           let label = Label(match.1 ?? match.2 ?? match.3 ?? "") {
            return resolved(label)
        }
        if allowOCRDigitConfusions,
           let match = text.prefixMatch(of: #/[Il]([0-9]{1,2})[.)]\s*\S/#),
           let label = Label("1" + match.1) {
            return resolved(label)
        }
        if allowBare {
            if let match = text.prefixMatch(of: #/([1-9][0-9]{0,2})\s+[\p{L}"'“‘(\[]/#),
               let label = Label(match.1) {
                return resolved(label)
            }
        }
        guard allowRaised, let raised = raisedLabel(for: line, in: page) else { return nil }
        // A raised number over a line that starts with a different bare number is the same disagreement.
        if preferring != nil, let match = text.prefixMatch(of: #/([1-9][0-9]{0,2})\s+[\p{L}"'“‘(\[]/#),
           let label = Label(match.1), label != raised.label, let settled = resolved(label) {
            return settled
        }
        return Site(label: raised.label, box: line.box.union(raised.box))
    }

    private static func orderedUnique(_ sites: [Site]) -> Bool {
        guard Set(sites.map(\.label)).count == sites.count else { return false }
        let numbers = sites.compactMap(\.label.number)
        return zip(numbers, numbers.dropFirst()).allSatisfy { $0 < $1 }
    }

    private static func longestIncreasingSites(_ items: [(Page, Site)]) -> [(Page, Site)] {
        let nums = items.compactMap { item -> (Page, Site, Int)? in
            item.1.label.number.map { (item.0, item.1, $0) }
        }
        guard !nums.isEmpty else { return [] }
        var dp = Array(repeating: 1, count: nums.count)
        var prev = Array(repeating: -1, count: nums.count)
        var bestIdx = 0
        for i in 0..<nums.count {
            for j in 0..<i where nums[j].2 < nums[i].2 {
                if dp[j] + 1 > dp[i] {
                    dp[i] = dp[j] + 1
                    prev[i] = j
                }
            }
            if dp[i] > dp[bestIdx] { bestIdx = i }
        }
        var out: [(Page, Site)] = []
        var cur = bestIdx
        while cur >= 0 {
            out.append((nums[cur].0, nums[cur].1))
            cur = prev[cur]
        }
        return out.reversed()
    }

    private static func link(_ marker: Site, _ source: Page, _ note: Site, _ target: Page) -> Link {
        Link(source: source.index, marker: marker.box.applying(source.toPDF),
             target: target.index, note: note.box.applying(target.toPDF))
    }
}
