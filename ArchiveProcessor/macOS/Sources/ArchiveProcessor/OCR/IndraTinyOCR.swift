import Accelerate
import CoreGraphics
import CoreML
import Foundation
import ImageIO

/// One recognized printed-Latin text line from bundled Indra Tiny, in page pixel coordinates.
struct IndraTinyLine: Equatable, Sendable {
    let box: CGRect
    let text: String
    let confidence: Float
}

/// Complete page result from bundled Indra Tiny: ordered lines, boxes, and joined plain text.
struct IndraTinyPage: Equatable, Sendable {
    let lines: [IndraTinyLine]
    let pageSize: CGSize

    var text: String {
        lines.map(\.text).joined(separator: "\n")
    }
}

/// Errors raised by `IndraTinyOCR` when bundled models fail to load or return malformed outputs.
enum IndraTinyError: LocalizedError, Sendable {
    case missingResource(String)
    case missingModelOutput(String)
    case imagePreparation(String, vImage_Error)

    var errorDescription: String? {
        switch self {
        case .missingResource(let name):
            "Bundled Indra Tiny resource missing: \(name)."
        case .missingModelOutput(let stage):
            "Indra Tiny Core ML model returned a missing or malformed output at \(stage)."
        case .imagePreparation(let operation, let code):
            "Indra Tiny could not \(operation) the page image (Accelerate error \(code))."
        }
    }
}

/// Native macOS Core ML port of Datalab Indra Tiny (`datalab-to/indra-tiny@3ad0f39b22b21028792139f257a80986b51ea51b`,
/// Apache-2.0). Runs completely offline on CPU with zero third-party runtime or network access.
final class IndraTinyOCR: @unchecked Sendable {
    private final class CancellationFlag: @unchecked Sendable {
        private let lock = NSLock()
        private var cancelled = false

        func cancel() {
            lock.lock()
            cancelled = true
            lock.unlock()
        }

        func check() throws {
            lock.lock()
            let isCancelled = cancelled
            lock.unlock()
            if isCancelled { throw CancellationError() }
        }
    }
    private struct VocabConfig: Decodable {
        let det_long_side: Int
        let rec_height: Int
        let rec_window: Int
        let order_thumb_h: Int
        let order_thumb_w: Int
        let blank: Int
        let chars: [String]
    }

    private struct GrayImage {
        let width: Int
        let height: Int
        let pixels: [UInt8]
    }

    private struct DetBox {
        var x0: Float
        var y0: Float
        var x1: Float
        var y1: Float
        var score: Float

        var width: Float { max(1, x1 - x0) }
        var height: Float { max(1, y1 - y0) }
    }

    private struct RecLine {
        let text: String
        let confidence: Float
        let tokens: [(id: Int, x: Float)]
    }

    private static let maxDecodeSide = 4096
    private static let inputMultiple = 32
    private static let outStride = 2
    private static let coreXShrink: Float = 0.15
    private static let detThresh: Float = 0.5
    private static let detMinArea = 2
    private static let adaptiveMinH: Float = 9.0
    private static let adaptiveTargetH: Float = 12.0
    private static let adaptiveMaxSide = 2048

    private static let padY: Float = 0.2
    private static let padX: Float = 0.3
    private static let widthMultiple = 8
    private static let minBatchWidth = 32
    private static let maxCropWidth = 4096
    private static let minConf: Float = 0.5
    private static let splitGap: Float = 3.0
    private static let gutterGap: Float = 1.6
    private static let gutterEdges = 3
    private static let markerGap: Float = 2.5
    private static let previewSide = 1600
    private static let skewSide = 800
    private static let deskewMax: Double = 45.0
    private static let deskewMin: Double = 0.3
    private static let maxOrderLines = 512
    private static let thumbContext: Float = 0.25

    // BLOCK_CLASSES in indra_ocr/order_post.py: Grid labels are Table (5), Table-Of-Contents (8), Form (9).
    private static let gridClassIDs: Set<Int> = [5, 8, 9]
    private static let sentenceEnd = Set(".!?:;。！？：；．")
    private static let bulletStart = Set("•-–▪◦*·→")
    private static let leaderChars = Set(".·…‥_-–—=")
    private static let dashChars = Set("-–—")
    private static let bulletMarkers = Set("•◦▪▫●○■□‣⁃∙*")
    private static let enumeratorRegex = try! NSRegularExpression(
        pattern: #"^(?:(\d{1,3}|[A-Za-z])[.)]|\((\d{1,3}|[A-Za-z]|[ivxlcIVXLC]{1,5})\))$"#
    )

    private let detModel: MLModel
    private let recModel: MLModel
    private let orderModel: MLModel
    private let config: VocabConfig
    private let spaceID: Int?
    private let queue = DispatchQueue(label: "ArchiveProcessor.IndraTinyOCR", qos: .userInitiated)

    /// Shared bundled engine load result (lazy-loaded on first use), preserving any load error.
    static let sharedResult: Result<IndraTinyOCR, Error> = Result { try IndraTinyOCR(bundle: .main) }
    static var shared: IndraTinyOCR? { try? sharedResult.get() }

    /// Load compiled `.mlmodelc` models and `IndraTinyVocab.json` from an app bundle.
    convenience init(bundle: Bundle) throws {
        guard let detURL = bundle.url(forResource: "IndraTinyDet", withExtension: "mlmodelc") else {
            throw IndraTinyError.missingResource("IndraTinyDet.mlmodelc")
        }
        guard let recURL = bundle.url(forResource: "IndraTinyRec", withExtension: "mlmodelc") else {
            throw IndraTinyError.missingResource("IndraTinyRec.mlmodelc")
        }
        guard let ordURL = bundle.url(forResource: "IndraTinyOrder", withExtension: "mlmodelc") else {
            throw IndraTinyError.missingResource("IndraTinyOrder.mlmodelc")
        }
        guard let vocabURL = bundle.url(forResource: "IndraTinyVocab", withExtension: "json") else {
            throw IndraTinyError.missingResource("IndraTinyVocab.json")
        }
        try self.init(detURL: detURL, recURL: recURL, orderURL: ordURL, vocabURL: vocabURL)
    }

    /// Load from explicit URLs (compiled `.mlmodelc` or uncompiled `.mlpackage` for tests).
    init(detURL: URL, recURL: URL, orderURL: URL, vocabURL: URL) throws {
        self.detModel = try Self.loadCPUModel(at: detURL)
        self.recModel = try Self.loadCPUModel(at: recURL)
        self.orderModel = try Self.loadCPUModel(at: orderURL)
        let data = try Data(contentsOf: vocabURL)
        let cfg = try JSONDecoder().decode(VocabConfig.self, from: data)
        self.config = cfg
        self.spaceID = cfg.chars.firstIndex(of: " ").map { $0 + 1 }
    }

    private static func loadCPUModel(at url: URL) throws -> MLModel {
        let modelURL: URL
        if url.pathExtension == "mlpackage" || url.pathExtension == "mlmodel" {
            modelURL = try MLModel.compileModel(at: url)
        } else {
            modelURL = url
        }
        let mlConfig = MLModelConfiguration()
        mlConfig.computeUnits = .cpuOnly
        return try MLModel(contentsOf: modelURL, configuration: mlConfig)
    }

    /// Recognize a page image file on disk (EXIF orientation applied). Runs serially on the engine's CPU queue
    /// and honors task cancellation before decoding, after detection, between recognition batches, and before ordering.
    func recognize(imageURL: URL) async throws -> IndraTinyPage {
        try Task.checkCancellation()
        let flag = CancellationFlag()
        return try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { continuation in
                queue.async {
                    do {
                        try flag.check()
                        let (gray, originalSize) = try Self.decodeGrayscale(url: imageURL)
                        let page = try self.recognizeGrayscale(gray, originalSize: originalSize, cancel: flag)
                        continuation.resume(returning: page)
                    } catch {
                        continuation.resume(throwing: error)
                    }
                }
            }
        } onCancel: {
            flag.cancel()
        }
    }

    /// Recognize an already-decoded `CGImage` on the engine's CPU queue, honoring task cancellation.
    func recognize(cgImage: CGImage) async throws -> IndraTinyPage {
        try Task.checkCancellation()
        let flag = CancellationFlag()
        return try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { continuation in
                queue.async {
                    do {
                        try flag.check()
                        let (gray, originalSize) = try Self.renderGrayscale(cgImage: cgImage)
                        let page = try self.recognizeGrayscale(gray, originalSize: originalSize, cancel: flag)
                        continuation.resume(returning: page)
                    } catch {
                        continuation.resume(throwing: error)
                    }
                }
            }
        } onCancel: {
            flag.cancel()
        }
    }

    // MARK: - Core pipeline

    private func recognizeGrayscale(_ gray: GrayImage, originalSize: CGSize, cancel: CancellationFlag) throws -> IndraTinyPage {
        try cancel.check()
        guard gray.width >= 4, gray.height >= 4 else {
            return IndraTinyPage(lines: [], pageSize: originalSize)
        }

        // Deskew tilted scans before detection so horizontal line crops do not cut across adjacent rows
        // (matching upstream indra_ocr.pipeline.estimate_skew / rotate_page).
        let skewAngle = try Self.estimateSkew(gray)
        let workingGray: GrayImage
        let appliedSkew: Double
        if abs(skewAngle) >= Self.deskewMin {
            workingGray = try Self.rotateGray(gray, degreesCCW: skewAngle, edgeExtend: true)
            appliedSkew = skewAngle
        } else {
            workingGray = gray
            appliedSkew = 0.0
        }
        try cancel.check()

        let boxes = try detectLines(workingGray)
        try cancel.check()
        guard !boxes.isEmpty else {
            return IndraTinyPage(lines: [], pageSize: originalSize)
        }

        let recognized = try recognizeLines(workingGray, boxes: boxes, cancel: cancel)
        try cancel.check()

        // Split lines at wide horizontal gaps and aligned column gutters, then tidy leaders/list markers.
        let gutters = gutterCuts(boxes: boxes, recs: recognized)
        var splitBoxes: [DetBox] = []
        var splitRecs: [RecLine] = []
        for idx in boxes.indices {
            let box = boxes[idx]
            let rec = recognized[idx]
            for (sb, sr) in splitLine(box: box, rec: rec, gapFactor: Self.splitGap, extraCuts: gutters[idx]) {
                let trimmed = sr.text.trimmingCharacters(in: .whitespacesAndNewlines)
                guard !trimmed.isEmpty else { continue }
                splitBoxes.append(sb)
                splitRecs.append(RecLine(text: trimmed, confidence: sr.confidence, tokens: sr.tokens))
            }
        }
        (splitBoxes, splitRecs) = Self.tidyLines(boxes: splitBoxes, recs: splitRecs, spaceID: spaceID)

        guard !splitBoxes.isEmpty else {
            return IndraTinyPage(lines: [], pageSize: originalSize)
        }

        let order = try computeReadingOrder(gray: workingGray, boxes: splitBoxes, texts: splitRecs.map(\.text))
        try cancel.check()
        let scaleX = originalSize.width / Double(workingGray.width)
        let scaleY = originalSize.height / Double(workingGray.height)
        let lines = order.map { i -> IndraTinyLine in
            let rawBox = splitBoxes[i]
            let b = appliedSkew != 0.0
                ? Self.unrotateBox(rawBox, degreesCCW: appliedSkew, width: workingGray.width, height: workingGray.height)
                : rawBox
            let r = splitRecs[i]
            let rect = CGRect(
                x: Double(b.x0) * scaleX,
                y: Double(b.y0) * scaleY,
                width: Double(max(0, b.x1 - b.x0)) * scaleX,
                height: Double(max(0, b.y1 - b.y0)) * scaleY
            )
            return IndraTinyLine(box: rect, text: r.text, confidence: r.confidence)
        }
        return IndraTinyPage(lines: lines, pageSize: originalSize)
    }

    // MARK: - 1. Grayscale image loading & resizing

    private static func decodeGrayscale(url: URL) throws -> (GrayImage, CGSize) {
        guard let source = CGImageSourceCreateWithURL(url as CFURL, nil) else {
            throw CocoaError(.fileReadCorruptFile)
        }
        let props = CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any]
        let rawW = (props?[kCGImagePropertyPixelWidth] as? Int) ?? 0
        let rawH = (props?[kCGImagePropertyPixelHeight] as? Int) ?? 0
        let orient = (props?[kCGImagePropertyOrientation] as? Int) ?? 1
        let swapped = (5...8).contains(orient)
        let origW = swapped ? rawH : rawW
        let origH = swapped ? rawW : rawH
        let maxSide = max(origW, origH)
        // Cap decoded long side to `maxDecodeSide` (<= 16 MP grayscale) so huge archival scans cannot OOM.
        let decodeMax = maxSide > 0 ? min(maxSide, maxDecodeSide) : maxDecodeSide
        guard let image = CGImageSourceCreateThumbnailAtIndex(source, 0, [
            kCGImageSourceCreateThumbnailFromImageAlways: true,
            kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: decodeMax
        ] as CFDictionary) else {
            throw CocoaError(.fileReadCorruptFile)
        }
        let (gray, _) = try renderGrayscale(cgImage: image)
        let originalSize = (origW > 0 && origH > 0) ? CGSize(width: origW, height: origH) : CGSize(width: gray.width, height: gray.height)
        return (gray, originalSize)
    }

    private static func renderGrayscale(cgImage: CGImage) throws -> (GrayImage, CGSize) {
        let origW = cgImage.width
        let origH = cgImage.height
        guard origW > 0, origH > 0 else { throw CocoaError(.fileReadCorruptFile) }
        let maxSide = max(origW, origH)
        let scale = maxSide > maxDecodeSide ? Double(maxDecodeSide) / Double(maxSide) : 1.0
        let w = max(1, Int((Double(origW) * scale).rounded(.toNearestOrEven)))
        let h = max(1, Int((Double(origH) * scale).rounded(.toNearestOrEven)))
        var pixels = [UInt8](repeating: 255, count: w * h)
        let ok = pixels.withUnsafeMutableBytes { buf -> Bool in
            guard let base = buf.baseAddress,
                  let ctx = CGContext(
                    data: base, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w,
                    space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue
                  ) else { return false }
            ctx.setFillColor(gray: 1, alpha: 1)
            ctx.fill(CGRect(x: 0, y: 0, width: w, height: h))
            ctx.interpolationQuality = .high
            ctx.draw(cgImage, in: CGRect(x: 0, y: 0, width: w, height: h))
            return true
        }
        guard ok else { throw CocoaError(.fileReadCorruptFile) }
        return (GrayImage(width: w, height: h, pixels: pixels), CGSize(width: origW, height: origH))
    }

    /// Resize a grayscale byte buffer using Accelerate (`vImageScale_Planar8` — area/Lanczos for downscale, linear for upscale).
    private static func resizeGray(_ src: [UInt8], srcW: Int, srcH: Int, dstW: Int, dstH: Int, linearOnly: Bool = false) throws -> [UInt8] {
        if srcW == dstW && srcH == dstH { return src }
        var dst = [UInt8](repeating: 255, count: dstW * dstH)
        let flags: vImage_Flags = linearOnly ? vImage_Flags(kvImageNoFlags) : vImage_Flags(kvImageHighQualityResampling)
        let error = src.withUnsafeBytes { srcBuf in
            dst.withUnsafeMutableBytes { dstBuf in
                var s = vImage_Buffer(
                    data: UnsafeMutableRawPointer(mutating: srcBuf.baseAddress!),
                    height: vImagePixelCount(srcH), width: vImagePixelCount(srcW), rowBytes: srcW
                )
                var d = vImage_Buffer(
                    data: dstBuf.baseAddress!,
                    height: vImagePixelCount(dstH), width: vImagePixelCount(dstW), rowBytes: dstW
                )
                return vImageScale_Planar8(&s, &d, nil, flags)
            }
        }
        guard error == kvImageNoError else { throw IndraTinyError.imagePreparation("resize", error) }
        return dst
    }

    // MARK: - 1b. Deskew (matching indra_ocr.pipeline.estimate_skew / rotate_page / unrotate_box)

    private static func inkThumb(_ gray: GrayImage, side: Int) throws -> GrayImage {
        let s = Double(side) / Double(max(gray.width, gray.height))
        let nw = max(1, Int((Double(gray.width) * s).rounded(.toNearestOrEven)))
        let nh = max(1, Int((Double(gray.height) * s).rounded(.toNearestOrEven)))
        let small = try resizeGray(gray.pixels, srcW: gray.width, srcH: gray.height, dstW: nw, dstH: nh)
        var ink = [UInt8](repeating: 0, count: small.count)
        for i in 0..<small.count {
            ink[i] = 255 &- small[i]
        }
        return GrayImage(width: nw, height: nh, pixels: ink)
    }

    private static func rotateGray(_ gray: GrayImage, degreesCCW: Double, edgeExtend: Bool) throws -> GrayImage {
        let w = gray.width, h = gray.height
        var dst = [UInt8](repeating: 0, count: w * h)
        let rad = Float(degreesCCW * Double.pi / 180.0)
        let flags: vImage_Flags = edgeExtend
            ? vImage_Flags(kvImageEdgeExtend)
            : vImage_Flags(kvImageBackgroundColorFill)
        let error = gray.pixels.withUnsafeBytes { sb in
            dst.withUnsafeMutableBytes { db in
                var s = vImage_Buffer(
                    data: UnsafeMutableRawPointer(mutating: sb.baseAddress!),
                    height: vImagePixelCount(h), width: vImagePixelCount(w), rowBytes: w
                )
                var d = vImage_Buffer(
                    data: db.baseAddress!,
                    height: vImagePixelCount(h), width: vImagePixelCount(w), rowBytes: w
                )
                return vImageRotate_Planar8(&s, &d, nil, rad, 0, flags)
            }
        }
        guard error == kvImageNoError else { throw IndraTinyError.imagePreparation("rotate", error) }
        return GrayImage(width: w, height: h, pixels: dst)
    }

    private static func rowSharpness(_ ink: GrayImage, degreesCCW: Double) throws -> Double {
        let rot = degreesCCW == 0.0 ? ink : try rotateGray(ink, degreesCCW: degreesCCW, edgeExtend: false)
        let w = rot.width, h = rot.height
        guard h >= 2 else { return 0.0 }
        var prevSum: Int64 = 0
        for x in 0..<w { prevSum += Int64(rot.pixels[x]) }
        var total = 0.0
        for y in 1..<h {
            let rowOff = y * w
            var curSum: Int64 = 0
            for x in 0..<w { curSum += Int64(rot.pixels[rowOff + x]) }
            let diff = Double(curSum - prevSum)
            total += diff * diff
            prevSum = curSum
        }
        return total
    }

    private static func estimateSkew(_ gray: GrayImage) throws -> Double {
        let small: GrayImage
        let maxDim = max(gray.width, gray.height)
        if maxDim > previewSide {
            let s = Double(previewSide) / Double(maxDim)
            let nw = max(1, Int((Double(gray.width) * s).rounded(.toNearestOrEven)))
            let nh = max(1, Int((Double(gray.height) * s).rounded(.toNearestOrEven)))
            small = GrayImage(width: nw, height: nh, pixels: try resizeGray(gray.pixels, srcW: gray.width, srcH: gray.height, dstW: nw, dstH: nh))
        } else {
            small = gray
        }

        let fine = try inkThumb(small, side: skewSide)
        var inkSum: UInt64 = 0
        for p in fine.pixels { inkSum += UInt64(p) }
        if Double(inkSum) / Double(max(1, fine.pixels.count)) < 0.003 * 255.0 {
            return 0.0
        }

        let coarse = try inkThumb(small, side: (skewSide * 3) / 16)
        var coarseGrid: [Double] = []
        var a = -deskewMax
        while a <= deskewMax + 1e-6 {
            coarseGrid.append(a)
            a += 2.0
        }
        let coarseScores = try coarseGrid.map { try rowSharpness(coarse, degreesCCW: $0) }
        let top2 = coarseScores.indices.sorted { coarseScores[$0] < coarseScores[$1] }.suffix(2)
        var starts: [Double] = [0.0]
        for idx in top2 {
            let val = coarseGrid[idx]
            if !starts.contains(where: { abs($0 - val) < 1e-6 }) {
                starts.append(val)
            }
        }

        var nearKeys: [Int] = []
        var nearMap: [Int: Double] = [:]
        for a0 in starts {
            var cur = a0 - 2.0
            while cur <= a0 + 2.0 + 1e-6 {
                let key = Int((cur * 10.0).rounded())
                if nearMap[key] == nil {
                    nearKeys.append(key)
                    nearMap[key] = try rowSharpness(fine, degreesCCW: Double(key) / 10.0)
                }
                cur += 0.5
            }
        }
        let bestNearKey = nearKeys.max { (nearMap[$0] ?? -1) < (nearMap[$1] ?? -1) } ?? 0
        let a1 = Double(bestNearKey) / 10.0

        var bestAngle = a1
        var bestScore = -1.0
        for step in -5...5 {
            let cand = a1 + Double(step) * 0.1
            let sc = try rowSharpness(fine, degreesCCW: cand)
            if sc > bestScore {
                bestScore = sc
                bestAngle = cand
            }
        }
        return bestAngle
    }

    private static func unrotateBox(_ box: DetBox, degreesCCW: Double, width: Int, height: Int) -> DetBox {
        let cx = Double(width) * 0.5
        let cy = Double(height) * 0.5
        // Forward rotation rotated CCW by +degreesCCW (in y-down image coords: x' = dx*cos + dy*sin, y' = -dx*sin + dy*cos).
        // Inverse rotation rotates by -degreesCCW: x = dx*cos - dy*sin, y = dx*sin + dy*cos.
        let rad = degreesCCW * Double.pi / 180.0
        let cosA = cos(rad)
        let sinA = sin(rad)
        let xs = [Double(box.x0), Double(box.x1)]
        let ys = [Double(box.y0), Double(box.y1)]
        var minX = Double.infinity, minY = Double.infinity
        var maxX = -Double.infinity, maxY = -Double.infinity
        for x in xs {
            for y in ys {
                let dx = x - cx
                let dy = y - cy
                let ux = cx + dx * cosA - dy * sinA
                let uy = cy + dx * sinA + dy * cosA
                if ux < minX { minX = ux }
                if ux > maxX { maxX = ux }
                if uy < minY { minY = uy }
                if uy > maxY { maxY = uy }
            }
        }
        let w = Double(width), h = Double(height)
        return DetBox(
            x0: Float(min(max(minX, 0.0), w)),
            y0: Float(min(max(minY, 0.0), h)),
            x1: Float(min(max(maxX, 0.0), w)),
            y1: Float(min(max(maxY, 0.0), h)),
            score: box.score
        )
    }

    // MARK: - 2. Line detection (det.onnx)

    private func detectLines(_ gray: GrayImage) throws -> [DetBox] {
        var (boxes, scale) = try detectAt(gray, longSide: config.det_long_side)
        if boxes.count >= 8 {
            let medH = Self.median(boxes.map(\.height))
            if medH < Self.adaptiveMinH {
                let rawLS = Double(config.det_long_side) * Double(Self.adaptiveTargetH) / Double(max(medH, 1.0))
                let ls = (min(Self.adaptiveMaxSide, Int(rawLS)) / Self.inputMultiple) * Self.inputMultiple
                if ls > config.det_long_side {
                    (boxes, scale) = try detectAt(gray, longSide: ls)
                }
            }
        }
        let invScale = Float(1.0 / scale)
        let maxW = Float(gray.width)
        let maxH = Float(gray.height)
        for i in boxes.indices {
            boxes[i].x0 = min(max(boxes[i].x0 * invScale, 0), maxW)
            boxes[i].y0 = min(max(boxes[i].y0 * invScale, 0), maxH)
            boxes[i].x1 = min(max(boxes[i].x1 * invScale, 0), maxW)
            boxes[i].y1 = min(max(boxes[i].y1 * invScale, 0), maxH)
        }
        return boxes
    }

    private func detectAt(_ gray: GrayImage, longSide: Int) throws -> ([DetBox], Double) {
        let scale = Double(longSide) / Double(max(gray.height, gray.width))
        let nh = max(1, Int((Double(gray.height) * scale).rounded(.toNearestOrEven)))
        let nw = max(1, Int((Double(gray.width) * scale).rounded(.toNearestOrEven)))
        let resized = try Self.resizeGray(gray.pixels, srcW: gray.width, srcH: gray.height, dstW: nw, dstH: nh)

        let ph = ((nh + Self.inputMultiple - 1) / Self.inputMultiple) * Self.inputMultiple
        let pw = ((nw + Self.inputMultiple - 1) / Self.inputMultiple) * Self.inputMultiple
        let inputArr = try MLMultiArray(shape: [1, 1, NSNumber(value: ph), NSNumber(value: pw)], dataType: .float32)
        let rowStride = inputArr.strides[2].intValue
        let colStride = inputArr.strides[3].intValue
        inputArr.withUnsafeMutableBufferPointer(ofType: Float.self) { buf, _ in
            buf.initialize(repeating: 0)
            for y in 0..<nh {
                let dstRow = y * rowStride
                let srcRow = y * nw
                for x in 0..<nw {
                    buf[dstRow + x * colStride] = 1.0 - Float(resized[srcRow + x]) / 255.0
                }
            }
        }

        let provider = try MLDictionaryFeatureProvider(dictionary: ["x": inputArr])
        let prediction = try detModel.prediction(from: provider)
        guard let out = prediction.featureValue(for: "out")?.multiArrayValue,
              out.shape.count == 4, out.shape[1].intValue >= 3 else {
            throw IndraTinyError.missingModelOutput("det")
        }
        return (Self.decodeDetOutput(out), scale)
    }

    private static func decodeDetOutput(_ out: MLMultiArray) -> [DetBox] {
        let h = out.shape[2].intValue
        let w = out.shape[3].intValue
        let cStride = out.strides[1].intValue
        let yStride = out.strides[2].intValue
        let xStride = out.strides[3].intValue
        let total = h * w

        var mask = [UInt8](repeating: 0, count: total)
        var probs = [Float](repeating: 0, count: total)
        var topDist = [Float](repeating: 0, count: total)
        var botDist = [Float](repeating: 0, count: total)

        out.withUnsafeBufferPointer(ofType: Float.self) { ptr in
            for y in 0..<h {
                let rowOff = y * yStride
                let flatRow = y * w
                for x in 0..<w {
                    let idx = rowOff + x * xStride
                    let logit = ptr[idx]
                    let p = 1.0 / (1.0 + exp(-logit))
                    let fi = flatRow + x
                    probs[fi] = p
                    if p > detThresh {
                        mask[fi] = 1
                        topDist[fi] = ptr[cStride + idx]
                        botDist[fi] = ptr[2 * cStride + idx]
                    }
                }
            }
        }

        // 4-connected component labeling via BFS.
        var visited = [UInt8](repeating: 0, count: total)
        var queue = [Int]()
        queue.reserveCapacity(256)
        var boxes: [DetBox] = []
        let s = Float(outStride)

        for start in 0..<total where mask[start] == 1 && visited[start] == 0 {
            visited[start] = 1
            queue.removeAll(keepingCapacity: true)
            queue.append(start)
            var head = 0
            var area = 0
            var minX = w
            var maxX = 0
            var sumY0: Float = 0
            var sumY1: Float = 0
            var sumScore: Float = 0

            while head < queue.count {
                let cur = queue[head]
                head += 1
                let cy = cur / w
                let cx = cur - cy * w
                area += 1
                if cx < minX { minX = cx }
                if cx > maxX { maxX = cx }
                let yc = (Float(cy) + 0.5) * s
                sumY0 += yc - topDist[cur]
                sumY1 += yc + botDist[cur]
                sumScore += probs[cur]

                if cx > 0 {
                    let nb = cur - 1
                    if mask[nb] == 1 && visited[nb] == 0 { visited[nb] = 1; queue.append(nb) }
                }
                if cx + 1 < w {
                    let nb = cur + 1
                    if mask[nb] == 1 && visited[nb] == 0 { visited[nb] = 1; queue.append(nb) }
                }
                if cy > 0 {
                    let nb = cur - w
                    if mask[nb] == 1 && visited[nb] == 0 { visited[nb] = 1; queue.append(nb) }
                }
                if cy + 1 < h {
                    let nb = cur + w
                    if mask[nb] == 1 && visited[nb] == 0 { visited[nb] = 1; queue.append(nb) }
                }
            }

            guard area >= detMinArea else { continue }
            let invArea = 1.0 / Float(area)
            let y0 = sumY0 * invArea
            let y1 = sumY1 * invArea
            let lh = max(1.0, y1 - y0)
            let ex = min(coreXShrink * lh, 0.5 * lh)
            let x0 = Float(minX) * s - ex
            let x1 = Float(maxX + 1) * s + ex
            boxes.append(DetBox(x0: x0, y0: y0, x1: x1, y1: y1, score: sumScore * invArea))
        }
        return boxes
    }

    // MARK: - 3. Line recognition (rec.onnx)

    private struct LineCrop {
        let width: Int
        let height: Int
        let ink: [Float]
        let ix0: Float
        let cw: Float
    }

    private func recognizeLines(_ gray: GrayImage, boxes: [DetBox], cancel: CancellationFlag) throws -> [RecLine] {
        let crops = try boxes.map { try cropLine(gray, box: $0) }
        var out = Array(repeating: RecLine(text: "", confidence: 0, tokens: []), count: boxes.count)
        let batches = Self.widthBatches(widths: crops.map(\.width))

        for batch in batches {
            try cancel.check()
            let maxW = max(batch.map { crops[$0].width }.max() ?? Self.minBatchWidth, Self.minBatchWidth)
            let wm = ((maxW + Self.widthMultiple - 1) / Self.widthMultiple) * Self.widthMultiple
            let h = config.rec_height * config.rec_window
            let bCount = batch.count

            let xArr = try MLMultiArray(shape: [NSNumber(value: bCount), 1, NSNumber(value: h), NSNumber(value: wm)], dataType: .float32)
            let wArr = try MLMultiArray(shape: [NSNumber(value: bCount)], dataType: .int32)
            let bStride = xArr.strides[0].intValue
            let yStride = xArr.strides[2].intValue
            let xStride = xArr.strides[3].intValue

            xArr.withUnsafeMutableBufferPointer(ofType: Float.self) { buf, _ in
                buf.initialize(repeating: 0)
                for (k, lineIdx) in batch.enumerated() {
                    let crop = crops[lineIdx]
                    let base = k * bStride
                    for y in 0..<h {
                        let dstRow = base + y * yStride
                        let srcRow = y * crop.width
                        for x in 0..<crop.width {
                            buf[dstRow + x * xStride] = crop.ink[srcRow + x]
                        }
                    }
                }
            }
            wArr.withUnsafeMutableBufferPointer(ofType: Int32.self) { buf, _ in
                for (k, lineIdx) in batch.enumerated() {
                    buf[k] = Int32(crops[lineIdx].width)
                }
            }

            let provider = try MLDictionaryFeatureProvider(dictionary: ["x": xArr, "widths": wArr])
            let pred = try recModel.prediction(from: provider)
            guard let idsArr = pred.featureValue(for: "ids")?.multiArrayValue,
                  let lenArr = pred.featureValue(for: "lengths")?.multiArrayValue,
                  let logArr = pred.featureValue(for: "logits")?.multiArrayValue,
                  idsArr.shape.count == 2, logArr.shape.count == 3 else {
                throw IndraTinyError.missingModelOutput("rec")
            }

            let tMax = max(idsArr.shape[1].intValue, 1)
            let vocabSize = logArr.shape[2].intValue
            let stridePx = Float(wm) / Float(tMax)

            let idBStride = idsArr.strides[0].intValue
            let idTStride = idsArr.strides[1].intValue
            let logBStride = logArr.strides[0].intValue
            let logTStride = logArr.strides[1].intValue
            let logVStride = logArr.strides[2].intValue

            for (k, lineIdx) in batch.enumerated() {
                let n = min(lenArr[k].intValue, tMax)
                guard n > 0 else { continue }
                var keptSteps: [Int] = []
                var keptIDs: [Int] = []
                var prev = -1
                for t in 0..<n {
                    let id = idsArr[k * idBStride + t * idTStride].intValue
                    if id != config.blank && id != prev {
                        keptSteps.append(t)
                        keptIDs.append(id)
                    }
                    prev = id
                }
                guard !keptIDs.isEmpty else { continue }

                // Compute peak softmax probability at each kept timestep (matching indra_ocr/ctc.py).
                var sumProb: Float = 0
                logArr.withUnsafeBufferPointer(ofType: Float.self) { lptr in
                    for t in keptSteps {
                        let base = k * logBStride + t * logTStride
                        var maxVal: Float = -.greatestFiniteMagnitude
                        for v in 0..<vocabSize {
                            let val = lptr[base + v * logVStride]
                            if val > maxVal { maxVal = val }
                        }
                        var sumExp: Float = 0
                        for v in 0..<vocabSize {
                            sumExp += exp(lptr[base + v * logVStride] - maxVal)
                        }
                        sumProb += 1.0 / sumExp
                    }
                }
                let conf = sumProb / Float(keptSteps.count)
                guard conf >= Self.minConf else { continue }

                let crop = crops[lineIdx]
                let f = crop.cw / Float(crop.width)
                var text = ""
                text.reserveCapacity(keptIDs.count)
                var toks: [(id: Int, x: Float)] = []
                toks.reserveCapacity(keptIDs.count)
                for (id, step) in zip(keptIDs, keptSteps) {
                    if id >= 1 && id <= config.chars.count {
                        text += config.chars[id - 1]
                    }
                    let px = crop.ix0 + (Float(step) + 0.5) * stridePx * f
                    toks.append((id: id, x: px))
                }
                out[lineIdx] = RecLine(text: text, confidence: conf, tokens: toks)
            }
        }
        return out
    }

    private func cropLine(_ gray: GrayImage, box: DetBox) throws -> LineCrop {
        let dark = Self.isDarkLine(gray, box: box)
        let window = config.rec_window
        let effPadY = (Float(window) * (1.0 + 2.0 * Self.padY) - 1.0) / 2.0
        let targetH = config.rec_height * window

        let h = max(1.0, box.y1 - box.y0)
        let ix0 = Int(floor(box.x0 - Self.padX * h))
        let iy0 = Int(floor(box.y0 - effPadY * h))
        let ix1 = Int(ceil(box.x1 + Self.padX * h))
        let iy1 = Int(ceil(box.y1 + effPadY * h))
        let cw = max(1, ix1 - ix0)
        let ch = max(1, iy1 - iy0)

        let bg: UInt8 = dark ? 0 : 255
        var crop = [UInt8](repeating: bg, count: cw * ch)
        let sx0 = max(0, ix0), sy0 = max(0, iy0)
        let sx1 = min(gray.width, ix1), sy1 = min(gray.height, iy1)
        if sx1 > sx0 && sy1 > sy0 {
            let copyW = sx1 - sx0
            for y in sy0..<sy1 {
                let dstOff = (y - iy0) * cw + (sx0 - ix0)
                let srcOff = y * gray.width + sx0
                crop[dstOff..<(dstOff + copyW)] = gray.pixels[srcOff..<(srcOff + copyW)]
            }
        }

        let outW = max(Self.widthMultiple, min(Self.maxCropWidth, Int((Double(cw) * Double(targetH) / Double(ch)).rounded(.toNearestOrEven))))
        let resized = try Self.resizeGray(crop, srcW: cw, srcH: ch, dstW: outW, dstH: targetH, linearOnly: ch <= targetH)
        var ink = [Float](repeating: 0, count: outW * targetH)
        if dark {
            for i in 0..<resized.count { ink[i] = Float(resized[i]) / 255.0 }
        } else {
            for i in 0..<resized.count { ink[i] = 1.0 - Float(resized[i]) / 255.0 }
        }
        return LineCrop(width: outW, height: targetH, ink: ink, ix0: Float(ix0), cw: Float(cw))
    }

    private static func isDarkLine(_ gray: GrayImage, box: DetBox) -> Bool {
        let x0 = max(0, Int(box.x0)), y0 = max(0, Int(box.y0))
        let x1 = min(gray.width, Int(box.x1) + 1), y1 = min(gray.height, Int(box.y1) + 1)
        guard x1 > x0, y1 > y0 else { return false }
        var hist = [Int](repeating: 0, count: 256)
        var count = 0
        for y in y0..<y1 {
            let row = y * gray.width
            for x in x0..<x1 {
                hist[Int(gray.pixels[row + x])] += 1
                count += 1
            }
        }
        guard count > 0 else { return false }
        func pct(_ q: Double) -> Double {
            let target = q * Double(count - 1)
            let loIdx = Int(floor(target))
            let hiIdx = min(loIdx + 1, count - 1)
            let frac = target - Double(loIdx)
            var cum = 0
            var loVal = 0.0, hiVal = 0.0
            var foundLo = false
            for v in 0..<256 {
                cum += hist[v]
                if !foundLo && cum > loIdx { loVal = Double(v); foundLo = true }
                if cum > hiIdx { hiVal = Double(v); break }
            }
            return loVal + (hiVal - loVal) * frac
        }
        let lo = pct(0.02), med = pct(0.5), hi = pct(0.98)
        return (hi - med) > 2.0 * (med - lo) + 8.0
    }

    private static func widthBatches(widths: [Int], maxBatch: Int = 64, maxRatio: Double = 1.3, minWidth: Int = 64, maxArea: Int = 64 * 640) -> [[Int]] {
        let order = widths.indices.sorted { widths[$0] < widths[$1] }
        var batches: [[Int]] = []
        for i in order {
            let wi = max(widths[i], minWidth)
            if let last = batches.last,
               last.count < maxBatch,
               Double(wi) <= maxRatio * Double(max(widths[last[0]], minWidth)),
               (last.count + 1) * wi <= maxArea {
                batches[batches.count - 1].append(i)
            } else {
                batches.append([i])
            }
        }
        return batches
    }

    private func gutterCuts(boxes: [DetBox], recs: [RecLine]) -> [[Float]] {
        var cuts = [[Float]](repeating: [], count: boxes.count)
        for i in boxes.indices {
            let h = max(1.0, boxes[i].y1 - boxes[i].y0)
            let xs = recs[i].tokens.compactMap { $0.id == spaceID ? nil : $0.x }
            guard xs.count >= 2 else { continue }
            var mine: [Float] = []
            for k in 0..<(xs.count - 1) {
                let a = xs[k], c = xs[k + 1]
                if c - a <= Self.gutterGap * h { continue }
                let gl = a + 0.35 * h
                let gr = c - 0.35 * h
                var near = 0
                for j in boxes.indices where j != i {
                    if abs(boxes[j].x1 - gl) < 0.5 * h || abs(boxes[j].x0 - gr) < 0.5 * h {
                        near += 1
                        if near >= Self.gutterEdges { break }
                    }
                }
                if near >= Self.gutterEdges {
                    mine.append(0.5 * (a + c))
                }
            }
            cuts[i] = mine
        }
        return cuts
    }

    private func splitLine(box: DetBox, rec: RecLine, gapFactor: Float, extraCuts: [Float] = []) -> [(DetBox, RecLine)] {
        guard !rec.tokens.isEmpty else { return [] }
        let nonSpace = rec.tokens.filter { $0.id != spaceID }
        guard nonSpace.count >= 2 else { return [(box, rec)] }
        let threshold = gapFactor * box.height
        var cuts: [Float] = []
        for i in 0..<(nonSpace.count - 1) {
            if nonSpace[i + 1].x - nonSpace[i].x > threshold {
                cuts.append(0.5 * (nonSpace[i].x + nonSpace[i + 1].x))
            }
        }
        for c in extraCuts {
            if !cuts.contains(where: { abs($0 - c) < 1e-3 }) {
                cuts.append(c)
            }
        }
        cuts.sort()
        guard !cuts.isEmpty else { return [(box, rec)] }

        var parts: [(DetBox, RecLine)] = []
        var prevX: Float = -.infinity
        let bounds = cuts + [Float.infinity]
        for cutX in bounds {
            let subToks = rec.tokens.filter { $0.x >= prevX && $0.x < cutX }
            prevX = cutX
            let trimmedToks = subToks.drop(while: { $0.id == spaceID }).reversed().drop(while: { $0.id == spaceID }).reversed()
            guard let first = trimmedToks.first, let last = trimmedToks.last else { continue }
            var text = ""
            for tok in trimmedToks where tok.id >= 1 && tok.id <= config.chars.count {
                text += config.chars[tok.id - 1]
            }
            let pad = 0.25 * box.height
            let sx0 = min(max(box.x0, first.x - pad), box.x1)
            let sx1 = max(sx0, min(box.x1, last.x + pad))
            let sb = DetBox(
                x0: sx0,
                y0: box.y0,
                x1: sx1,
                y1: box.y1,
                score: box.score
            )
            parts.append((sb, RecLine(text: text, confidence: rec.confidence, tokens: Array(trimmedToks))))
        }
        return parts
    }

    private static func isListMarker(_ text: String) -> Bool {
        if text.count == 1, let ch = text.first, bulletMarkers.contains(ch) { return true }
        let range = NSRange(text.startIndex..<text.endIndex, in: text)
        return enumeratorRegex.firstMatch(in: text, range: range) != nil
    }

    private static func tidyLines(boxes: [DetBox], recs: [RecLine], spaceID: Int?) -> ([DetBox], [RecLine]) {
        guard !boxes.isEmpty else { return ([], []) }
        var outBoxes = boxes
        var outRecs = recs
        var keep = [Bool](repeating: true, count: boxes.count)

        for i in outRecs.indices {
            let core = outRecs[i].text.filter { $0 != " " }
            if !core.isEmpty && core.allSatisfy({ leaderChars.contains($0) }) {
                let wide = outBoxes[i].width >= 3.0 * outBoxes[i].height
                let hasDash = core.contains(where: { dashChars.contains($0) })
                if core.count >= 3 || wide || !hasDash {
                    keep[i] = false
                }
            }
        }

        for i in outRecs.indices where keep[i] {
            let t = outRecs[i].text.trimmingCharacters(in: .whitespacesAndNewlines)
            guard isListMarker(t) else { continue }
            let hi = outBoxes[i].height
            var bestIdx: Int?
            var bestGap: Float = .infinity
            for j in outRecs.indices where j != i && keep[j] {
                guard !outRecs[j].text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { continue }
                let hj = outBoxes[j].height
                let ov = min(outBoxes[i].y1, outBoxes[j].y1) - max(outBoxes[i].y0, outBoxes[j].y0)
                if ov < 0.5 * min(hi, hj) { continue }
                let gap = outBoxes[j].x0 - outBoxes[i].x1
                if gap >= -0.3 * hi && gap <= markerGap * max(hi, hj) && gap < bestGap {
                    bestGap = gap
                    bestIdx = j
                }
            }
            guard let best = bestIdx else { continue }
            let tj = outRecs[best].text.trimmingCharacters(in: .whitespacesAndNewlines)
            var mergedToks = outRecs[best].tokens
            if let sp = spaceID, !outRecs[i].tokens.isEmpty, !mergedToks.isEmpty {
                let midX = 0.5 * (outBoxes[i].x1 + outBoxes[best].x0)
                mergedToks = outRecs[i].tokens + [(id: sp, x: midX)] + mergedToks
            }
            outRecs[best] = RecLine(text: "\(t) \(tj)", confidence: outRecs[best].confidence, tokens: mergedToks)
            outBoxes[best] = DetBox(
                x0: min(outBoxes[i].x0, outBoxes[best].x0),
                y0: min(outBoxes[i].y0, outBoxes[best].y0),
                x1: max(outBoxes[i].x1, outBoxes[best].x1),
                y1: max(outBoxes[i].y1, outBoxes[best].y1),
                score: outBoxes[best].score
            )
            keep[i] = false
        }

        var keptBoxes: [DetBox] = []
        var keptRecs: [RecLine] = []
        for i in keep.indices where keep[i] {
            keptBoxes.append(outBoxes[i])
            keptRecs.append(outRecs[i])
        }
        return (keptBoxes, keptRecs)
    }

    // MARK: - 4. Reading order (order.onnx)

    private func computeReadingOrder(gray: GrayImage, boxes: [DetBox], texts: [String]) throws -> [Int] {
        let n = boxes.count
        if n < 2 { return Array(0..<n) }
        if n > Self.maxOrderLines { return Self.orderXYCut(boxes) }

        let featsArr = try MLMultiArray(shape: [1, NSNumber(value: n), 16], dataType: .float32)
        let maskArr = try MLMultiArray(shape: [1, NSNumber(value: n)], dataType: .float32)
        let hasImgArr = try MLMultiArray(shape: [1, NSNumber(value: n)], dataType: .float32)
        let th = config.order_thumb_h
        let tw = config.order_thumb_w
        let thumbsArr = try MLMultiArray(shape: [1, NSNumber(value: n), 1, NSNumber(value: th), NSNumber(value: tw)], dataType: .float32)

        let pageW = Float(gray.width)
        let pageH = Float(gray.height)
        let medH = max(Self.median(boxes.map(\.height)), 1e-3)

        let fNStride = featsArr.strides[1].intValue
        let fCStride = featsArr.strides[2].intValue
        featsArr.withUnsafeMutableBufferPointer(ofType: Float.self) { buf, _ in
            buf.initialize(repeating: 0)
            for i in 0..<n {
                let b = boxes[i]
                let w = max(b.x1 - b.x0, 1e-3)
                let h = max(b.y1 - b.y0, 1e-3)
                let base = i * fNStride
                buf[base + 0 * fCStride] = b.x0 / pageW
                buf[base + 1 * fCStride] = b.y0 / pageH
                buf[base + 2 * fCStride] = b.x1 / pageW
                buf[base + 3 * fCStride] = b.y1 / pageH
                buf[base + 4 * fCStride] = (b.x0 + b.x1) / (2 * pageW)
                buf[base + 5 * fCStride] = (b.y0 + b.y1) / (2 * pageH)
                buf[base + 6 * fCStride] = w / pageW
                buf[base + 7 * fCStride] = log(h / medH)
                buf[base + 8 * fCStride] = log(w / h) / 4.0
                buf[base + 9 * fCStride] = medH / pageH * 20.0

                let t = texts[i].trimmingCharacters(in: .whitespacesAndNewlines)
                if !t.isEmpty {
                    let chars = Array(t)
                    buf[base + 10 * fCStride] = log1p(Float(chars.count)) / 5.0
                    let digits = chars.filter(\.isNumber).count
                    buf[base + 11 * fCStride] = Float(digits) / Float(chars.count)
                    let prefix3 = String(chars.prefix(3)).trimmingCharacters(in: CharacterSet(charactersIn: ".)"))
                    let isList = Self.bulletStart.contains(chars[0]) || (chars.count > 3 && !prefix3.isEmpty && prefix3.allSatisfy(\.isNumber))
                    buf[base + 12 * fCStride] = isList ? 1.0 : 0.0
                    buf[base + 13 * fCStride] = chars.last == "-" ? 1.0 : 0.0
                    buf[base + 14 * fCStride] = chars.last.map { Self.sentenceEnd.contains($0) } == true ? 1.0 : 0.0
                    buf[base + 15 * fCStride] = chars[0].isUppercase ? 1.0 : 0.0
                }
            }
        }

        maskArr.withUnsafeMutableBufferPointer(ofType: Float.self) { buf, _ in buf.initialize(repeating: 1.0) }
        hasImgArr.withUnsafeMutableBufferPointer(ofType: Float.self) { buf, _ in buf.initialize(repeating: 1.0) }

        let thNStride = thumbsArr.strides[1].intValue
        let thYStride = thumbsArr.strides[3].intValue
        let thXStride = thumbsArr.strides[4].intValue
        try thumbsArr.withUnsafeMutableBufferPointer(ofType: Float.self) { buf, _ in
            buf.initialize(repeating: 0)
            for (i, b) in boxes.enumerated() {
                let h = max(2.0, b.y1 - b.y0)
                let a = max(0, Int(b.y0 - Self.thumbContext * h))
                let z = min(gray.height, Int(b.y1 + Self.thumbContext * h))
                let c = max(0, Int(b.x0))
                let d = min(gray.width, Int(b.x1))
                let ch = z - a, cw = d - c
                guard ch >= 2, cw >= 1 else { continue }
                var crop = [UInt8](repeating: 255, count: ch * cw)
                for y in 0..<ch {
                    let srcOff = (a + y) * gray.width + c
                    crop[(y * cw)..<((y + 1) * cw)] = gray.pixels[srcOff..<(srcOff + cw)]
                }
                let outW = max(1, min(tw, Int((Double(cw) * Double(th) / Double(ch)).rounded(.toNearestOrEven))))
                let resized = try Self.resizeGray(crop, srcW: cw, srcH: ch, dstW: outW, dstH: th, linearOnly: true)
                let base = i * thNStride
                for y in 0..<th {
                    let dstRow = base + y * thYStride
                    let srcRow = y * outW
                    for x in 0..<outW {
                        buf[dstRow + x * thXStride] = (255.0 - Float(resized[srcRow + x])) / 255.0
                    }
                }
            }
        }

        let provider = try MLDictionaryFeatureProvider(dictionary: [
            "feats": featsArr, "mask": maskArr, "thumbs": thumbsArr, "has_img": hasImgArr
        ])
        let pred = try orderModel.prediction(from: provider)
        guard let aArr = pred.featureValue(for: "a")?.multiArrayValue,
              let clsArr = pred.featureValue(for: "cls")?.multiArrayValue,
              let sameArr = pred.featureValue(for: "same")?.multiArrayValue,
              aArr.shape.count == 3, clsArr.shape.count == 3, sameArr.shape.count == 3 else {
            throw IndraTinyError.missingModelOutput("order")
        }

        // Extract [N, N] pairwise order logits, [N, 10] class logits, [N, N] same-block logits.
        var aMat = [Float](repeating: 0, count: n * n)
        var sameMat = [Double](repeating: 0, count: n * n)
        var clsMat = [Float](repeating: 0, count: n * 10)

        let aR = aArr.strides[1].intValue, aC = aArr.strides[2].intValue
        aArr.withUnsafeBufferPointer(ofType: Float.self) { ptr in
            for i in 0..<n { for j in 0..<n { aMat[i * n + j] = ptr[i * aR + j * aC] } }
        }
        let sR = sameArr.strides[1].intValue, sC = sameArr.strides[2].intValue
        sameArr.withUnsafeBufferPointer(ofType: Float.self) { ptr in
            for i in 0..<n { for j in 0..<n { sameMat[i * n + j] = Double(ptr[i * sR + j * sC]) } }
        }
        let cR = clsArr.strides[1].intValue, cC = clsArr.strides[2].intValue
        clsArr.withUnsafeBufferPointer(ofType: Float.self) { ptr in
            for i in 0..<n { for k in 0..<10 { clsMat[i * 10 + k] = ptr[i * cR + k * cC] } }
        }

        return Self.decodeBlocksOrder(a: aMat, same: sameMat, cls: clsMat, boxes: boxes)
    }

    private static func decodeBlocksOrder(a: [Float], same: [Double], cls: [Float], boxes: [DetBox]) -> [Int] {
        let n = boxes.count
        if n <= 1 { return Array(0..<n) }
        let blocks = clusterSameBlock(same: same, n: n)
        var inner: [[Int]] = []
        inner.reserveCapacity(blocks.count)
        for block in blocks {
            var clsSum = [Float](repeating: 0, count: 10)
            for idx in block {
                for k in 0..<10 { clsSum[k] += cls[idx * 10 + k] }
            }
            let bestCls = clsSum.indices.max(by: { clsSum[$0] < clsSum[$1] }) ?? 0
            let subBoxes = block.map { boxes[$0] }
            let local = gridClassIDs.contains(bestCls) ? orderTopDown(subBoxes) : orderXYCut(subBoxes)
            inner.append(local.map { block[$0] })
        }

        let m = blocks.count
        if m <= 1 { return inner.first ?? [] }
        var ab = [Float](repeating: 0, count: m * m)
        for p in 0..<m {
            for q in (p + 1)..<m {
                var sum: Double = 0
                for i in blocks[p] {
                    for j in blocks[q] {
                        sum += Double(a[i * n + j])
                    }
                }
                let mean = Float(sum / Double(blocks[p].count * blocks[q].count))
                ab[p * m + q] = mean
                ab[q * m + p] = -mean
            }
        }
        let blockOrder = decodeOrder(a: ab, n: m)
        return blockOrder.flatMap { inner[$0] }
    }

    private static func clusterSameBlock(same: [Double], n: Int) -> [[Int]] {
        var S = same
        for i in 0..<n { S[i * n + i] = 0 }
        var size = [Double](repeating: 1, count: n)
        var alive = [Bool](repeating: true, count: n)
        var members = (0..<n).map { [$0] }
        var M = S
        for i in 0..<n { M[i * n + i] = -.infinity }

        func argmaxRow(_ r: Int) -> (Int, Double) {
            var bestJ = 0, bestV = -Double.infinity
            let off = r * n
            for j in 0..<n where M[off + j] > bestV {
                bestV = M[off + j]
                bestJ = j
            }
            return (bestJ, bestV)
        }

        var best = [Int](repeating: 0, count: n)
        var bestV = [Double](repeating: -.infinity, count: n)
        for i in 0..<n { (best[i], bestV[i]) = argmaxRow(i) }

        for _ in 0..<(n - 1) {
            var a = 0, topV = -Double.infinity
            for i in 0..<n where bestV[i] > topV { topV = bestV[i]; a = i }
            if topV <= 0 { break }
            var b = best[a]
            if a > b { swap(&a, &b) }

            for j in 0..<n {
                S[a * n + j] += S[b * n + j]
                S[j * n + a] += S[j * n + b]
            }
            S[a * n + a] = 0
            size[a] += size[b]
            alive[b] = false
            members[a].append(contentsOf: members[b])

            for j in 0..<n {
                let v = (alive[j] && j != a) ? S[a * n + j] / (size[a] * size[j]) : -.infinity
                M[a * n + j] = v
                M[j * n + a] = v
                M[b * n + j] = -.infinity
                M[j * n + b] = -.infinity
            }
            bestV[b] = -.infinity
            (best[a], bestV[a]) = argmaxRow(a)

            for j in 0..<n where alive[j] && j != a {
                if best[j] == a || best[j] == b {
                    (best[j], bestV[j]) = argmaxRow(j)
                } else if M[a * n + j] > bestV[j] {
                    best[j] = a
                    bestV[j] = M[a * n + j]
                }
            }
        }
        return (0..<n).filter { alive[$0] }.map { members[$0].sorted() }
    }

    private static func decodeOrder(a: [Float], n: Int, sweeps: Int = 4) -> [Int] {
        if n <= 1 { return Array(0..<n) }
        var lp = [Double](repeating: 0, count: n * n)
        for i in 0..<(n * n) {
            let v = Double(-a[i])
            lp[i] = v > 30 ? -v : -log1p(exp(v))
        }
        var rowScore = [Double](repeating: 0, count: n)
        for i in 0..<n {
            var rSum = 0.0, cSum = 0.0
            for j in 0..<n { rSum += lp[i * n + j]; cSum += lp[j * n + i] }
            rowScore[i] = rSum - cSum
        }
        var order = (0..<n).sorted { rowScore[$0] > rowScore[$1] }

        for _ in 0..<sweeps {
            var improved = false
            let snapshot = order
            for x in snapshot {
                let cur = order.firstIndex(of: x) ?? 0
                let rest = order.filter { $0 != x }
                let m = rest.count
                var prefix = [Double](repeating: 0, count: m + 1)
                for k in 0..<m { prefix[k + 1] = prefix[k] + lp[rest[k] * n + x] }
                var suffix = [Double](repeating: 0, count: m + 1)
                for k in stride(from: m - 1, through: 0, by: -1) { suffix[k] = suffix[k + 1] + lp[x * n + rest[k]] }
                var bestK = cur
                var bestGain = prefix[cur] + suffix[cur]
                for k in 0...m {
                    let g = prefix[k] + suffix[k]
                    if g > bestGain + 1e-6 {
                        bestGain = g
                        bestK = k
                    }
                }
                if bestK != cur {
                    var next = rest
                    next.insert(x, at: bestK)
                    order = next
                    improved = true
                }
            }
            if !improved { break }
        }
        return order
    }

    private static func orderTopDown(_ boxes: [DetBox]) -> [Int] {
        guard !boxes.isEmpty else { return [] }
        let medH = max(median(boxes.map(\.height)) * 0.5, 1e-3)
        return boxes.indices.sorted { a, b in
            let ra = Int(((boxes[a].y0 + boxes[a].y1) * 0.5 / medH).rounded(.toNearestOrEven))
            let rb = Int(((boxes[b].y0 + boxes[b].y1) * 0.5 / medH).rounded(.toNearestOrEven))
            return ra != rb ? ra < rb : boxes[a].x0 < boxes[b].x0
        }
    }

    private static func orderXYCut(_ boxes: [DetBox]) -> [Int] {
        func bestCut(_ ids: [Int], vertical: Bool) -> (Float, Int, [Int]) {
            let sorted = ids.sorted { vertical ? boxes[$0].y0 < boxes[$1].y0 : boxes[$0].x0 < boxes[$1].x0 }
            var end = vertical ? boxes[sorted[0]].y1 : boxes[sorted[0]].x1
            var bestGap: Float = 0
            var bestK = -1
            for k in 1..<sorted.count {
                let lo = vertical ? boxes[sorted[k]].y0 : boxes[sorted[k]].x0
                let hi = vertical ? boxes[sorted[k]].y1 : boxes[sorted[k]].x1
                let gap = lo - end
                if gap > bestGap { bestGap = gap; bestK = k }
                if hi > end { end = hi }
            }
            return (bestGap, bestK, sorted)
        }

        func rec(_ ids: [Int]) -> [Int] {
            if ids.count <= 1 { return ids }
            let (gy, ky, oy) = bestCut(ids, vertical: true)
            let (gx, kx, ox) = bestCut(ids, vertical: false)
            if ky < 0 && kx < 0 {
                let sub = ids.map { boxes[$0] }
                return orderTopDown(sub).map { ids[$0] }
            }
            let (k, o) = gy >= gx ? (ky, oy) : (kx, ox)
            return rec(Array(o[..<k])) + rec(Array(o[k...]))
        }
        return rec(Array(boxes.indices))
    }

    private static func median(_ values: [Float]) -> Float {
        guard !values.isEmpty else { return 0 }
        let s = values.sorted()
        let mid = s.count / 2
        return s.count % 2 == 1 ? s[mid] : 0.5 * (s[mid - 1] + s[mid])
    }
}
