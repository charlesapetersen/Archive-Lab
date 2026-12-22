package com.archiveprocessor.capture.data

import android.content.Context
import android.os.Build
import com.archiveprocessor.capture.BuildConfig
import java.io.File
import java.io.OutputStream
import java.nio.ByteBuffer
import java.nio.charset.CodingErrorAction
import java.nio.file.AtomicMoveNotSupportedException
import java.nio.file.Files
import java.nio.file.StandardCopyOption
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Non-PII build and device summary attached to exported Android diagnostics logs (W52.capture-log-export).
 * Matches the Mac apps' `AppDiagnosticsInfo` and iPhone's `CaptureDiagnosticsInfo` header format.
 */
data class CaptureDiagnosticsInfo(
    val appName: String,
    val applicationId: String,
    val versionName: String,
    val versionCode: Int,
    val androidRelease: String,
    val apiLevel: Int,
    val deviceModel: String,
) {
    /** Plain-text summary for the exported log header (no tokens, emails, file paths, or corpus text). */
    val summaryText: String
        get() = buildString {
            appendLine("App: $appName ($applicationId)")
            appendLine("Version: $versionName ($versionCode)")
            appendLine("Android: $androidRelease (API $apiLevel)")
            append("Device: $deviceModel")
        }

    companion object {
        private val FILE_DATE: DateTimeFormatter =
            DateTimeFormatter.ofPattern("yyyy-MM-dd").withZone(ZoneOffset.UTC)

        fun current(): CaptureDiagnosticsInfo {
            val manufacturer = (Build.MANUFACTURER ?: "").trim()
            val model = (Build.MODEL ?: "Android").trim()
            val device = when {
                manufacturer.isEmpty() -> model.ifEmpty { "Android" }
                model.startsWith(manufacturer, ignoreCase = true) -> model
                else -> "$manufacturer $model"
            }
            return CaptureDiagnosticsInfo(
                appName = "Archive Capture",
                applicationId = BuildConfig.APPLICATION_ID,
                versionName = BuildConfig.VERSION_NAME,
                versionCode = BuildConfig.VERSION_CODE,
                androidRelease = Build.VERSION.RELEASE ?: "unknown",
                apiLevel = Build.VERSION.SDK_INT,
                deviceModel = device,
            )
        }

        fun exportFileName(now: Instant = Instant.now()): String =
            "archive-capture-android-diagnostics-${FILE_DATE.format(now)}.log"
    }
}

enum class CaptureLogCategory(val label: String) {
    CAPTURE("Capture"),
    TRANSPORT("Transport"),
    PAIRING("Pairing"),
    SESSION("Session"),
    CRASH("Crash"),
    DIAGNOSTICS("Diagnostics"),
}

enum class CaptureLogLevel(val label: String) {
    INFO("INFO"),
    WARN("WARN"),
    ERROR("ERROR"),
}

/**
 * Defense-in-depth sanitizer: strips accidental credentials (including JSON key-value pairs),
 * emails, and image/base64 payloads before any line is persisted or exported.
 */
object CaptureLogSanitizer {
    private val BEARER = Regex("""(?i)\bBearer\s+[A-Za-z0-9._~+/=-]+""")
    private val JSON_SECRET = Regex("""(?i)"(token|relay|relayToken|access_token|refresh_token|authorization|secret)"\s*:\s*"(?:\\.|[^"\\])*"""")
    private val KV_SECRET = Regex("""(?i)\b(token|relay|relayToken|access_token|refresh_token|secret)\s*([=:])\s*[^\s,;"'&}]+""")
    private val EMAIL = Regex("""[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}""")
    private val DATA_URI = Regex("""(?i)data:image/[a-z0-9.+-]+;base64,[A-Za-z0-9+/=]+""")
    private val LONG_BLOB = Regex("""[A-Za-z0-9+/=_-]{64,}""")

    fun sanitize(raw: String): String {
        var s = raw
            .replace("\r\n", " ")
            .replace("\n", " ")
            .replace("\r", " ")
        s = DATA_URI.replace(s, "[REDACTED-IMAGE]")
        s = BEARER.replace(s, "Bearer [REDACTED]")
        s = JSON_SECRET.replace(s) { m -> "\"${m.groupValues[1]}\":\"[REDACTED]\"" }
        s = KV_SECRET.replace(s) { m -> "${m.groupValues[1]}${m.groupValues[2]}[REDACTED]" }
        s = EMAIL.replace(s, "[REDACTED-EMAIL]")
        s = LONG_BLOB.replace(s, "[REDACTED-DATA]")
        return s.trim()
    }

    /** Truncates [text] to at most [maxUtf8Bytes] without splitting a multibyte UTF-8 code point. */
    fun truncateUtf8(text: String, maxUtf8Bytes: Int): String {
        if (maxUtf8Bytes <= 0) return ""
        if (text.toByteArray(Charsets.UTF_8).size <= maxUtf8Bytes) return text
        val sb = StringBuilder()
        var used = 0
        var i = 0
        while (i < text.length) {
            val cp = text.codePointAt(i)
            val charCount = Character.charCount(cp)
            val byteLen = when {
                cp <= 0x7F -> 1
                cp <= 0x7FF -> 2
                cp <= 0xFFFF -> 3
                else -> 4
            }
            if (used + byteLen > maxUtf8Bytes) break
            sb.appendCodePoint(cp)
            used += byteLen
            i += charCount
        }
        return sb.toString()
    }
}

/**
 * Bounded persistent ring log for recent capture, transport, and crash diagnostics.
 * Routine writes run on a serialized background daemon thread so camera/UI threads never block on disk I/O;
 * crash recording writes synchronously on the crashing thread as a best-effort path before process exit.
 */
class CaptureLogStore(
    private val directory: File,
    fileName: String = "capture-diagnostics.log",
    maxEntries: Int = DEFAULT_MAX_ENTRIES,
    maxBytes: Int = DEFAULT_MAX_BYTES,
) {
    private sealed interface DiskRead {
        data object Missing : DiskRead
        data class Loaded(val lines: List<String>) : DiskRead
        data object Unreadable : DiskRead
    }

    private val lock = Any()
    private val logFile = File(directory, fileName)
    private val entryCap = maxEntries.coerceAtLeast(1)
    private val byteCap = maxBytes.coerceAtLeast(256)
    private val pendingLines = mutableListOf<String>()
    private val writer: ExecutorService = Executors.newSingleThreadExecutor { runnable ->
        Thread(runnable, "archive-capture-diagnostics").apply { isDaemon = true }
    }

    fun log(
        level: CaptureLogLevel,
        category: CaptureLogCategory,
        message: String,
        timestamp: Instant = Instant.now(),
    ) {
        val clean = CaptureLogSanitizer.sanitize(message)
        if (clean.isEmpty()) return
        val line = "[${DateTimeFormatter.ISO_INSTANT.format(timestamp)}] [${level.label}] [${category.label}] $clean"
        runCatching {
            writer.execute {
                synchronized(lock) {
                    appendLocked(line)
                }
            }
        }
    }

    /**
     * Records an allowlisted uncaught crash summary (main/worker thread role, exception class, top stack frames —
     * never raw exception messages or arbitrary thread names) synchronously before process exit.
     */
    fun recordUncaughtException(
        threadName: String,
        throwable: Throwable,
        timestamp: Instant = Instant.now(),
    ) {
        val threadRole = if (threadName == "main") "main" else "worker"
        val type = throwable.javaClass.name
        val frames = throwable.stackTrace.take(8).joinToString(" <- ") { frame ->
            "${frame.className}.${frame.methodName}(${frame.fileName ?: "?"}:${frame.lineNumber})"
        }
        val summary = "uncaught exception on thread=$threadRole type=$type" +
            if (frames.isNotEmpty()) " | at $frames" else ""
        val line = "[${DateTimeFormatter.ISO_INSTANT.format(timestamp)}] [${CaptureLogLevel.ERROR.label}] [${CaptureLogCategory.CRASH.label}] $summary"
        synchronized(lock) {
            appendLocked(line)
        }
    }

    /** Waits for queued background writes to complete before reading or exporting. */
    private fun flush() {
        runCatching { writer.submit {}.get() }
    }

    fun entries(): List<String> {
        flush()
        return synchronized(lock) {
            when (val r = readDiskLocked()) {
                is DiskRead.Loaded -> (r.lines + pendingLines).takeLast(entryCap)
                DiskRead.Missing, DiskRead.Unreadable -> pendingLines.toList()
            }
        }
    }

    /**
     * Formats the full diagnostics export matching Mac's Help ▸ Export Logs and iOS's CaptureDiagnostics.
     * Contains only allowlisted capture, transport, and crash events — never photographs, document text, or credentials.
     */
    fun collectRecentLogs(
        info: CaptureDiagnosticsInfo = CaptureDiagnosticsInfo.current(),
        maxEntries: Int = DEFAULT_MAX_ENTRIES,
        now: Instant = Instant.now(),
    ): String {
        flush()
        val lines = mutableListOf(
            "=== Archive Capture Diagnostics Log ===",
            info.summaryText,
            "Exported: ${DateTimeFormatter.ISO_INSTANT.format(now)}",
            "Privacy: Contains recent capture, transport, and crash diagnostics only. No photographs, document text, or credentials are included.",
            ""
        )
        val (recorded, diskUnreadable) = synchronized(lock) {
            when (val r = readDiskLocked()) {
                is DiskRead.Loaded -> (r.lines + pendingLines) to false
                DiskRead.Missing -> pendingLines.toList() to false
                DiskRead.Unreadable -> pendingLines.toList() to true
            }
        }
        if (diskUnreadable) {
            lines.add("(Previous diagnostics log file on disk could not be read; showing current-session entries only.)")
        }
        var output = recorded
        if (output.size > maxEntries) {
            lines.add("… (${output.size - maxEntries} earlier entries omitted) …")
            output = output.takeLast(maxEntries)
        }
        if (output.isEmpty()) {
            lines.add("(No capture or transport log entries recorded yet.)")
        } else {
            lines.addAll(output)
        }
        return lines.joinToString("\n") + "\n"
    }

    fun writeExportTo(
        outputStream: OutputStream,
        info: CaptureDiagnosticsInfo = CaptureDiagnosticsInfo.current(),
        now: Instant = Instant.now(),
    ) {
        val bytes = collectRecentLogs(info = info, now = now).toByteArray(Charsets.UTF_8)
        outputStream.write(bytes)
        outputStream.flush()
    }

    private fun readDiskLocked(): DiskRead {
        if (!logFile.exists()) return DiskRead.Missing
        if (!logFile.isFile) return DiskRead.Unreadable
        return try {
            val bytes = Files.readAllBytes(logFile.toPath())
            val decoder = Charsets.UTF_8.newDecoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT)
            val text = decoder.decode(ByteBuffer.wrap(bytes)).toString()
            DiskRead.Loaded(text.split('\n').filter { it.isNotEmpty() })
        } catch (_: Exception) {
            DiskRead.Unreadable
        }
    }

    private fun appendLocked(line: String) {
        val lines = when (val r = readDiskLocked()) {
            is DiskRead.Loaded -> (r.lines + pendingLines).toMutableList()
            DiskRead.Missing -> pendingLines.toMutableList()
            DiskRead.Unreadable -> {
                // Preserve unreadable file on disk rather than clobbering history; buffer in memory.
                pendingLines.add(line)
                while (pendingLines.size > entryCap) pendingLines.removeAt(0)
                return
            }
        }
        lines.add(line)
        while (lines.size > entryCap) {
            lines.removeAt(0)
        }
        var data = (lines.joinToString("\n") + "\n").toByteArray(Charsets.UTF_8)
        while (data.size > byteCap && lines.size > 1) {
            val drop = (lines.size / 4).coerceAtLeast(1).coerceAtMost(lines.size - 1)
            repeat(drop) { lines.removeAt(0) }
            data = (lines.joinToString("\n") + "\n").toByteArray(Charsets.UTF_8)
        }
        if (data.size > byteCap && lines.isNotEmpty()) {
            val truncated = CaptureLogSanitizer.truncateUtf8(lines.last(), (byteCap - 1).coerceAtLeast(1)) + "\n"
            data = truncated.toByteArray(Charsets.UTF_8)
        }
        val moved = try {
            if (!directory.exists()) directory.mkdirs()
            val tmp = File(directory, "${logFile.name}.tmp")
            tmp.writeBytes(data)
            try {
                Files.move(tmp.toPath(), logFile.toPath(), StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE)
                true
            } catch (_: AtomicMoveNotSupportedException) {
                Files.move(tmp.toPath(), logFile.toPath(), StandardCopyOption.REPLACE_EXISTING)
                true
            } catch (_: Exception) {
                runCatching { tmp.delete() }
                false
            }
        } catch (_: Exception) {
            false
        }
        if (moved) {
            pendingLines.clear()
        } else {
            // Preserve existing logFile on disk and retain unsaved entries for future exports/flushes.
            pendingLines.add(line)
            while (pendingLines.size > entryCap) pendingLines.removeAt(0)
        }
    }

    companion object {
        const val DEFAULT_MAX_ENTRIES = 2000
        const val DEFAULT_MAX_BYTES = 256 * 1024
    }
}

/** Shared diagnostics logger and crash recorder for the Android capture app. */
object CaptureLog {
    @Volatile
    private var store: CaptureLogStore? = null
    private val crashHandlerInstalled = AtomicBoolean(false)

    fun init(context: Context) {
        val dir = File(context.applicationContext.filesDir, "diagnostics")
        if (store == null) {
            synchronized(this) {
                if (store == null) {
                    store = CaptureLogStore(dir)
                }
            }
        }
        installCrashHandlerOnce()
    }

    private fun installCrashHandlerOnce() {
        if (!crashHandlerInstalled.compareAndSet(false, true)) return
        val previous = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { thread, throwable ->
            runCatching {
                store?.recordUncaughtException(thread.name, throwable)
            }
            previous?.uncaughtException(thread, throwable)
        }
    }

    fun info(category: CaptureLogCategory, message: String) {
        store?.log(CaptureLogLevel.INFO, category, message)
    }

    fun warn(category: CaptureLogCategory, message: String) {
        store?.log(CaptureLogLevel.WARN, category, message)
    }

    fun error(category: CaptureLogCategory, message: String) {
        store?.log(CaptureLogLevel.ERROR, category, message)
    }

    fun collectRecentLogs(context: Context): String {
        init(context)
        return store?.collectRecentLogs() ?: ""
    }

    fun writeExportTo(context: Context, outputStream: OutputStream) {
        init(context)
        store?.writeExportTo(outputStream)
    }
}
