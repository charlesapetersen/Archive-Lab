import Foundation
import CoreGraphics
import CoreText
import ImageIO
import ObjectiveC.runtime
import UniformTypeIdentifiers
import Vision

// Counts Vision requests performed through VNImageRequestHandler so S-424 tests can verify that
// PageKindClassifier's VisionClient.pageKindSnapshot skips VerticalScript's detector and recognizer passes.
final class VisionRequestCounter: @unchecked Sendable {
    static let shared = VisionRequestCounter()
    private let lock = NSLock()
    private var recognizeCount = 0
    private var detectCount = 0
    private var installed = false

    func installIfNeeded() {
        lock.withLock {
            guard !installed else { return }
            installed = true
            let cls: AnyClass = VNImageRequestHandler.self
            let origSel = NSSelectorFromString("performRequests:error:")
            let swizSel = #selector(VNImageRequestHandler.ap_countedPerformRequests(_:error:))
            if let orig = class_getInstanceMethod(cls, origSel),
               let swiz = class_getInstanceMethod(cls, swizSel) {
                method_exchangeImplementations(orig, swiz)
            }
        }
    }

    func reset() {
        lock.withLock {
            recognizeCount = 0
            detectCount = 0
        }
    }

    func record(_ requests: [VNRequest]) {
        lock.withLock {
            for r in requests {
                if r is VNRecognizeTextRequest { recognizeCount += 1 }
                else if r is VNDetectTextRectanglesRequest { detectCount += 1 }
            }
        }
    }

    var counts: (recognize: Int, detect: Int) {
        lock.withLock { (recognizeCount, detectCount) }
    }
}

extension VNImageRequestHandler {
    @objc func ap_countedPerformRequests(_ requests: [VNRequest], error: NSErrorPointer) -> Bool {
        VisionRequestCounter.shared.record(requests)
        return ap_countedPerformRequests(requests, error: error)
    }
}

// W50.rc-proc-vertical-cjk-warning — the real VisionClient and VerticalScript on rendered pages: vertical Japanese,
// Chinese and Korean get the vertical message, a sparse page and one with its columns set close among them; horizontal Japanese,
// Chinese and Korean, an English page, the same pages stored sideways and a blank page do not. The app-domain types below are the minimal shape VisionClient returns (as vision-ocr-headless).
enum DocumentClassification: Sendable {}

struct OCRResult: Sendable {
    var text: String?
    var classification: DocumentClassification?
    var rotationDegrees: Int?
    var errorMessage: String?
    var errorCode: String?
    var readPoorly: ReadQualityFlag? = nil
    var visionLineConfidence: Double? = nil
}

enum OCRError: Error { case imageLoadFailed }

@main
struct VerticalScriptHeadlessDriver {
    static func main() async {
        var results: [String] = []
        func check(_ name: String, _ condition: Bool) { results.append("\(condition ? "PASS" : "FAIL"): \(name)") }
        func note(_ text: String) { results.append("NOTE: \(text)") }
        let fm = FileManager.default
        // VERTICAL_SCRIPT_KEEP names a folder that keeps the rendered pages, to look at them.
        let keep = ProcessInfo.processInfo.environment["VERTICAL_SCRIPT_KEEP"]
        let root = keep.map { URL(fileURLWithPath: $0, isDirectory: true) }
            ?? fm.temporaryDirectory.appendingPathComponent("APVerticalScript-\(UUID().uuidString)", isDirectory: true)
        try? fm.createDirectory(at: root, withIntermediateDirectories: true)
        defer { if keep == nil { try? fm.removeItem(at: root) } }

        // 1. The rule.
        typealias V = VerticalScript
        check("1 a short reading is checked, a longer one is not", V.needsCheck(keptCharacters: 0)
              && V.needsCheck(keptCharacters: V.checkAtOrBelow) && !V.needsCheck(keptCharacters: V.checkAtOrBelow + 1))
        func rule(_ upright: Double, _ turned: Double, across: Double? = nil, down: Double? = nil) -> Bool {
            V.looksVertical(upright: .init(lines: upright, spacing: across), turned: .init(lines: turned, spacing: down))
        }
        check("1 long turned lines and short upright ones are vertical", rule(1, 6))
        check("1 too little text turned is not, whatever its spacing",
              !rule(0, V.minimumTurnedLines - 0.1) && !rule(0, V.minimumTurnedLines - 0.1, across: 3, down: 1))
        check("1 a turned page not far longer than upright is not", !rule(4, 4 * V.minimumRatio - 0.1))
        check("1 unless its characters are spaced wider along the rows than down the columns",
              rule(8, 4, across: 2, down: 1.2) && !rule(8, 4, across: 1.3, down: 1.2) && !rule(8, 4, across: 2, down: nil))
        check("1 wide spacing needs turned lines of at least one fifth the upright lines",
              !rule(13, 1.85, across: 2, down: 1.2)
              && !rule(10, 1.99, across: 2, down: 1.2)
              && rule(10, 2, across: 2, down: 1.2))
        check("1 long turned lines whose characters are closer along the rows are a sideways page",
              !rule(1, 6, across: 1.1, down: 1.4) && rule(1, 6, across: 1.4, down: 1.4))
        check("1 four quarter turns come back", [CGImagePropertyOrientation.up, .right, .down, .left, .upMirrored,
              .leftMirrored, .downMirrored, .rightMirrored].allSatisfy { o in
                  V.quarterTurn(V.quarterTurn(V.quarterTurn(V.quarterTurn(o)))) == o && V.quarterTurn(o) != o })
        check("1 the page's message gives the reason only; the advice names the readers and where to choose them",
              !V.message.contains("Sonnet") && V.advice.contains("Claude Sonnet 5.5") && V.advice.contains("Qwen3-VL 8B")
              && V.advice.contains("Settings › Processing › Reader") && V.failureHint.hasPrefix("Why failed: "))
        check("1 S-424: the advice and failure hint fit all three scripts without naming Meiji",
              !V.advice.localizedCaseInsensitiveContains("Meiji")
              && !V.failureHint.localizedCaseInsensitiveContains("Meiji")
              && !V.summary(files: 1).localizedCaseInsensitiveContains("Meiji"))
        check("1 the message, the row and the summary name all three scripts", [V.message, V.rowNote, V.summary(files: 2)]
              .allSatisfy { $0.contains("vertical Chinese, Japanese or Korean, which Apple Vision cannot read") })
        check("1 the summary counts files and carries the advice", V.summary(files: 1).hasPrefix("1 file looks like")
              && V.summary(files: 3).hasPrefix("3 files look like") && V.summary(files: 3).hasSuffix(V.advice))
        check("1 marks: the message or the flag", V.marks(OCRResult(text: nil, errorMessage: V.message))
              && V.marks(OCRResult(text: "明", readPoorly: ReadQualityFlag(visionConfidence: 0.9, verticalScript: true)))
              && !V.marks(OCRResult(text: nil, errorMessage: "Apple Vision found no text meeting the confidence threshold."))
              && !V.marks(OCRResult(text: "a", readPoorly: ReadQualityFlag(visionConfidence: 0.5))))
        let flag = ReadQualityFlag(visionConfidence: 0.99, verticalScript: true)
        check("1 a vertical flag is the most concerning", ReadQualityFlag.worst([ReadQualityFlag(visionConfidence: 0.1), flag]) == flag)
        let legacy = #"{"visionConfidence":0.5}"#
        check("1 a flag saved before decodes as not vertical",
              (try? JSONDecoder().decode(ReadQualityFlag.self, from: Data(legacy.utf8)))?.verticalScript == nil)

        // 2. The real Vision reader on rendered pages, with the shipped default settings and with Japanese named.
        let ja = "明治十年九月、内務省衛生局は虎列刺病の流行に就て各府県へ達を発し、予防の心得を広く人民に示すべしと命じたり。"
            + "病毒は飲食の不潔より伝はるもの多ければ、井戸の水を煮沸し、腐敗せる魚肉を食ふこと勿れ。"
        let zh = "光緒二十年夏，廣州疫氣大作，死者相枕藉。地方官設局施藥，延醫診治，然民間多信巫祝，不肯就醫。"
            + "紳士集議，以為宜清溝渠，禁售腐肉，並勸居民勤於灑掃，庶幾疫癘可息。"
        let ko = "대한민국 임시정부는 오늘 위원회를 열고 각 지방의 형편을 조사하기로 결정하였다. "
            + "회원들은 기록을 먼저 정리한 뒤에 도서관에 빌려주기로 하였으며, 다음 모임은 삼월에 열기로 하였다. "
        let ar = "اجتمعت اللجنة في الرابع من شهر آذار للنظر في تقرير اللجنة الفرعية عن المحفوظات، واتفق الأعضاء على فهرسة "
            + "الأوراق قبل إعارة أي منها إلى مكتبة الجامعة. "
        let en = "The committee met on the fourth of March to consider the report of the subcommittee on archives. "
            + "Members agreed that the papers should be catalogued before any were lent to the university library. "
        let pages: [(name: String, text: String, font: String, vertical: Bool, sideways: Bool, expectVertical: Bool)] = [
            ("vertical-japanese", ja, "HiraMinProN-W3", true, false, true),
            ("vertical-chinese", zh, "STSongti-TC-Regular", true, false, true),
            // W52.proc-vertical-cjk-floor: a few columns on an empty page, and columns close enough to read as rows.
            ("sparse-vertical-chinese", zh, "STSongti-TC-Regular", true, false, true),
            ("dense-vertical-japanese", ja, "HiraMinProN-W3", true, false, true),
            // W52.proc-vertical-floor-korean: the message names Korean too.
            ("vertical-korean", ko, "AppleMyungjo", true, false, true),
            ("horizontal-japanese", ja, "HiraMinProN-W3", false, false, false),
            ("horizontal-chinese", zh, "STSongti-TC-Regular", false, false, false),
            ("horizontal-korean", ko, "AppleMyungjo", false, false, false),
            ("english", en, "Times-Roman", false, false, false),
            ("sideways-english", en, "Times-Roman", false, true, false),
            // Stored a quarter turn off, a horizontal page has a vertical page's geometry; the turned read rules it out.
            ("sideways-horizontal-japanese", ja, "HiraMinProN-W3", false, true, false),
            ("sideways-horizontal-chinese", zh, "STSongti-TC-Regular", false, true, false),
            ("sideways-horizontal-korean", ko, "AppleMyungjo", false, true, false),
            ("sideways-arabic", ar, "GeezaPro", false, true, false),
            ("blank", "", "Times-Roman", false, false, false),
        ]
        for page in pages {
            let url = root.appendingPathComponent("\(page.name).jpg")
            guard render(page.text, font: page.font, vertical: page.vertical, sideways: page.sideways,
                         gap: page.name.hasPrefix("dense") ? 48 : 80, repeats: page.name.hasPrefix("sparse") ? 3 : 10,
                         at: url) else {
                check("2 \(page.name) renders", false); continue
            }
            if page.expectVertical, let image = CGImageSourceCreateWithURL(url as CFURL, nil)
                .flatMap({ CGImageSourceCreateImageAtIndex($0, 0, nil) }) {
                let upright = V.layout(image, orientation: .up, turned: false)?.lines ?? -1
                let turned = V.layout(image, orientation: .up, turned: true)?.lines ?? -1
                note(String(format: "%@: upright %.2f, turned %.2f", page.name, upright, turned))
                // Each pins its own limit: at the 1.0 floor of 3 and ratio of 2 it was missed.
                if page.name.hasPrefix("sparse") { check("2 the sparse page is under 3 turned lines", turned < 3) }
                if page.name.hasPrefix("dense") { check("2 the dense page's ratio is under 2", turned < 2 * upright) }
            }
            for languages in [["en-US"], ["ja-JP"]] {
                let settings = VisionOCRSettings(languages: languages, usesFastRecognition: false, minimumConfidence: 0,
                                                 customWords: [])
                let name = "\(page.name) (\(languages[0]))"
                do {
                    let result = try await VisionClient(settings: settings).ocr(imageURL: url)
                    let said = result.errorMessage == VerticalScript.message || result.readPoorly?.verticalScript == true
                    check("2 \(name) \(page.expectVertical ? "says it is vertical" : "is not called vertical")",
                          said == page.expectVertical)
                    if page.expectVertical, result.text != nil {
                        check("2 \(name) keeps the few characters Vision read and flags them",
                              result.errorMessage == nil && result.readPoorly?.verticalScript == true)
                    }
                    note("\(name): \((result.text ?? "").count) characters, \(result.errorCode ?? "no error")")
                } catch {
                    check("2 \(name) does not throw", false)
                }
            }
        }

        // 3. S-424: PageKindClassifier's VisionClient.pageKindSnapshot must skip VerticalScript's extra Vision passes,
        // while a subsequent Apple Vision ocr() call on the same page still reuses the snapshot and computes the verdict.
        VisionRequestCounter.shared.installIfNeeded()
        PageVisionCache.shared.removeAll()
        let sidewaysKoreanURL = root.appendingPathComponent("sideways-horizontal-korean.jpg")
        VisionRequestCounter.shared.reset()
        let sidewaysSnap = await VisionClient.pageKindSnapshot(imageURL: sidewaysKoreanURL)
        let sidewaysCounts = VisionRequestCounter.shared.counts
        note("S-424 pageKindSnapshot(sideways-horizontal-korean): recognize=\(sidewaysCounts.recognize) detect=\(sidewaysCounts.detect)")
        check("3 S-424: pageKindSnapshot on sideways near-empty page runs 1 recognize and 0 detect requests",
              sidewaysSnap != nil && sidewaysCounts.recognize == 1 && sidewaysCounts.detect == 0)

        let verticalKoreanURL = root.appendingPathComponent("vertical-korean.jpg")
        VisionRequestCounter.shared.reset()
        let verticalSnap = await VisionClient.pageKindSnapshot(imageURL: verticalKoreanURL)
        let verticalSnapCounts = VisionRequestCounter.shared.counts
        note("S-424 pageKindSnapshot(vertical-korean): recognize=\(verticalSnapCounts.recognize) detect=\(verticalSnapCounts.detect)")
        check("3 S-424: pageKindSnapshot on vertical Korean page runs 1 recognize and 0 detect requests",
              verticalSnap != nil && verticalSnapCounts.recognize == 1 && verticalSnapCounts.detect == 0)

        VisionRequestCounter.shared.reset()
        do {
            let afterSnap = try await VisionClient(settings: .default).ocr(imageURL: verticalKoreanURL)
            let afterSnapCounts = VisionRequestCounter.shared.counts
            note("S-424 ocr after pageKindSnapshot(vertical-korean): recognize=\(afterSnapCounts.recognize) detect=\(afterSnapCounts.detect) vertical=\(V.marks(afterSnap))")
            check("3 S-424: Vision ocr() after pageKindSnapshot still flags vertical Korean",
                  V.marks(afterSnap))
            check("3 S-424: Vision ocr() after pageKindSnapshot reuses main read and runs vertical check",
                  afterSnapCounts.detect == 2 && afterSnapCounts.recognize <= 4)

            VisionRequestCounter.shared.reset()
            let cachedAgain = try await VisionClient(settings: .default).ocr(imageURL: verticalKoreanURL)
            let cachedCounts = VisionRequestCounter.shared.counts
            check("3 S-424: repeated Vision ocr() reuses cached main read and vertical verdict",
                  V.marks(cachedAgain) && cachedCounts.recognize == 0 && cachedCounts.detect == 0)
        } catch {
            check("3 S-424: Vision ocr() after pageKindSnapshot does not throw (\(error))", false)
        }

        let passed = !results.contains { $0.hasPrefix("FAIL") }
        print((passed ? "ALL PASS\n" : "SOME FAILED\n") + results.joined(separator: "\n"))
        exit(passed ? 0 : 1)
    }

    /// A 2400 x 3200 page of `text` repeated, set in vertical columns right to left or in horizontal lines, stored
    /// with `gap` between them, turned a quarter when `sideways` (with no orientation tag, as a scanner writes a page fed sideways).
    private static func render(_ text: String, font: String, vertical: Bool, sideways: Bool, gap: CGFloat,
                               repeats: Int, at url: URL) -> Bool {
        let w = 2400, h = 3200
        let (cw, ch) = sideways ? (h, w) : (w, h)
        guard let context = CGContext(data: nil, width: cw, height: ch, bitsPerComponent: 8, bytesPerRow: 0,
                                      space: CGColorSpaceCreateDeviceRGB(),
                                      bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else { return false }
        context.setFillColor(CGColor(gray: 1, alpha: 1))
        context.fill(CGRect(x: 0, y: 0, width: cw, height: ch))
        if sideways { context.translateBy(x: CGFloat(cw), y: 0); context.rotate(by: .pi / 2) }
        if !text.isEmpty {
            var attributes: [NSAttributedString.Key: Any] = [
                kCTFontAttributeName as NSAttributedString.Key: CTFontCreateWithName(font as CFString, 44, nil),
                kCTForegroundColorAttributeName as NSAttributedString.Key: CGColor(gray: 0.1, alpha: 1)]
            if vertical { attributes[kCTVerticalFormsAttributeName as NSAttributedString.Key] = true }
            // Print's leading: a gap of most of a character between lines or columns. Set solid, a page of CJK is a
            // grid that reads as rows and columns alike, which no printed page is.
            var leading = gap
            let style = withUnsafeBytes(of: &leading) { bytes in
                [CTParagraphStyleSetting(spec: .lineSpacingAdjustment, valueSize: MemoryLayout<CGFloat>.size,
                                         value: bytes.baseAddress!)].withUnsafeBufferPointer {
                    CTParagraphStyleCreate($0.baseAddress, 1)
                }
            }
            attributes[kCTParagraphStyleAttributeName as NSAttributedString.Key] = style
            let string = NSAttributedString(string: String(repeating: text, count: repeats), attributes: attributes)
            let setter = CTFramesetterCreateWithAttributedString(string)
            let frameAttributes: [CFString: Any] = vertical
                ? [kCTFrameProgressionAttributeName: CTFrameProgression.rightToLeft.rawValue] : [:]
            let path = CGPath(rect: CGRect(x: 200, y: 250, width: w - 400, height: h - 500), transform: nil)
            CTFrameDraw(CTFramesetterCreateFrame(setter, CFRange(location: 0, length: 0), path,
                                                 frameAttributes as CFDictionary), context)
        }
        guard let image = context.makeImage(),
              let destination = CGImageDestinationCreateWithURL(url as CFURL, UTType.jpeg.identifier as CFString, 1, nil)
        else { return false }
        CGImageDestinationAddImage(destination, image, [kCGImageDestinationLossyCompressionQuality: 0.9] as CFDictionary)
        return CGImageDestinationFinalize(destination)
    }
}
