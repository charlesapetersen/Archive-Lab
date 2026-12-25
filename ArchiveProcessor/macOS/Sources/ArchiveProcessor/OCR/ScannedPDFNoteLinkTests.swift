#if DEBUG
import ArchiveCore
import CoreText
import Foundation
import PDFKit
import ProcessorCore
import VisionOCRKit

/// Printed note links on the Scanned PDFs mode's own output (S-445): a drawn book goes through `ScannedPDFEngine` and
/// the real `PDFNoteLinkWriter`, and every link in the published file is followed to the note it names.
@MainActor
extension TextLayerTestDriver {
    private struct DrawnLine {
        let text: String
        let x: CGFloat
        /// The top of the line as a fraction of the page, and its type size in pixels.
        let y: CGFloat
        var size: CGFloat = 46
        /// The note number printed raised at the end of the line.
        var marker: String?
    }

    private static let drawnPage = CGSize(width: 1700, height: 2200)   // US Letter at 200 dpi: 612 × 792 points

    private static func drawnBody(_ markers: [Int: String]) -> [DrawnLine] {
        let words = ["The records of the harbor board were moved to", "the city archive after the flood of that year and",
                     "were listed by two clerks over the next winter", "The ledgers name each vessel and the cargo that"]
        return (0..<16).map { DrawnLine(text: words[$0 % 4], x: 0.12, y: 0.12 + CGFloat($0) * 0.045, marker: markers[$0]) }
    }

    /// Two body pages with notes 1 to 4, then a Notes page in two columns.
    private static var twoColumnBook: [[DrawnLine]] {
        let left = ["1. Harbor board minutes, box 3.", "Folder nine holds the index.", "2. Report of the city clerk.",
                    "Printed in the spring edition."]
        let right = ["3. Ledger of vessels, volume two.", "The first volume is missing.", "4. Letter to the mayor, May.",
                     "A copy is in the same box."]
        let columns = [(left, 0.10), (right, 0.55)].flatMap { column, x in
            column.enumerated().map { DrawnLine(text: $1, x: x, y: 0.22 + CGFloat($0) * 0.05, size: 38) }
        }
        return [drawnBody([3: "1", 9: "2"]), drawnBody([4: "3", 11: "4"]),
                [DrawnLine(text: "NOTES", x: 0.45, y: 0.12)] + columns]
    }

    /// Two essays, each with its own Notes page numbered from 1.
    private static var perEssayBook: [[DrawnLine]] {
        func notes(_ texts: [String], from y: CGFloat) -> [DrawnLine] {
            [DrawnLine(text: "NOTES", x: 0.42, y: y - 0.08)]
                + texts.enumerated().map { DrawnLine(text: $1, x: 0.12, y: y + CGFloat($0) * 0.05, size: 38) }
        }
        return [drawnBody([3: "1", 9: "2"]),
                notes(["1. Harbor board minutes for the year of the flood.", "2. Report of the city clerk, printed that spring."], from: 0.20),
                drawnBody([5: "1", 12: "2"]),
                notes(["1. Ledger of vessels, the second of two volumes.", "2. Letter to the mayor on the matter of the port."], from: 0.40)]
    }

    private static func drawnText(_ line: DrawnLine) -> (line: CTLine, markerX: CGFloat, width: CGFloat) {
        let font = CTFontCreateWithName("Times-Roman" as CFString, line.size, nil)
        let text = NSMutableAttributedString(string: line.text, attributes: [.init(kCTFontAttributeName as String): font])
        if let marker = line.marker {
            text.append(NSAttributedString(string: marker, attributes: [
                .init(kCTFontAttributeName as String): CTFontCreateWithName("Times-Roman" as CFString, line.size * 0.62, nil),
                .init(kCTBaselineOffsetAttributeName as String): line.size * 0.36]))
        }
        let drawn = CTLineCreateWithAttributedString(text)
        return (drawn, CTLineGetOffsetForStringIndex(drawn, line.text.utf16.count, nil),
                CGFloat(CTLineGetTypographicBounds(drawn, nil, nil, nil)))
    }

    private static func drawnImage(_ lines: [DrawnLine]) throws -> CGImage {
        guard let context = CGContext(data: nil, width: Int(drawnPage.width), height: Int(drawnPage.height),
                                      bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceGray(),
                                      bitmapInfo: CGImageAlphaInfo.none.rawValue) else { throw PDFError.writeFailed }
        context.setFillColor(gray: 1, alpha: 1)
        context.fill(CGRect(origin: .zero, size: drawnPage))
        for line in lines {
            context.textPosition = CGPoint(x: line.x * drawnPage.width,
                                           y: drawnPage.height * (1 - line.y) - line.size * 0.8)
            CTLineDraw(drawnText(line).line, context)
        }
        guard let image = context.makeImage() else { throw PDFError.writeFailed }
        return image
    }

    /// What a perfect read of the drawn page finds, so the check does not turn on Vision seeing every raised number.
    private static func drawnEvidence(_ lines: [DrawnLine], index: Int, bounds: CGRect) -> PrintedNoteLinks.Page {
        let read = lines.sorted { ($0.y, $0.x) < ($1.y, $1.x) }.map { line in
            PrintedNoteLinks.Line(text: line.text, box: CGRect(x: line.x, y: line.y,
                                                               width: drawnText(line).width / drawnPage.width,
                                                               height: line.size / drawnPage.height))
        }
        return .init(index: index, lines: read, markers: drawnMarkers(lines), raisedLabels: [],
                     toPDF: CGAffineTransform(a: bounds.width, b: 0, c: 0, d: -bounds.height,
                                              tx: bounds.minX, ty: bounds.maxY))
    }

    private static func drawnMarkers(_ lines: [DrawnLine]) -> [PrintedNoteLinks.Site] {
        lines.compactMap { line in
            guard let marker = line.marker, let label = PrintedNoteLinks.Label(marker[...]) else { return nil }
            let drawn = drawnText(line)
            return .init(label: label, box: CGRect(x: line.x + drawn.markerX / drawnPage.width, y: line.y,
                                                   width: (drawn.width - drawn.markerX) / drawnPage.width,
                                                   height: line.size * 0.45 / drawnPage.height))
        }
    }

    static func scannedPDFNoteLinkChecks(in dir: URL) async {
        // Each marker's note is on the page named here: (marker page, note page).
        await scannedPDFNoteLinkCheck("two-column endnotes", twoColumnBook, notesPage: [0: 2, 1: 2], in: dir)
        await scannedPDFNoteLinkCheck("restarted per-essay endnotes", perEssayBook, notesPage: [0: 1, 2: 3], in: dir)
    }

    private static func scannedPDFNoteLinkCheck(_ name: String, _ book: [[DrawnLine]], notesPage: [Int: Int],
                                                in dir: URL) async {
        let work = dir.appendingPathComponent("scanned-" + name.replacingOccurrences(of: " ", with: "-"), isDirectory: true)
        do {
            try FileManager.default.createDirectory(at: work, withIntermediateDirectories: false)
            let source = work.appendingPathComponent("book.pdf")
            var box = CGRect(x: 0, y: 0, width: 612, height: 792)
            guard let context = CGContext(source as CFURL, mediaBox: &box, nil) else { throw PDFError.writeFailed }
            for lines in book {
                context.beginPDFPage(nil)
                context.draw(try drawnImage(lines), in: box)
                context.endPDFPage()
            }
            context.closePDF()
            let input = try Data(contentsOf: source)

            let evidence = book.enumerated().map { drawnEvidence($1, index: $0, bounds: box) }
            let linker: ScannedPDFEngine.Linker = { staged in
                let linked = try PDFNoteLinkWriter.linkedCandidate(staged, budget: PDFChildBudget()) { _, index in
                    evidence.indices.contains(index) ? evidence[index] : nil
                }
                return (linked.url, linked.report.details().map { [$0] } ?? [])
            }
            var settings = ScannedPDFSettings(readerTag: "")
            settings.linkPrintedNotes = true
            let request = ScannedPDFEngine.Request(source: source, destination: work.appendingPathComponent("book.ocr.pdf"),
                                                   password: nil, settings: settings)
            let outcome = await ScannedPDFEngine.run(request, control: RunControl(), reader: nil, linker: linker)
            guard outcome.status == .succeeded, let output = outcome.output, let made = PDFDocument(url: output) else {
                return check("S-445 \(name): the engine wrote the PDF", false, outcome.message)
            }
            check("S-445 \(name): the links were saved with no warning", outcome.notes.isEmpty, "\(outcome.notes)")
            check("S-445 \(name): the pages and the source are unchanged",
                  try made.pageCount == book.count && Data(contentsOf: source) == input, "\(made.pageCount) pages")

            var wrong: [String] = []
            for (index, lines) in book.enumerated() {
                let links = made.page(at: index)?.annotations.filter { $0.type == "Link" } ?? []
                let markers = drawnMarkers(lines)
                if links.count != markers.count { wrong.append("page \(index + 1) has \(links.count) links") }
                for marker in markers {
                    let place = marker.box.applying(evidence[index].toPDF)
                    let hit = links.filter { $0.bounds.contains(CGPoint(x: place.midX, y: place.midY)) }
                    let target = hit.first?.destination ?? (hit.first?.action as? PDFActionGoTo)?.destination
                    guard hit.count == 1, let target, let page = target.page, let expected = notesPage[index],
                          let note = book[expected].first(where: { $0.text.hasPrefix(marker.label.value + ". ") }) else {
                        wrong.append("page \(index + 1) note \(marker.label.value): \(hit.count) links"); continue
                    }
                    // The link opens just above and left of the note's first line.
                    let want = CGPoint(x: note.x * box.width - 3, y: (1 - note.y) * box.height + 12)
                    if made.index(for: page) != expected || abs(target.point.x - want.x) > 0.01
                        || abs(target.point.y - want.y) > 0.01 {
                        wrong.append("page \(index + 1) note \(marker.label.value) opens page \(made.index(for: page) + 1) at \(target.point)")
                    }
                }
            }
            check("S-445 \(name): every number opens its own note", wrong.isEmpty, wrong.joined(separator: "; "))
            if let keep = ProcessInfo.processInfo.environment["TEXTLAYER_TEST_KEEP"] {
                // In its own folder: the script validates the kept PDFs beside it as PDF/A, which this mode never claims.
                let folder = URL(fileURLWithPath: keep).appendingPathComponent("scanned", isDirectory: true)
                try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
                let copy = folder.appendingPathComponent(work.lastPathComponent + ".pdf")
                try? FileManager.default.removeItem(at: copy)
                try FileManager.default.copyItem(at: output, to: copy)
            }
        } catch {
            check("S-445 \(name)", false, error.localizedDescription)
        }
    }
}
#endif
