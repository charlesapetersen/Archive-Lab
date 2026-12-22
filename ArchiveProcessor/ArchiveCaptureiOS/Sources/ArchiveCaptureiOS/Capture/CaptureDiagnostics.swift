import Foundation
import OSLog
#if canImport(MetricKit) && os(iOS)
import MetricKit
#endif

/// Non-PII build and device summary attached to exported phone diagnostics logs (W52.capture-log-export).
/// Matches the Mac apps' `AppDiagnosticsInfo` header format (`packages/ArchiveCore/Sources/ArchiveCoreUI/Support/AppDiagnostics.swift`).
struct CaptureDiagnosticsInfo: Equatable, Sendable {
    let appName: String
    let bundleIdentifier: String
    let version: String
    let build: String
    let gitSHA: String
    let osVersion: String
    let hardwareModel: String

    static func current(bundle: Bundle = .main) -> CaptureDiagnosticsInfo {
        let info = bundle.infoDictionary ?? [:]
        let appName = (info["CFBundleDisplayName"] as? String)
            ?? (info["CFBundleName"] as? String)
            ?? "Archive Capture"
        let bundleID = bundle.bundleIdentifier ?? "com.archivelabapp.capture.ios"
        let version = (info["CFBundleShortVersionString"] as? String) ?? "unknown"
        let build = (info["CFBundleVersion"] as? String) ?? "unknown"
        let sha = (info["ArchiveGitSHA"] as? String) ?? "dev"
        let osVersion = ProcessInfo.processInfo.operatingSystemVersionString
        let hw = Self.readHardwareModel()
        return CaptureDiagnosticsInfo(
            appName: appName,
            bundleIdentifier: bundleID,
            version: version,
            build: build,
            gitSHA: sha,
            osVersion: osVersion,
            hardwareModel: hw
        )
    }

    /// Plain-text summary for the exported log header (no user-chosen device name, tokens, paths, or corpus text).
    var summaryText: String {
        """
        App: \(appName) (\(bundleIdentifier))
        Version: \(version) (\(build))
        Commit: \(gitSHA)
        OS: \(osVersion)
        Hardware: \(hardwareModel)
        """
    }

    static func exportFileName(date: Date = Date()) -> String {
        let fmt = DateFormatter()
        fmt.calendar = Calendar(identifier: .gregorian)
        fmt.locale = Locale(identifier: "en_US_POSIX")
        fmt.timeZone = TimeZone(secondsFromGMT: 0)
        fmt.dateFormat = "yyyy-MM-dd"
        return "archive-capture-ios-diagnostics-\(fmt.string(from: date)).log"
    }

    private static func readHardwareModel() -> String {
        var size = 0
        #if os(iOS)
        let key = "hw.machine"
        #else
        let key = "hw.model"
        #endif
        guard sysctlbyname(key, nil, &size, nil, 0) == 0, size > 0 else { return "iPhone" }
        var buffer = [CChar](repeating: 0, count: size)
        guard sysctlbyname(key, &buffer, &size, nil, 0) == 0 else { return "iPhone" }
        let bytes = buffer.prefix { $0 != 0 }.map { UInt8(bitPattern: $0) }
        return String(decoding: bytes, as: UTF8.self)
    }
}

enum CaptureLogCategory: String, Sendable {
    case capture = "Capture"
    case transport = "Transport"
    case pairing = "Pairing"
    case session = "Session"
    case crash = "Crash"
    case diagnostics = "Diagnostics"
}

enum CaptureLogLevel: String, Sendable {
    case info = "INFO"
    case warning = "WARN"
    case error = "ERROR"
}

/// Defense-in-depth sanitizer: strips accidental credentials (including JSON key-value pairs),
/// emails, and image/base64 payloads before any line is persisted or exported.
enum CaptureLogSanitizer {
    private static let bearerRegex = try! NSRegularExpression(
        pattern: #"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+"#
    )
    private static let jsonSecretRegex = try! NSRegularExpression(
        pattern: #"(?i)"(token|relay|relayToken|access_token|refresh_token|authorization|secret)"\s*:\s*"(?:\\.|[^"\\])*""#
    )
    private static let kvSecretRegex = try! NSRegularExpression(
        pattern: #"(?i)\b(token|relay|relayToken|access_token|refresh_token|secret)\s*([=:])\s*[^\s,;\"'&}]+"#
    )
    private static let emailRegex = try! NSRegularExpression(
        pattern: #"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"#
    )
    private static let dataUriRegex = try! NSRegularExpression(
        pattern: #"(?i)data:image/[a-z0-9.+-]+;base64,[A-Za-z0-9+/=]+"#
    )
    private static let longBlobRegex = try! NSRegularExpression(
        pattern: #"[A-Za-z0-9+/=_-]{64,}"#
    )

    static func sanitize(_ raw: String) -> String {
        var s = raw
            .replacingOccurrences(of: "\r\n", with: " ")
            .replacingOccurrences(of: "\n", with: " ")
            .replacingOccurrences(of: "\r", with: " ")
        s = replace(s, regex: dataUriRegex, with: "[REDACTED-IMAGE]")
        s = replace(s, regex: bearerRegex, with: "Bearer [REDACTED]")
        s = replace(s, regex: jsonSecretRegex, with: "\"$1\":\"[REDACTED]\"")
        s = replace(s, regex: kvSecretRegex, with: "$1$2[REDACTED]")
        s = replace(s, regex: emailRegex, with: "[REDACTED-EMAIL]")
        s = replace(s, regex: longBlobRegex, with: "[REDACTED-DATA]")
        return s.trimmingCharacters(in: .whitespaces)
    }

    private static func replace(_ input: String, regex: NSRegularExpression, with template: String) -> String {
        let range = NSRange(input.startIndex..<input.endIndex, in: input)
        return regex.stringByReplacingMatches(in: input, options: [], range: range, withTemplate: template)
    }

    /// Truncates `text` to at most `maxUTF8Bytes` without splitting a multibyte UTF-8 scalar.
    static func truncateUTF8(_ text: String, maxUTF8Bytes: Int) -> String {
        guard maxUTF8Bytes > 0 else { return "" }
        let utf8 = text.utf8
        if utf8.count <= maxUTF8Bytes { return text }
        var used = 0
        var end = text.startIndex
        for idx in text.unicodeScalars.indices {
            let scalarLen = text.unicodeScalars[idx].utf8.count
            if used + scalarLen > maxUTF8Bytes { break }
            used += scalarLen
            end = text.unicodeScalars.index(after: idx)
        }
        return String(text[..<end])
    }
}

/// Bounded persistent ring log for recent capture, transport, and crash diagnostics.
/// Routine writes are serialized on a background utility queue so camera and UI threads never block on disk I/O.
/// Keeps UIKit/Photos/AVFoundation out so the standalone host test suite can verify it directly.
final class CaptureLogStore: @unchecked Sendable {
    static let defaultMaxEntries = 2000
    static let defaultMaxBytes = 256 * 1024

    private enum DiskRead {
        case missing
        case loaded([String])
        case unreadable
    }

    private let queue = DispatchQueue(label: "com.archivelabapp.capture.diagnostics", qos: .utility)
    private let logURL: URL
    private let subsystem: String
    private let maxEntries: Int
    private let maxBytes: Int
    private let emitToOSLog: Bool
    private var loggers: [CaptureLogCategory: Logger] = [:]
    private var pendingLines: [String] = []

    init(
        directory: URL = CaptureLogStore.defaultDirectory(),
        fileName: String = "capture-diagnostics.log",
        subsystem: String = Bundle.main.bundleIdentifier ?? "com.archivelabapp.capture.ios",
        maxEntries: Int = CaptureLogStore.defaultMaxEntries,
        maxBytes: Int = CaptureLogStore.defaultMaxBytes,
        emitToOSLog: Bool = true
    ) {
        self.logURL = directory.appendingPathComponent(fileName)
        self.subsystem = subsystem
        self.maxEntries = max(1, maxEntries)
        self.maxBytes = max(256, maxBytes)
        self.emitToOSLog = emitToOSLog
    }

    static func defaultDirectory() -> URL {
        let base = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first
            ?? FileManager.default.temporaryDirectory
        return base.appendingPathComponent("ArchiveCapture", isDirectory: true)
    }

    func log(_ level: CaptureLogLevel, category: CaptureLogCategory, _ message: String, date: Date = Date()) {
        let clean = CaptureLogSanitizer.sanitize(message)
        guard !clean.isEmpty else { return }
        let stamp = Self.formatTimestamp(date)
        let line = "[\(stamp)] [\(level.rawValue)] [\(category.rawValue)] \(clean)"

        queue.async { [self] in
            emitOSLogOnQueue(level, category: category, clean: clean)
            appendOnQueue(line)
        }
    }

    /// Synchronously persists a high-priority entry (such as a MetricKit crash diagnostic) before returning.
    func logSync(_ level: CaptureLogLevel, category: CaptureLogCategory, _ message: String, date: Date = Date()) {
        let clean = CaptureLogSanitizer.sanitize(message)
        guard !clean.isEmpty else { return }
        let stamp = Self.formatTimestamp(date)
        let line = "[\(stamp)] [\(level.rawValue)] [\(category.rawValue)] \(clean)"

        queue.sync {
            emitOSLogOnQueue(level, category: category, clean: clean)
            appendOnQueue(line)
        }
    }

    private func emitOSLogOnQueue(_ level: CaptureLogLevel, category: CaptureLogCategory, clean: String) {
        guard emitToOSLog else { return }
        let logger = loggers[category] ?? {
            let created = Logger(subsystem: subsystem, category: category.rawValue)
            loggers[category] = created
            return created
        }()
        switch level {
        case .info: logger.info("\(clean, privacy: .public)")
        case .warning: logger.notice("\(clean, privacy: .public)")
        case .error: logger.error("\(clean, privacy: .public)")
        }
    }

    func entries() -> [String] {
        queue.sync {
            switch readDiskOnQueue() {
            case .loaded(let lines):
                return Array((lines + pendingLines).suffix(maxEntries))
            case .missing, .unreadable:
                return pendingLines
            }
        }
    }

    /// Formats the full diagnostics export matching Mac's `AppDiagnostics.collectRecentLogs`.
    /// Contains only allowlisted capture, transport, and MetricKit crash diagnostics — never photographs,
    /// document text, raw framework message bodies, or credentials.
    func collectRecentLogs(
        bundle: Bundle = .main,
        maxEntries exportCap: Int = CaptureLogStore.defaultMaxEntries,
        now: Date = Date()
    ) -> String {
        let info = CaptureDiagnosticsInfo.current(bundle: bundle)
        var lines: [String] = [
            "=== Archive Capture Diagnostics Log ===",
            info.summaryText,
            "Exported: \(Self.formatTimestamp(now))",
            "Privacy: Contains recent capture, transport, and crash diagnostics only. No photographs, document text, or credentials are included.",
            ""
        ]

        let (recorded, diskUnreadable): ([String], Bool) = queue.sync {
            switch readDiskOnQueue() {
            case .loaded(let diskLines):
                return (diskLines + pendingLines, false)
            case .missing:
                return (pendingLines, false)
            case .unreadable:
                return (pendingLines, true)
            }
        }

        if diskUnreadable {
            lines.append("(Previous diagnostics log file on disk could not be read; showing current-session entries only.)")
        }

        var output = recorded
        if output.count > exportCap {
            lines.append("… (\(output.count - exportCap) earlier entries omitted) …")
            output = Array(output.suffix(exportCap))
        }

        if output.isEmpty {
            lines.append("(No capture or transport log entries recorded yet.)")
        } else {
            lines.append(contentsOf: output)
        }

        return lines.joined(separator: "\n") + "\n"
    }

    /// Writes a fresh diagnostics file in a unique per-export subdirectory so overlapping share sheets
    /// never overwrite or remove a file another sheet is still reading.
    func writeExportFile(
        to exportBaseDirectory: URL? = nil,
        bundle: Bundle = .main,
        date: Date = Date()
    ) throws -> URL {
        let base = exportBaseDirectory ?? FileManager.default.temporaryDirectory
            .appendingPathComponent("archive-capture-diagnostics", isDirectory: true)
        let fm = FileManager.default
        try fm.createDirectory(at: base, withIntermediateDirectories: true)

        // Prune only exporter-created directories ("export-*") with a readable modification time older than 1 hour.
        if let children = try? fm.contentsOfDirectory(
            at: base,
            includingPropertiesForKeys: [.contentModificationDateKey, .isDirectoryKey],
            options: [.skipsHiddenFiles]
        ) {
            let cutoff = date.addingTimeInterval(-3600)
            for child in children where child.lastPathComponent.hasPrefix("export-") {
                guard let values = try? child.resourceValues(forKeys: [.contentModificationDateKey, .isDirectoryKey]),
                      values.isDirectory == true,
                      let mtime = values.contentModificationDate,
                      mtime < cutoff else { continue }
                try? fm.removeItem(at: child)
            }
        }

        let uniqueDir = base.appendingPathComponent("export-\(UUID().uuidString)", isDirectory: true)
        try fm.createDirectory(at: uniqueDir, withIntermediateDirectories: true)
        let destination = uniqueDir.appendingPathComponent(CaptureDiagnosticsInfo.exportFileName(date: date))
        let content = collectRecentLogs(bundle: bundle, now: date)
        try Data(content.utf8).write(to: destination, options: .atomic)
        return destination
    }

    private func readDiskOnQueue() -> DiskRead {
        let fm = FileManager.default
        guard fm.fileExists(atPath: logURL.path) else { return .missing }
        guard let data = try? Data(contentsOf: logURL),
              let text = String(data: data, encoding: .utf8) else {
            return .unreadable
        }
        return .loaded(text.split(separator: "\n", omittingEmptySubsequences: true).map(String.init))
    }

    private func appendOnQueue(_ line: String) {
        let fm = FileManager.default
        let dir = logURL.deletingLastPathComponent()
        if !fm.fileExists(atPath: dir.path) {
            try? fm.createDirectory(at: dir, withIntermediateDirectories: true)
        }

        var lines: [String]
        switch readDiskOnQueue() {
        case .loaded(let existing):
            lines = existing + pendingLines
        case .missing:
            lines = pendingLines
        case .unreadable:
            // Preserve the unreadable file on disk rather than clobbering prior history; keep pending entries in memory.
            pendingLines.append(line)
            if pendingLines.count > maxEntries {
                pendingLines = Array(pendingLines.suffix(maxEntries))
            }
            return
        }

        lines.append(line)
        if lines.count > maxEntries {
            lines = Array(lines.suffix(maxEntries))
        }
        var data = Data((lines.joined(separator: "\n") + "\n").utf8)
        while data.count > maxBytes && lines.count > 1 {
            let dropCount = max(1, lines.count / 4)
            lines.removeFirst(min(dropCount, lines.count - 1))
            data = Data((lines.joined(separator: "\n") + "\n").utf8)
        }
        if data.count > maxBytes, let last = lines.last {
            let truncated = CaptureLogSanitizer.truncateUTF8(last, maxUTF8Bytes: max(1, maxBytes - 1)) + "\n"
            data = Data(truncated.utf8)
        }
        if (try? data.write(to: logURL, options: .atomic)) != nil {
            pendingLines.removeAll()
        } else {
            pendingLines.append(line)
            if pendingLines.count > maxEntries {
                pendingLines = Array(pendingLines.suffix(maxEntries))
            }
        }
    }

    private static func formatTimestamp(_ date: Date) -> String {
        let fmt = ISO8601DateFormatter()
        fmt.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return fmt.string(from: date)
    }
}

#if canImport(MetricKit) && os(iOS)
/// Persists allowlisted MetricKit crash diagnostic codes (no user paths or message bodies) when iOS delivers them.
final class CaptureMetricKitSubscriber: NSObject, MXMetricManagerSubscriber {
    static let shared = CaptureMetricKitSubscriber()
    private var started = false

    func start() {
        guard !started else { return }
        started = true
        MXMetricManager.shared.add(self)
    }

    func didReceive(_ payloads: [MXDiagnosticPayload]) {
        for payload in payloads {
            guard let crashes = payload.crashDiagnostics else { continue }
            for crash in crashes {
                let version = crash.applicationVersion
                let signal = crash.signal?.intValue ?? -1
                let excType = crash.exceptionType?.intValue ?? -1
                let excCode = crash.exceptionCode?.intValue ?? -1
                CaptureLog.shared.logSync(
                    .error,
                    category: .crash,
                    "MetricKit crash diagnostic appVersion=\(version) signal=\(signal) exceptionType=\(excType) exceptionCode=\(excCode)"
                )
            }
        }
    }
}
#endif

/// Shared diagnostics logger for the iPhone capture app.
enum CaptureLog {
    static let shared = CaptureLogStore()

    static func info(_ category: CaptureLogCategory, _ message: String) {
        shared.log(.info, category: category, message)
    }

    static func warning(_ category: CaptureLogCategory, _ message: String) {
        shared.log(.warning, category: category, message)
    }

    static func error(_ category: CaptureLogCategory, _ message: String) {
        shared.log(.error, category: category, message)
    }
}
