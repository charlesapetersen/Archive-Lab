import SwiftUI
import XCTest
import ProcessorCore

final class SettingsAdvisorIntakeTests: XCTestCase {
    func testScriptChoicesKeepTheirStoredNamesAndDistinctLabels() {
        let scripts: [(CollectionScript, String, String)] = [
            (.japanese, "japanese", "Japanese (Kana / Kanji)"),
            (.korean, "korean", "Korean (Hangul / Hanja)"),
            (.persianOttomanUrdu, "persianOttomanUrdu", "Persian / Ottoman / Urdu"),
            (.otherHistorical, "otherHistorical", "Other historical script"),
        ]
        for entry in WritingCatalog.script.entries {
            XCTAssertEqual(CollectionScript(rawValue: entry.id)?.label, entry.name)
        }
        for (script, storedName, label) in scripts {
            XCTAssertEqual(CollectionScript(rawValue: storedName), script)
            XCTAssertEqual(script.label, label)
            XCTAssertFalse(script.isLatinForm)
            XCTAssertNil(script.stratum)
        }
        XCTAssertEqual(CollectionScript(rawValue: "chinese")?.stratum, "N5")
        XCTAssertTrue(CollectionScript(rawValue: "fraktur")?.isLatinForm == true)
    }

    private static let similar: [InDomainCandidate] = {
        struct Table: Decodable { let in_domain_candidates: [InDomainCandidate] }
        let root = (0..<5).reduce(URL(fileURLWithPath: #filePath)) { url, _ in url.deletingLastPathComponent() }
        let file = root.appendingPathComponent("ArchiveProcessor/segbench-results/settings-routes-app.json")
        return (try? JSONDecoder().decode(Table.self, from: Data(contentsOf: file)).in_domain_candidates) ?? []
    }()

    private func similar(_ scripts: Set<String> = [], _ languages: [String] = [], _ from: Int? = nil, _ to: Int? = nil,
                         kinds: [String: Double] = [:]) -> [String] {
        InDomainCandidate.matching(Self.similar, scripts: scripts, languages: languages, from: from, to: to,
                                   kindShares: kinds).map(\.id)
    }

    func testSimilarMaterialReadersFollowTheScriptLanguageAndDates() {
        XCTAssertFalse(Self.similar.isEmpty)
        XCTAssertEqual(similar(["Mlym"]), ["emem-indic-print"])
        XCTAssertEqual(similar([], ["ml"]), ["emem-indic-print"], "a language brings its usual script")
        let german = InDomainCandidate.matching(Self.similar, scripts: [], languages: ["de"], from: nil, to: nil,
                                                kindShares: [:])
        XCTAssertTrue(Set(german.map(\.id)).isSuperset(of: ["mannheim-german-hands", "churro-german-hands"]))
        let testedCount = german.filter { $0.testedPages > 0 }.count
        XCTAssertTrue(german.prefix(testedCount).allSatisfy { $0.testedPages > 0 }, "tested readers come first")
        XCTAssertEqual(similar(["fraktur"], ["de"]), ["churro-fraktur"], "a chosen script replaces the usual ones")
        XCTAssertEqual(similar(["fraktur"], ["de"], 1950, 1960), [])
        XCTAssertTrue(similar(["arabic"]).contains("muharaf-arabic"))
        XCTAssertFalse(similar([], ["fa"]).contains("muharaf-arabic"))
        XCTAssertFalse(similar(["arabic"]).contains("churro-arabic-hands"), "it did not hold up on unseen Arabic pages")
    }

    func testSimilarMaterialUsesKnownKindsWithTheSameLanguageAndDates() {
        let all = similar(["latin"], ["es"], 1700, 1850)
        XCTAssertTrue(all.contains("churro-iberian-hands"))
        XCTAssertTrue(all.contains("churro-spanish-print"))
        XCTAssertEqual(similar(["latin"], ["es"], 1700, 1850, kinds: ["printed": 100]), ["churro-spanish-print"])
        XCTAssertEqual(similar(["latin"], ["es"], 1700, 1850, kinds: ["newspapers": 100]), ["churro-spanish-print"])
        let handwriting = similar(["latin"], ["es"], 1700, 1850, kinds: ["handwritten": 100, "printed": 0])
        XCTAssertTrue(handwriting.contains("churro-iberian-hands"))
        XCTAssertFalse(handwriting.contains("churro-spanish-print"))
        XCTAssertEqual(similar(["latin"], ["es"], 1700, 1850, kinds: ["typewritten": 100]), [])
        XCTAssertEqual(similar(["latin"], ["fr"], 1850, 1950, kinds: ["typewritten": 100]), ["churro-typescripts"])
        XCTAssertEqual(similar(["latin"], ["es"], 1700, 1850, kinds: ["handwritten": 50, "printed": 50]), all)
        XCTAssertEqual(similar(["latin"], ["es"], 1700, 1850, kinds: ["mixed": 100]), all)
    }

    func testLatinAlphabetNeedsALanguageAndDatesSoOrdinaryEnglishStaysQuiet() {
        XCTAssertEqual(similar(), [])
        XCTAssertEqual(similar([], ["en"]), [])
        XCTAssertEqual(similar(["latin"], ["en"], 1750, 1850), [])
        XCTAssertEqual(similar(["latin"], [], 1500, 1900), [])
        XCTAssertEqual(similar(["latin"], ["es"], 1850, nil), ["churro-spanish-print"])
    }

    func testSimilarMaterialWordingSaysWhatWasTestedAndTheTerms() throws {
        let german = try XCTUnwrap(Self.similar.first { $0.id == "churro-german-hands" })
        XCTAssertTrue(german.terms.contains("non-commercial or research use only"))
        for candidate in Self.similar {
            XCTAssertEqual(candidate.evidence.hasPrefix("No independent test"), candidate.testedPages == 0, candidate.id)
            XCTAssertEqual(candidate.url.scheme, "https")
        }
        let odia = try XCTUnwrap(Self.similar.first { $0.id == "emem-indic-odia" })
        XCTAssertTrue(odia.evidence.hasPrefix("Scored 53.8% on 40 test pages."))
        XCTAssertTrue(odia.evidence.contains("Edition overlap is unknown"))
        XCTAssertTrue(odia.evidence.hasSuffix("It misreads about half the text, so check every page."))
        let indic = try XCTUnwrap(Self.similar.first { $0.id == "emem-indic-print" })
        XCTAssertTrue(indic.evidence.hasPrefix("Scored 78.9–90.1% on 160 test pages."))
        XCTAssertTrue(indic.evidence.contains("transfer unverified"))
    }

    @MainActor
    func testSimilarMaterialNotesDistinguishManagedAndExternalReaders() throws {
        let managed: Set<String> = ["stanford-oval/churro-3B"]
        let churro = try XCTUnwrap(Self.similar.first { $0.id == "churro-german-hands" })
        let kraken = try XCTUnwrap(Self.similar.first { $0.id == "mannheim-german-hands" })
        XCTAssertEqual(churro.availabilityNote(managedRepositories: managed, offeredRepositories: managed,
                                               offersStep4Download: true),
                       "Download in Step 4 (Model setup) or Settings › Models.")
        XCTAssertEqual(churro.availabilityNote(managedRepositories: managed, offeredRepositories: managed,
                                               offersStep4Download: false),
                       "Download in Settings › Models.")
        XCTAssertEqual(churro.availabilityNote(managedRepositories: managed, offeredRepositories: []),
                       "Unavailable on this Mac.")
        XCTAssertEqual(kraken.availabilityNote(managedRepositories: managed, offeredRepositories: managed,
                                               offersStep4Download: true),
                       "Download and run separately.")

        let notes = InDomainCandidateNotes(candidates: [kraken, churro], managedRepositories: managed,
                                           offeredRepositories: managed, offersStep4Download: false)
        let image = try XCTUnwrap(ImageRenderer(content: notes.frame(width: 560)).cgImage)
        XCTAssertEqual(image.width, 560)
        XCTAssertGreaterThan(image.height, 100)
    }

    func testJapanesePilotSeparatesMeijiPrintFromKuzushiji() {
        let local = caveats([.japanese: 100], staysOnMac: true)
        XCTAssertEqual(local.count, 1)
        XCTAssertTrue(local[0].contains("Qwen3-VL 8B"))
        XCTAssertFalse(local[0].contains("%"), "the withdrawn N7 figures stay out (owner, 2026-12-16)")
        XCTAssertFalse(local[0].contains("N7"))
        XCTAssertTrue(local[0].contains("Pilot older handwriting separately"))
        XCTAssertFalse(local[0].contains("Gemini"))

        let online = caveats([.japanese: 2], staysOnMac: false)
        XCTAssertEqual(online.count, 1)
        XCTAssertTrue(online[0].contains("Gemini 4 Hydrogen Low"))
        XCTAssertFalse(online[0].contains("N7"))
        XCTAssertFalse(online[0].contains("88.07%"))
        XCTAssertTrue(online[0].contains("53.06%"))
        XCTAssertTrue(online[0].contains("E13 earthquake chronicle"))
    }

    func testKoreanPilotChecksBothWritingSystemsAndColumnOrder() {
        let online = caveats([.korean: 33], staysOnMac: false).joined()
        for words in ["five Korean pages", "Hangul and Hanja", "column order", "73.64%", "N9 historical print"] {
            XCTAssertTrue(online.contains(words), words)
        }
        let local = caveats([.korean: 33], staysOnMac: true).joined()
        XCTAssertTrue(local.contains("five Korean pages"))
        XCTAssertFalse(local.contains("GPT-6.2"))
    }

    func testPersianMeasurementIsLimitedToQajarMaterial() {
        let online = caveats([.persianOttomanUrdu: 8], staysOnMac: false).joined()
        for words in ["five pages", "right-to-left", "Qajar Persian print", "93.39%", "36 printed pages", "one handwritten decree"] {
            XCTAssertTrue(online.contains(words), words)
        }
        let local = caveats([.persianOttomanUrdu: 8], staysOnMac: true).joined()
        XCTAssertTrue(local.contains("particular script and hand"))
        XCTAssertFalse(local.contains("Gemini"))
    }

    func testOtherScriptOffersFivePagePilotAtAnyPositiveShare() {
        for staysOnMac in [true, false] {
            let notes = caveats([.otherHistorical: 0.1], staysOnMac: staysOnMac)
            XCTAssertEqual(notes.count, 1)
            XCTAssertTrue(notes[0].contains("five representative pages"))
            XCTAssertTrue(notes[0].contains("original script"))
            XCTAssertFalse(notes[0].contains("Javanese"))
            let javanese = CollectionScript(rawValue: "Java")!
            XCTAssertTrue(caveats([javanese: 20]).joined().contains("7 of 40"))
        }
        XCTAssertTrue(caveats([.otherHistorical: 0, .japanese: -1, .latin: 100]).isEmpty)
    }

    func testCustomAndAdditionalScriptsKeepTheirNamesAndShareOnePilot() throws {
        let tibetan = try XCTUnwrap(CollectionScript(rawValue: "Tibt"))
        let custom = try XCTUnwrap(CollectionScript.stored("custom-Local hand: 甲:37.5"))
        XCTAssertEqual(custom.script.label, "Local hand: 甲")
        XCTAssertEqual(custom.share, 37.5)
        XCTAssertNil(custom.script.stratum)
        XCTAssertNil(tibetan.stratum)
        let notes = caveats([custom.script: 37.5, tibetan: 50, .otherHistorical: 12.5])
        XCTAssertEqual(notes.count, 1)
        XCTAssertTrue(notes[0].contains("original script"))
    }

    func testVerticalLayoutBlocksVisionAndAnyVisionCascadeOnly() {
        let blocker = SettingsAdvisorIntake.verticalReadingBlocker
        XCTAssertNil(blocker(false, "apple-vision", []))
        XCTAssertNil(blocker(true, "apple-fm-27", []))
        XCTAssertNil(blocker(true, "qwen3-vl-8b-mlx4", []))
        XCTAssertNil(blocker(true, "cascade", ["qwen3-vl-8b-mlx4"]))
        let vision = blocker(true, "apple-vision", [])
        XCTAssertTrue(vision?.contains("does not read vertical columns") == true)
        XCTAssertFalse(vision?.contains("%") == true, "the withdrawn N7 Vision figure stays out")
        XCTAssertEqual(blocker(true, "cascade", ["other", "apple-vision"]), vision)

        let notes = caveats(verticalText: true, runsAppleVision: true).joined()
        XCTAssertTrue(notes.contains("column order"))
        let switched = caveats(verticalText: true).joined()
        XCTAssertFalse(switched.contains("Apple Vision"))
        XCTAssertFalse(switched.contains("choose"))
        XCTAssertTrue(switched.contains("column order"))
        XCTAssertTrue(caveats(runsAppleVision: true).isEmpty)
    }

    func testTableCaveatUsesInclusiveCombinedShare() {
        XCTAssertTrue(caveats(kinds: ["forms": 9.9, "registers": 10]).isEmpty)
        for mix in [["forms": 20.0], ["registers": 20], ["forms": 12, "registers": 8], ["registers": 80]] {
            let notes = caveats(kinds: mix)
            XCTAssertEqual(notes.count, 1)
            XCTAssertTrue(notes[0].contains("wrong rows or columns"))
            XCTAssertTrue(notes[0].contains("before exporting"))
        }
    }

    func testDiplomaticCaveatCoexistsWithOtherAdvice() {
        let notes = caveats([.otherHistorical: 100], kinds: ["registers": 20],
                            verticalText: true, diplomaticSpelling: true)
        XCTAssertEqual(notes.count, 4)
        XCTAssertTrue(notes.contains { $0.contains("silently modernize spelling") && $0.contains("original spelling") })
        XCTAssertFalse(caveats(verticalText: true).contains(SettingsAdvisorIntake.diplomaticCaveat))
    }

    @MainActor
    func testGuideTargetsTheTrackedDocumentAndNotesRenderAtSheetWidth() {
        let guide = SettingsAdvisorIntake.guideURL
        XCTAssertEqual(SettingsAdvisorIntake.guideTitle, "Historical OCR Guide")
        XCTAssertEqual(guide.scheme, "https")
        XCTAssertEqual(guide.host, "github.com")
        XCTAssertEqual(guide.path, "/charlesapetersen/Archive-Lab/blob/main/docs/HISTORICAL_OCR_GUIDE.md")

        let linkOnly = ImageRenderer(content: SettingsAdvisorIntakeNotes(caveats: []).frame(width: 560))
        let detailed = ImageRenderer(content: SettingsAdvisorIntakeNotes(caveats: caveats(
            [.japanese: 50, .otherHistorical: 50], kinds: ["forms": 20],
            verticalText: true, diplomaticSpelling: true, runsAppleVision: true
        )).frame(width: 560))
        guard let linkImage = linkOnly.cgImage, let detailedImage = detailed.cgImage else {
            return XCTFail("The Advisor notes did not render")
        }
        XCTAssertEqual(detailedImage.width, 560)
        XCTAssertGreaterThan(detailedImage.height, linkImage.height)
    }

    func testLanguageCaveatsApplyToEitherReaderAndNameOnlyLanguagesWithLimitedGuidance() throws {
        for runsAppleVision in [false, true] {
            XCTAssertTrue(caveats(runsAppleVision: runsAppleVision, languages: ["en", "de"]).isEmpty)
            let notes = caveats(runsAppleVision: runsAppleVision, languages: ["en", "he", "no", "custom-Field dialect"])
            let note = try XCTUnwrap(notes.first)
            XCTAssertEqual(notes.count, 1)
            for name in ["Hebrew", "Norwegian", "Field dialect"] {
                XCTAssertTrue(note.contains(name))
            }
            XCTAssertFalse(note.contains("English"))
            XCTAssertEqual(note.components(separatedBy: "five representative pages").count, 2)
        }
    }

    private func caveats(_ scripts: [CollectionScript: Double] = [:], kinds: [String: Double] = [:],
                         verticalText: Bool = false, diplomaticSpelling: Bool = false, staysOnMac: Bool = true,
                         runsAppleVision: Bool = false, languages: [String] = []) -> [String] {
        SettingsAdvisorIntake.caveats(
            scriptShares: scripts, documentKindShares: kinds, verticalText: verticalText,
            diplomaticSpelling: diplomaticSpelling, staysOnMac: staysOnMac, runsAppleVision: runsAppleVision,
            languages: languages
        )
    }
}
