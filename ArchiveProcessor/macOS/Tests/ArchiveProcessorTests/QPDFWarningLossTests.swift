#if DEBUG
import CoreGraphics
import Foundation
import PDFKit
import ProcessorCore
import VisionOCRKit
import XCTest

/// S-462: qpdf exit 3 ("succeeded with warnings") can write a damaged page's picture as empty while its text and box
/// read back unchanged.
final class QPDFWarningLossTests: XCTestCase {
    private var scratch: URL!

    override func setUpWithError() throws {
        try XCTSkipIf(CompressedPage.qpdf == nil, "qpdf is needed")
        scratch = FileManager.default.temporaryDirectory.appendingPathComponent("qpdf-warnings-" + UUID().uuidString)
        try FileManager.default.createDirectory(at: scratch, withIntermediateDirectories: true)
    }

    override func tearDownWithError() throws {
        if let scratch { try? FileManager.default.removeItem(at: scratch) }
    }

    private func darkPixels(_ url: URL, page: Int = 0) throws -> Int {
        let doc = try XCTUnwrap(PDFDocument(url: url))
        let drawn = try XCTUnwrap(ScannedPDFSpreads.draw(try XCTUnwrap(doc.page(at: page)), dpi: 72))
        let data = try XCTUnwrap(drawn.dataProvider?.data) as Data
        return stride(from: 0, to: data.count, by: 4).filter { data[$0] < 128 }.count
    }

    private func split(_ source: URL, to output: URL) throws -> Int {
        let doc = try XCTUnwrap(PDFDocument(url: source))
        let seen = try XCTUnwrap(PDFToImageConverter.renderPageImage(try XCTUnwrap(doc.page(at: 1))))
        let crop = FacingSpread.Crop(width: seen.width, height: seen.height, quarterTurns: 0, top: seen.width / 2,
                                     bottom: seen.width / 2, side: FacingSpread.Order.leftToRight.first)
        let plan = ScannedPDFSpreadPlan(order: .leftToRight, spreads: [.init(sourcePageIndex: 1, crop: crop)])
        return try ScannedPDFSpreads.writeSplitCopy(of: source, password: nil, plan: plan, to: output, work: scratch,
                                                    control: RunControl())
    }

    func testSplitRefusesAKeptPageWhosePictureQPDFWouldDrop() throws {
        let source = try QPDFWarningFixture.write(.imageEnd, spread: true, in: scratch)
        XCTAssertGreaterThan(try darkPixels(source), 10_000, "Quartz draws the source's picture")
        let output = scratch.appendingPathComponent("split.pdf")
        XCTAssertThrowsError(try split(source, to: output)) {
            XCTAssertTrue($0.localizedDescription.contains("page 1"), $0.localizedDescription)
        }
    }

    func testSplitKeepsADamagedFileThatLosesNothing() throws {
        let source = try QPDFWarningFixture.write(.xrefOffset, spread: true, in: scratch)
        let output = scratch.appendingPathComponent("split.pdf")
        XCTAssertEqual(try split(source, to: output), 3)
        XCTAssertEqual(try darkPixels(output), try darkPixels(source))
    }
}
#endif
