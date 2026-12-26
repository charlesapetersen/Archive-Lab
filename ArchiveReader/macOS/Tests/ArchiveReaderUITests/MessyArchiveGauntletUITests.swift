import CryptoKit
import Darwin
import XCTest

/// W50.beta5-h-messy-gauntlet — Hostile & messy real-world historian archive gauntlet in real Archive Reader.
///
/// Runs only when the scratch messy-archive fixture built by `ops/verify/build-messy-gauntlet.py`
/// is staged at `/Volumes/My Shared Files/rehearsal/w50-beta5-messy-gauntlet/archive` (or
/// `AR_MESSY_GAUNTLET_SRC`). Skips cleanly outside that lane.
@MainActor
final class MessyArchiveGauntletUITests: XCTestCase {

    static var stagedSourcePath: String {
        if let override = ProcessInfo.processInfo.environment["AR_MESSY_GAUNTLET_SRC"], !override.isEmpty {
            return override
        }
        return "/Volumes/My Shared Files/rehearsal/w50-beta5-messy-gauntlet/archive"
    }

    private var app: XCUIApplication!
    private var guestWorkDir: URL?
    private var guestArchiveDir: URL?

    override func setUp() async throws {
        try XCTSkipUnless(
            FileManager.default.fileExists(atPath: Self.stagedSourcePath),
            "Messy archive gauntlet runs only when staged at \(Self.stagedSourcePath)"
        )
        continueAfterFailure = false
    }

    override func tearDown() async throws {
        if let app, app.state == .runningForeground {
            app.typeKey("q", modifierFlags: .command)
            let exited = waitUntil(timeout: 15) { app.state == .notRunning }
            if !exited { app.terminate() }
        }
        if let work = guestWorkDir {
            unlockRecursively(work)
            try? FileManager.default.removeItem(at: work)
        }
        guestWorkDir = nil
        guestArchiveDir = nil
    }

    func testMessyHistorianArchiveGauntlet() throws {
        let fm = FileManager.default
        let workDir = URL(fileURLWithPath: FixtureUITestCase.canonicalFixturePath, isDirectory: true)
            .appendingPathComponent("MessyGauntlet-\(UUID().uuidString)", isDirectory: true)
        let archiveDir = workDir.appendingPathComponent("archive", isDirectory: true)
        try fm.createDirectory(at: workDir, withIntermediateDirectories: true)
        guestWorkDir = workDir
        guestArchiveDir = archiveDir

        try fm.copyItem(at: URL(fileURLWithPath: Self.stagedSourcePath), to: archiveDir)

        // Compute SHA-256 baseline of every untouched file BEFORE locking 08-ReadOnly-Folder
        let baseline = try computeUntouchedHashes(in: archiveDir)
        XCTAssertEqual(baseline.count, 26, "Expected exactly 26 untouched files in messy fixture (including .icloud stubs)")

        // Enforce 0555 read-only directory & 0444 PDF inside the guest copy
        let roDir = archiveDir.appendingPathComponent("08-ReadOnly-Folder", isDirectory: true)
        let roFile = roDir.appendingPathComponent("readonly-letter-1919.pdf")
        XCTAssertTrue(fm.fileExists(atPath: roFile.path))
        XCTAssertEqual(chmod(roFile.path, 0o444), 0, "chmod 0444 on readonly PDF failed")
        XCTAssertEqual(chmod(roDir.path, 0o555), 0, "chmod 0555 on readonly folder failed")

        let indexPath = workDir.appendingPathComponent("gauntlet-content-index.sqlite3").path
        app = .archiveUITestApp()
        app.launchArguments += [
            "-ARUITestRootPath", archiveDir.path,
            "-ARUITestCatalogue", "YES",
            "-ARUITestContentIndexPath", indexPath,
        ]
        app.launch()
        app.activate()

        let mainWindow = app.windows["Archive Reader"]
        XCTAssertTrue(mainWindow.waitForExistence(timeout: 15), "Archive Reader main window should appear")
        let table = app.tables["ar.table"]
        XCTAssertTrue(table.waitForExistence(timeout: 15), "Archive Reader file table should appear")

        // Wait for all 24 PDFs (must NOT include the two .pdf-named folders or .icloud placeholders)
        XCTAssertTrue(waitUntil(timeout: 45) { table.tableRows.count >= 24 },
                      "Expected 24 PDF rows in messy archive, got \(table.tableRows.count)")
        XCTAssertEqual(table.tableRows.count, 24,
                       "Expected exactly 24 PDFs (no .pdf-named folder or .icloud placeholder false positives)")
        saveScreenshot("messy-reader-list")

        // Probe hostile & messy documents by name filter, opening each in a document window
        let probes: [(query: String, label: String, expectedText: String?)] = [
            ("١٩٢٣", "messy-reader-rtl", nil),
            ("long-320-pages", "messy-reader-320p", "page 1 of 320"),
            ("mixed-orientation-mediabox", "messy-reader-mixed-geom", "page 1 of 6"),
            ("user-password-locked", "messy-reader-encrypted", "password-protected"),
            ("zero-byte", "messy-reader-zero-byte", "Could not open"),
            ("broken-xref", "messy-reader-broken-xref", "Could not open"),
            ("readonly-letter-1919", "messy-reader-readonly", nil),
            ("inside-pdf-named-folder", "messy-reader-inside-pdf-folder", nil),
            ("LongName", "messy-reader-longname", nil),
        ]

        let filterField = app.textFields["ar.filter.name"]
        XCTAssertTrue(filterField.waitForExistence(timeout: 10), "Name filter field should exist")

        for probe in probes {
            filterField.click()
            filterField.typeKey("a", modifierFlags: .command)
            filterField.typeKey(.delete, modifierFlags: [])
            filterField.typeText(probe.query)

            XCTAssertTrue(waitUntil(timeout: 10) { table.tableRows.count == 1 },
                          "Filter '\(probe.query)' should isolate 1 row, got \(table.tableRows.count)")
            let row = table.tableRows.element(boundBy: 0)
            row.coordinate(withNormalizedOffset: CGVector(dx: 0.35, dy: 0.5)).click()
            RunLoop.current.run(until: Date().addingTimeInterval(0.3))

            // Open document window via Cmd+O and assert a document window actually opened
            app.typeKey("o", modifierFlags: .command)
            XCTAssertTrue(waitUntil(timeout: 10) { self.app.windows.count >= 2 },
                          "Document window should open for \(probe.label)")
            XCTAssertEqual(app.state, .runningForeground, "Reader must not crash on \(probe.label)")
            if let expectedText = probe.expectedText {
                let pred = NSPredicate(format: "value CONTAINS[c] %@ OR label CONTAINS[c] %@", expectedText, expectedText)
                XCTAssertTrue(
                    waitUntil(timeout: 8) {
                        self.app.staticTexts.matching(pred).count > 0
                    },
                    "Expected '\(expectedText)' in document window for \(probe.label)"
                )
            }
            saveScreenshot(probe.label)

            // Close document window and assert it closes
            app.typeKey("w", modifierFlags: .command)
            XCTAssertTrue(waitUntil(timeout: 8) { self.app.windows.count == 1 },
                          "Document window should close for \(probe.label)")
        }

        // Clear filter
        filterField.click()
        filterField.typeKey("a", modifierFlags: .command)
        filterField.typeKey(.delete, modifierFlags: [])
        XCTAssertTrue(waitUntil(timeout: 10) { table.tableRows.count == 24 },
                      "Clearing filter should restore 24 rows, got \(table.tableRows.count)")

        // Concurrent external file edits & renames while Archive Reader is running
        let concDir = archiveDir.appendingPathComponent("09-Concurrent-Targets", isDirectory: true)
        let mutableURL = concDir.appendingPathComponent("mutable-target.pdf")
        let controlURL = concDir.appendingPathComponent("untouched-control.pdf")
        let renamedURL = concDir.appendingPathComponent("mutable-target-renamed.pdf")
        let newExternalURL = concDir.appendingPathComponent("external-arrival.pdf")

        // 1. Overwrite mutable-target.pdf with fresh bytes while Reader is live
        let controlData = try Data(contentsOf: controlURL)
        try controlData.write(to: mutableURL, options: .atomic)
        RunLoop.current.run(until: Date().addingTimeInterval(0.6))

        // 2. Rename mutable-target.pdf -> mutable-target-renamed.pdf while Reader is live
        try fm.moveItem(at: mutableURL, to: renamedURL)
        // 3. Drop a brand-new PDF into the watched tree while Reader is live
        try controlData.write(to: newExternalURL, options: .atomic)
        RunLoop.current.run(until: Date().addingTimeInterval(1.5))

        // Confirm Reader stays live, refreshes to 25 rows, reflects renamed & new files, and retires old name
        XCTAssertEqual(app.state, .runningForeground, "Reader must survive concurrent external edits/renames")
        XCTAssertTrue(mainWindow.exists && table.exists, "Main window and table must stay intact")
        XCTAssertTrue(waitUntil(timeout: 20) { table.tableRows.count == 25 },
                      "Expected table to refresh to 25 rows after rename + new arrival, got \(table.tableRows.count)")

        filterField.click()
        filterField.typeText("mutable-target-renamed")
        XCTAssertTrue(waitUntil(timeout: 10) { table.tableRows.count == 1 },
                      "Renamed file mutable-target-renamed.pdf should appear in Reader")

        filterField.click()
        filterField.typeKey("a", modifierFlags: .command)
        filterField.typeKey(.delete, modifierFlags: [])
        filterField.typeText("external-arrival")
        XCTAssertTrue(waitUntil(timeout: 10) { table.tableRows.count == 1 },
                      "Newly arrived external-arrival.pdf should appear in Reader")

        filterField.click()
        filterField.typeKey("a", modifierFlags: .command)
        filterField.typeKey(.delete, modifierFlags: [])
        filterField.typeText("mutable-target.pdf")
        XCTAssertTrue(waitUntil(timeout: 10) { table.tableRows.count == 0 },
                      "Old filename mutable-target.pdf should no longer appear after external rename")
        saveScreenshot("messy-reader-after-concurrent")

        // Clean quit
        app.typeKey("q", modifierFlags: .command)
        XCTAssertTrue(waitUntil(timeout: 15) { self.app.state == .notRunning },
                      "Archive Reader should quit cleanly without hanging")

        // Verify 100% SHA-256 preservation and exact untouched file set (no stray app-written files)
        let after = try computeUntouchedHashes(in: archiveDir)
        XCTAssertEqual(Set(after.keys), Set(baseline.keys), "Untouched file set changed (unexpected added or missing files)")
        for (rel, want) in baseline {
            XCTAssertEqual(after[rel], want, "Untouched file mutated or missing: \(rel)")
        }
        NSLog("[messy-gauntlet] Reader verified %d/%d untouched files SHA-256 identical", baseline.count, baseline.count)
    }

    private func computeUntouchedHashes(in root: URL) throws -> [String: String] {
        var result: [String: String] = [:]
        let fm = FileManager.default
        guard let e = fm.enumerator(at: root, includingPropertiesForKeys: [.isRegularFileKey]) else {
            return result
        }
        let basePath = root.standardizedFileURL.path + "/"
        while let url = e.nextObject() as? URL {
            let vals = try url.resourceValues(forKeys: [.isRegularFileKey])
            guard vals.isRegularFile == true else { continue }
            let rel = url.standardizedFileURL.path.replacingOccurrences(of: basePath, with: "")
            if rel == ".archive-suite-root.json"
                || rel == "09-Concurrent-Targets/mutable-target.pdf"
                || rel == "09-Concurrent-Targets/mutable-target-renamed.pdf"
                || rel == "09-Concurrent-Targets/external-arrival.pdf" {
                continue
            }
            let data = try Data(contentsOf: url)
            let digest = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
            result[rel] = digest
        }
        return result
    }

    private func unlockRecursively(_ root: URL) {
        let fm = FileManager.default
        _ = chmod(root.path, 0o755)
        if let e = fm.enumerator(at: root, includingPropertiesForKeys: [.isDirectoryKey]) {
            while let url = e.nextObject() as? URL {
                let isDir = (try? url.resourceValues(forKeys: [.isDirectoryKey]).isDirectory) ?? false
                _ = chmod(url.path, isDir ? 0o755 : 0o644)
            }
        }
    }

    private func waitUntil(timeout: TimeInterval, _ predicate: () -> Bool) -> Bool {
        let deadline = Date().addingTimeInterval(timeout)
        while Date() < deadline {
            if predicate() { return true }
            RunLoop.current.run(until: Date().addingTimeInterval(0.15))
        }
        return predicate()
    }

    private func saveScreenshot(_ name: String) {
        let shot = XCUIScreen.main.screenshot()
        let attachment = XCTAttachment(screenshot: shot)
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
        if let dir = ProcessInfo.processInfo.environment["AR_SCREENSHOT_DIR"], !dir.isEmpty {
            let out = URL(fileURLWithPath: dir).appendingPathComponent("\(name).png")
            try? shot.pngRepresentation.write(to: out)
        }
    }
}
