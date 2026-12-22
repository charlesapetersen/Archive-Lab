package com.archiveprocessor.capture.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.ByteArrayOutputStream
import java.io.File
import java.time.Instant

/**
 * W52.capture-log-export — verifies Android diagnostics log persistence, UTF-8 byte bounding,
 * redaction, allowlisted crash capture, and export formatting (no photographs, document text, or credentials).
 */
class CaptureDiagnosticsTest {

    @get:Rule
    val tempDir = TemporaryFolder()

    @Test
    fun `sanitizer strips credentials, JSON secrets, emails, image data URIs, long blobs and newlines`() {
        val raw = "Authorization: Bearer secretTok123 {\"token\":\"short-secret\"} {\"secret\":\"esc\\\"tail-secret\"} token=mySecret relay=r999 user@example.com " +
            "data:image/jpeg;base64,/9j/4AAQSkZJRg== " + "A".repeat(80) + "\nnext line"
        val clean = CaptureLogSanitizer.sanitize(raw)
        assertFalse("bearer redacted: $clean", clean.contains("secretTok123"))
        assertFalse("JSON token redacted: $clean", clean.contains("short-secret"))
        assertFalse("escaped JSON secret redacted: $clean", clean.contains("tail-secret"))
        assertFalse("token= redacted: $clean", clean.contains("mySecret"))
        assertFalse("relay= redacted: $clean", clean.contains("r999"))
        assertFalse("email redacted: $clean", clean.contains("user@example.com"))
        assertFalse("data URI redacted: $clean", clean.contains("/9j/4AAQ"))
        assertFalse("long base64 blob redacted: $clean", clean.contains("A".repeat(64)))
        assertFalse("newlines collapsed: $clean", clean.contains('\n'))
        assertTrue("bearer placeholder: $clean", clean.contains("Bearer [REDACTED]"))
        assertTrue("JSON placeholder: $clean", clean.contains("\"token\":\"[REDACTED]\""))
        assertTrue("email placeholder: $clean", clean.contains("[REDACTED-EMAIL]"))
        assertTrue("image placeholder: $clean", clean.contains("[REDACTED-IMAGE]"))
        assertTrue("blob placeholder: $clean", clean.contains("[REDACTED-DATA]"))
    }

    @Test
    fun `ring store persists across instances, bounds entries, and records allowlisted crash fields only`() {
        val dir = tempDir.newFolder("diag")
        val store = CaptureLogStore(dir, maxEntries = 5, maxBytes = 4096)
        for (i in 1..7) {
            store.log(CaptureLogLevel.INFO, CaptureLogCategory.TRANSPORT, "upload $i token=secret$i")
        }
        store.entries() // flush async writer before synchronous crash write
        store.recordUncaughtException(
            threadName = "custom-worker-/Users/alice/secret.pdf",
            throwable = IllegalStateException("private exception text /Users/secret/doc.pdf"),
            timestamp = Instant.parse("2026-12-21T12:00:00Z"),
        )

        val reloaded = CaptureLogStore(dir, maxEntries = 5, maxBytes = 4096)
        val entries = reloaded.entries()
        assertEquals(5, entries.size)
        assertTrue("oldest entries trimmed: ${entries.first()}", entries.first().contains("upload 4"))
        assertTrue("crash recorded: ${entries.last()}", entries.last().contains("[ERROR] [Crash]"))
        assertTrue("thread role allowlisted: ${entries.last()}", entries.last().contains("thread=worker"))
        assertFalse("arbitrary thread name omitted: ${entries.last()}", entries.last().contains("alice"))
        assertTrue("crash class recorded: ${entries.last()}", entries.last().contains("IllegalStateException"))
        assertFalse("raw exception message omitted: ${entries.last()}", entries.last().contains("private exception text"))
        assertFalse("raw file path omitted: ${entries.last()}", entries.last().contains("/Users/secret"))
        assertTrue("no secret persisted", entries.none { it.contains("secret") })
    }

    @Test
    fun `multibyte UTF-8 oversized single entry stays within byte cap`() {
        val dir = tempDir.newFolder("tight")
        val store = CaptureLogStore(dir, maxEntries = 10, maxBytes = 256)
        store.log(CaptureLogLevel.INFO, CaptureLogCategory.CAPTURE, "漢".repeat(200))
        store.entries()
        val bytes = File(dir, "capture-diagnostics.log").readBytes()
        assertTrue("bounded to byte cap (got ${bytes.size})", bytes.size <= 256)
        assertTrue("ends with newline", bytes.last() == '\n'.code.toByte())
    }

    @Test
    fun `malformed UTF-8 log file is treated as unreadable and preserved on disk`() {
        val dir = tempDir.newFolder("bad-utf8")
        val logFile = File(dir, "capture-diagnostics.log")
        val invalid = byteArrayOf(0xFF.toByte(), 0xFE.toByte(), 0xFD.toByte())
        logFile.writeBytes(invalid)

        val store = CaptureLogStore(dir)
        store.log(CaptureLogLevel.INFO, CaptureLogCategory.CAPTURE, "after unreadable")
        val exported = store.collectRecentLogs()
        assertTrue("invalid file preserved", logFile.readBytes().contentEquals(invalid))
        assertTrue("export notes unreadable file", exported.contains("could not be read"))
        assertTrue("pending entry exported", exported.contains("after unreadable"))
    }

    @Test
    fun `export file name and header format match Mac and iOS conventions`() {
        val fixed = Instant.parse("2026-12-21T18:30:00Z")
        assertEquals("archive-capture-android-diagnostics-2026-12-21.log", CaptureDiagnosticsInfo.exportFileName(fixed))

        val dir = tempDir.newFolder("export")
        val store = CaptureLogStore(dir)
        store.log(CaptureLogLevel.WARN, CaptureLogCategory.TRANSPORT, "wifi /photo failed group=g12345678 seq=3 (HTTP 503)", fixed)

        val info = CaptureDiagnosticsInfo(
            appName = "Archive Capture",
            applicationId = "com.archivelabapp.capture",
            versionName = "1.0.0",
            versionCode = 1,
            androidRelease = "15",
            apiLevel = 35,
            deviceModel = "Google Pixel 9",
        )
        val out = ByteArrayOutputStream()
        store.writeExportTo(out, info = info, now = fixed)
        val text = out.toString(Charsets.UTF_8.name())
        assertTrue(text.contains("=== Archive Capture Diagnostics Log ==="))
        assertTrue(text.contains("App: Archive Capture (com.archivelabapp.capture)"))
        assertTrue(text.contains("Version: 1.0.0 (1)"))
        assertTrue(text.contains("Android: 15 (API 35)"))
        assertTrue(text.contains("Device: Google Pixel 9"))
        assertTrue(text.contains("Exported: 2026-12-21T18:30:00Z"))
        assertTrue(text.contains("No photographs, document text, or credentials are included."))
        assertTrue(text.contains("[WARN] [Transport] wifi /photo failed group=g12345678 seq=3 (HTTP 503)"))
    }
}
