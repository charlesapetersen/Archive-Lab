import CoreGraphics
import XCTest
@testable import ProcessorCore

final class CPUPageGeometryShadowTests: XCTestCase {
    func testConsecutiveFolioAndRunningHeaderAndMidSentence() {
        let p1 = CPUPageGeometry(
            source: .indraTiny,
            pageSize: CGSize(width: 1000, height: 1400),
            lines: [
                .init(text: "ANNUAL REPORT OF THE TREASURER  12", box: CGRect(x: 0.1, y: 0.04, width: 0.8, height: 0.02)),
                .init(text: "First paragraph of the document discusses the fiscal year.", box: CGRect(x: 0.1, y: 0.15, width: 0.8, height: 0.02)),
                .init(text: "Second line continues the explanation of regional budgets.", box: CGRect(x: 0.1, y: 0.20, width: 0.8, height: 0.02)),
                .init(text: "The committee reviewed all appropriations and concluded that", box: CGRect(x: 0.1, y: 0.80, width: 0.8, height: 0.02)),
            ]
        )
        let p2 = CPUPageGeometry(
            source: .indraTiny,
            pageSize: CGSize(width: 1000, height: 1400),
            lines: [
                .init(text: "13  ANNUAL REPORT OF THE TREASURER", box: CGRect(x: 0.1, y: 0.04, width: 0.8, height: 0.02)),
                .init(text: "further expenditures must remain within the approved ceiling.", box: CGRect(x: 0.1, y: 0.15, width: 0.8, height: 0.02)),
                .init(text: "Additional line with closing details for the second page.", box: CGRect(x: 0.1, y: 0.20, width: 0.8, height: 0.02)),
                .init(text: "Submitted respectfully by the undersigned members.", box: CGRect(x: 0.1, y: 0.25, width: 0.8, height: 0.02)),
            ]
        )

        let ev = SegmentationShadowEvidence.gapEvidence(pages: [p1, p2], fixedGaps: [false])
        XCTAssertEqual(ev.count, 1)
        XCTAssertTrue(ev[0].consecutiveFolio)
        XCTAssertTrue(ev[0].matchingRunningHeader)
        XCTAssertTrue(ev[0].midSentenceContinuation)
        XCTAssertTrue(ev[0].supportsContinuation)
    }

    func testWindowScheduleSkipsAllFixedAndDefersRedundantOnlyWhenCovered() {
        // 10 pages -> 4 windows with pages=7, stride=3: 0..<4, 0..<7, 3..<10, 6..<10
        let windows = [0..<4, 0..<7, 3..<10, 6..<10]
        // Gaps 0, 1, 2 fixed; gaps 3..8 all have strong CPU continuation
        let evidence: [SegmentationShadowEvidence.GapEvidence] = (0..<9).map { g in
            SegmentationShadowEvidence.GapEvidence(
                gap: g,
                fixed: g < 3,
                consecutiveFolio: g >= 3,
                matchingRunningHeader: false,
                midSentenceContinuation: false
            )
        }
        let schedule = SegmentationShadowEvidence.planWindows(windows: windows, evidence: evidence)
        XCTAssertEqual(schedule.skippedFixed, [0..<4])
        // Every non-fixed gap (3..8) must remain covered by at least one primary window
        for g in 3..<9 {
            XCTAssertTrue(schedule.primary.contains { $0.lowerBound <= g && g < $0.upperBound - 1 },
                          "gap \(g) lost primary coverage")
        }
        // At least one redundant overlapping window should be deferred
        XCTAssertFalse(schedule.deferred.isEmpty)
    }

    func testPromotionSafetyGatePromotesOnFailureOrNewOrLowConfidence() {
        let evidence = (0..<6).map { g in
            SegmentationShadowEvidence.GapEvidence(
                gap: g, fixed: false, consecutiveFolio: true,
                matchingRunningHeader: false, midSentenceContinuation: false
            )
        }
        let deferred = [0..<4, 3..<7]

        // All gaps have unanimous high-confidence continue -> promote nothing
        let none = SegmentationShadowEvidence.windowsToPromote(
            deferred: deferred, evidence: evidence,
            primaryVotes: { _ in [(isNew: false, confidence: 1.0)] },
            confidenceLevel: 0.995
        )
        XCTAssertTrue(none.isEmpty)

        // Gap 1 received a .new vote -> promote 0..<4 only
        let onNew = SegmentationShadowEvidence.windowsToPromote(
            deferred: deferred, evidence: evidence,
            primaryVotes: { g in g == 1 ? [(isNew: true, confidence: 1.0)] : [(isNew: false, confidence: 1.0)] },
            confidenceLevel: 0.995
        )
        XCTAssertEqual(onNew, [0..<4])

        // Gap 4 had 0 votes (primary window failed) -> promote 3..<7
        let onMissing = SegmentationShadowEvidence.windowsToPromote(
            deferred: deferred, evidence: evidence,
            primaryVotes: { g in g == 4 ? [] : [(isNew: false, confidence: 1.0)] },
            confidenceLevel: 0.995
        )
        XCTAssertEqual(onMissing, [3..<7])

        // Gap 5 had low confidence (0.98 <= 0.995) -> promote 3..<7
        let onLowConf = SegmentationShadowEvidence.windowsToPromote(
            deferred: deferred, evidence: evidence,
            primaryVotes: { g in g == 5 ? [(isNew: false, confidence: 0.98)] : [(isNew: false, confidence: 1.0)] },
            confidenceLevel: 0.995
        )
        XCTAssertEqual(onLowConf, [3..<7])
    }

    func testNoteLinkShadowRouterPrunesEmptyTilesAndSkipsBlankTargets() {
        let bodyPage = PrintedNoteLinks.Page(
            index: 0,
            lines: [
                .init(text: "Main text on page one with a footnote below.", box: CGRect(x: 0.1, y: 0.10, width: 0.8, height: 0.03)),
                .init(text: "Second line of body prose on the first page.", box: CGRect(x: 0.1, y: 0.15, width: 0.8, height: 0.03)),
                .init(text: "Third line of body prose continuing the argument.", box: CGRect(x: 0.1, y: 0.20, width: 0.8, height: 0.03)),
                .init(text: "1. First note text at the bottom of the page.", box: CGRect(x: 0.1, y: 0.85, width: 0.7, height: 0.02)),
            ],
            markers: [],
            raisedLabels: [],
            toPDF: .identity,
            rules: [0.80]
        )
        let tiles: [Int: [PrintedNoteLinkShadowRouter.Tile]] = [
            0: [
                .init(id: 0, ownerBox: CGRect(x: 0.08, y: 0.08, width: 0.84, height: 0.15)), // overlaps body lines
                .init(id: 1, ownerBox: CGRect(x: 0.08, y: 0.40, width: 0.84, height: 0.20)), // whitespace gap
            ]
        ]
        let plan = PrintedNoteLinkShadowRouter.plan(pages: [bodyPage], tilesByPage: tiles)
        XCTAssertEqual(plan.totalPages, 1)
        XCTAssertEqual(plan.routedPages.count, 1)
        guard let first = plan.routedPages.first else { return }
        XCTAssertEqual(first.keptTileIDs, [0])
        XCTAssertEqual(first.skippedEmptyTileIDs, [1])
        XCTAssertEqual(plan.keptTiles, 1)
        XCTAssertEqual(plan.skippedEmptyTiles, 1)
    }

    func testPrintedNoteLinesConversionPreservesReadingOrder() {
        let geom = CPUPageGeometry(
            source: .indraTiny,
            pageSize: CGSize(width: 1000, height: 1500),
            lines: [
                .init(text: "Second line", box: CGRect(x: 0.1, y: 0.20, width: 0.5, height: 0.02)),
                .init(text: "   ", box: CGRect(x: 0.1, y: 0.15, width: 0.5, height: 0.02)),
                .init(text: "First line", box: CGRect(x: 0.1, y: 0.10, width: 0.5, height: 0.02)),
            ]
        )
        let converted = geom.printedNoteLines
        XCTAssertEqual(converted.map(\.text), ["First line", "Second line"])
    }

    /// S-451: a page read as photographed answers for its upright copy.
    func testTurnedMovesEachBoxWithThePage() throws {
        // On a page photographed on its side, the first line of the upright page runs up its left edge.
        let photographed = CPUPageGeometry(source: .appleVision, pageSize: CGSize(width: 1500, height: 1000), lines: [
            .init(text: "Second", box: CGRect(x: 0.20, y: 0.30, width: 0.02, height: 0.60), confidence: 0.5),
            .init(text: "First", box: CGRect(x: 0.10, y: 0.40, width: 0.02, height: 0.50), confidence: 0.9),
        ])
        let upright = photographed.turned(clockwise: 90)
        XCTAssertEqual(upright.pageSize, CGSize(width: 1000, height: 1500))
        XCTAssertEqual(upright.lines.map(\.text), ["First", "Second"])
        XCTAssertEqual(upright.lines.map(\.confidence), [0.9, 0.5])
        let first = try XCTUnwrap(upright.lines.first).box
        for (got, want) in zip([first.minX, first.minY, first.width, first.height], [0.10, 0.10, 0.50, 0.02]) {
            XCTAssertEqual(got, want, accuracy: 1e-9)
        }
        XCTAssertEqual(photographed.turned(clockwise: 360), photographed)
        let half = photographed.turned(clockwise: 180)
        XCTAssertEqual(half.pageSize, photographed.pageSize)
        XCTAssertEqual(half.lines.map(\.text), ["First", "Second"])
        let threeQuarters = photographed.turned(clockwise: -90)
        for (a, b) in zip(threeQuarters.lines, half.turned(clockwise: 90).lines) {
            XCTAssertEqual(a.text, b.text)
            XCTAssertEqual(a.box.minX, b.box.minX, accuracy: 1e-9)
            XCTAssertEqual(a.box.minY, b.box.minY, accuracy: 1e-9)
        }
    }
}
