#if DEBUG
import CoreGraphics
import ProcessorCore
import XCTest

/// W49.proc-s438-verify: a book or article set in two columns is not a run of facing-page scans (S-438), and its
/// References page is read in column order from the heading down (S-439).
final class PrintedNoteLinkTwoColumnBookTests: XCTestCase {
    private typealias NoteLinks = PrintedNoteLinks

    private let leftX: CGFloat = 0.10, rightX: CGFloat = 0.51, columnWidth: CGFloat = 0.39

    private func line(_ text: String, y: CGFloat, x: CGFloat, width: CGFloat? = nil) -> NoteLinks.Line {
        NoteLinks.Line(text: text, box: CGRect(x: x, y: y, width: width ?? columnWidth, height: 0.014))
    }

    private func site(_ label: String, y: CGFloat, x: CGFloat) -> NoteLinks.Site {
        NoteLinks.Site(label: NoteLinks.Label(label[...])!, box: CGRect(x: x, y: y, width: 0.008, height: 0.009))
    }

    private func page(_ index: Int, _ lines: [NoteLinks.Line], markers: [NoteLinks.Site] = [],
                      toPDF: CGAffineTransform = .identity) -> NoteLinks.Page {
        let ordered = lines.sorted { ($0.box.minY, $0.box.minX) < ($1.box.minY, $1.box.minX) }
        return NoteLinks.Page(index: index, lines: ordered, markers: markers, raisedLabels: [], toPDF: toPDF)
    }

    private func column(x: CGFloat, from top: CGFloat = 0.14) -> [NoteLinks.Line] {
        stride(from: top, to: 0.80, by: 0.03).map { line("Body text of a printed column line.", y: $0, x: x) }
    }

    /// One marker low in the left column and one high in the right: the right one is later in reading order.
    private func bodyPage(_ index: Int, _ labels: [String] = [], folio: Int? = nil,
                          toPDF: CGAffineTransform = .identity) -> NoteLinks.Page {
        var lines = column(x: leftX) + column(x: rightX)
        if let folio { lines.append(line("\(folio)", y: 0.90, x: 0.49, width: 0.02)) }
        let places = [(CGFloat(0.65), CGFloat(0.30)), (CGFloat(0.20), CGFloat(0.72))]
        return page(index, lines, markers: zip(labels, places).map { site($0, y: $1.0, x: $1.1) }, toPDF: toPDF)
    }

    private func notes(_ numbers: ClosedRange<Int>, x: CGFloat, from top: CGFloat = 0.18) -> [NoteLinks.Line] {
        numbers.enumerated().flatMap { offset, n in
            [line("\(n). Author, Title of a Cited Work.", y: top + CGFloat(offset) * 0.06, x: x),
             line("City: Publisher, second line of it.", y: top + CGFloat(offset) * 0.06 + 0.02, x: x + 0.01,
                  width: columnWidth - 0.01)]
        }
    }

    // MARK: S-438

    func testFourPageTwoColumnArticleWithCenteredNotesHeadingLinksBothColumns() {
        for transform in [CGAffineTransform.identity,
                          CGAffineTransform(a: 612, b: 0, c: 0, d: -792, tx: 0, ty: 792)] {
            let body = (0..<3).map { bodyPage($0, ["\($0 * 2 + 1)", "\($0 * 2 + 2)"], toPDF: transform) }
            let back = page(3, [line("NOTES", y: 0.12, x: 0.46, width: 0.09)] + notes(1...3, x: leftX) + notes(4...6, x: rightX),
                            toPDF: transform)
            let links = NoteLinks.find(in: body + [back])
            XCTAssertEqual(links.map(\.source), [0, 0, 1, 1, 2, 2])
            XCTAssertEqual(links.map { $0.note.applying(transform.inverted()).minX > 0.4 },
                           [false, false, false, true, true, true])
        }
    }

    func testTwoColumnBookWithOneFolioPerPageAlignsNotesToPageRanges() {
        let markers = [2: ["1", "2"], 4: ["3", "4"], 6: ["5", "6"]]
        let body = (0..<8).map { bodyPage($0, markers[$0] ?? [], folio: $0 + 1) }
        let back = [("1-3", 1...2), ("4-5", 3...4), ("6-8", 5...6)].enumerated().map { offset, item in
            page(8 + offset, [line("Notes to pp. \(item.0)", y: 0.05, x: 0.38, width: 0.24)]
                    + notes(item.1.lowerBound...item.1.lowerBound, x: leftX) + column(x: leftX, from: 0.30)
                    + notes(item.1.upperBound...item.1.upperBound, x: rightX) + column(x: rightX, from: 0.30))
        }
        let links = NoteLinks.find(in: body + back)
        XCTAssertEqual(links.map { [$0.source, $0.target] }, [[2, 8], [2, 8], [4, 9], [4, 9], [6, 10], [6, 10]])
    }

    /// The other side of the rule: a wide scan is two pages even when only one of its folios could be read, including a
    /// scan stored upright and turned by its PDF rotation.
    func testWideScansWithOneReadableFolioStayFacingPages() {
        for transform in [CGAffineTransform(a: 1000, b: 0, c: 0, d: -700, tx: 0, ty: 700),
                          CGAffineTransform(a: 0, b: 1000, c: 700, d: 0, tx: 0, ty: 0)] {
            func spread(_ index: Int, _ labels: [String] = []) -> NoteLinks.Page {
                page(index, column(x: leftX) + column(x: rightX) + [line("\(index * 2 + 2)", y: 0.90, x: 0.86, width: 0.02)],
                     markers: zip(labels, [0.30, 0.72]).map { site($0, y: 0.30, x: $1) }, toPDF: transform)
            }
            let body = (0..<6).map { spread($0, $0 == 2 ? ["1", "1"] : []) }
            // Page 5 is the left half of the third scan and page 6 the right half; each has its own note 1.
            func back(_ index: Int, _ left: String, _ right: String) -> NoteLinks.Page {
                page(index, [line("Notes to pp. \(left)", y: 0.05, x: leftX, width: 0.24),
                             line("Notes to pp. \(right)", y: 0.05, x: rightX, width: 0.24)]
                        + notes(1...1, x: leftX) + column(x: leftX, from: 0.30)
                        + notes(1...1, x: rightX) + column(x: rightX, from: 0.30), toPDF: transform)
            }
            let links = NoteLinks.find(in: body + [back(6, "1-4", "5"), back(7, "6", "7-12")])
            XCTAssertEqual(links.map { [$0.source, $0.target] }, [[2, 6], [2, 7]])
        }
    }

    /// The readable folio may change sides: 2, 3, 6, 7 rises by one between some scans of a facing-page book.
    func testWideScansWhoseReadableFolioChangesSidesStayFacingPages() {
        let wide = CGAffineTransform(a: 1000, b: 0, c: 0, d: -700, tx: 0, ty: 700)
        func spread(_ index: Int, folio: Int, _ labels: [String] = []) -> NoteLinks.Page {
            page(index, column(x: leftX) + column(x: rightX)
                    + [line("\(folio)", y: 0.90, x: folio % 2 == 0 ? 0.86 : 0.12, width: 0.02)],
                 markers: zip(labels, [0.30, 0.72]).map { site($0, y: 0.30, x: $1) }, toPDF: wide)
        }
        let body = [2, 3, 6, 7, 10, 11].enumerated().map { spread($0, folio: $1, $0 == 2 ? ["1", "1"] : []) }
        func back(_ index: Int, _ left: String, _ right: String) -> NoteLinks.Page {
            page(index, [line("Notes to pp. \(left)", y: 0.05, x: leftX, width: 0.24),
                         line("Notes to pp. \(right)", y: 0.05, x: rightX, width: 0.24)]
                    + notes(1...1, x: leftX) + column(x: leftX, from: 0.30)
                    + notes(1...1, x: rightX) + column(x: rightX, from: 0.30), toPDF: wide)
        }
        let links = NoteLinks.find(in: body + [back(6, "1-4", "5"), back(7, "6", "7-12")])
        XCTAssertEqual(links.map { [$0.source, $0.target] }, [[2, 6], [2, 7]])
    }

    /// One wide page per scan, its folio in the outer corner: page 1 right, page 2 left, and so on.
    func testWideSinglePageScansWithOuterCornerFoliosStayOnePageEach() {
        let wide = CGAffineTransform(a: 1000, b: 0, c: 0, d: -700, tx: 0, ty: 700)
        let body = (0..<8).map { index in
            page(index, column(x: leftX) + column(x: rightX)
                    + [line("\(index + 1)", y: 0.90, x: index % 2 == 0 ? 0.86 : 0.12, width: 0.02)],
                 markers: [2, 4, 6].contains(index) ? [site("1", y: 0.65, x: 0.30), site("2", y: 0.20, x: 0.72)] : [],
                 toPDF: wide)
        }
        let back = ["1-3", "4-5", "6-8"].enumerated().map { offset, range in
            page(8 + offset, [line("Notes to pp. \(range)", y: 0.05, x: 0.38, width: 0.24)]
                    + notes(1...1, x: leftX) + column(x: leftX, from: 0.30)
                    + notes(2...2, x: rightX) + column(x: rightX, from: 0.30), toPDF: wide)
        }
        XCTAssertEqual(NoteLinks.find(in: body + back).map { [$0.source, $0.target] }, [[2, 8], [2, 8], [4, 9], [4, 9], [6, 10], [6, 10]])
    }

    // MARK: S-439

    func testTableHeadNamedReferencesDoesNotReplaceTheBibliographyHeading() {
        let table = page(-1, column(x: leftX) + [line("References", y: 0.14, x: rightX, width: 0.12)]
                            + column(x: rightX, from: 0.17))
        let refs = page(2, [line("References", y: 0.10, x: 0.44, width: 0.12)]
                            + entries(cited[..<3], x: leftX, from: 0.16) + entries(cited[3...], x: rightX, from: 0.16))
        let body = [-3, -2].map { page($0, column(x: leftX) + column(x: rightX)) }
        // The citations stand after the table, so starting the bibliography at the table would lose them.
        XCTAssertEqual(BibliographyCitationLinks.find(in: body + [table, citingPage(), refs]).count, 6)
    }

    func testRunningHeaderOnLaterReferencePagesIsNotASecondBibliography() {
        let uncited = ["Grant", "Hayes", "Irwin", "Jones", "Klein"]
        let first = page(1, [line("References", y: 0.10, x: 0.44, width: 0.12)]
                            + entries(cited[..<2] + uncited, x: leftX, from: 0.16)
                            + entries(cited[2..<4] + uncited, x: rightX, from: 0.16))
        let later = page(2, [line("214", y: 0.05, x: leftX, width: 0.03), line("References", y: 0.05, x: 0.78, width: 0.12)]
                            + entries([cited[4]] + uncited, x: leftX, from: 0.12)
                            + entries([cited[5]] + uncited, x: rightX, from: 0.12))
        XCTAssertEqual(BibliographyCitationLinks.find(in: [citingPage(), first, later]).count, 6)
    }

    /// The heading sits a little closer to the running header than a Notes heading may.
    func testReferencesHeadingCloseUnderRunningHeaderStillSpansBothColumns() {
        let refs = page(1, [line("Journal of Printed Studies", y: 0.0797, x: 0.35, width: 0.30),
                            line("References", y: 0.0996, x: 0.45, width: 0.13)]
                            + entries(cited[..<3], x: leftX, from: 0.16) + entries(cited[3...], x: rightX, from: 0.16))
        XCTAssertEqual(BibliographyCitationLinks.find(in: [citingPage(), refs]).count, 6)
    }

    private let cited = ["Adams", "Baker", "Clark", "Davis", "Evans", "Frank"]

    private func citingPage() -> NoteLinks.Page {
        page(0, cited.enumerated().map { line("An earlier claim (\($1) 1990).", y: 0.20 + CGFloat($0) * 0.04, x: 0.10, width: 0.75) })
    }

    private func entries(_ names: ArraySlice<String>, x: CGFloat, from top: CGFloat) -> [NoteLinks.Line] {
        names.enumerated().flatMap { offset, name in
            [line("\(name), J. 1990. A cited book.", y: top + CGFloat(offset) * 0.05, x: x),
             line("City: Publisher.", y: top + CGFloat(offset) * 0.05 + 0.016, x: x + 0.03, width: columnWidth - 0.03)]
        }
    }

    func testCenteredReferencesHeadingUnderRunningHeaderKeepsEveryLeftColumnEntry() {
        let refs = page(1, [line("Journal of Printed Studies", y: 0.05, x: 0.35, width: 0.30),
                            line("References", y: 0.10, x: 0.44, width: 0.12)]
                            + entries(cited[..<3], x: leftX, from: 0.16) + entries(cited[3...], x: rightX, from: 0.16))
        let links = BibliographyCitationLinks.find(in: [citingPage(), refs])
        XCTAssertEqual(links.map { Int(($0.marker.minY * 100).rounded()) }, [20, 24, 28, 32, 36, 40])
    }

    func testReferencesHeadingPartWayDownTheLeftColumnKeepsBothColumns() {
        let above = stride(from: CGFloat(0.14), to: 0.42, by: 0.03).map { line("Closing text of the article itself.", y: $0, x: leftX) }
        let refs = page(1, above + [line("References", y: 0.47, x: leftX, width: 0.12)]
                            + entries(cited[..<3], x: leftX, from: 0.51) + entries(cited[3...], x: rightX, from: 0.14)
                            + column(x: rightX, from: 0.32).map { line("Unnumbered closing matter.", y: $0.box.minY, x: rightX + 0.03, width: 0.36) })
        XCTAssertEqual(BibliographyCitationLinks.find(in: [citingPage(), refs]).count, 6)
    }

    func testReferencesHeadingInTheRightColumnLeavesTheLeftColumnAsBody() {
        // The left column is the article's own text; one paragraph opens like an entry and must not become one.
        let left = [line("Adams, J. 1990. was the first to say so.", y: 0.14, x: leftX)]
            + stride(from: CGFloat(0.17), to: 0.70, by: 0.03).map { line("Closing text of the article itself.", y: $0, x: leftX) }
        let right = [line("Closing text of the article itself.", y: 0.14, x: rightX),
                     line("Closing text of the article itself.", y: 0.17, x: rightX),
                     line("References", y: 0.22, x: rightX, width: 0.12)]
            + entries(cited[1...], x: rightX, from: 0.26)
        let links = BibliographyCitationLinks.find(in: [citingPage(), page(1, left + right)])
        XCTAssertEqual(links.map { Int(($0.marker.minY * 100).rounded()) }, [24, 28, 32, 36, 40])
        XCTAssertTrue(links.allSatisfy { $0.note.minX == rightX })
    }
}
#endif
