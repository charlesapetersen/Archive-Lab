package com.archiveprocessor.capture.data

import android.content.ContentProvider
import android.content.ContentValues
import android.content.pm.ProviderInfo
import android.database.Cursor
import android.net.Uri
import android.os.Bundle
import android.os.Looper
import android.os.ParcelFileDescriptor
import android.provider.DocumentsContract
import androidx.lifecycle.viewModelScope
import com.archiveprocessor.capture.capture.CaptureViewModel
import kotlinx.coroutines.cancel
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.shadows.ShadowContentResolver
import java.io.File
import java.io.FileNotFoundException
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.TimeUnit

/** S-466 — "Export logs" may be pointed at a file that already exists. It must replace the whole file, on
 *  providers where plain "w" does not truncate too, and a failed export must never delete the chosen file. */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [29])
class LogExportDocumentTest {
    @get:Rule val tmp = TemporaryFolder()

    private val app = RuntimeEnvironment.getApplication()
    private val main = shadowOf(Looper.getMainLooper())
    private val uri = DocumentsContract.buildDocumentUri(AUTHORITY, "log")
    private lateinit var vm: CaptureViewModel
    private lateinit var document: File

    @Before fun setUp() {
        vm = CaptureViewModel(app)
        document = tmp.newFile("existing.log").apply { writeText(OLD_LINE.repeat(5_000)) }
    }

    @After fun tearDown() {
        vm.viewModelScope.cancel()
    }

    private enum class Behavior { WRITABLE, OPEN_FAILS, WRITE_FAILS }

    /** A document provider that truncates only when the mode asks for it. */
    private class FakeDocumentProvider(private val file: File, private val behavior: Behavior) : ContentProvider() {
        val modes = CopyOnWriteArrayList<String>()
        val calls = CopyOnWriteArrayList<String>()

        override fun onCreate() = true

        override fun openFile(uri: Uri, mode: String): ParcelFileDescriptor {
            modes += mode
            return when (behavior) {
                Behavior.OPEN_FAILS -> throw FileNotFoundException("simulated open failure")
                // Writing to a read-only descriptor fails after the open succeeded.
                Behavior.WRITE_FAILS -> ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY)
                Behavior.WRITABLE -> {
                    val truncate = if ('t' in mode) ParcelFileDescriptor.MODE_TRUNCATE else 0
                    ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_WRITE_ONLY or truncate)
                }
            }
        }

        override fun call(method: String, arg: String?, extras: Bundle?): Bundle {
            calls += method
            return Bundle()
        }

        override fun insert(uri: Uri, values: ContentValues?): Uri? = null
        override fun update(uri: Uri, values: ContentValues?, selection: String?, selectionArgs: Array<out String>?) = 0
        override fun delete(uri: Uri, selection: String?, selectionArgs: Array<out String>?): Int {
            calls += "delete"
            return 0
        }
        override fun query(uri: Uri, projection: Array<out String>?, selection: String?,
                           selectionArgs: Array<out String>?, sortOrder: String?): Cursor? = null
        override fun getType(uri: Uri) = "text/plain"
    }

    private fun export(behavior: Behavior): Triple<FakeDocumentProvider, Boolean, String> {
        val provider = FakeDocumentProvider(document, behavior)
        provider.attachInfo(app, ProviderInfo().apply { authority = AUTHORITY; exported = true })
        ShadowContentResolver.registerProviderInternal(AUTHORITY, provider)
        var result: Pair<Boolean, String>? = null
        vm.exportLogsTo(uri) { ok, msg -> result = ok to msg }
        val deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(10)
        while (result == null && System.nanoTime() < deadline) {
            main.idle()
            Thread.sleep(10)
        }
        val (ok, msg) = result ?: error("Timed out waiting for the export")
        return Triple(provider, ok, msg)
    }

    @Test fun exportReplacesTheWholeOfALongerExistingFile() {
        val (provider, ok, msg) = export(Behavior.WRITABLE)

        assertTrue(msg, ok)
        assertEquals(listOf("wt"), provider.modes.toList())
        val written = document.readText()
        assertTrue(written.startsWith("=== Archive Capture Diagnostics Log ==="))
        assertFalse("bytes of the old file must not survive", written.contains(OLD_LINE.trim()))
    }

    @Test fun failedOpenKeepsTheChosenFile() {
        val before = document.readText()
        val (provider, ok, msg) = export(Behavior.OPEN_FAILS)

        assertFalse(ok)
        assertEquals(1, provider.modes.size)
        assertEquals("the chosen file must not be deleted", emptyList<String>(), provider.calls.toList())
        assertEquals(before, document.readText())
        assertEquals("Could not export logs (FileNotFoundException). The chosen file may be empty or incomplete.", msg)
    }

    @Test fun failedWriteDoesNotDeleteTheChosenFile() {
        val (provider, ok, msg) = export(Behavior.WRITE_FAILS)

        assertFalse(ok)
        assertEquals(1, provider.modes.size)
        assertEquals("the chosen file must not be deleted", emptyList<String>(), provider.calls.toList())
        assertTrue(msg, msg.endsWith("The chosen file may be empty or incomplete."))
        assertEquals(msg, vm.statusMessage)
    }

    private companion object {
        const val AUTHORITY = "com.archiveprocessor.test.documents"
        const val OLD_LINE = "old file contents\n"
    }
}
