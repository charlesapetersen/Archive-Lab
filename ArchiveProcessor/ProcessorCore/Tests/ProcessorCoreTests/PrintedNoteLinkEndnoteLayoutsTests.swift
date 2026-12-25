#if DEBUG
import CoreGraphics
import ProcessorCore
import XCTest

/// W52.note-link-endnote-layouts: two-column Notes sections and per-essay / per-chapter Notes in edited volumes.
final class PrintedNoteLinkEndnoteLayoutsTests: XCTestCase {
    private typealias NoteLinks = PrintedNoteLinks

    private func line(_ text: String, y: CGFloat, x: CGFloat = 0.10, width: CGFloat = 0.75,
                      height: CGFloat = 0.016) -> NoteLinks.Line {
        NoteLinks.Line(text: text, box: CGRect(x: x, y: y, width: width, height: height))
    }

    private func site(_ label: String, y: CGFloat, x: CGFloat = 0.40) -> NoteLinks.Site {
        NoteLinks.Site(label: NoteLinks.Label(label[...])!, box: CGRect(x: x, y: y, width: 0.01, height: 0.01))
    }

    private func page(_ index: Int, _ lines: [NoteLinks.Line], markers: [NoteLinks.Site] = [],
                      raised: [NoteLinks.Site] = [], rules: [CGFloat] = []) -> NoteLinks.Page {
        let ordered = lines.sorted { ($0.box.minY, $0.box.minX) < ($1.box.minY, $1.box.minX) }
        return NoteLinks.Page(index: index, lines: ordered, markers: markers, raisedLabels: raised,
                              toPDF: .identity, rules: rules)
    }

    private func bodyLines(from top: CGFloat, to bottom: CGFloat, x: CGFloat = 0.10, width: CGFloat = 0.75,
                           height: CGFloat = 0.018, step: CGFloat = 0.03) -> [NoteLinks.Line] {
        stride(from: top, to: bottom, by: step).map {
            line("Body text of an ordinary printed paragraph line.", y: $0, x: x, width: width, height: height)
        }
    }

    private func bodyPage(_ index: Int, _ labels: [String]) -> NoteLinks.Page {
        page(index, bodyLines(from: 0.12, to: 0.88),
             markers: labels.enumerated().map { site($1, y: 0.20 + CGFloat($0) * 0.12) })
    }

    // MARK: Two-column Notes sections

    func testNarrowGutterTwoColumnPageSplitsCenteredInGutterAndPreservesEdgeMarkers() {
        // Real academic 2-column gutter: left [0.206..0.518], right [0.536..0.846] (gap = 0.018).
        let leftLines = stride(from: 0.16, to: 0.78, by: 0.03).map {
            line("Left column printed prose line.", y: $0, x: 0.206, width: 0.312, height: 0.014)
        }
        let rightLines = stride(from: 0.16, to: 0.78, by: 0.03).map {
            line("Right column printed prose line.", y: $0, x: 0.536, width: 0.310, height: 0.014)
        }
        // Marker "2" sits near the right edge of the left column (x=0.506..0.516, midX=0.511).
        let body = page(0, leftLines + rightLines,
                        markers: [site("1", y: 0.25, x: 0.32),
                                  site("2", y: 0.65, x: 0.506),
                                  site("3", y: 0.25, x: 0.72),
                                  site("4", y: 0.65, x: 0.72)])
        XCTAssertFalse(body.isSingleColumn)
        let cols = NoteLinks.splitColumns(in: body)
        XCTAssertEqual(cols.count, 2)
        XCTAssertEqual(cols[0].markers.map(\.label.value), ["1", "2"])
        XCTAssertEqual(cols[1].markers.map(\.label.value), ["3", "4"])

        // Two-column Notes section with the same narrow gutter.
        let notesLeft = [
            line("NOTES", y: 0.12, x: 0.206, width: 0.08, height: 0.014),
            line("1. First left-column note entry.", y: 0.18, x: 0.206, width: 0.312, height: 0.014),
            line("Continuation of note one.", y: 0.21, x: 0.206, width: 0.312, height: 0.014),
            line("2. Second left-column note entry.", y: 0.27, x: 0.206, width: 0.312, height: 0.014),
            line("Continuation of note two.", y: 0.30, x: 0.206, width: 0.312, height: 0.014),
            line("More text for note two.", y: 0.33, x: 0.206, width: 0.312, height: 0.014),
        ]
        let notesRight = [
            line("3. Third note at top of right column.", y: 0.18, x: 0.536, width: 0.310, height: 0.014),
            line("Continuation of note three.", y: 0.21, x: 0.536, width: 0.310, height: 0.014),
            line("4. Fourth note in right column.", y: 0.27, x: 0.536, width: 0.310, height: 0.014),
            line("Continuation of note four.", y: 0.30, x: 0.536, width: 0.310, height: 0.014),
            line("More text for note four.", y: 0.33, x: 0.536, width: 0.310, height: 0.014),
        ]
        let notes = page(1, notesLeft + notesRight)
        let links = NoteLinks.find(in: [body, notes])
        XCTAssertEqual(links.count, 4)
        XCTAssertEqual(links.map(\.note.minX), [0.206, 0.206, 0.536, 0.536])
        XCTAssertEqual(links.map(\.note.minY), [0.18, 0.27, 0.18, 0.27])
    }

    func testTwoColumnBackmatterLeftColumnMidPageOpenerReadsTopOfRightColumn() {
        let body = [bodyPage(0, ["1"]), bodyPage(1, ["2"])]
        // NOTES starts at y=0.50 in left column; right column continues at y=0.14 with notes 4 and 5.
        let openerLeft = [
            line("Final body sentence above notes.", y: 0.14, x: 0.08, width: 0.38, height: 0.015),
            line("Another body line with reference three.", y: 0.20, x: 0.08, width: 0.38, height: 0.015),
            line("Third body line with reference four.", y: 0.26, x: 0.08, width: 0.38, height: 0.015),
            line("Last body line before heading.", y: 0.32, x: 0.08, width: 0.38, height: 0.015),
            line("NOTES", y: 0.50, x: 0.08, width: 0.09, height: 0.015),
            line("1. First note below heading.", y: 0.56, x: 0.08, width: 0.38, height: 0.014),
            line("2. Second note in left col.", y: 0.62, x: 0.08, width: 0.38, height: 0.014),
            line("3. Third note in left col.", y: 0.68, x: 0.08, width: 0.38, height: 0.014),
        ]
        let openerRight = [
            line("4. Fourth note at top of right col.", y: 0.14, x: 0.54, width: 0.38, height: 0.014),
            line("Continuation of note four.", y: 0.20, x: 0.54, width: 0.38, height: 0.014),
            line("5. Fifth note in right col.", y: 0.26, x: 0.54, width: 0.38, height: 0.014),
            line("Continuation of note five.", y: 0.32, x: 0.54, width: 0.38, height: 0.014),
            line("Closing line of note five.", y: 0.38, x: 0.54, width: 0.38, height: 0.014),
        ]
        let opener = page(2, openerLeft + openerRight,
                          markers: [site("3", y: 0.20, x: 0.35), site("4", y: 0.26, x: 0.35), site("5", y: 0.32, x: 0.35)])
        let links = NoteLinks.find(in: body + [opener])
        XCTAssertEqual(links.count, 5)
        XCTAssertEqual(links.map(\.note.minY), [0.56, 0.62, 0.68, 0.14, 0.26])
    }

    func testTwoColumnBackmatterRightColumnMidPageOpenerPreservesLeftColumnBody() {
        let body = [bodyPage(0, ["1"]), bodyPage(1, ["2"])]
        let openerLeft = [
            line("Left column body line one.", y: 0.14, x: 0.08, width: 0.38, height: 0.015),
            line("Left column body line two.", y: 0.20, x: 0.08, width: 0.38, height: 0.015),
            line("Left column body line three.", y: 0.26, x: 0.08, width: 0.38, height: 0.015),
            line("Left column body line four.", y: 0.42, x: 0.08, width: 0.38, height: 0.015),
            line("Left column body line five.", y: 0.48, x: 0.08, width: 0.38, height: 0.015),
        ]
        let openerRight = [
            line("Right column final body line.", y: 0.14, x: 0.54, width: 0.38, height: 0.015),
            line("Right column closing sentence.", y: 0.20, x: 0.54, width: 0.38, height: 0.015),
            line("NOTES", y: 0.36, x: 0.54, width: 0.09, height: 0.015),
            line("1. First note in right col.", y: 0.42, x: 0.54, width: 0.38, height: 0.014),
            line("2. Second note in right col.", y: 0.48, x: 0.54, width: 0.38, height: 0.014),
            line("3. Third note in right col.", y: 0.54, x: 0.54, width: 0.38, height: 0.014),
            line("4. Fourth note in right col.", y: 0.60, x: 0.54, width: 0.38, height: 0.014),
        ]
        let opener = page(2, openerLeft + openerRight,
                          markers: [site("3", y: 0.26, x: 0.30), site("4", y: 0.14, x: 0.72)])
        let links = NoteLinks.find(in: body + [opener])
        XCTAssertEqual(links.count, 4)
        XCTAssertEqual(links.map(\.source), [0, 1, 2, 2])
        XCTAssertEqual(links.map(\.note.minY), [0.42, 0.48, 0.54, 0.60])
    }

    func testTwoColumnBackmatterWithSpanningChapterHeadingsMaintainsBandReadingOrder() {
        func chapterPage(_ index: Int, _ number: Int, _ labels: [String]) -> NoteLinks.Page {
            page(index, [line("Chapter \(number)", y: 0.12, x: 0.40, width: 0.16, height: 0.018)]
                    + bodyLines(from: 0.18, to: 0.85),
                 markers: labels.enumerated().map { site($1, y: 0.24 + CGFloat($0) * 0.14) })
        }
        // Centered NOTES and centered mid-page "Chapter 2" spanning both columns.
        let back = page(4, [
            line("NOTES", y: 0.08, x: 0.44, width: 0.12, height: 0.016),
            line("Chapter 1", y: 0.14, x: 0.42, width: 0.16, height: 0.016),
            line("1. Ch1 note one in left col.", y: 0.20, x: 0.08, width: 0.38, height: 0.014),
            line("Continuation of Ch1 note one.", y: 0.23, x: 0.08, width: 0.38, height: 0.014),
            line("2. Ch1 note two in left col.", y: 0.27, x: 0.08, width: 0.38, height: 0.014),
            line("3. Ch1 note three in right col.", y: 0.20, x: 0.54, width: 0.38, height: 0.014),
            line("Continuation of Ch1 note three.", y: 0.23, x: 0.54, width: 0.38, height: 0.014),
            line("4. Ch1 note four in right col.", y: 0.27, x: 0.54, width: 0.38, height: 0.014),
            line("Chapter 2", y: 0.46, x: 0.42, width: 0.16, height: 0.016),
            line("1. Ch2 note one in left col.", y: 0.52, x: 0.08, width: 0.38, height: 0.014),
            line("Continuation of Ch2 note one.", y: 0.55, x: 0.08, width: 0.38, height: 0.014),
            line("2. Ch2 note two in right col.", y: 0.52, x: 0.54, width: 0.38, height: 0.014),
            line("Continuation of Ch2 note two.", y: 0.55, x: 0.54, width: 0.38, height: 0.014),
        ])
        let book = [
            chapterPage(0, 1, ["1", "2"]),
            bodyPage(1, ["3", "4"]),
            chapterPage(2, 2, ["1", "2"]),
            bodyPage(3, []),
            back,
        ]
        let links = NoteLinks.find(in: book)
        XCTAssertEqual(links.count, 6)
        let ch1Links = links.filter { $0.source <= 1 }
        let ch2Links = links.filter { $0.source == 2 }
        XCTAssertEqual(ch1Links.count, 4)
        XCTAssertTrue(ch1Links.allSatisfy { $0.note.minY < 0.40 })
        XCTAssertEqual(ch2Links.count, 2)
        XCTAssertTrue(ch2Links.allSatisfy { $0.note.minY > 0.50 })
    }

    func testHangingIndentStandaloneNumericAnchorLinksWithoutMatchingRightFolio() {
        let body = [bodyPage(0, ["1", "2"]), bodyPage(1, ["3"])]
        let notes = page(2, [
            line("233", y: 0.06, x: 0.82, width: 0.03, height: 0.012),
            line("NOTES", y: 0.12, x: 0.44, width: 0.12, height: 0.015),
            line("1", y: 0.20, x: 0.10, width: 0.02, height: 0.012),
            line("First hanging-indent citation line.", y: 0.20, x: 0.13, width: 0.65, height: 0.014),
            line("2", y: 0.26, x: 0.10, width: 0.02, height: 0.012),
            line("Second hanging-indent citation line.", y: 0.26, x: 0.13, width: 0.65, height: 0.014),
            line("3. Third regular citation line.", y: 0.32, x: 0.10, width: 0.68, height: 0.014),
        ])
        let links = NoteLinks.find(in: body + [notes])
        XCTAssertEqual(links.count, 3)
        XCTAssertEqual(links.map(\.note.minY), [0.20, 0.26, 0.32])
    }

    func testTwoColumnRangedNotesWithColonFoliosAndRomanFrontMatter() {
        let folios = ["viii : Preface", "Preface : ix", "x : Preface", "Preface",
                      "1 : Introduction", "Introduction:2", "3:Introduction", "Introduction : 4", "5 : Introduction"]
        let markers: [Int: [String]] = [3: ["1", "2"], 5: ["5"], 7: ["6"]]
        let body = folios.enumerated().map { index, folio in
            page(index, [line(folio, y: 0.06, width: 0.35)] + bodyLines(from: 0.14, to: 0.75),
                 markers: (markers[index] ?? []).enumerated().map { site($1, y: 0.22 + 0.1 * CGFloat($0)) })
        }
        let opener = page(9, [line("Notes", y: 0.12, x: 0.40, width: 0.15),
                              line("1. Initial front matter citation.", y: 0.24)])
        let roman = page(10, [line("250 : Notes to Pages xi–xi", y: 0.06, width: 0.34),
                              line("2. Front matter citation in the right column.", y: 0.25, x: 0.56, width: 0.36)]
                         + bodyLines(from: 0.14, to: 0.25, x: 0.10, width: 0.36)
                         + bodyLines(from: 0.14, to: 0.25, x: 0.56, width: 0.36))
        let transition = page(11, [line("Notes to Pages xi–2 : 251", y: 0.06, width: 0.35),
                                  line("5. Citation at the end of a mixed folio range.", y: 0.24)])
        let arabic = page(12, [line("252 : Notes to Pages 3–5", y: 0.06, width: 0.35),
                               line("6. Citation after the numbering transition.", y: 0.24)])
        let book = body + [opener, roman, transition, arabic]
        XCTAssertEqual(NoteLinks.backmatterRouting(in: book).startsAtPage, 9)
        let links = NoteLinks.find(in: book)
        XCTAssertEqual(links.map { [$0.source, $0.target] }, [[3, 9], [3, 10], [5, 11], [7, 12]])
        XCTAssertEqual(links.first(where: { $0.target == 10 })?.note.minX, 0.56)
    }

    // MARK: Per-essay and per-chapter Notes in edited volumes

    func testThreeEssaysWithTopOfPageNotesHeadingsAreNotRejectedAsRunningHeaders() {
        func topNotes(_ index: Int, _ count: Int) -> NoteLinks.Page {
            let hdr = line("NOTES", y: 0.09, x: 0.44, width: 0.12, height: 0.015)
            let items = (1...count).map { n in
                line("\(n). Citation \(n) for this essay.", y: 0.16 + CGFloat(n) * 0.035, height: 0.015)
            }
            return page(index, [hdr] + items)
        }
        let book = [
            bodyPage(0, ["1", "2"]), topNotes(1, 2),
            bodyPage(2, ["1", "2"]), topNotes(3, 2),
            bodyPage(4, ["1", "2"]), topNotes(5, 2),
        ]
        let links = NoteLinks.find(in: book)
        XCTAssertEqual(links.map { [$0.source, $0.target] },
                       [[0, 1], [0, 1], [2, 3], [2, 3], [4, 5], [4, 5]])
    }

    func testRunningFolioBetweenNotesOneAndTwoDoesNotLookLikeAnEssayRestart() {
        let first = page(1, [line("Notes", y: 0.12), line("1. First note of the essay.", y: 0.24)])
        let continuation = page(2, [
            line("246", y: 0.065, width: 0.033), line("AUTHOR NAME", y: 0.065, x: 0.17, width: 0.15),
            line("2. Second note of the essay.", y: 0.14), line("3. Third note of the essay.", y: 0.20),
        ])
        let last = page(4, [line("Notes", y: 0.12), line("1. First note of the next essay.", y: 0.24),
                            line("2. Second note of the next essay.", y: 0.30)])
        let book = [bodyPage(0, ["1", "2", "3"]), first, continuation, bodyPage(3, ["1", "2"]), last]
        XCTAssertEqual(NoteLinks.find(in: book).map { [$0.source, $0.target] },
                       [[0, 1], [0, 2], [0, 2], [3, 4], [3, 4]])
    }

    func testAmbiguousNumberingInOneEssayDoesNotDiscardIndependentEssays() {
        func notes(_ index: Int, labels: [Int]) -> NoteLinks.Page {
            page(index, [line("Notes", y: 0.12)] + labels.enumerated().map {
                line("\($1). A numbered citation.", y: 0.24 + 0.05 * CGFloat($0))
            })
        }
        let book = [bodyPage(0, ["1", "2"]), notes(1, labels: [1, 2]),
                    bodyPage(2, ["1", "2"]), notes(3, labels: [1, 2, 3, 1, 2]),
                    bodyPage(4, ["1", "2"]), notes(5, labels: [1, 2])]
        XCTAssertEqual(NoteLinks.find(in: book).map { [$0.source, $0.target] },
                       [[0, 1], [0, 1], [4, 5], [4, 5]])
        XCTAssertNil(NoteLinks.backmatterRouting(in: book).unlinkedTargets[2])
    }

    func testTruncatedThreeDigitMarkersDoNotDiscardEarlierEssayPages() {
        let firstNotes = page(1, [line("Notes", y: 0.12), line("1. First note of the essay.", y: 0.24),
                                  line("2. Second note of the essay.", y: 0.30)])
        let lastNotes = page(5, [line("Notes", y: 0.12)] + [1, 2, 31, 33, 130, 132, 134].enumerated().map {
            line("\($1). A numbered citation.", y: 0.24 + 0.05 * CGFloat($0))
        })
        let book = [bodyPage(0, ["1", "2"]), firstNotes, bodyPage(2, ["1", "2", "31", "33"]),
                    bodyPage(3, ["130", "31", "132", "33"]), bodyPage(4, ["134"]), lastNotes]
        XCTAssertEqual(NoteLinks.find(in: book).filter { $0.target == 5 }.map(\.source), [2, 2, 2, 2, 3, 3, 4])
    }

    func testEssayNotesStartingMidPageTreatNextPageRunningHeaderAsContinuation() {
        // Each essay's NOTES heading sits part-way down a page and the next page repeats "NOTES" as its header.
        var pages: [NoteLinks.Page] = []
        for essay in 0..<3 {
            let base = essay * 4
            pages.append(bodyPage(base, ["1", "2"]))
            pages.append(bodyPage(base + 1, ["3", "4"]))
            pages.append(page(base + 2, bodyLines(from: 0.12, to: 0.40) + [
                line("NOTES", y: 0.50, x: 0.42, width: 0.12),
                line("1. First note of this essay.", y: 0.58),
                line("2. Second note of this essay.", y: 0.64),
            ]))
            pages.append(page(base + 3, [
                line("NOTES", y: 0.06, x: 0.42, width: 0.12),
                line("3. Third note of this essay.", y: 0.14),
                line("4. Fourth note of this essay.", y: 0.20),
            ]))
        }
        let links = NoteLinks.find(in: pages)
        XCTAssertEqual(links.count, 12)
        for (i, link) in links.enumerated() {
            let base = i / 4 * 4
            XCTAssertEqual(link.source, base + (i % 4) / 2)
            XCTAssertEqual(link.target, base + 2 + (i % 4) / 2)
        }
    }

    func testShortTableWithCloseCellsLeavesPageSingleColumn() {
        func rows(_ count: Int) -> [NoteLinks.Line] {
            (0..<count).flatMap { n -> [NoteLinks.Line] in
                let y = 0.60 + CGFloat(n) * 0.03
                return [line("Left cell or column text", y: y, x: 0.10, width: 0.36),
                        line("Right cell or column text", y: y, x: 0.48, width: 0.36)]
            }
        }
        let prose = bodyLines(from: 0.12, to: 0.55)
        XCTAssertTrue(page(0, prose + rows(4)).isSingleColumn)
        XCTAssertFalse(page(0, prose + rows(5)).isSingleColumn)
    }

    func testDenseFacingPageBookSplitsWithoutRepeatedHeadingScans() {
        // The heading test once ran at every candidate gutter: minutes on a real 377-page facing-page book.
        let lines = stride(from: 0.05, to: 0.95, by: 0.012).flatMap { y in
            [line("Left page prose with some words in it", y: y, x: 0.06, width: 0.30, height: 0.010),
             line("a short run of text", y: y, x: 0.37, width: 0.09, height: 0.010),
             line("Right page prose with some words in it", y: y, x: 0.54, width: 0.30, height: 0.010)]
        }
        let dense = page(0, lines)
        let start = Date()
        for _ in 0..<20 { XCTAssertEqual(NoteLinks.splitColumns(in: dense).count, 2) }
        XCTAssertLessThan(Date().timeIntervalSince(start), 20)
    }

    func testPerEssayCenteredTwoColumnNotesScansLeftAndRightColumnsInOrder() {
        func twoColNotes(_ index: Int) -> NoteLinks.Page {
            page(index, [
                line("NOTES", y: 0.10, x: 0.45, width: 0.10, height: 0.015),
                line("1. First essay note in left col.", y: 0.18, x: 0.08, width: 0.38, height: 0.014),
                line("Continuation of note one.", y: 0.21, x: 0.08, width: 0.38, height: 0.014),
                line("2. Second essay note in left col.", y: 0.26, x: 0.08, width: 0.38, height: 0.014),
                line("Continuation of note two.", y: 0.29, x: 0.08, width: 0.38, height: 0.014),
                line("3. Third essay note in right col.", y: 0.18, x: 0.54, width: 0.38, height: 0.014),
                line("Continuation of note three.", y: 0.21, x: 0.54, width: 0.38, height: 0.014),
                line("4. Fourth essay note in right col.", y: 0.26, x: 0.54, width: 0.38, height: 0.014),
                line("Continuation of note four.", y: 0.29, x: 0.54, width: 0.38, height: 0.014),
            ])
        }
        let book = [
            bodyPage(0, ["1", "2"]), bodyPage(1, ["3", "4"]), twoColNotes(2),
            bodyPage(3, ["1", "2"]), bodyPage(4, ["3", "4"]), twoColNotes(5),
        ]
        let links = NoteLinks.find(in: book)
        XCTAssertEqual(links.count, 8)
        XCTAssertEqual(links.filter { $0.target == 2 }.map(\.source), [0, 0, 1, 1])
        XCTAssertEqual(links.filter { $0.target == 5 }.map(\.source), [3, 3, 4, 4])
    }

    func testPerEssayLongDiscursiveNoteSpansFullPageAndStopsAtNextChapterHeading() {
        let notes1a = page(1, [
            line("Notes to Chapter 1", y: 0.10, x: 0.35, width: 0.30, height: 0.015),
            line("1. First note for chapter one.", y: 0.18, height: 0.015),
            line("2. Beginning of a very long discursive note.", y: 0.24, height: 0.015),
        ])
        // Continuation page with zero new note starts.
        let notes1b = page(2, bodyLines(from: 0.14, to: 0.80, height: 0.015))
        let notes1c = page(3, [
            line("Conclusion of note two.", y: 0.14, height: 0.015),
            line("3. Third note for chapter one.", y: 0.22, height: 0.015),
        ])
        let ch2Body = page(4, [
            line("Chapter 2", y: 0.12, x: 0.40, width: 0.16, height: 0.018),
        ] + bodyLines(from: 0.20, to: 0.84), markers: [site("1", y: 0.30), site("2", y: 0.45)])
        let notes2 = page(5, [
            line("Notes to Chapter 2", y: 0.10, x: 0.35, width: 0.30, height: 0.015),
            line("1. First note for chapter two.", y: 0.18, height: 0.015),
            line("2. Second note for chapter two.", y: 0.24, height: 0.015),
        ])
        let book = [bodyPage(0, ["1", "2", "3"]), notes1a, notes1b, notes1c, ch2Body, notes2]
        let links = NoteLinks.find(in: book)
        XCTAssertEqual(links.map { [$0.source, $0.target] }, [[0, 1], [0, 1], [0, 3], [4, 5], [4, 5]])
    }

    func testPerEssayUnlinkedTargetsBoundMissingNotesToTheirOwnEssayIncludingMarkerlessPages() {
        func essayNotes(_ index: Int, _ count: Int) -> NoteLinks.Page {
            page(index, [line("NOTES", y: 0.12, x: 0.44, width: 0.12, height: 0.015)]
                    + (1...count).map { n in
                        line("\(n). Essay citation \(n).", y: 0.20 + CGFloat(n) * 0.035, height: 0.015)
                    })
        }
        // Essay 1 (pages 0-2, notes on 3): note 2 is missing on markerless page 1.
        // Essay 2 (pages 4-6, notes on 7): Vision found 0 markers (all 3 notes unlinked on pages 4-6).
        let book = [
            bodyPage(0, ["1"]), bodyPage(1, []), bodyPage(2, ["3"]), essayNotes(3, 3),
            bodyPage(4, []), bodyPage(5, []), bodyPage(6, []), essayNotes(7, 3),
        ]
        XCTAssertEqual(NoteLinks.find(in: book).map { [$0.source, $0.target] }, [[0, 3], [2, 3]])
        let targets = NoteLinks.unlinkedTargets(in: book).mapValues { $0.map(\.value).sorted() }
        XCTAssertEqual(targets[0], ["2"])
        XCTAssertEqual(targets[1], ["2"])
        XCTAssertEqual(targets[2], ["2"])
        XCTAssertEqual(targets[4], ["1", "2", "3"])
        XCTAssertEqual(targets[5], ["1", "2", "3"])
        XCTAssertEqual(targets[6], ["1", "2", "3"])
        XCTAssertNil(targets[3])
        XCTAssertNil(targets[7])
    }

    func testEditedVolumeAlternatingVersoRectoRunningHeadersAlignBackmatterEssayNotes() {
        func verso(_ index: Int, _ markers: [String]) -> NoteLinks.Page {
            page(index, [line("EDITED VOLUME TITLE", y: 0.05, x: 0.30, width: 0.40, height: 0.012)]
                    + bodyLines(from: 0.14, to: 0.85),
                 markers: markers.enumerated().map { site($1, y: 0.25 + CGFloat($0) * 0.15) })
        }
        func recto(_ index: Int, _ essayTitle: String, _ markers: [String]) -> NoteLinks.Page {
            page(index, [line(essayTitle, y: 0.05, x: 0.28, width: 0.44, height: 0.012)]
                    + bodyLines(from: 0.14, to: 0.85),
                 markers: markers.enumerated().map { site($1, y: 0.25 + CGFloat($0) * 0.15) })
        }
        let body = [
            verso(0, ["1"]),
            recto(1, "THE COLONIAL ARCHIVE", ["2"]),
            verso(2, []),
            recto(3, "THE COLONIAL ARCHIVE", ["3"]),
            verso(4, ["1"]),
            recto(5, "FRONTIER TRADE NETWORKS", ["2"]),
            verso(6, []),
            recto(7, "FRONTIER TRADE NETWORKS", ["3"]),
        ]
        let back = page(8, [
            line("NOTES", y: 0.08, x: 0.44, width: 0.12, height: 0.015),
            line("The Colonial Archive", y: 0.15, x: 0.30, width: 0.40, height: 0.015),
            line("1. Archive note one.", y: 0.21, height: 0.014),
            line("2. Archive note two.", y: 0.25, height: 0.014),
            line("3. Archive note three.", y: 0.29, height: 0.014),
            line("Frontier Trade Networks", y: 0.40, x: 0.30, width: 0.40, height: 0.015),
            line("1. Frontier note one.", y: 0.46, height: 0.014),
            line("2. Frontier note two.", y: 0.50, height: 0.014),
            line("3. Frontier note three.", y: 0.54, height: 0.014),
        ])
        let links = NoteLinks.find(in: body + [back])
        XCTAssertEqual(links.count, 6)
        let essay1 = links.filter { $0.source <= 3 }
        let essay2 = links.filter { $0.source >= 4 }
        XCTAssertEqual(essay1.count, 3)
        XCTAssertTrue(essay1.allSatisfy { $0.note.minY < 0.35 })
        XCTAssertEqual(essay2.count, 3)
        XCTAssertTrue(essay2.allSatisfy { $0.note.minY > 0.42 })
    }

    func testEditedVolumeStartingOnRectoTakesEssayTitlesFromOddFolios() {
        // Verso = author, recto = essay title, and the scan's first page (position 0) is a recto.
        func leaf(_ index: Int, _ header: String, _ markers: [String]) -> NoteLinks.Page {
            page(index, [line(header, y: 0.05, x: 0.28, width: 0.44, height: 0.012),
                         line("\(index + 1)", y: 0.93, x: 0.49, width: 0.02, height: 0.012)]
                    + bodyLines(from: 0.14, to: 0.85),
                 markers: markers.enumerated().map { site($1, y: 0.25 + CGFloat($0) * 0.15) })
        }
        let body = [
            leaf(0, "THE COLONIAL ARCHIVE", ["1"]), leaf(1, "JANE EXAMPLE", ["2"]),
            leaf(2, "THE COLONIAL ARCHIVE", ["3"]), leaf(3, "JANE EXAMPLE", []),
            leaf(4, "FRONTIER TRADE NETWORKS", ["1"]), leaf(5, "JOHN SAMPLE", ["2"]),
            leaf(6, "FRONTIER TRADE NETWORKS", ["3"]), leaf(7, "JOHN SAMPLE", []),
        ]
        let back = page(8, [
            line("NOTES", y: 0.08, x: 0.44, width: 0.12, height: 0.015),
            line("The Colonial Archive", y: 0.15, x: 0.30, width: 0.40, height: 0.015),
            line("1. Archive note one.", y: 0.21, height: 0.014),
            line("2. Archive note two.", y: 0.25, height: 0.014),
            line("3. Archive note three.", y: 0.29, height: 0.014),
            line("Frontier Trade Networks", y: 0.40, x: 0.30, width: 0.40, height: 0.015),
            line("1. Frontier note one.", y: 0.46, height: 0.014),
            line("2. Frontier note two.", y: 0.50, height: 0.014),
            line("3. Frontier note three.", y: 0.54, height: 0.014),
        ])
        let links = NoteLinks.find(in: body + [back])
        XCTAssertEqual(links.map(\.source), [0, 1, 2, 4, 5, 6])
        XCTAssertEqual(links.map(\.note.minY), [0.21, 0.25, 0.29, 0.46, 0.50, 0.54])
    }

    func testStrayNotesHeadingInBodyDoesNotSuppressBackmatterLinks() {
        let stray = page(2, bodyLines(from: 0.12, to: 0.40)
            + [line("Notes", y: 0.50, x: 0.44, width: 0.12)] + bodyLines(from: 0.58, to: 0.85))
        let notes = page(4, [line("NOTES", y: 0.12, x: 0.44, width: 0.12, height: 0.015)]
            + (1...4).map { line("\($0). Citation \($0).", y: 0.18 + CGFloat($0) * 0.04, height: 0.015) })
        let book = [bodyPage(0, ["1", "2"]), bodyPage(1, ["3", "4"]), stray, bodyPage(3, []), notes]
        XCTAssertEqual(NoteLinks.find(in: book).map { [$0.source, $0.target] }, [[0, 4], [0, 4], [1, 4], [1, 4]])
    }

    func testCenteredNotesHeadingLevelWithFolioKeepsLeftColumnNotes() {
        let left = (0..<8).map { n in
            line(n % 2 == 0 ? "\(n / 2 + 1). Left column note." : "continued citation text",
                 y: 0.16 + CGFloat(n) * 0.03, x: 0.08, width: 0.38, height: 0.014)
        }
        let right = (0..<8).map { n in
            line(n % 2 == 0 ? "\(n / 2 + 5). Right column note." : "continued citation text",
                 y: 0.16 + CGFloat(n) * 0.03, x: 0.54, width: 0.38, height: 0.014)
        }
        let notes = page(2, [line("232", y: 0.08, x: 0.08, width: 0.03, height: 0.012),
                             line("NOTES", y: 0.08, x: 0.46, width: 0.10, height: 0.015)] + left + right)
        let book = [bodyPage(0, ["1", "2", "3", "4"]), bodyPage(1, ["5", "6", "7", "8"]), notes]
        XCTAssertEqual(NoteLinks.find(in: book).count, 8)
    }

    func testOffCenterTableCellsLeavePageSingleColumn() {
        let table = (0..<8).flatMap { n -> [NoteLinks.Line] in
            let y = 0.60 + CGFloat(n) * 0.03
            return [line("Label", y: y, x: 0.10, width: 0.17), line("Value of the row", y: y, x: 0.29, width: 0.55)]
        }
        XCTAssertTrue(page(0, bodyLines(from: 0.12, to: 0.55) + table).isSingleColumn)
    }
}
#endif
