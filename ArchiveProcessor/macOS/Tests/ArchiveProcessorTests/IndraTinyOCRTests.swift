import AppKit
import CoreGraphics
import Foundation
import XCTest

final class IndraTinyOCRTests: XCTestCase {
    private static let resourcesDir: URL = URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent() // ArchiveProcessorTests
        .deletingLastPathComponent() // Tests
        .deletingLastPathComponent() // macOS
        .appendingPathComponent("Sources/ArchiveProcessor/Resources", isDirectory: true)

    private static let sharedEngine: IndraTinyOCR? = try? IndraTinyOCR(
        detURL: resourcesDir.appendingPathComponent("IndraTinyDet.mlpackage"),
        recURL: resourcesDir.appendingPathComponent("IndraTinyRec.mlpackage"),
        orderURL: resourcesDir.appendingPathComponent("IndraTinyOrder.mlpackage"),
        vocabURL: resourcesDir.appendingPathComponent("IndraTinyVocab.json")
    )

    private func engine() throws -> IndraTinyOCR {
        try XCTUnwrap(Self.sharedEngine, "Failed to load bundled Indra Tiny Core ML models")
    }

    private func renderSyntheticPage(width: Int, height: Int, background: CGFloat = 0.97, draw: (CGContext) -> Void) throws -> CGImage {
        let rep = NSBitmapImageRep(
            bitmapDataPlanes: nil, pixelsWide: width, pixelsHigh: height,
            bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false,
            colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0
        )
        let unwrapped = try XCTUnwrap(rep)
        let nsCtx = try XCTUnwrap(NSGraphicsContext(bitmapImageRep: unwrapped))
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = nsCtx
        let cg = nsCtx.cgContext
        cg.setFillColor(red: background, green: background, blue: background, alpha: 1)
        cg.fill(CGRect(x: 0, y: 0, width: width, height: height))
        draw(cg)
        NSGraphicsContext.restoreGraphicsState()
        return try XCTUnwrap(unwrapped.cgImage)
    }

    private func drawLine(_ text: String, at point: CGPoint, size: CGFloat, height: Int) {
        let font = NSFont(name: "Times New Roman", size: size) ?? NSFont.systemFont(ofSize: size)
        let attrs: [NSAttributedString.Key: Any] = [
            .font: font,
            .foregroundColor: NSColor(white: 0.08, alpha: 1)
        ]
        // NSGraphicsContext uses bottom-left origin; convert from top-down y.
        let y = CGFloat(height) - point.y - size * 1.2
        NSString(string: text).draw(at: CGPoint(x: point.x, y: y), withAttributes: attrs)
    }

    func testSingleColumnPrintedLatinTextAndBoxes() async throws {
        let ocr = try engine()
        let img = try renderSyntheticPage(width: 900, height: 600) { _ in
            self.drawLine("STANFORD UNIVERSITY ARCHIVES", at: CGPoint(x: 80, y: 60), size: 32, height: 600)
            self.drawLine("October 14, 1968", at: CGPoint(x: 80, y: 125), size: 24, height: 600)
            self.drawLine("Enclosed please find the printed minutes of the", at: CGPoint(x: 80, y: 195), size: 24, height: 600)
            self.drawLine("Committee on Historical Collections for Autumn 1968.", at: CGPoint(x: 80, y: 235), size: 24, height: 600)
        }
        let page = try await ocr.recognize(cgImage: img)
        XCTAssertEqual(page.lines.count, 4)
        XCTAssertTrue(page.text.contains("STANFORD UNIVERSITY ARCHIVES"), page.text)
        XCTAssertTrue(page.text.contains("October 14, 1968"), page.text)
        XCTAssertTrue(page.text.contains("Committee on Historical Collections"), page.text)
        for line in page.lines {
            XCTAssertGreaterThan(line.box.width, 20)
            XCTAssertGreaterThan(line.box.height, 8)
            XCTAssertGreaterThanOrEqual(line.box.minX, 0)
            XCTAssertLessThanOrEqual(line.box.maxX, 900)
            XCTAssertGreaterThanOrEqual(line.confidence, 0.5)
        }
    }

    func testTwoColumnReadingOrder() async throws {
        let ocr = try engine()
        let img = try renderSyntheticPage(width: 1100, height: 650) { _ in
            self.drawLine("ANNUAL REPORT OF THE LIBRARY", at: CGPoint(x: 80, y: 50), size: 32, height: 650)
            let left = [
                "First column paragraph one begins",
                "here with printed Latin text and",
                "continues down the left column."
            ]
            let right = [
                "Second column starts at the top",
                "right after the left column ends",
                "across both multi-column blocks."
            ]
            for (i, line) in left.enumerated() {
                self.drawLine(line, at: CGPoint(x: 80, y: 145 + i * 44), size: 24, height: 650)
            }
            for (i, line) in right.enumerated() {
                self.drawLine(line, at: CGPoint(x: 590, y: 145 + i * 44), size: 24, height: 650)
            }
        }
        let page = try await ocr.recognize(cgImage: img)
        let text = page.text
        let leftEnd = try XCTUnwrap(text.range(of: "left column"))
        let rightStart = try XCTUnwrap(text.range(of: "Second column"))
        XCTAssertLessThan(leftEnd.lowerBound, rightStart.lowerBound, "Expected left column before right column:\n\(text)")
    }

    func testBoxFolderLabelIdentifiers() async throws {
        let ocr = try engine()
        let img = try renderSyntheticPage(width: 720, height: 380, background: 0.94) { cg in
            cg.setStrokeColor(red: 0.15, green: 0.15, blue: 0.15, alpha: 1)
            cg.setLineWidth(3)
            cg.stroke(CGRect(x: 36, y: 36, width: 648, height: 308))
            self.drawLine("RG 27 - SERIES IV", at: CGPoint(x: 80, y: 80), size: 32, height: 380)
            self.drawLine("BOX 23 - FOLDER 12", at: CGPoint(x: 80, y: 150), size: 32, height: 380)
            self.drawLine("Budget Hearings, 1962-1965", at: CGPoint(x: 80, y: 225), size: 24, height: 380)
        }
        let page = try await ocr.recognize(cgImage: img)
        for token in ["RG 27", "SERIES IV", "BOX 23", "FOLDER 12", "1962-1965"] {
            XCTAssertTrue(page.text.contains(token), "Missing \(token) in: \(page.text)")
        }
    }

    func testBlankAndRuledPagesProduceNoFalsePositives() async throws {
        let ocr = try engine()
        let blank = try renderSyntheticPage(width: 900, height: 1200, background: 0.98) { _ in }
        let blankPage = try await ocr.recognize(cgImage: blank)
        XCTAssertTrue(blankPage.lines.isEmpty, "Expected 0 lines on blank page, got: \(blankPage.text)")

        let ruled = try renderSyntheticPage(width: 900, height: 1200, background: 0.96) { cg in
            cg.setStrokeColor(red: 0.72, green: 0.72, blue: 0.72, alpha: 1)
            cg.setLineWidth(2)
            for y in stride(from: 120, to: 1100, by: 42) {
                cg.move(to: CGPoint(x: 60, y: y))
                cg.addLine(to: CGPoint(x: 840, y: y))
            }
            cg.strokePath()
        }
        let ruledPage = try await ocr.recognize(cgImage: ruled)
        XCTAssertTrue(ruledPage.lines.isEmpty, "Expected 0 lines on ruled blank page, got: \(ruledPage.text)")
    }

    func testCancelledTaskPropagatesCancellationError() async throws {
        let ocr = try engine()
        let img = try renderSyntheticPage(width: 400, height: 200) { _ in
            self.drawLine("Cancel test", at: CGPoint(x: 40, y: 40), size: 24, height: 200)
        }
        let task = Task {
            try await ocr.recognize(cgImage: img)
        }
        task.cancel()
        do {
            _ = try await task.value
            XCTFail("Expected CancellationError")
        } catch is CancellationError {
            // Expected
        }
    }

    func testTiltedPrintedPageDeskewsAndReadsCleanly() async throws {
        let ocr = try engine()
        let img = try renderSyntheticPage(width: 1100, height: 700) { cg in
            cg.translateBy(x: 550, y: 350)
            cg.rotate(by: CGFloat(-2.2 * Double.pi / 180.0))
            cg.translateBy(x: -550, y: -350)
            self.drawLine("DEPARTMENT OF HISTORICAL ARCHIVES", at: CGPoint(x: 110, y: 120), size: 28, height: 700)
            self.drawLine("Typewritten memorandum dated November 12, 1954", at: CGPoint(x: 110, y: 180), size: 22, height: 700)
            self.drawLine("All catalogued correspondence remains in Box 14.", at: CGPoint(x: 110, y: 222), size: 22, height: 700)
            self.drawLine("Please verify shelfmarks before returning folders.", at: CGPoint(x: 110, y: 264), size: 22, height: 700)
        }
        let page = try await ocr.recognize(cgImage: img)
        XCTAssertTrue(page.text.contains("DEPARTMENT OF HISTORICAL ARCHIVES"), page.text)
        XCTAssertTrue(page.text.contains("November 12, 1954"), page.text)
        XCTAssertTrue(page.text.contains("Box 14"), page.text)
        XCTAssertTrue(page.text.contains("shelfmarks"), page.text)
    }
}
