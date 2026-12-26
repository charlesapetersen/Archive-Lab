#if DEBUG
import Foundation

/// Scratch PDFs that make qpdf exit 3, shared by the unit and headless tests of S-462.
enum QPDFWarningFixture {
    enum Damage {
        /// The image's `endstream` runs into its `endobj`: Quartz still draws it, qpdf writes an empty stream.
        case imageEnd
        /// A wrong `startxref`: qpdf warns and rebuilds the table, losing nothing.
        case xrefOffset
    }

    /// Page 1 a checkerboard image and a word; with `spread`, page 2 a wide page to split.
    static func write(_ damage: Damage, spread: Bool, in folder: URL) throws -> URL {
        let image = Data((0..<64 * 64).map { UInt8(($0 % 64 / 8 + $0 / 64 / 8) % 2 == 1 ? 0 : 255) })
        func stream(_ dict: String, _ body: Data) -> Data {
            Data("<<\(dict)/Length \(body.count)>>\nstream\n".utf8) + body + Data("\nendstream".utf8)
        }
        var objects: [Data] = [
            Data("<</Type/Catalog/Pages 2 0 R>>".utf8),
            Data("<</Type/Pages/Kids[3 0 R\(spread ? " 6 0 R" : "")]/Count \(spread ? 2 : 1)>>".utf8),
            Data("""
                <</Type/Page/Parent 2 0 R/MediaBox[0 0 200 200]/Contents 4 0 R/Resources<</XObject<</Im0 8 0 R>>\
                /Font<</F1 5 0 R>>>>>>
                """.utf8),
            stream("", Data("q 200 0 0 200 0 0 cm /Im0 Do Q BT /F1 12 Tf 10 10 Td (hello) Tj ET".utf8)),
            Data("<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>".utf8),
            Data("<</Type/Page/Parent 2 0 R/MediaBox[0 0 400 200]/Contents 7 0 R/Resources<<>>>>".utf8),
            stream("", Data("40 40 120 120 re f 240 40 120 120 re f".utf8)),
        ]
        // Last, so no later `endstream` is there for qpdf to recover to.
        objects.append(stream("/Type/XObject/Subtype/Image/Width 64/Height 64/ColorSpace/DeviceGray/BitsPerComponent 8",
                              image))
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
            trailer\n<</Size \(objects.count + 1)/Root 1 0 R>>\nstartxref
            \(damage == .xrefOffset ? xref + 3 : xref)\n%%EOF\n
            """.utf8)
        if damage == .imageEnd {
            guard let end = pdf.range(of: Data("\nendstream\nendobj\n".utf8), options: .backwards) else {
                throw CocoaError(.fileWriteUnknown)
            }
            pdf.replaceSubrange(end, with: Data("\nendstreamndobj\n".utf8))
        }
        let url = folder.appendingPathComponent("damaged-\(UUID().uuidString).pdf")
        try pdf.write(to: url)
        return url
    }
}
#endif
