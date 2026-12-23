import CoreGraphics
import Foundation
import ImageIO
import Vision

/// W50.rc-proc-vertical-cjk-warning (owner, 2026-12-09: "Queue for 1.0. This is important.") — Apple Vision reads
/// no vertical columns (its N7 bench figure was withdrawn by the 2026-12-14 integrity audit and is no longer quoted),
/// and the page said only that no text came back. When
/// Vision reads almost nothing on a page, this asks Vision's text-region detector whether the page is set in
/// columns: a page of vertical columns gives long text lines once it is turned a quarter, and few upright, or its
/// characters stand further apart along the rows than down the columns. Horizontal Chinese and Japanese, and a page
/// stored sideways, can give the same geometry, so the page is then also read, as shown and turned: those pages give
/// Vision's readers text, vertical columns do not. A page called vertical gets
/// `message` on its result and a line in the run summary that names readers measured on vertical print.
///
/// Measured in `segbench-results/vertical-script-check.md`, with the pages it still misses or calls wrongly.
enum VerticalScript {
    /// Vision's reading is checked only when it kept at most this many non-space characters.
    static let checkAtOrBelow = 40
    /// The turned page's long text lines, summed and counted in page heights. The lower floor catches
    /// sparse vertical pages, and the spacing ratio below excludes the horizontal Thai false positives
    /// seen at this floor (W52.proc-vertical-false-rows).
    static let minimumTurnedLines = 1.0
    /// How many times the upright page's line length the turned page's must be. Columns set close together also read
    /// as rows: a dense spread measured 1.38. Not needed when the characters' spacing says columns.
    static let minimumRatio = 1.3
    /// How much wider the characters are spaced along the upright page's rows than along the turned page's, in
    /// character widths, for the spacing alone to say columns. A column's characters nearly touch and the gap between
    /// columns is wider; Vision's detector takes many an open page of columns for rows, but measures that gap.
    static let minimumSpacingGain = 0.3
    /// Spacing can override the usual ratio only if the turned page has at least this share of the upright lines.
    /// Horizontal Thai can have wide character gaps with almost no long lines when turned.
    static let minimumSpacingRatio = 0.2
    /// The turned read counts only lines Vision is at least this sure of: with Japanese named, Vision reads rotated
    /// kanji as up to 231 characters of low-confidence noise (at most 15 above this floor on N7), while a sideways
    /// Greek print page kept 251 (`segbench-results/vertical-script-check.md`, "Pages stored sideways").
    static let turnedReadConfidence: Float = 0.5
    /// Vision's Chinese and Japanese readers, for the read of the page as shown. They read horizontal text whichever
    /// way the page is stored, and next to nothing in vertical columns.
    static let columnLanguages = ["zh-Hans", "zh-Hant", "ja-JP"]
    /// Vision's Arabic reader also reads a page stored sideways, and returns low-confidence text for Hebrew and Greek
    /// ones, so its lines count at any confidence.
    static let sidewaysLanguages = ["ar-SA"]

    /// What the page's result says. It is written into the output PDF's text page and the run's journal, so it
    /// carries the reason only; the readers and settings path, which change, are `advice`, shown in the app.
    static let message = "This page looks like vertical Chinese, Japanese or Korean, which Apple Vision cannot read."

    /// Readers that read vertical columns, named without figures: the N7 scores once quoted here were withdrawn by the
    /// 2026-12-14 integrity audit (owner, 2026-12-16: drop the N7 numbers until a rebuilt figure returns).
    static let advice = "On vertical Meiji print, try a reader that reads columns, such as Claude Sonnet 5.5 or Qwen3-VL 8B, "
        + "which runs on this Mac. Choose one under Settings › Processing › Reader and process the page again."

    /// A file's row when Vision kept a few characters of a vertical page.
    static let rowNote = "Looks like vertical Chinese, Japanese or Korean, which Apple Vision cannot read"

    /// A failed file's row: why, and what to do.
    static let failureHint = "Why failed: " + advice

    /// The run summary's line for `count` such files.
    static func summary(files count: Int) -> String {
        (count == 1 ? "1 file looks like" : "\(count) files look like")
            + " vertical Chinese, Japanese or Korean, which Apple Vision cannot read. " + advice
    }

    /// Whether `result` is a page this check called vertical: read to nothing (the message) or to a few characters
    /// (the flag).
    static func marks(_ result: OCRResult) -> Bool {
        result.readPoorly?.verticalScript == true || result.errorMessage == message
    }

    /// Whether Vision's reading, `keptCharacters` long, is short enough to check.
    static func needsCheck(keptCharacters: Int) -> Bool { keptCharacters <= checkAtOrBelow }

    /// What Vision's text-region detector finds in one frame of a page.
    struct Layout {
        /// The summed length of the long text lines (at least four times as long as tall), in page sides of the frame.
        var lines: Double
        /// The median distance between neighbouring characters in those lines, in character widths, or nil when
        /// too few characters could be measured.
        var spacing: Double?
    }

    /// The verdict from the page's layout as shown and turned a quarter.
    static func looksVertical(upright: Layout, turned: Layout) -> Bool {
        guard turned.lines >= minimumTurnedLines else { return false }
        let long = turned.lines >= minimumRatio * upright.lines
        guard let across = upright.spacing, let down = turned.spacing else { return long }
        // Characters closer along the rows than down the columns are a horizontal page stored sideways.
        if long { return across >= down }
        return turned.lines >= minimumSpacingRatio * upright.lines && across - down >= minimumSpacingGain
    }

    /// Whether `image`, shown upright by `orientation`, looks like a page of vertical text columns. `languages` are
    /// the reading's, for the turned read that rules out a page stored sideways.
    static func looksVertical(_ image: CGImage, orientation: CGImagePropertyOrientation, languages: [String]) -> Bool {
        guard let upright = layout(image, orientation: orientation, turned: false),
              let turned = layout(image, orientation: orientation, turned: true),
              looksVertical(upright: upright, turned: turned) else { return false }
        // A horizontal page stored a quarter turn off has the same geometry. Read it turned: a script Vision knows
        // then reads, and vertical columns turned a quarter do not.
        guard let turnedCharacters = characters(image, orientation: quarterTurn(orientation), languages: languages,
                                                confidentAtLeast: turnedReadConfidence) else { return false }
        guard needsCheck(keptCharacters: turnedCharacters) else { return false }
        // Read as shown, whatever languages the user chose: horizontal Chinese or Japanese under the English default,
        // and a sideways page in a script the turned read was not asked for, both give text here.
        guard let shownCharacters = characters(image, orientation: orientation, languages: columnLanguages,
                                               confidentAtLeast: turnedReadConfidence),
              needsCheck(keptCharacters: shownCharacters) else { return false }
        guard let arabicCharacters = characters(image, orientation: orientation, languages: sidewaysLanguages),
              needsCheck(keptCharacters: arabicCharacters) else { return false }
        // Horizontal Korean stored sideways can survive the other reads when the user's languages omit Korean.
        guard let koreanCharacters = characters(image, orientation: quarterTurn(orientation), languages: ["ko-KR"],
                                                confidentAtLeast: turnedReadConfidence) else { return false }
        return needsCheck(keptCharacters: koreanCharacters)
    }

    /// The page's layout in one frame, or nil when the request fails. `turned` reads the page a quarter turn from upright.
    static func layout(_ image: CGImage, orientation: CGImagePropertyOrientation, turned: Bool) -> Layout? {
        let frame = turned ? quarterTurn(orientation) : orientation
        let request = VNDetectTextRectanglesRequest()
        request.reportCharacterBoxes = true
        do { try VNImageRequestHandler(cgImage: image, orientation: frame, options: [:]).perform([request]) } catch {
            return nil
        }
        // Normalised boxes are in the upright frame of `frame`; its pixel sides swap when it is sideways.
        let sideways = [.left, .leftMirrored, .right, .rightMirrored].contains(frame)
        let width = Double(sideways ? image.height : image.width), height = Double(sideways ? image.width : image.height)
        guard width > 0, height > 0 else { return nil }
        var total = 0.0
        var spacings: [Double] = []
        for line in request.results ?? [] {
            let w = line.boundingBox.width * width, h = line.boundingBox.height * height
            guard w > 4 * h else { continue }
            total += w
            // Boxes narrower than half the line's height are strokes and punctuation, not characters.
            let characters = (line.characterBoxes ?? []).map(\.boundingBox).filter { $0.width * width >= h / 2 }
            guard characters.count >= 3 else { continue }
            let steps = zip(characters, characters.dropFirst()).map { ($1.midX - $0.midX) * width }
            guard let step = median(steps), let size = median(characters.map { $0.width * width }), size > 0 else { continue }
            // Each line counts by its characters.
            spacings += Array(repeating: step / size, count: characters.count)
        }
        return Layout(lines: total / width, spacing: median(spacings))
    }

    private static func median(_ values: [Double]) -> Double? {
        guard !values.isEmpty else { return nil }
        let sorted = values.sorted(), middle = sorted.count / 2
        return sorted.count % 2 == 1 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2
    }

    /// How many non-space characters Vision's accurate recognizer reads from `image` shown by `frame`, in lines it is
    /// at least `confidentAtLeast` sure of, or nil when the request fails.
    static func characters(_ image: CGImage, orientation frame: CGImagePropertyOrientation, languages: [String],
                           confidentAtLeast: Float = 0) -> Int? {
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.usesLanguageCorrection = true
        if !languages.isEmpty { request.recognitionLanguages = languages }
        request.automaticallyDetectsLanguage = languages.isEmpty
        do { try VNImageRequestHandler(cgImage: image, orientation: frame, options: [:]).perform([request]) } catch {
            return nil
        }
        return (request.results ?? []).reduce(0) { sum, line in
            guard let top = line.topCandidates(1).first, top.confidence >= confidentAtLeast else { return sum }
            return sum + top.string.filter { !$0.isWhitespace }.count
        }
    }

    /// `orientation` followed by a further quarter turn: the same stored pixels shown sideways.
    static func quarterTurn(_ orientation: CGImagePropertyOrientation) -> CGImagePropertyOrientation {
        switch orientation {
        case .up: return .right
        case .right: return .down
        case .down: return .left
        case .left: return .up
        case .upMirrored: return .leftMirrored
        case .leftMirrored: return .downMirrored
        case .downMirrored: return .rightMirrored
        case .rightMirrored: return .upMirrored
        @unknown default: return .right
        }
    }
}
