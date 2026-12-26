import CoreGraphics
import Foundation
import PDFKit
import XCTest
@testable import VisionOCRKit

/// S-469: Verify whether VisionOCRKit's qpdf calls accept exit 3 ("succeeded with warnings")
/// when a damaged image stream (`endstream` running into `endobj`, as in S-462's
/// `QPDFWarningFixture.imageEnd`) is silently written empty.
final class QPDFWarningExitTests: XCTestCase {
    private var scratch: URL!
    private var qpdf: String!

    override func setUpWithError() throws {
        qpdf = try XCTUnwrap(JBIG2.merger, "qpdf is needed")
        scratch = FileManager.default.temporaryDirectory
            .appendingPathComponent("vok-qpdf-exit3-" + UUID().uuidString)
        try FileManager.default.createDirectory(at: scratch, withIntermediateDirectories: true)
    }

    override func tearDownWithError() throws {
        if let scratch { try? FileManager.default.removeItem(at: scratch) }
    }

    private enum Damage {
        case imageEnd
        case xrefOffset
    }

    /// Matches S-462's `QPDFWarningFixture`: page 1 has a 64x64 checkerboard image and the word
    /// "hello"; the image stream is last so qpdf cannot recover to a later `endstream`.
    private func writeFixture(_ damage: Damage, title: String? = nil) throws -> URL {
        let image = Data((0..<64 * 64).map { UInt8(($0 % 64 / 8 + $0 / 64 / 8) % 2 == 1 ? 0 : 255) })
        func stream(_ dict: String, _ body: Data) -> Data {
            Data("<<\(dict)/Length \(body.count)>>\nstream\n".utf8) + body + Data("\nendstream".utf8)
        }
        var objects: [Data] = [
            Data("<</Type/Catalog/Pages 2 0 R>>".utf8),
            Data("<</Type/Pages/Kids[3 0 R]/Count 1>>".utf8),
            Data("""
                <</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Contents 4 0 R/Resources<</XObject<</Im0 6 0 R>>\
                /Font<</F1 5 0 R>>>>>>
                """.utf8),
            stream("", Data("q 200 0 0 200 0 0 cm /Im0 Do Q BT /F1 12 Tf 10 10 Td (hello) Tj ET".utf8)),
            Data("<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>".utf8),
        ]
        // Image stream last, so no later `endstream` is there for qpdf to recover to.
        objects.append(stream("/Type/XObject/Subtype/Image/Width 64/Height 64/ColorSpace/DeviceGray/BitsPerComponent 8",
                              image))
        var infoRef = ""
        if let title {
            objects.append(Data("<</Title(\(title))>>".utf8))
            infoRef = "/Info \(objects.count) 0 R"
        }
        var pdf = Data("%PDF-1.6\n".utf8)
        var offsets: [Int] = []
        for (index, object) in objects.enumerated() {
            offsets.append(pdf.count)
            pdf += Data("\(index + 1) 0 obj\n".utf8) + object + Data("\nendobj\n".utf8)
        }
        let xref = pdf.count
        pdf += Data("xref\n0 \(objects.count + 1)\n0000000000 65535 f \n".utf8)
        for offset in offsets { pdf += Data(String(format: "%010d 00000 n \n", offset).utf8) }
        pdf += Data("""
            trailer\n<</Size \(objects.count + 1)/Root 1 0 R\(infoRef)>>\nstartxref
            \(damage == .xrefOffset ? xref + 3 : xref)\n%%EOF\n
            """.utf8)
        if damage == .imageEnd {
            let needle = Data("\nendstream\nendobj\n".utf8)
            // Find the image object's endstream (object 6).
            guard let imgStart = pdf.range(of: Data("6 0 obj\n".utf8)),
                  let end = pdf.range(of: needle, in: imgStart.upperBound..<pdf.endIndex) else {
                throw CocoaError(.fileWriteUnknown)
            }
            pdf.replaceSubrange(end, with: Data("\nendstreamndobj\n".utf8))
        }
        let url = scratch.appendingPathComponent("fixture-\(damage)-\(UUID().uuidString).pdf")
        try pdf.write(to: url)
        return url
    }

    /// A clean 1-page blank PDF of the same size for overlay / info-source / annotation-source.
    private func writeCleanPDF(title: String? = nil, withHighlight: Bool = false) throws -> URL {
        let url = scratch.appendingPathComponent("clean-\(UUID().uuidString).pdf")
        var box = CGRect(x: 0, y: 0, width: 200, height: 200)
        var info: [CFString: Any]? = nil
        if let title { info = [kCGPDFContextTitle: title] }
        let ctx = try XCTUnwrap(CGContext(url as CFURL, mediaBox: &box, info as CFDictionary?))
        ctx.beginPDFPage(nil)
        ctx.endPDFPage()
        ctx.closePDF()
        if withHighlight {
            let doc = try XCTUnwrap(PDFDocument(url: url))
            let page = try XCTUnwrap(doc.page(at: 0))
            let ann = PDFAnnotation(bounds: CGRect(x: 10, y: 10, width: 50, height: 20),
                                    forType: .highlight, withProperties: nil)
            page.addAnnotation(ann)
            XCTAssertTrue(doc.write(to: url))
        }
        return url
    }

    private func darkPixels(_ url: URL, page index: Int = 0) throws -> Int {
        let doc = try XCTUnwrap(PDFDocument(url: url))
        let page = try XCTUnwrap(doc.page(at: index))
        let rect = page.bounds(for: .mediaBox)
        let w = Int(rect.width), h = Int(rect.height)
        let cs = CGColorSpaceCreateDeviceGray()
        let ctx = try XCTUnwrap(CGContext(data: nil, width: w, height: h, bitsPerComponent: 8,
                                          bytesPerRow: w, space: cs,
                                          bitmapInfo: CGImageAlphaInfo.none.rawValue))
        ctx.setFillColor(gray: 1, alpha: 1)
        ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
        if let cgPage = page.pageRef {
            ctx.drawPDFPage(cgPage)
        }
        let data = try XCTUnwrap(ctx.data)
        let ptr = data.assumingMemoryBound(to: UInt8.self)
        var dark = 0
        for i in 0..<(w * h) where ptr[i] < 128 { dark += 1 }
        return dark
    }

    private func assertRefuses(
        _ name: String,
        sourceDark: Int,
        _ call: () throws -> Void
    ) throws {
        XCTAssertGreaterThan(sourceDark, 10_000, "Quartz draws the source checkerboard")
        XCTAssertThrowsError(try call(), "\(name) must refuse qpdf exit 3 rather than risk dropping a picture") { error in
            print("[\(name)] REFUSED: \(error.localizedDescription)")
        }
    }

    func testJBIG2SpliceRejectsImageLoss() throws {
        let src = try writeFixture(.imageEnd)
        let before = try darkPixels(src)
        let out = scratch.appendingPathComponent("spliced.pdf")
        try assertRefuses("JBIG2.splice", sourceDark: before) {
            try JBIG2.splice(source: src, password: nil, into: src, passthrough: [1],
                             pageCount: 1, to: out, using: qpdf)
        }
    }

    func testJBIG2TextlessCopyRejectsImageLoss() throws {
        let src = try writeFixture(.imageEnd)
        let before = try darkPixels(src)
        let out = scratch.appendingPathComponent("textless.pdf")
        try assertRefuses("JBIG2.textlessCopy", sourceDark: before) {
            _ = try JBIG2.textlessCopy(of: src, password: nil, budgets: [1: 1000],
                                       to: out, using: qpdf)
        }
    }

    func testJBIG2OverlayRejectsImageLoss() throws {
        let src = try writeFixture(.imageEnd)
        let before = try darkPixels(src)
        let text = try writeCleanPDF()
        let out = scratch.appendingPathComponent("overlaid.pdf")
        try assertRefuses("JBIG2.overlay", sourceDark: before) {
            try JBIG2.overlay(text: text, onto: src, to: out, using: qpdf)
        }
    }

    func testJBIG2SetCropBoxesRejectsImageLoss() throws {
        let src = try writeFixture(.imageEnd)
        let before = try darkPixels(src)
        try assertRefuses("JBIG2.setCropBoxes", sourceDark: before) {
            try JBIG2.setCropBoxes([1: CGRect(x: 0, y: 0, width: 190, height: 190)],
                                   in: src, using: qpdf)
        }
    }

    func testJBIG2SetOutlineRejectsImageLoss() throws {
        let src = try writeFixture(.imageEnd)
        let before = try darkPixels(src)
        let outline = [SearchableWriter.OutlineItem(title: "Chapter 1", pageIndex: 0, left: nil, top: nil, children: [])]
        try assertRefuses("JBIG2.setOutline", sourceDark: before) {
            try JBIG2.setOutline(outline, in: src, using: qpdf)
        }
    }

    func testJBIG2CarryDocumentInfoRejectsImageLoss() throws {
        let src = try writeFixture(.imageEnd)
        let before = try darkPixels(src)
        let infoSource = try writeCleanPDF(title: "Test Title")
        try assertRefuses("JBIG2.carryDocumentInfo", sourceDark: before) {
            try JBIG2.carryDocumentInfo(from: infoSource, password: nil, into: src, using: qpdf)
        }
    }

    func testAnnotationsTransplantRejectsImageLoss() throws {
        let src = try writeFixture(.imageEnd)
        let before = try darkPixels(src)
        let annotSource = try writeCleanPDF(withHighlight: true)
        try assertRefuses("Annotations.transplant", sourceDark: before) {
            try Annotations.transplant(from: annotSource, into: src, password: nil,
                                       qpdf: qpdf, scratch: scratch)
        }
    }

    func testSearchableWriterInsertTextPagesRejectsImageLoss() throws {
        let src = try writeFixture(.imageEnd)
        let before = try darkPixels(src)
        let out = scratch.appendingPathComponent("with-text.pdf")
        let pages = [SearchableWriter.TextPage(page: 1, text: "Transcribed sample text.")]
        try assertRefuses("SearchableWriter.insertTextPages", sourceDark: before) {
            _ = try SearchableWriter.insertTextPages(pages, reader: "Test", into: src,
                                                     pageCount: 1, scratch: scratch,
                                                     to: out, using: qpdf)
        }
    }
}
