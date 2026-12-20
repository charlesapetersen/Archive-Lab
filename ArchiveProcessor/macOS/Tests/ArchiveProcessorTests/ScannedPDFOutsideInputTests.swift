#if DEBUG
import CoreGraphics
import CoreText
import Darwin
import Foundation
import PDFKit
import ProcessorCore
import VisionOCRKit
import XCTest

/// W50.beta3-h-proc-sanitizers-fuzz: deterministic seeded outside-input fuzzing for Scanned PDFs mode.
/// Exercises truncated/corrupt/0-page/password-locked/mixed-born-digital PDFs, malformed or half-written
/// crash-resume journals, and unusual filenames on synthetic scratch files only. Never the real corpus.
final class ScannedPDFOutsideInputTests: XCTestCase {
    private var scratch: URL!

    private static var iterations: Int {
        ProcessInfo.processInfo.environment["ARCHIVE_INPUT_FUZZ_LONG"] == "1" ? 2_048 : 64
    }

    override func setUpWithError() throws {
        scratch = FileManager.default.temporaryDirectory
            .appendingPathComponent("scanned-pdf-outside-input-" + UUID().uuidString)
        try FileManager.default.createDirectory(at: scratch, withIntermediateDirectories: true)
    }

    override func tearDownWithError() throws {
        if let scratch { try? FileManager.default.removeItem(at: scratch) }
    }

    // MARK: - Deterministic PRNG

    private struct SplitMix64 {
        var state: UInt64

        mutating func next() -> UInt64 {
            state &+= 0x9E37_79B9_7F4A_7C15
            var z = state
            z = (z ^ (z >> 30)) &* 0xBF58_476D_1CE4_E5B9
            z = (z ^ (z >> 27)) &* 0x94D0_49BB_1331_11EB
            return z ^ (z >> 31)
        }

        mutating func nextInt(upperBound: Int) -> Int {
            precondition(upperBound > 0)
            return Int(next() % UInt64(upperBound))
        }

        mutating func bytes(count: Int) -> Data {
            var data = Data(count: count)
            data.withUnsafeMutableBytes { raw in
                var i = 0
                while i < count {
                    var v = next()
                    let n = min(8, count - i)
                    withUnsafeBytes(of: &v) { src in
                        for j in 0..<n { raw[i + j] = src[j] }
                    }
                    i += n
                }
            }
            return data
        }
    }

    // MARK: - Synthetic PDF builders

    private static let pageSize = CGSize(width: 288, height: 216)

    private func makeScanImage() throws -> CGImage {
        let width = 360, height = 270
        let ctx = try XCTUnwrap(CGContext(data: nil, width: width, height: height, bitsPerComponent: 8,
                                          bytesPerRow: 0, space: CGColorSpaceCreateDeviceGray(),
                                          bitmapInfo: CGImageAlphaInfo.none.rawValue))
        ctx.setFillColor(gray: 1, alpha: 1)
        ctx.fill(CGRect(x: 0, y: 0, width: width, height: height))
        ctx.setFillColor(gray: 0.1, alpha: 1)
        ctx.fill(CGRect(x: 40, y: 120, width: 280, height: 18))
        ctx.fill(CGRect(x: 40, y: 80, width: 220, height: 18))
        return try XCTUnwrap(ctx.makeImage())
    }

    private func makePDFData(digitalPages: [Bool], password: String? = nil) throws -> Data {
        let data = NSMutableData()
        guard let consumer = CGDataConsumer(data: data as CFMutableData) else {
            throw XCTSkip("Unable to create CGDataConsumer")
        }
        var box = CGRect(origin: .zero, size: Self.pageSize)
        var info: [String: Any] = [:]
        if let password {
            info[kCGPDFContextUserPassword as String] = password
            info[kCGPDFContextOwnerPassword as String] = password
        }
        let ctx = try XCTUnwrap(CGContext(consumer: consumer, mediaBox: &box, info as CFDictionary))
        let scan = try makeScanImage()
        let digitalBody = "This born-digital page carries real selectable text drawn by CoreText, "
            + "with well over one hundred and twenty characters for mixed-PDF handling."
        for isDigital in digitalPages {
            ctx.beginPDFPage(nil)
            if isDigital {
                let attr = NSAttributedString(string: digitalBody, attributes: [
                    NSAttributedString.Key(kCTFontAttributeName as String):
                        CTFontCreateWithName("Helvetica" as CFString, 12, nil)
                ])
                let frame = CTFramesetterCreateFrame(
                    CTFramesetterCreateWithAttributedString(attr),
                    CFRange(location: 0, length: 0),
                    CGPath(rect: box.insetBy(dx: 24, dy: 24), transform: nil),
                    nil)
                CTFrameDraw(frame, ctx)
            } else {
                ctx.draw(scan, in: box)
            }
            ctx.endPDFPage()
        }
        ctx.closePDF()
        return data as Data
    }

    /// Structurally valid 0-page PDF (empty /Kids array and /Count 0).
    private static let zeroPagePDFData = Data("""
    %PDF-1.4
    1 0 obj
    << /Type /Catalog /Pages 2 0 R >>
    endobj
    2 0 obj
    << /Type /Pages /Kids [] /Count 0 >>
    endobj
    xref
    0 3
    0000000000 65535 f 
    0000000009 00000 n 
    0000000058 00000 n 
    trailer
    << /Size 3 /Root 1 0 R >>
    startxref
    115
    %%EOF
    """.utf8)

    // MARK: - 1. Malformed / half-written crash-resume journals

    func testGeneratedMalformedResumeJournalsNeverCrashAndRecoverCleanly() throws {
        let count = Self.iterations
        let seed: UInt64 = 0x50C3_F001
        var rng = SplitMix64(state: seed)
        print("Processor outside-input iterations: \(count)")

        let storeRoot = scratch.appendingPathComponent("journals", isDirectory: true)
        let store = ScannedPDFCheckpointStore(root: storeRoot)
        let fm = FileManager.default
        try fm.createDirectory(at: storeRoot, withIntermediateDirectories: true)

        let sourceURL = scratch.appendingPathComponent("synthetic-book.pdf")
        try Data("synthetic-source".utf8).write(to: sourceURL)
        let key = ScannedPDFCheckpointKey(sourceSHA256: String(repeating: "a", count: 64),
                                          sourceBytes: 16,
                                          fingerprint: #"{"schema":1}"#)

        // Reference valid manifest & page JSON bytes for truncation/mutation.
        let sampleManifest = ScannedPDFCheckpointStore.Manifest(
            digest: "ref-digest",
            sourcePath: sourceURL.path,
            sourceSHA256: key.sourceSHA256,
            sourceBytes: key.sourceBytes,
            fingerprint: key.fingerprint,
            pageCount: 4,
            created: Date(timeIntervalSince1970: 1_700_000_000),
            updated: Date(timeIntervalSince1970: 1_700_000_100)
        )
        let validManifestBytes = try ScannedPDFCheckpointStore.encoder.encode(sampleManifest)
        let samplePage = ScannedPDFCheckpointPage(
            number: 1, text: "Hello world", handwritten: false,
            width: 1000, height: 1400, aligned: nil, vision: nil, readerName: "Fake"
        )
        let validPageBytes = try ScannedPDFCheckpointStore.encoder.encode(samplePage)
        let sampleRec = ScannedPDFRecognisedPage(number: 2, recognition: Data([0x01, 0x02, 0x03]))
        let validRecBytes = try ScannedPDFCheckpointStore.encoder.encode(sampleRec)

        for index in 0..<count {
            let folderName = "fuzz-\(index)"
            let folder = storeRoot.appendingPathComponent(folderName, isDirectory: true)
            try fm.createDirectory(at: folder, withIntermediateDirectories: true)
            defer { try? fm.removeItem(at: folder) }

            let mode = index % 8
            let manifestURL = folder.appendingPathComponent(ScannedPDFCheckpointStore.manifestName)
            let page1URL = ScannedPDFCheckpoint.url(for: 1, in: folder)
            let page2URL = ScannedPDFCheckpoint.url(for: 2, in: folder)

            switch mode {
            case 0:
                // Half-written (truncated) manifest.json
                let cut = rng.nextInt(upperBound: max(1, validManifestBytes.count))
                try validManifestBytes.prefix(cut).write(to: manifestURL)
            case 1:
                // Random binary garbage in manifest.json
                let len = rng.nextInt(upperBound: 256)
                try rng.bytes(count: len).write(to: manifestURL)
            case 2:
                // Valid JSON manifest with wrong digest or wrong version
                var bad = sampleManifest
                if index.isMultiple(of: 2) {
                    bad.version = 999
                }
                let encoded = try ScannedPDFCheckpointStore.encoder.encode(bad)
                try encoded.write(to: manifestURL)
            case 3:
                // Valid manifest, half-written page-00001.json and page-00002.json
                let okManifest = ScannedPDFCheckpointStore.Manifest(
                    digest: folderName, sourcePath: sourceURL.path,
                    sourceSHA256: key.sourceSHA256, sourceBytes: key.sourceBytes,
                    fingerprint: key.fingerprint, pageCount: 4,
                    created: Date(timeIntervalSince1970: 1_700_000_000),
                    updated: Date(timeIntervalSince1970: 1_700_000_100)
                )
                try ScannedPDFCheckpointStore.write(okManifest, in: folder)
                let cut1 = rng.nextInt(upperBound: max(1, validPageBytes.count))
                try validPageBytes.prefix(cut1).write(to: page1URL)
                let cut2 = rng.nextInt(upperBound: max(1, validRecBytes.count))
                try validRecBytes.prefix(cut2).write(to: page2URL)
            case 4:
                // Valid manifest, page file with mismatched page number or wrong version
                let okManifest = ScannedPDFCheckpointStore.Manifest(
                    digest: folderName, sourcePath: sourceURL.path,
                    sourceSHA256: key.sourceSHA256, sourceBytes: key.sourceBytes,
                    fingerprint: key.fingerprint, pageCount: 4,
                    created: Date(timeIntervalSince1970: 1_700_000_000),
                    updated: Date(timeIntervalSince1970: 1_700_000_100)
                )
                try ScannedPDFCheckpointStore.write(okManifest, in: folder)
                let wrongNum = ScannedPDFCheckpointPage(
                    number: 99, text: "Wrong", handwritten: false,
                    width: 10, height: 10, aligned: nil, vision: nil
                )
                try ScannedPDFCheckpointStore.encoder.encode(wrongNum).write(to: page1URL)
                var wrongVer = sampleRec
                wrongVer.version = 0
                try ScannedPDFCheckpointStore.encoder.encode(wrongVer).write(to: page2URL)
            case 5:
                // Directory where page-00001.json is expected, plus weird filenames
                try fm.createDirectory(at: page1URL, withIntermediateDirectories: true)
                try Data("{}".utf8).write(to: folder.appendingPathComponent("page-99999999999999999999999.json"))
                try Data("{}".utf8).write(to: folder.appendingPathComponent("page--0001.json"))
                try Data("{}".utf8).write(to: folder.appendingPathComponent("page-abc.json"))
            case 6:
                // Invalid UTF-8 / NUL-bearing JSON in manifest and page files
                var badBytes = Data("{\"version\":1,\"digest\":\"\(folderName)\",".utf8)
                badBytes.append(contentsOf: [0x00, 0xFF, 0xFE, 0x80])
                try badBytes.write(to: manifestURL)
                try badBytes.write(to: page1URL)
            default:
                // Missing manifest entirely, only stray page file
                try rng.bytes(count: 64).write(to: page1URL)
            }

            let parsedManifest = ScannedPDFCheckpointStore.manifest(in: folder)
            if mode == 0 || mode == 1 || mode == 2 || mode == 5 || mode == 6 || mode == 7 {
                XCTAssertNil(parsedManifest, "seed \(seed), case \(index), mode \(mode)")
            } else {
                let m = try XCTUnwrap(parsedManifest, "seed \(seed), case \(index), mode \(mode)")
                let cp = ScannedPDFCheckpoint(folder: folder, manifest: m)
                XCTAssertNil(cp.page(1), "seed \(seed), case \(index), mode \(mode)")
                XCTAssertNil(cp.recognised(2), "seed \(seed), case \(index), mode \(mode)")
            }

            // Periodically exercise store-level unfinished(), prune(), and open() recovery.
            if index.isMultiple(of: 64) {
                _ = store.unfinished()
                store.prune(now: Date(timeIntervalSince1970: 1_700_000_200), olderThan: 3600)
                let cp = try store.open(key, source: sourceURL, pageCount: 4)
                XCTAssertNil(cp.page(1), "fresh/recovered checkpoint should not accept corrupt page 1")
                cp.remove()
            }
        }
    }

    // MARK: - 2. Unusual filenames (destination reservation + intake)

    func testGeneratedUnusualFilenamesPreserveSafetyAndNeverOverwriteSource() throws {
        let count = Self.iterations
        let seed: UInt64 = 0x50C3_F002
        var rng = SplitMix64(state: seed)

        let dir = scratch.appendingPathComponent("filenames", isDirectory: true)
        let outDir = scratch.appendingPathComponent("out", isDirectory: true)
        let fm = FileManager.default
        try fm.createDirectory(at: dir, withIntermediateDirectories: true)
        try fm.createDirectory(at: outDir, withIntermediateDirectories: true)

        let fragments = [
            "Box 1", "史料", "שטר", "وثيقة", "Ελληνικά", "Архив",
            "Café", "Cafe\u{0301}", "a..b", "report.ocr", "file (2)",
            "quote's \"name\"", "semi;colon", "pct%20#1?x", "bracket[0]",
            " leading ", "trailing ", "A_B-C+D=E"
        ]
        let extensions = ["pdf", "PDF", "Pdf"]
        let textFormats = Array(Prefs.TextFormat.allCases)

        var reserved = Set<String>()
        for index in 0..<count {
            let f1 = fragments[rng.nextInt(upperBound: fragments.count)]
            let f2 = fragments[rng.nextInt(upperBound: fragments.count)]
            let ext = extensions[rng.nextInt(upperBound: extensions.count)]
            // Keep filename well within NAME_MAX while packing adversarial characters.
            let rawStem = "\(f1)_\(f2)_\(index)"
            let stem = String(rawStem.prefix(90))
            let source = dir.appendingPathComponent("\(stem).\(ext)")

            var settings = ScannedPDFSettings(readerTag: ScannedPDFSettings.builtInReaderTag)
            settings.besideOriginal = (index % 2 == 0)
            settings.outputMode = (index % 3 == 0) ? .extractText : .searchablePDF
            settings.textFormat = textFormats[index % textFormats.count]

            let dest = ScannedPDFDestination.reserve(
                for: source,
                settings: settings,
                outputFolder: settings.besideOriginal ? nil : outDir,
                reserved: &reserved
            )
            let context = "seed \(seed), case \(index), src=\(source.lastPathComponent), dst=\(dest.lastPathComponent)"
            XCTAssertFalse(ScannedPDFDestination.sameLocation(dest, source), context)
            XCTAssertNotEqual(dest.lastPathComponent, "", context)

            // Reserve a second time for the exact same source: must pick a distinct slot.
            let dest2 = ScannedPDFDestination.reserve(
                for: source,
                settings: settings,
                outputFolder: settings.besideOriginal ? nil : outDir,
                reserved: &reserved
            )
            XCTAssertNotEqual(ScannedPDFDestination.canonicalKey(dest),
                              ScannedPDFDestination.canonicalKey(dest2), context)
            XCTAssertFalse(ScannedPDFDestination.sameLocation(dest2, source), context)

            // Periodically create real files and dangling symlinks to exercise lstat + ScannedPDFIntake.collect.
            if index.isMultiple(of: 64) {
                let realDir = scratch.appendingPathComponent("real-\(index)", isDirectory: true)
                try fm.createDirectory(at: realDir, withIntermediateDirectories: true)
                defer { try? fm.removeItem(at: realDir) }

                let srcFile = realDir.appendingPathComponent("\(stem).\(ext)")
                try Data("%PDF-1.4\n".utf8).write(to: srcFile)
                let nonPDF = realDir.appendingPathComponent("\(stem).txt")
                try Data("note".utf8).write(to: nonPDF)

                // Create a dangling symlink at attempt 1's output path; reserve must skip past it.
                let besideSettings = ScannedPDFSettings(readerTag: ScannedPDFSettings.builtInReaderTag)
                let firstCandidate = ScannedPDFDestination.candidate(
                    for: srcFile, in: realDir, suffix: ".ocr.pdf", attempt: 1)
                try fm.createSymbolicLink(atPath: firstCandidate.path,
                                          withDestinationPath: "/nonexistent/dangling-\(index)")
                var localReserved = Set<String>()
                let chosen = ScannedPDFDestination.reserve(
                    for: srcFile, settings: besideSettings, outputFolder: nil, reserved: &localReserved)
                XCTAssertNotEqual(chosen.path, firstCandidate.path,
                                  "must not overwrite dangling symlink: \(context)")

                let collected = ScannedPDFIntake.collect([srcFile, srcFile, realDir])
                XCTAssertEqual(collected.files.count, 1, context)
                XCTAssertEqual(collected.ignored.count, 1, context)
            }
        }
    }

    // MARK: - 3. Malformed, 0-page, password-locked, and mixed born-digital PDFs

    func testGeneratedMalformedAndEdgeCasePDFsThroughScannedPDFEngine() async throws {
        let count = Self.iterations
        let seed: UInt64 = 0x50C3_F003
        var rng = SplitMix64(state: seed)

        let scannedBytes = try makePDFData(digitalPages: [false])
        let mixedBytes = try makePDFData(digitalPages: [false, true])
        let digitalOnlyBytes = try makePDFData(digitalPages: [true, true])
        let lockedBytes = try makePDFData(digitalPages: [false], password: "archive-secret")

        let workDir = scratch.appendingPathComponent("pdfs", isDirectory: true)
        try FileManager.default.createDirectory(at: workDir, withIntermediateDirectories: true)
        let srcURL = workDir.appendingPathComponent("input.pdf")
        let dstURL = workDir.appendingPathComponent("input.ocr.pdf")

        var settings = ScannedPDFSettings(readerTag: "fake-reader")
        settings.rebuildImages = false
        settings.useJBIG2 = false
        settings.warnDigitalText = false

        let fakeReader: ScannedPDFEngine.PageReader = { _, page in
            ScannedPDFPageReading(text: "Synthetic OCR text for page \(page)", handwritten: false)
        }
        let fakeVision: ScannedPDFEngine.VisionReader = { _, _, _, _, _ in nil }

        let canRunFullPDFWrite = CompressedPage.missingTools.isEmpty
        var fullWritePasses = 0

        for index in 0..<count {
            try? FileManager.default.removeItem(at: srcURL)
            try? FileManager.default.removeItem(at: dstURL)

            let kind = index % 6
            let context = "seed \(seed), case \(index), kind \(kind)"
            var password: String? = nil
            var expectStatus: ScannedPDFJob.Status? = nil

            switch kind {
            case 0:
                // 0-byte or truncated valid PDF at a seeded offset
                let cut = index == 0 ? 0 : rng.nextInt(upperBound: max(1, scannedBytes.count - 1))
                try scannedBytes.prefix(cut).write(to: srcURL)
                expectStatus = .failed
            case 1:
                // Corrupt / random bytes (half with a %PDF-1.7 header prefix, half pure binary)
                var payload = index.isMultiple(of: 2) ? Data("%PDF-1.7\n".utf8) : Data()
                payload.append(rng.bytes(count: 16 + rng.nextInt(upperBound: 512)))
                try payload.write(to: srcURL)
                expectStatus = .failed
            case 2:
                // Structurally valid 0-page PDF
                try Self.zeroPagePDFData.write(to: srcURL)
                expectStatus = .failed
            case 3:
                // Password-locked PDF with missing or wrong password
                try lockedBytes.write(to: srcURL)
                password = index.isMultiple(of: 2) ? nil : "wrong-\(index)"
                expectStatus = .needsPassword
            case 4:
                // Password-locked PDF with right password (full write on deterministic sample, fast open check otherwise)
                try lockedBytes.write(to: srcURL)
                password = "archive-secret"
                if canRunFullPDFWrite && index < 24 {
                    expectStatus = .succeeded
                } else {
                    let doc = try XCTUnwrap(PDFDocument(url: srcURL), context)
                    XCTAssertTrue(doc.isLocked, context)
                    XCTAssertTrue(doc.unlock(withPassword: "archive-secret"), context)
                    XCTAssertEqual(doc.pageCount, 1, context)
                    continue
                }
            default:
                // Mixed born-digital + scanned PDF, or born-digital-only PDF
                if index.isMultiple(of: 2) {
                    try mixedBytes.write(to: srcURL)
                    if canRunFullPDFWrite && index < 36 {
                        expectStatus = .succeeded
                    } else {
                        let doc = try XCTUnwrap(PDFDocument(url: srcURL), context)
                        XCTAssertEqual(doc.pageCount, 2, context)
                        continue
                    }
                } else {
                    try digitalOnlyBytes.write(to: srcURL)
                    if canRunFullPDFWrite && index < 36 {
                        expectStatus = .succeeded
                    } else {
                        let doc = try XCTUnwrap(PDFDocument(url: srcURL), context)
                        XCTAssertEqual(doc.pageCount, 2, context)
                        continue
                    }
                }
            }

            var req = ScannedPDFEngine.Request(
                source: srcURL,
                destination: dstURL,
                password: password,
                settings: settings,
                readerName: "Fake"
            )
            req.visionReader = fakeVision
            let control = RunControl()
            let outcome = await ScannedPDFEngine.run(req, control: control, reader: fakeReader)

            if let expected = expectStatus {
                // Note: CoreGraphics can occasionally salvage a slightly truncated PDF missing only trailing bytes
                // after %%EOF; if kind == 0 actually opened and succeeded, ensure the output is a readable PDF.
                if kind == 0 && outcome.status == .succeeded {
                    let outURL = try XCTUnwrap(outcome.output, context)
                    XCTAssertNotNil(PDFDocument(url: outURL), "salvaged output must be valid PDF: \(context)")
                } else {
                    XCTAssertEqual(outcome.status, expected, "\(context): msg=\(outcome.message)")
                }
            }
            if outcome.status == .succeeded {
                fullWritePasses += 1
                let outURL = try XCTUnwrap(outcome.output, context)
                XCTAssertTrue(FileManager.default.fileExists(atPath: outURL.path), context)
                XCTAssertGreaterThan(PDFDocument(url: outURL)?.pageCount ?? 0, 0, context)
                try? FileManager.default.removeItem(at: outURL)
            } else {
                XCTAssertNil(outcome.output, "failed/locked run must not publish output: \(context)")
                XCTAssertFalse(FileManager.default.fileExists(atPath: dstURL.path),
                               "failed/locked run must not leave destination file: \(context)")
            }
        }

        if canRunFullPDFWrite {
            XCTAssertGreaterThan(fullWritePasses, 0, "expected at least one full unlocked/mixed PDF write")
        }
    }
}
#endif
