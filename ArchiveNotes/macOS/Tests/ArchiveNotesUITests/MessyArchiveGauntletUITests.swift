import CryptoKit
import Darwin
import XCTest

/// W50.beta5-h-messy-gauntlet — Hostile & messy real-world historian archive gauntlet in real Archive Notebook.
///
/// Runs only when the scratch messy-archive fixture built by `ops/verify/build-messy-gauntlet.py`
/// is staged at `/Volumes/My Shared Files/rehearsal/w50-beta5-messy-gauntlet/archive` (or
/// `AN_MESSY_GAUNTLET_SRC`). Skips cleanly outside that lane.
@MainActor
final class MessyArchiveGauntletUITests: XCTestCase {

    static var stagedSourcePath: String {
        if let override = ProcessInfo.processInfo.environment["AN_MESSY_GAUNTLET_SRC"], !override.isEmpty {
            return override
        }
        return "/Volumes/My Shared Files/rehearsal/w50-beta5-messy-gauntlet/archive"
    }

    private var app: XCUIApplication!
    private var guestWorkDir: URL?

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
    }

    func testMessyHistorianArchiveNotesGauntlet() throws {
        let fm = FileManager.default
        let workDir = URL(fileURLWithPath: NotesFixtureUITestCase.canonicalFixturePath, isDirectory: true)
            .appendingPathComponent("MessyGauntlet-\(UUID().uuidString)", isDirectory: true)
        let archiveDir = workDir.appendingPathComponent("archive", isDirectory: true)
        let storeDir = workDir.appendingPathComponent("MessyNotes.archivenotes", isDirectory: true)
        try fm.createDirectory(at: workDir, withIntermediateDirectories: true)
        guestWorkDir = workDir

        try fm.copyItem(at: URL(fileURLWithPath: Self.stagedSourcePath), to: archiveDir)
        let baseline = try computeUntouchedHashes(in: archiveDir)
        XCTAssertEqual(baseline.count, 26, "Expected exactly 26 untouched files in messy fixture")

        // Lock 08-ReadOnly-Folder to 0555 and its PDF to 0444
        let roDir = archiveDir.appendingPathComponent("08-ReadOnly-Folder", isDirectory: true)
        let roFile = roDir.appendingPathComponent("readonly-letter-1919.pdf")
        XCTAssertEqual(chmod(roFile.path, 0o444), 0)
        XCTAssertEqual(chmod(roDir.path, 0o555), 0)

        // Build scratch .archivenotes library referencing messy archive files
        let corpusGuid = "b5000000-5e55-4000-8000-000000000001"
        let notesGuid = UUID().uuidString.lowercased()
        let created = "2026-12-25T00:00:00Z"
        try fm.createDirectory(at: storeDir.appendingPathComponent("items"), withIntermediateDirectories: true)
        try fm.createDirectory(at: storeDir.appendingPathComponent("Templates"), withIntermediateDirectories: true)
        try "{\"guid\":\"\(notesGuid)\",\"name\":\"Messy Gauntlet Notes\",\"kind\":\"notes\",\"createdAt\":\"\(created)\"}\n"
            .write(to: storeDir.appendingPathComponent(".archive-suite-root.json"), atomically: true, encoding: .utf8)

        let idUnicode = "11111111-1111-4111-8111-111111111111"
        let idHostile = "22222222-2222-4222-8222-222222222222"
        let idConcurrent = "33333333-3333-4333-8333-333333333333"

        try writeNote(
            store: storeDir, id: idUnicode,
            filename: "وثيقة — Ελληνικά Café.md",
            title: "وثيقة — Ελληνικά Café",
            created: created,
            body: """
            # Multilingual Messy Note

            Citing Arabic RTL and 320-page register:
            [Arabic RTL Deed](archivereader://reveal?root=\(corpusGuid)&rel=01-Unicode-RTL%2F%D9%88%D8%AB%D9%8A%D9%82%D8%A9_%D8%AA%D8%A7%D8%B1%D9%8A%D8%AE%D9%8A%D8%A9_%D9%A1%D9%A9%D9%A2%D9%A3.pdf&page=1)
            [320-Page Register p.160](archivereader://reveal?root=\(corpusGuid)&rel=05-Large-And-Geometry%2Flong-320-pages.pdf&page=160)
            """
        )
        try writeNote(
            store: storeDir, id: idHostile,
            filename: "Hostile Targets Note.md",
            title: "Hostile Targets Note",
            created: created,
            body: """
            # Hostile PDF & Cloud Targets

            - [Encrypted PDF](archivereader://reveal?root=\(corpusGuid)&rel=03-Encrypted%2Fuser-password-locked.pdf&page=1)
            - [Corrupt 0-byte PDF](archivereader://reveal?root=\(corpusGuid)&rel=04-Corrupt%2Fzero-byte.pdf&page=1)
            - [Cloud Placeholder](archivereader://reveal?root=\(corpusGuid)&rel=07-Cloud-Placeholders%2F.evicted-archival-letter.pdf.icloud&page=1)
            - [Read-Only Folder PDF](archivereader://reveal?root=\(corpusGuid)&rel=08-ReadOnly-Folder%2Freadonly-letter-1919.pdf&page=1)
            - [Inside PDF-Named Folder](archivereader://reveal?root=\(corpusGuid)&rel=02-PDF-Named-Folders%2FDeceptive%20Folder%20Named%20Like%20A%20Document.pdf%2Finside-pdf-named-folder.pdf&page=1)
            """
        )
        let concurrentNoteURL = try writeNote(
            store: storeDir, id: idConcurrent,
            filename: "Concurrent Edit Target.md",
            title: "Concurrent Edit Target",
            created: created,
            body: """
            # Concurrent Edit Target

            Initial body before external modification.
            """
        )

        let indexPath = workDir.appendingPathComponent("messy-notes-index.sqlite3").path
        app = .archiveUITestApp()
        app.launchArguments += [
            "-ANUITestStorePath", storeDir.path,
            "-ANUITestTrashPath", storeDir.appendingPathComponent(".finder-trash").path,
            "-ANUITestIndexPath", indexPath,
            "-ANUITestRootPickPath", archiveDir.path,
            "-ANUITestZoteroStub", "YES",
            "-an.noteWindow.kindFilter", "notes",
        ]
        app.launch()
        app.activate()

        let window = app.windows["Archive Notebook"]
        XCTAssertTrue(window.waitForExistence(timeout: 20), "Archive Notebook main window should appear")

        // Assert all 3 messy notes actually loaded in the notes list
        let concurrentLabel = window.staticTexts["Concurrent Edit Target"].firstMatch
        let hostileLabel = window.staticTexts["Hostile Targets Note"].firstMatch
        let unicodePred = NSPredicate(format: "value CONTAINS %@ OR label CONTAINS %@", "Ελληνικά", "Ελληνικά")
        XCTAssertTrue(concurrentLabel.waitForExistence(timeout: 15), "Concurrent Edit Target note must load")
        XCTAssertTrue(hostileLabel.waitForExistence(timeout: 10), "Hostile Targets Note must load")
        XCTAssertTrue(waitUntil(timeout: 10) { window.staticTexts.matching(unicodePred).count > 0 },
                      "Unicode/RTL note must load")

        // Open Hostile Targets Note in the editor to verify it loads without crashing
        hostileLabel.click()
        RunLoop.current.run(until: Date().addingTimeInterval(0.8))
        XCTAssertEqual(app.state, .runningForeground, "Archive Notebook should render Hostile Targets Note")

        // Open Concurrent Edit Target in the editor so a live editor buffer exists BEFORE external write/rename
        concurrentLabel.click()
        RunLoop.current.run(until: Date().addingTimeInterval(0.8))
        XCTAssertEqual(app.state, .runningForeground, "Archive Notebook should open Concurrent Edit Target")
        saveScreenshot("messy-notes-initial")

        // Concurrent external edits & renames while Concurrent Edit Target is OPEN in Archive Notebook:
        // 1. Externally edit Concurrent Edit Target.md on disk
        let updatedBody = """
        ---
        schema: 1
        id: \(idConcurrent)
        kind: note
        title: Concurrent Edit Target
        tags: [gauntlet, external-edit]
        roundup: false
        created: \(created)
        modified: 2026-12-26T00:00:00Z
        ---
        # Concurrent Edit Target

        Externally updated body while Archive Notebook is open.
        """
        try updatedBody.write(to: concurrentNoteURL, atomically: true, encoding: .utf8)

        // 2. Externally rename Concurrent Edit Target.md to a new filename inside its item directory
        let renamedNoteURL = concurrentNoteURL.deletingLastPathComponent()
            .appendingPathComponent("Concurrent Edit Target (Externally Renamed).md")
        try fm.moveItem(at: concurrentNoteURL, to: renamedNoteURL)

        // 3. Externally rename mutable-target.pdf in the linked messy archive
        let concArcDir = archiveDir.appendingPathComponent("09-Concurrent-Targets", isDirectory: true)
        try fm.moveItem(
            at: concArcDir.appendingPathComponent("mutable-target.pdf"),
            to: concArcDir.appendingPathComponent("mutable-target-renamed.pdf")
        )

        RunLoop.current.run(until: Date().addingTimeInterval(2.0))
        XCTAssertEqual(app.state, .runningForeground, "Archive Notebook must survive concurrent external edits/renames")
        XCTAssertTrue(window.exists, "Archive Notebook window must remain intact")
        // Switch away to Hostile Targets Note to trigger any note-switch flush path
        hostileLabel.click()
        RunLoop.current.run(until: Date().addingTimeInterval(0.8))
        saveScreenshot("messy-notes-after-concurrent")

        // Clean quit
        app.typeKey("q", modifierFlags: .command)
        XCTAssertTrue(waitUntil(timeout: 15) { self.app.state == .notRunning },
                      "Archive Notebook should quit cleanly without hanging")

        // Verify the external edit was NOT silently overwritten or lost, and no stale copy reappeared at old path
        let survivingNoteText = try String(contentsOf: renamedNoteURL, encoding: .utf8)
        XCTAssertTrue(survivingNoteText.contains("Externally updated body while Archive Notebook is open."),
                      "External note edit must not be silently lost or overwritten")
        XCTAssertFalse(fm.fileExists(atPath: concurrentNoteURL.path),
                       "No stale copy should reappear at the old filename after external rename")

        // Verify 100% SHA-256 preservation and exact untouched file set
        let after = try computeUntouchedHashes(in: archiveDir)
        XCTAssertEqual(Set(after.keys), Set(baseline.keys), "Untouched archive file set changed")
        for (rel, want) in baseline {
            XCTAssertEqual(after[rel], want, "Untouched archive file mutated or missing: \(rel)")
        }
        NSLog("[messy-gauntlet] Notes verified %d/%d untouched archive files SHA-256 identical", baseline.count, baseline.count)
    }

    @discardableResult
    private func writeNote(store: URL, id: String, filename: String, title: String, created: String, body: String) throws -> URL {
        let dir = store.appendingPathComponent("items/\(id)", isDirectory: true)
        try FileManager.default.createDirectory(at: dir.appendingPathComponent("assets"), withIntermediateDirectories: true)
        let url = dir.appendingPathComponent(filename)
        let text = """
        ---
        schema: 1
        id: \(id)
        kind: note
        title: \(title)
        tags: [gauntlet]
        roundup: false
        created: \(created)
        modified: \(created)
        ---
        \(body)
        """
        try text.write(to: url, atomically: true, encoding: .utf8)
        return url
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
                || rel == "09-Concurrent-Targets/mutable-target-renamed.pdf" {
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
        if let dir = ProcessInfo.processInfo.environment["AN_SCREENSHOT_DIR"], !dir.isEmpty {
            let out = URL(fileURLWithPath: dir).appendingPathComponent("\(name).png")
            try? shot.pngRepresentation.write(to: out)
        }
    }
}
