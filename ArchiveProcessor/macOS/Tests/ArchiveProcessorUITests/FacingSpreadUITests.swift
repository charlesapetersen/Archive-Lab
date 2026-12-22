#if DEBUG
import AppKit
import PDFKit
import XCTest

@MainActor
final class FacingSpreadUITests: XCTestCase {
    func testOptInRightFirstAndKeepWhole() throws {
        continueAfterFailure = false
        let fm = FileManager.default
        let root = fm.temporaryDirectory.appendingPathComponent("w52-\(UUID().uuidString)", isDirectory: true)
        let input = root.appendingPathComponent("Input", isDirectory: true)
        let output = root.appendingPathComponent("Output", isDirectory: true)
        for folder in [input, output] { try fm.createDirectory(at: folder, withIntermediateDirectories: true) }
        let split = try FacingSpreadFixture.encoded(FacingSpreadFixture.image(top: 445, bottom: 516))
        for (name, bytes) in [
            ("A - split", split), ("B - keep", split),
            ("C - ambiguous", try FacingSpreadFixture.encoded(FacingSpreadFixture.image(crossing: true))),
            ("D - single", try FacingSpreadFixture.encoded(FacingSpreadFixture.image(shape: .single)))
        ] {
            try bytes.write(to: input.appendingPathComponent(name + ".png"))
        }
        let app = XCUIApplication.archiveProcessorUITestApp()
        defer { app.terminate() }
        app.launchArguments = UITestLaunch.arguments([
            "-APUITestMode", "-APUITestLocalAgent", "-APUITestFacingSpreadReader",
            "-APUITestInputImages", input.path, "-APUITestOutputDirectory", output.path, "-outputDirectory", output.path,
            "-useAppleVision", "NO", "-useGateway", "NO", "-batchMode", "NO",
            "-preOCRedInput", "NO", "-mergeDocuments", "NO", "-taggingModeRaw", "none",
            "-reviewRotation", "NO", "-rotationModeRaw", "off", "-reviewDocumentSegmentation", "NO",
            "-enableCollectionSegmentation", "NO", "-outputImageFile", "NO", "-macItemFields", "NO"
        ])
        app.launchEnvironment = [
            "ARCHIVEPROC_HEADLESS": "1",
            "ARCHIVEPROC_TEST_STATE_ROOT": root.appendingPathComponent("state").path
        ]
        app.launch()
        app.activate()
        let settings = app.showSettingsWindow()
        XCTAssertTrue(app.showSettingsPanel("Advanced"))
        let toggle = settings.descendants(matching: .any)["ap.settings.splitFacingPages"].firstMatch
        XCTAssertTrue(toggle.waitForExistence(timeout: 10))
        let order = settings.descendants(matching: .any)["ap.settings.facingSpreadOrder"].firstMatch
        if order.exists { toggle.click() }
        XCTAssertFalse(order.exists)
        takeShot(app, name: "w52-facing-pages-off", in: root)
        toggle.click()
        XCTAssertTrue(order.waitForExistence(timeout: 5))
        order.click()
        let rtl = app.menuItems["Right to left"].firstMatch
        XCTAssertTrue(rtl.waitForExistence(timeout: 5))
        rtl.click()
        takeShot(app, name: "w52-facing-pages-rtl-setting", in: root)
        app.typeKey("w", modifierFlags: .command)

        let start = app.descendants(matching: .any)["ap.ocr.start"]
        XCTAssertTrue(start.waitForExistence(timeout: 20))
        let enabled = XCTNSPredicateExpectation(predicate: NSPredicate(format: "enabled == true"), object: start)
        XCTAssertEqual(XCTWaiter.wait(for: [enabled], timeout: 20), .completed)
        start.click()
        let splitButton = app.buttons["ap.spread.split"]
        let proposed = splitButton.waitForExistence(timeout: 35)
        if !proposed { takeShot(app, name: "w52-facing-pages-proposal-missing", in: root) }
        XCTAssertTrue(proposed, app.debugDescription)
        XCTAssertTrue(app.staticTexts["ap.spread.order"].exists)
        takeShot(app, name: "w52-facing-pages-right-first", in: root)
        splitButton.click()
        let second = app.sheets.containing(.staticText, identifier: "B - keep.png").firstMatch
        XCTAssertTrue(second.waitForExistence(timeout: 30))
        takeShot(app, name: "w52-facing-pages-keep-whole", in: root)
        app.buttons["ap.spread.keep"].click()

        let deadline = Date().addingTimeInterval(120)
        var outputs: [URL] = []
        repeat {
            outputs = (try? fm.contentsOfDirectory(at: output, includingPropertiesForKeys: nil))?
                .filter { $0.pathExtension == "pdf" && !$0.lastPathComponent.hasPrefix(".") } ?? []
            if outputs.count == 4 { break }
            RunLoop.current.run(until: Date().addingTimeInterval(0.25))
        } while Date() < deadline
        if outputs.count != 4 { takeShot(app, name: "w52-facing-pages-filing-missing", in: root) }
        XCTAssertEqual(outputs.count, 4, app.debugDescription)
        XCTAssertFalse(splitButton.exists)
        let reading = try XCTUnwrap(outputs.first { $0.lastPathComponent.hasPrefix("A - split") })
        let pdf = try XCTUnwrap(PDFDocument(url: reading))
        XCTAssertEqual(pdf.pageCount, 4, "Two image/text pairs")
        for whole in outputs where whole != reading {
            XCTAssertEqual(PDFDocument(url: whole)?.pageCount, 2, whole.lastPathComponent)
        }
        for index in [0, 2] {
            let page = try XCTUnwrap(pdf.page(at: index))
            let thumbnail = page.thumbnail(of: CGSize(width: 250, height: 250), for: .mediaBox)
            let rendered = try XCTUnwrap(thumbnail.tiffRepresentation.flatMap(NSBitmapImageRep.init(data:)))
            let pixels = (0..<rendered.pixelsHigh).flatMap { y in
                (0..<rendered.pixelsWide).compactMap { x in
                    rendered.colorAt(x: x, y: y)?.usingColorSpace(.deviceRGB)?.redComponent
                }
            }
            XCTAssertGreaterThan(pixels.filter { $0 < 0.4 }.count, 100, "Image page \(index + 1) rendered")
        }
        let preservation = try XCTUnwrap(fm.enumerator(at: output.appendingPathComponent("Preservation"),
                                                      includingPropertiesForKeys: nil))
        let files = preservation.compactMap { $0 as? URL }
        let mapURL = try XCTUnwrap(files.first { $0.lastPathComponent == "pages.json"
            && (try? String(contentsOf: $0, encoding: .utf8))?.contains("facingPage") == true })
        let map = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(contentsOf: mapURL)) as? [String: Any])
        let pages = try XCTUnwrap(map["pages"] as? [[String: Any]])
        XCTAssertEqual(pages.compactMap { ($0["facingPage"] as? [String: Any])?["side"] as? String }, ["right", "left"])
        XCTAssertEqual(pages.compactMap { $0["originalPageIndex"] as? Int }, [0, 0])
        let names = try XCTUnwrap(map["storedNames"] as? [String])
        XCTAssertEqual(names.count, 1)
        XCTAssertEqual(try Data(contentsOf: mapURL.deletingLastPathComponent().appendingPathComponent(names[0])), split)
        XCTAssertEqual(try Data(contentsOf: input.appendingPathComponent("A - split.png")), split)
        takeShot(app, name: "w52-facing-pages-filed", in: root)
    }

    /// W40.verify-proc-files-spread-stop (S-393): a Process Files run waiting at "Split facing pages?" stops from the
    /// sheet's Stop Processing button, Escape, ⌘. and Processing ▸ Stop Processing without choosing a split or
    /// dispatching OCR. Keep Whole, Split Pages and Turn 180° stay separate choices.
    func testFacingPageReviewStopsFromSheetEscapeShortcutAndMenu() throws {
        continueAfterFailure = false
        let fm = FileManager.default
        let root = fm.temporaryDirectory.appendingPathComponent("s393-\(UUID().uuidString)", isDirectory: true)
        let input = root.appendingPathComponent("Input", isDirectory: true)
        let output = root.appendingPathComponent("Output", isDirectory: true)
        for folder in [input, output] { try fm.createDirectory(at: folder, withIntermediateDirectories: true) }
        let spreadBytes = try FacingSpreadFixture.encoded(FacingSpreadFixture.image(top: 445, bottom: 516))
        let sourceURL = input.appendingPathComponent("A - split.png")
        try spreadBytes.write(to: sourceURL)

        let app = XCUIApplication.archiveProcessorUITestApp()
        defer { app.terminate() }
        app.launchArguments = UITestLaunch.arguments([
            "-APUITestMode", "-APUITestLocalAgent", "-APUITestFacingSpreadReader",
            "-APUITestInputImages", input.path, "-APUITestOutputDirectory", output.path, "-outputDirectory", output.path,
            "-splitFacingPages", "YES",
            "-useAppleVision", "NO", "-useGateway", "NO", "-batchMode", "NO",
            "-preOCRedInput", "NO", "-mergeDocuments", "NO", "-taggingModeRaw", "none",
            "-reviewRotation", "NO", "-rotationModeRaw", "off", "-reviewDocumentSegmentation", "NO",
            "-enableCollectionSegmentation", "NO", "-outputImageFile", "NO", "-macItemFields", "NO"
        ])
        app.launchEnvironment = [
            "ARCHIVEPROC_HEADLESS": "1",
            "ARCHIVEPROC_TEST_STATE_ROOT": root.appendingPathComponent("state").path
        ]
        app.launch()
        app.activate()

        let start = app.descendants(matching: .any)["ap.ocr.start"].firstMatch
        let dismissRun = app.descendants(matching: .any)["ap.ocr.dismissRun"].firstMatch
        let review = app.staticTexts["Split facing pages?"].firstMatch

        func outputPDFs() -> [URL] {
            (try? fm.contentsOfDirectory(at: output, includingPropertiesForKeys: nil))?
                .filter { $0.pathExtension == "pdf" && !$0.lastPathComponent.hasPrefix(".") } ?? []
        }

        func waitEnabled(_ element: XCUIElement, timeout: TimeInterval, _ step: String) {
            XCTAssertTrue(element.waitForExistence(timeout: timeout), "\(step): missing \(element)\n" + app.debugDescription)
            let pred = XCTNSPredicateExpectation(predicate: NSPredicate(format: "enabled == true"), object: element)
            XCTAssertEqual(XCTWaiter.wait(for: [pred], timeout: timeout), .completed, "\(step): not enabled\n" + app.debugDescription)
        }

        func openReview(_ step: String) {
            if dismissRun.exists {
                waitEnabled(dismissRun, timeout: 15, "\(step) dismiss")
                dismissRun.click()
                XCTAssertTrue(dismissRun.waitForNonExistence(timeout: 15), "\(step): Dismiss stayed up\n" + app.debugDescription)
            }
            waitEnabled(start, timeout: 20, "\(step) start")
            start.click()
            XCTAssertTrue(review.waitForExistence(timeout: 35), "\(step): the facing-page review opens\n" + app.debugDescription)
            XCTAssertTrue(app.buttons["ap.spread.keep"].exists, "\(step): Keep Whole is offered")
            XCTAssertTrue(app.buttons["ap.spread.split"].exists, "\(step): Split Pages is offered")
            XCTAssertTrue(app.buttons["ap.spread.turn"].exists, "\(step): Turn 180° is offered")
        }

        func assertStopped(_ step: String) {
            XCTAssertTrue(review.waitForNonExistence(timeout: 15), "\(step): the review stayed up\n" + app.debugDescription)
            // Stopping during facing-page review leaves the working copy to be dismissed (never auto-deleted)
            // and never dispatches OCR or writes a PDF.
            waitEnabled(dismissRun, timeout: 20, "\(step) recovery")
            XCTAssertTrue(outputPDFs().isEmpty, "\(step): OCR wrote an output PDF after Stop: \(outputPDFs())")
            XCTAssertEqual(try? Data(contentsOf: sourceURL), spreadBytes, "\(step): original photograph changed")
        }

        // 1. The sheet's own Stop button.
        openReview("sheet Stop")
        let stop = app.buttons["ap.spread.stop"].firstMatch
        if !stop.exists { takeShot(app, name: "s393-unfixed-no-stop", in: root) }
        XCTAssertTrue(stop.exists, "S-393: the review offers no Stop\n" + app.debugDescription)
        takeShot(app, name: "s393-1-review-with-stop", in: root)
        stop.click()
        assertStopped("sheet Stop")

        // 2. Escape stops; it no longer means Keep Whole.
        openReview("Escape")
        app.typeKey(.escape, modifierFlags: [])
        assertStopped("Escape")

        // 3. ⌘. stops.
        openReview("⌘.")
        app.typeKey(".", modifierFlags: .command)
        assertStopped("⌘.")

        // 4. Processing ▸ Stop Processing stops.
        openReview("menu")
        app.menuBars.menuBarItems["Processing"].click()
        let stopItem = app.menuBars.menuItems["Stop Processing"]
        XCTAssertTrue(stopItem.waitForExistence(timeout: 5), app.debugDescription)
        XCTAssertTrue(stopItem.isEnabled, "Stop Processing is enabled during the review")
        stopItem.click()
        assertStopped("menu")
        takeShot(app, name: "s393-2-stopped-recovery", in: root)

        openReview("Settings in front of the review")
        let settings = app.showSettingsWindow()
        XCTAssertTrue(settings.exists, app.debugDescription)
        settings.typeKey(".", modifierFlags: .command)
        app.menuBars.menuBarItems["Processing"].click()
        XCTAssertTrue(stopItem.waitForExistence(timeout: 5), app.debugDescription)
        XCTAssertTrue(stopItem.isEnabled, app.debugDescription)
        stopItem.click()
        settings.typeKey("w", modifierFlags: .command)
        XCTAssertTrue(settings.waitForNonExistence(timeout: 5), app.debugDescription)
        XCTAssertFalse(review.waitForNonExistence(timeout: 2), "Stop in Settings must leave the run question open.")
        app.typeKey(".", modifierFlags: .command)
        assertStopped("back in the run window")

        // 5. Keep Whole is still its own choice: it closes the review and reads the photo whole.
        openReview("Keep Whole")
        app.buttons["ap.spread.keep"].click()
        XCTAssertTrue(review.waitForNonExistence(timeout: 15), app.debugDescription)
        let deadline = Date().addingTimeInterval(60)
        while outputPDFs().isEmpty && Date() < deadline {
            RunLoop.current.run(until: Date().addingTimeInterval(0.25))
        }
        let filed = outputPDFs()
        XCTAssertEqual(filed.count, 1, "Keep Whole goes on to file the photo\n" + app.debugDescription)
        XCTAssertEqual(PDFDocument(url: filed[0])?.pageCount, 2, "Whole photo produces 2-page PDF")
    }

    private func takeShot(_ app: XCUIApplication, name: String, in root: URL) {
        let screenshot = app.screenshot()
        let attachment = XCTAttachment(screenshot: screenshot)
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
        let file = root.appendingPathComponent(name + ".png")
        if (try? screenshot.pngRepresentation.write(to: file, options: .atomic)) != nil {
            print("[shot] \(name): wrote \(file.path)")
        }
    }
}

#endif
