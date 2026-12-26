#if DEBUG
import CoreGraphics
import ProcessorCore
import XCTest

/// W49.proc-s440-verify: Notes sections headed "Chapter Title (pp. 10-14)", and the lines that only look like part of one.
final class PrintedNoteLinkInlineRangeGuardTests: XCTestCase {
    private typealias NoteLinks = PrintedNoteLinks

    private func line(_ text: String, y: CGFloat, x: CGFloat = 0.10, width: CGFloat = 0.65) -> NoteLinks.Line {
        NoteLinks.Line(text: text, box: CGRect(x: x, y: y, width: width, height: 0.014))
    }

    private func site(_ label: String, y: CGFloat, width: CGFloat = 0.008, height: CGFloat = 0.009) -> NoteLinks.Site {
        NoteLinks.Site(label: NoteLinks.Label(label[...])!, box: CGRect(x: 0.40, y: y, width: width, height: height))
    }

    private func page(_ index: Int, _ lines: [NoteLinks.Line], markers: [NoteLinks.Site] = []) -> NoteLinks.Page {
        let ordered = lines.sorted { ($0.box.minY, $0.box.minX) < ($1.box.minY, $1.box.minX) }
        return NoteLinks.Page(index: index, lines: ordered, markers: markers, raisedLabels: [], toPDF: .identity)
    }

    private func bodyPage(_ index: Int, folio: Int, _ labels: [String] = [], heading: String? = nil) -> NoteLinks.Page {
        var lines = stride(from: CGFloat(0.20), to: 0.80, by: 0.03).map { line("A full line of body prose in this chapter.", y: $0) }
        if let heading { lines.append(line(heading, y: 0.13, width: 0.30)) }
        lines.append(line("\(folio)", y: 0.90, x: 0.45, width: 0.03))
        return page(index, lines, markers: labels.enumerated().map { site($1, y: 0.23 + CGFloat($0) * 0.06) })
    }

    /// Pages 10 to 27, one folio each, with the given markers on the named folios.
    private func body(_ labels: [Int: [String]], headings: [Int: String] = [:]) -> [NoteLinks.Page] {
        (10...27).map { bodyPage($0 - 10, folio: $0, labels[$0] ?? [], heading: headings[$0]) }
    }

    /// Lines set at `leading`, with a blank line above each one that starts with "#".
    private func notes(_ index: Int, from top: CGFloat = 0.08, leading: CGFloat = 0.018, header: [NoteLinks.Line] = [],
                       _ texts: [String]) -> NoteLinks.Page {
        var y = top, lines = header
        for text in texts {
            if text.hasPrefix("#") { y += 0.02 }
            lines.append(line(String(text.drop { $0 == "#" }), y: y))
            y += leading
        }
        return page(index, lines)
    }

    private func pairs(_ links: [NoteLinks.Link], _ pages: [NoteLinks.Page]) -> [String] {
        links.map { link in
            let note = pages.first { $0.index == link.target }!.lines.first { abs($0.box.minY - link.note.minY) < 0.001 }?.text ?? "?"
            return "\(link.source + 10): \(note)"
        }
    }

    // MARK: S-440

    private let threeChapters = [12: ["1", "2", "3"], 17: ["1", "2"], 23: ["1", "2"]]
    private let threeChapterLinks = ["12: 1. Alpha one.", "12: 2. Alpha two, Oxford", "12: 3. Alpha three.",
                                     "17: 1. Beta one.", "17: 2. Beta two.", "23: 1. Gamma one.", "23: 2. Gamma two."]

    /// The wrapped end of note 2 cites pages that belong to a later chapter.
    func testWrappedCitationWithPageRangeIsNotASectionHeading() {
        for leading in [0.018, 0.03] {
            let pages = body(threeChapters) + [notes(18, leading: leading, [
                "Notes", "#Alpha (pp. 10-14)", "1. Alpha one.", "2. Alpha two, Oxford", "University Press (pp. 15-20)", "3. Alpha three.",
                "#Beta (pp. 15-20)", "1. Beta one.", "2. Beta two.", "#Gamma (pp. 21-27)", "1. Gamma one.", "2. Gamma two.",
            ])]
            XCTAssertEqual(pairs(NoteLinks.find(in: pages), pages), threeChapterLinks, "leading \(leading)")
        }
    }

    /// The last note of a chapter cites a high page, and the chapters after it start lower.
    func testCitationToAHighPageDoesNotLockOutLaterChapters() {
        for (leading, cited) in [(0.018, "250-265"), (0.03, "250-265"), (0.03, "21-27")] {
            let pages = body(threeChapters) + [notes(18, leading: leading, [
                "Notes", "#Alpha (pp. 10-14)", "1. Alpha one.", "2. Alpha two, Oxford", "University Press (pp. \(cited))", "3. Alpha three.",
                "#Beta (pp. 15-20)", "1. Beta one.", "2. Beta two.", "#Gamma (pp. 21-27)", "1. Gamma one.", "2. Gamma two.",
            ])]
            XCTAssertEqual(pairs(NoteLinks.find(in: pages), pages), threeChapterLinks, "\(leading) \(cited)")
        }
    }

    /// Notes numbered through the book give no restart to tell a heading by; the spacing above the line does.
    func testWrappedCitationInContinuouslyNumberedNotes() {
        let pages = body([12: ["1", "2", "3"], 17: ["4", "5"], 23: ["6", "7"]]) + [notes(18, [
            "Notes", "#Alpha (pp. 10-14)", "1. Alpha one.", "2. Alpha two, Oxford", "University Press (pp. 21-27)", "3. Alpha three.",
            "#Beta (pp. 15-20)", "4. Beta one.", "5. Beta two.", "#Gamma (pp. 21-27)", "6. Gamma one.", "7. Gamma two.",
        ])]
        XCTAssertEqual(pairs(NoteLinks.find(in: pages), pages),
                       ["12: 1. Alpha one.", "12: 2. Alpha two, Oxford", "12: 3. Alpha three.", "17: 4. Beta one.",
                        "17: 5. Beta two.", "23: 6. Gamma one.", "23: 7. Gamma two."])
    }

    /// Three wrapped citations in rising order must not take over a book whose Notes are headed by chapter.
    func testWrappedCitationsDoNotReplaceChapterHeadings() {
        for leading in [0.018, 0.03] {
            let pages = body([12: ["1", "2", "3"], 17: ["1", "2", "3"], 23: ["1", "2", "3"]],
                             headings: [10: "Chapter 1: Alpha", 15: "Chapter 2: Beta", 21: "Chapter 3: Gamma"])
                + [notes(18, leading: leading, [
                    "Notes", "#Chapter 1: Alpha", "1. Smith, Letters.", "Oxford Press (pp. 10-14)", "2. Smith, Diaries.", "3. Smith, Papers.",
                    "#Chapter 2: Beta", "1. Jones, Letters.", "Oxford Press (pp. 15-20)", "2. Jones, Diaries.", "3. Jones, Papers.",
                    "#Chapter 3: Gamma", "1. Brown, Letters.", "Oxford Press (pp. 21-27)", "2. Brown, Diaries.", "3. Brown, Papers.",
                ])]
            XCTAssertEqual(pairs(NoteLinks.find(in: pages), pages),
                           ["12: 1. Smith, Letters.", "12: 2. Smith, Diaries.", "12: 3. Smith, Papers.",
                            "17: 1. Jones, Letters.", "17: 2. Jones, Diaries.", "17: 3. Jones, Papers.",
                            "23: 1. Brown, Letters.", "23: 2. Brown, Diaries.", "23: 3. Brown, Papers."], "leading \(leading)")
        }
    }

    /// The other side of the rule: a heading set solid, or one that wraps, still opens its section.
    func testTightAndWrappedSectionHeadingsStillOpenTheirSections() {
        let pages = body([12: ["1", "2"], 17: ["1", "2"], 23: ["1", "2"]]) + [notes(18, [
            "Notes", "#Alpha (pp. 10-14)", "1. Alpha one.", "2. Alpha two.", "Beta (pp. 15-20)", "1. Beta one.", "2. Beta two.",
            "#A Long Title That Wraps Before", "Gamma (pp. 21-27)", "1. Gamma one.", "2. Gamma two.",
        ])]
        XCTAssertEqual(pairs(NoteLinks.find(in: pages), pages),
                       ["12: 1. Alpha one.", "12: 2. Alpha two.", "17: 1. Beta one.", "17: 2. Beta two.",
                        "23: 1. Gamma one.", "23: 2. Gamma two."])
    }

    /// A page ends inside a note, on the line that cites pages of a later chapter.
    func testWrappedCitationOnTheLastLineOfAPageIsNotASectionHeading() {
        let pages = body(threeChapters) + [
            notes(18, ["Notes", "#Alpha (pp. 10-14)", "1. Alpha one.", "2. Alpha two, Oxford", "University Press (pp. 15-20)"]),
            notes(19, ["3. Alpha three.", "#Beta (pp. 15-20)", "1. Beta one.", "2. Beta two.",
                       "#Gamma (pp. 21-27)", "1. Gamma one.", "2. Gamma two."]),
        ]
        XCTAssertEqual(pairs(NoteLinks.find(in: pages), pages), threeChapterLinks)
    }

    /// S-453: the Notes begin in two columns, and a note runs over onto the first line of the second one.
    func testWrappedCitationAtTheTopOfTheSecondColumnIsNotASectionHeading() {
        func column(x: CGFloat, _ texts: [String]) -> [NoteLinks.Line] {
            texts.enumerated().map { line($1, y: 0.12 + CGFloat($0) * 0.018, x: x, width: 0.36) }
        }
        let opener = page(18, [line("Notes", y: 0.08, width: 0.10)]
            + column(x: 0.08, ["Alpha (pp. 10-14)"] + (1...4).flatMap { ["\($0). Alpha \($0), with the edition", "and the place it was printed."] }
                + ["5. Alpha 5, Oxford"])
            + column(x: 0.54, ["University Press (pp. 21-27)"]
                + (6...8).flatMap { ["\($0). Alpha \($0), with the edition", "and the place it was printed."] }))
        let second = notes(19, ["#Beta (pp. 15-20)", "1. Beta one.", "2. Beta two.",
                                "#Gamma (pp. 21-27)", "1. Gamma one.", "2. Gamma two."])
        let pages = body([12: ["1", "2", "3", "4"], 13: ["5", "6", "7", "8"], 17: ["1", "2"], 23: ["1", "2"]]) + [opener, second]
        XCTAssertEqual(NoteLinks.find(in: pages).map { $0.source + 10 }, [12, 12, 12, 12, 13, 13, 13, 13, 17, 17, 23, 23])
    }

    /// Headings with no notes under them must not outvote a section that has some.
    func testEmptyHeadingsDoNotDisplaceASectionWithNotes() {
        let pages = body(threeChapters) + [notes(18, [
            "Notes", "#Alpha (pp. 10-14)", "1. Alpha one.", "2. Alpha two, Oxford", "3. Alpha three.",
            "#Plates (pp. 24-25)", "#Maps (pp. 25-26)", "#Tables (pp. 26-27)",
            "#Beta (pp. 15-20)", "1. Beta one.", "2. Beta two.", "#Gamma (pp. 21-27)", "1. Gamma one.", "2. Gamma two.",
        ])]
        XCTAssertEqual(pairs(NoteLinks.find(in: pages), pages), threeChapterLinks)
    }

    // MARK: S-441

    func testSkippedFirstSectionDoesNotShiftUnlinkedTargets() {
        // Alpha's first three notes were lost, so its section is skipped. Beta 2 and Gamma 3 have no marker.
        let pages = body([17: ["1", "3"], 23: ["1", "2"], 26: ["1", "2"]]) + [notes(18, [
            "Notes", "#Alpha (pp. 10-14)", "4. Alpha four.", "5. Alpha five.",
            "#Beta (pp. 15-20)", "1. Beta one.", "2. Beta two.", "3. Beta three.",
            "#Gamma (pp. 21-24)", "1. Gamma one.", "2. Gamma two.", "3. Gamma three.",
            "#Delta (pp. 25-27)", "1. Delta one.", "2. Delta two.",
        ])]
        XCTAssertEqual(NoteLinks.find(in: pages).count, 6)
        let targets = NoteLinks.backmatterRouting(in: pages).unlinkedTargets.filter { !$0.value.isEmpty }
        XCTAssertEqual(targets.mapValues { $0.map(\.value).sorted() }, [7: ["2"], 13: ["3"], 14: ["3"]])
    }

    // MARK: S-442

    func testVersoFolioBesideRunningHeaderDoesNotEndContinuousNumbering() {
        let headers = [[line("242", y: 0.060, width: 0.03), line("BOOK TITLE", y: 0.060, x: 0.15, width: 0.20)],
                       [line("242 Book Title", y: 0.060, width: 0.25)],
                       [line("242", y: 0.060, width: 0.03), line("NOTES", y: 0.060, x: 0.15, width: 0.08)]]
        for header in headers {
            let pages = body([12: ["1", "2", "3"], 17: ["4", "5"], 23: ["6", "7"]]) + [
                notes(18, ["Notes", "#Alpha (pp. 10-14)", "1. Alpha one.", "2. Alpha two."]),
                notes(19, from: 0.10, header: header, [
                    "3. Alpha three.", "#Beta (pp. 15-20)", "4. Beta one.", "5. Beta two.",
                    "#Gamma (pp. 21-27)", "6. Gamma one.", "7. Gamma two."]),
            ]
            XCTAssertEqual(NoteLinks.find(in: pages).map { $0.source + 10 }, [12, 12, 12, 17, 17, 23, 23], header[0].text)
            XCTAssertEqual(NoteLinks.backmatterRouting(in: pages).mappedDefinitions, 7, header[0].text)
        }
    }

    /// Without a running header the first line of a page can be a note.
    func testNoteOnTheFirstLineOfAPageIsKept() {
        let pages = body([12: ["1", "2", "3"], 17: ["4", "5"], 23: ["6", "7"]]) + [
            notes(18, ["Notes", "#Alpha (pp. 10-14)", "1 Alpha one.", "2 Alpha two."]),
            notes(19, from: 0.065, ["3 Alpha three.", "#Beta (pp. 15-20)", "4 Beta one.", "5 Beta two.",
                                    "#Gamma (pp. 21-27)", "6 Gamma one.", "7 Gamma two."]),
        ]
        XCTAssertEqual(NoteLinks.find(in: pages).count, 7)
    }

    private func chapterBook(top header: [NoteLinks.Line], _ second: [String]) -> [NoteLinks.Page] {
        body([12: ["1", "2"], 21: ["1", "2"]], headings: [10: "Chapter 1: Alpha", 19: "Chapter 2: Beta"]) + [
            notes(18, ["Notes", "#Chapter 1: Alpha", "1. Alpha one.", "2. Alpha two."]),
            notes(19, from: 0.10, header: header, second),
        ]
    }

    func testVersoRunningHeaderIsNotANoteOfItsChapter() {
        let headers = [[line("242 Book Title", y: 0.060, width: 0.25)],
                       [line("242", y: 0.060, width: 0.03), line("Book Title", y: 0.060, x: 0.15, width: 0.20)]]
        for header in headers {
            let pages = chapterBook(top: header, ["3. Smith, Letters, 14.", "#Chapter 2: Beta", "1. Beta one.", "2. Beta two."])
            let routing = NoteLinks.backmatterRouting(in: pages)
            XCTAssertEqual(routing.mappedDefinitions, 5, header[0].text)
            XCTAssertFalse(routing.unlinkedTargets.values.contains { $0.contains { $0.value == "242" } }, header[0].text)
        }
    }

    func testChapterHeadingMergedWithItsFolioOpensTheChapter() {
        for heading in ["242 Notes to Chapter 2", "Notes to Chapter 2 243"] {
            let pages = chapterBook(top: [line(heading, y: 0.062, width: 0.35)], ["1. Beta one.", "2. Beta two."])
            XCTAssertEqual(pairs(NoteLinks.find(in: pages), pages),
                           ["12: 1. Alpha one.", "12: 2. Alpha two.", "21: 1. Beta one.", "21: 2. Beta two."], heading)
        }
    }

    /// A heading ends one page and its first note, well into a continuous numbering, starts the next.
    func testHighNoteOnTheFirstLineAfterAHeadingIsKept() {
        let alpha = (1...24).map { "\($0) Alpha \($0)." }
        let pages = body([11: ["1", "2", "3"], 13: ["22", "23", "24"], 17: ["25", "26"], 23: ["27", "28"]]) + [
            notes(18, ["Notes", "#Alpha (pp. 10-14)"] + alpha + ["#Beta (pp. 15-20)"]),
            notes(19, from: 0.065, ["25 Beta one.", "26 Beta two.", "#Gamma (pp. 21-27)", "27 Gamma one.", "28 Gamma two."]),
        ]
        XCTAssertEqual(NoteLinks.find(in: pages).map { $0.source + 10 }, [11, 11, 11, 13, 13, 13, 17, 17, 23, 23])
    }

    /// The heading ends one page, and note 1 stands apart from a longer note 2 on the next.
    func testNoteOneOnTheFirstLineAfterAHeadingIsKept() {
        let pages = body([12: ["1", "2"], 21: ["1", "2"]], headings: [10: "Chapter 1: Alpha", 19: "Chapter 2: Beta"]) + [
            notes(18, ["Notes", "#Chapter 1: Alpha", "1 Smith, Letters.", "2 Smith, Diaries.", "#Chapter 2: Beta"]),
            notes(19, from: 0.065, ["1 Jones, Letters.", "#2 Jones, Diaries, in the second", "edition, with the preface", "by the editor."]),
        ]
        XCTAssertEqual(NoteLinks.find(in: pages).map { $0.source + 10 }, [12, 12, 21, 21])
    }

    /// A note without a full stop after its number can begin like a heading.
    func testNoteThatBeginsLikeAHeadingStaysANote() {
        for note in ["3 Chapter 3 argues that prices fell.", "3 Introduction to the problem of prices.", "3 Notes to Chapter 2, above."] {
            let pages = body([12: ["1", "2", "3"], 21: ["1", "2"]], headings: [10: "Chapter 1: Alpha", 19: "Chapter 2: Beta"]) + [
                notes(18, ["Notes", "#Chapter 1: Alpha", "1 Smith, Letters.", "2 Smith, Diaries."]),
                notes(19, from: 0.065, [note, "#Chapter 2: Beta", "1 Jones, Letters.", "2 Jones, Diaries."]),
            ]
            XCTAssertEqual(NoteLinks.find(in: pages).map { $0.source + 10 }, [12, 12, 12, 21, 21], note)
        }
    }

    func testAppendixNumberAtTheTopOfAPageIsNotAFolio() {
        let pages = body([12: ["1", "2"], 21: ["1", "2"]], headings: [10: "Appendix 11: Alpha", 19: "Appendix 12: Beta"]) + [
            notes(18, ["Notes", "#Appendix 11", "1. Smith, Letters.", "2. Smith, Diaries."]),
            notes(19, ["Appendix 12", "1. Jones, Letters.", "2. Jones, Diaries."]),
        ]
        XCTAssertEqual(NoteLinks.find(in: pages).map { $0.source + 10 }, [12, 12, 21, 21])
    }

    // MARK: S-443

    func testInlineSectionsWithoutMarkersKeepTheirRoutingWhenABodyHeadingIsRead() {
        let texts = ["Notes", "#Alpha (pp. 10-14)", "1. Alpha one.", "2. Alpha two.", "#Beta (pp. 15-20)", "1. Beta one.",
                     "2. Beta two.", "#Gamma (pp. 21-27)", "1. Gamma one.", "2. Gamma two."]
        for headings in [[10: "Introduction"], [10: "Chapter 1: Alpha", 15: "Chapter 2: Beta"]] {
            let pages = body([:], headings: headings) + [notes(18, texts)]
            let routing = NoteLinks.backmatterRouting(in: pages)
            XCTAssertEqual(routing.mappedDefinitions, 6)
            XCTAssertEqual(routing.unlinkedTargets[2].map { $0.map(\.value).sorted() }, ["1", "2"])
        }
    }

    private func platePage(_ index: Int) -> NoteLinks.Page {
        page(index, [line("Plate 3. The harbour at dawn.", y: 0.80)], markers: [site("3", y: 0.80)])
    }

    func testPlateCaptionAndSpeckAreNotMarkersOfOneRunOfNotes() {
        let end = notes(9, ["Notes", "#1. Note one.", "2. Note two.", "3. Note three.", "4. Note four."])
        func book(_ third: NoteLinks.Page) -> [NoteLinks.Page] {
            [bodyPage(0, folio: 1, ["1"]), bodyPage(1, folio: 2, ["2"]), third, bodyPage(3, folio: 4), bodyPage(4, folio: 5, ["4"]), end]
        }
        XCTAssertEqual(NoteLinks.find(in: book(platePage(2))).map(\.source), [0, 1, 4])
        let speck = bodyPage(2, folio: 3)
        let specked = page(2, speck.lines, markers: [site("3", y: 0.30, width: 0.002, height: 0.002)])
        XCTAssertEqual(NoteLinks.find(in: book(specked)).map(\.source), [0, 1, 4])
    }

    func testPlateCaptionAndSpeckAreNotMarkersOfAnArticle() {
        func issue(_ extra: NoteLinks.Page) -> [NoteLinks.Page] {
            func close(_ index: Int) -> NoteLinks.Page {
                page(index, stride(from: CGFloat(0.12), to: 0.40, by: 0.03).map { line("A full line of body prose in this essay.", y: $0) }
                        + [line("Notes", y: 0.46, width: 0.08), line("1. Note one.", y: 0.50), line("2. Note two.", y: 0.53),
                           line("3. Note three.", y: 0.56), line("4. Note four.", y: 0.59)])
            }
            return [bodyPage(0, folio: 1, ["1", "2"]), extra, bodyPage(2, folio: 3, ["4"]), close(3),
                    bodyPage(4, folio: 5, ["1", "2"]), bodyPage(5, folio: 6, ["3", "4"]), close(6)]
        }
        XCTAssertEqual(NoteLinks.find(in: issue(platePage(1))).map(\.source), [0, 0, 2, 4, 4, 5, 5])
        let specked = page(1, bodyPage(1, folio: 2).lines, markers: [site("3", y: 0.30, width: 0.002, height: 0.002)])
        XCTAssertEqual(NoteLinks.find(in: issue(specked)).map(\.source), [0, 0, 2, 4, 4, 5, 5])
    }
}
#endif
