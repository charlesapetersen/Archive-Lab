import CoreGraphics
import ProcessorCore
import XCTest

final class PrintedNoteLinkLowQualityTests: XCTestCase {
    private typealias Notes = PrintedNoteLinks

    private func line(_ text: String, y: CGFloat, x: CGFloat = 0.12, width: CGFloat = 0.70, height: CGFloat = 0.018) -> Notes.Line {
        Notes.Line(text: text, box: CGRect(x: x, y: y, width: width, height: height))
    }

    private func page(_ index: Int, _ lines: [Notes.Line], markers: [String] = []) -> Notes.Page {
        let sites = markers.enumerated().map { offset, label in
            Notes.Site(label: Notes.Label(label[...])!,
                       box: CGRect(x: 0.45, y: 0.30 + CGFloat(offset) * 0.05, width: 0.01, height: 0.01))
        }
        return Notes.Page(index: index, lines: lines, markers: sites, raisedLabels: [], toPDF: .identity)
    }

    func testTightlyCroppedNotesOpenerAndChapterOpenersLinkCleanly() {
        // Simulates tightly-cropped scans where CHAPTER ONE/TWO sit at y=0.038..0.045 directly above
        // large display titles, and the centered NOTES opener sits at y=0.045.
        let body = [
            page(0, [
                line("CHAPTER ONE", y: 0.038, x: 0.07, width: 0.26, height: 0.020),
                line("Inch by Inch", y: 0.060, x: 0.07, width: 0.48, height: 0.052),
                line("Opening paragraph about the early campaign.", y: 0.18),
                line("Second line of body prose in chapter one.", y: 0.21),
                line("Third line of body prose in chapter one.", y: 0.24),
            ], markers: ["1", "2"]),
            page(1, [
                line("14 INCH BY INCH", y: 0.040, x: 0.07, width: 0.30),
                line("Continuation of chapter one prose.", y: 0.15),
                line("More prose in chapter one.", y: 0.18),
            ], markers: ["3"]),
            page(2, [
                line("CHAPTER TWO", y: 0.041, x: 0.07, width: 0.26, height: 0.020),
                line("Politics of Moderation", y: 0.063, x: 0.07, width: 0.50, height: 0.052),
                line("Opening paragraph about the later campaign.", y: 0.18),
                line("Second line of body prose in chapter two.", y: 0.21),
                line("Third line of body prose in chapter two.", y: 0.24),
            ], markers: ["1", "2"]),
            page(3, [
                line("42 POLITICS OF MODERATION", y: 0.040, x: 0.07, width: 0.30),
                line("Continuation of chapter two prose.", y: 0.15),
            ], markers: ["3"]),
        ]
        let notes = [
            page(4, [
                line("NOTES", y: 0.045, x: 0.38, width: 0.19, height: 0.031),
                line("Chapter One", y: 0.18, x: 0.42, width: 0.16, height: 0.019),
                line("1. First source for chapter one.", y: 0.24),
                line("2. Second source for chapter one.", y: 0.28),
                line("3. Third source for chapter one.", y: 0.32),
            ]),
            page(5, [
                line("Notes", y: 0.038, x: 0.80, width: 0.08, height: 0.018),
                line("Chapter Two", y: 0.18, x: 0.42, width: 0.16, height: 0.019),
                line("1. First source for chapter two.", y: 0.24),
                line("2. Second source for chapter two.", y: 0.28),
                line("3. Third source for chapter two.", y: 0.32),
            ]),
            page(6, [
                line("Notes", y: 0.038, x: 0.80, width: 0.08, height: 0.018),
                line("4. Fourth source for chapter two.", y: 0.24),
            ]),
        ]
        let links = Notes.find(in: body + notes)
        XCTAssertEqual(links.map { [$0.source, $0.target] }, [[0, 4], [0, 4], [1, 4], [2, 5], [2, 5], [3, 5]])
    }

    func testNoisyOCRMarkerOutlierAndOCRHeadingConfusionsDoNotDropChapters() {
        // Simulates worn 1-bit scans:
        // - Running headers "Introduction | 3" at y=0.086 must not spawn false chapters.
        // - A single noisy OCR marker "998" in a chapter must not wipe out explicit Chapter N alignment.
        // - "NOTES TO THE INTRODUCTION", "NOTES TO CHAPTER S" (5->S), and leading "I."/"I2." (1->I) recover.
        let body = [
            page(0, [
                line("Introduction", y: 0.20, x: 0.25, width: 0.21, height: 0.022),
                line("Overview of the History", y: 0.24, x: 0.25, width: 0.42, height: 0.024),
                line("First paragraph of the introduction.", y: 0.34),
                line("Second paragraph of the introduction.", y: 0.38),
            ], markers: ["1", "2"]),
            page(1, [
                line("Introduction | 3", y: 0.086, x: 0.14, width: 0.20, height: 0.014),
                line("More text in the introduction.", y: 0.18),
                line("Still inside the introduction.", y: 0.22),
            ], markers: ["3"]),
            page(2, [
                line("5", y: 0.12, x: 0.17, width: 0.03, height: 0.025),
                line("The Fifth Chapter Title", y: 0.20, x: 0.25, width: 0.50, height: 0.028),
                line("Opening paragraph of chapter five.", y: 0.32),
                line("Second line of chapter five prose.", y: 0.36),
                line("Third line of chapter five prose.", y: 0.40),
            ], markers: ["1", "2", "12", "998"]),
        ]
        let notes = [
            page(3, [
                line("Notes", y: 0.18, x: 0.25, width: 0.10, height: 0.022),
                line("NOTES TO THE INTRODUCTION", y: 0.28, x: 0.14, width: 0.33, height: 0.011),
                line("I. Opening source for the introduction.", y: 0.32),
                line("2. Second source for the introduction.", y: 0.36),
                line("3. Third source for the introduction.", y: 0.40),
                line("NOTES TO CHAPTER S", y: 0.52, x: 0.14, width: 0.23, height: 0.011),
                line("I. First source for chapter five.", y: 0.56),
                line("2. Second source for chapter five.", y: 0.60),
                line("I2. Twelfth source for chapter five.", y: 0.64),
            ]),
        ]
        let links = Notes.find(in: body + notes)
        XCTAssertEqual(links.count, 6)
        XCTAssertEqual(links.map(\.source), [0, 0, 1, 2, 2, 2])
        XCTAssertTrue(links.allSatisfy { $0.target == 3 })
    }

    func testDroppedChapterNumeralsRecoveredFromCorroboratedDisplayTitles() {
        // Simulates a worn scan where OCR dropped lone decorative numerals "1" and "3" above
        // display titles, while preserving "2" and "4", and each chapter title repeats in recto headers.
        let body = [
            page(0, [
                line("Complex Equality", y: 0.21, x: 0.21, width: 0.53, height: 0.055),
                line("Distributive justice is a large idea.", y: 0.44),
                line("It draws the entire world of goods.", y: 0.47),
            ], markers: ["1", "2"]),
            page(1, [
                line("Complex Equality", y: 0.04, x: 0.70, width: 0.20, height: 0.015),
                line("Continuation of chapter one.", y: 0.14),
            ]),
            page(2, [
                line("2", y: 0.095, x: 0.12, width: 0.03, height: 0.030),
                line("Membership", y: 0.20, x: 0.30, width: 0.38, height: 0.060),
                line("The idea of distributive justice.", y: 0.44),
                line("Presupposes a bounded world.", y: 0.47),
            ], markers: ["1", "2"]),
            page(3, [
                line("Membership", y: 0.04, x: 0.75, width: 0.15, height: 0.015),
                line("Continuation of chapter two.", y: 0.14),
            ]),
            page(4, [
                line("Hard Work", y: 0.20, x: 0.25, width: 0.40, height: 0.052),
                line("It is not a question of demand.", y: 0.44),
                line("Some work is hard and necessary.", y: 0.47),
            ], markers: ["1", "2"]),
            page(5, [
                line("Hard Work", y: 0.04, x: 0.75, width: 0.15, height: 0.015),
                line("Continuation of chapter three.", y: 0.14),
            ]),
            page(6, [
                line("4", y: 0.095, x: 0.12, width: 0.03, height: 0.030),
                line("Office", y: 0.20, x: 0.35, width: 0.25, height: 0.050),
                line("Simple equality in office.", y: 0.44),
                line("Meritocracy and qualification.", y: 0.47),
            ], markers: ["1", "2"]),
        ]
        let notes = [
            page(7, [
                line("NOTES", y: 0.045, x: 0.38, width: 0.19, height: 0.031),
                line("Chapter 1", y: 0.18, x: 0.44, width: 0.11, height: 0.018),
                line("1. Chapter one first note.", y: 0.24),
                line("2. Chapter one second note.", y: 0.28),
                line("Chapter 2", y: 0.36, x: 0.44, width: 0.11, height: 0.018),
                line("1. Chapter two first note.", y: 0.42),
                line("2. Chapter two second note.", y: 0.46),
            ]),
            page(8, [
                line("Chapter 3", y: 0.18, x: 0.44, width: 0.11, height: 0.018),
                line("1. Chapter three first note.", y: 0.24),
                line("2. Chapter three second note.", y: 0.28),
                line("Chapter 4", y: 0.36, x: 0.44, width: 0.11, height: 0.018),
                line("1. Chapter four first note.", y: 0.42),
                line("2. Chapter four second note.", y: 0.46),
            ]),
        ]
        let links = Notes.find(in: body + notes)
        XCTAssertEqual(links.map { [$0.source, $0.target] }, [[0, 7], [0, 7], [2, 7], [2, 7], [4, 8], [4, 8], [6, 8], [6, 8]])
    }

    func testUnconfirmedLeadingRomanIWithoutNoteTwoIsNotTreatedAsNoteOne() {
        let body = [
            page(0, [
                line("Chapter 1", y: 0.14, x: 0.12, width: 0.22, height: 0.022),
                line("Opening paragraph of chapter one.", y: 0.24),
            ], markers: ["1"]),
        ]
        let notes = [
            page(1, [
                line("NOTES", y: 0.12, x: 0.38, width: 0.19, height: 0.028),
                line("Chapter 1", y: 0.20, x: 0.42, width: 0.16, height: 0.019),
                line("I. Sources and abbreviations used in this chapter.", y: 0.28),
                line("Archives consulted include the city ledger.", y: 0.32),
            ]),
        ]
        XCTAssertTrue(Notes.find(in: body + notes).isEmpty)
    }
}
