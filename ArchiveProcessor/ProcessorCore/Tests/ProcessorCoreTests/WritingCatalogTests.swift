import ProcessorCore
import XCTest

final class WritingCatalogTests: XCTestCase {
    func testScriptSuggestionsNeverRestrictSearch() {
        XCTAssertEqual(WritingCatalog.typicalScripts(for: ["de", "ja"]), ["latin", "fraktur", "kurrent", "japanese"])
        XCTAssertTrue(WritingCatalog.typicalScripts(for: ["ota"]).contains("persianOttomanUrdu"))
        XCTAssertTrue(WritingCatalog.typicalScripts(for: ["custom-Local hand"]).isEmpty)
        XCTAssertTrue(WritingCatalog.script.results(for: "Tibetan").contains { $0.id == "Tibt" })
        XCTAssertTrue(WritingCatalog.language.measured.contains("ja"))
        XCTAssertFalse(WritingCatalog.language.measured.contains("custom-Japanese"))
    }

    func testWorldAndHistoricalNamesCodesAndAliases() {
        for catalog in [WritingCatalog.language, .script] {
            XCTAssertEqual(Set(catalog.entries.map(\.id)).count, catalog.entries.count)
            XCTAssertEqual(Set(catalog.entries.map(\.name)).count, catalog.entries.count)
            XCTAssertGreaterThan(catalog.entries.count, 100)
        }
        for (query, id) in [(" فارسی ", "fa"), ("GERMAN", "de"), ("中文", "zh"), ("Ancient Greek", "grc"),
                            ("Classical Chinese", "lzh"), ("Ottoman Turkish", "ota"), ("Swahili", "sw"),
                            ("Quechua", "qu"), ("Sanskrit", "sa"), ("Tamil", "ta")] {
            XCTAssertTrue(WritingCatalog.language.results(for: query).contains { $0.id == id }, query)
        }
        for (query, id) in [("fraktur", "fraktur"), ("Kuzushiji", "japanese"), ("Hanja", "korean"),
                            ("Otto", "persianOttomanUrdu"), ("ethiopic", "Ethi"), ("Tibetan", "Tibt"),
                            ("Brahmi", "Brah"), ("Cree", "Cans"), ("Cuneiform", "Xsux"),
                            ("Other historical script", "otherHistorical")] {
            XCTAssertTrue(WritingCatalog.script.results(for: query).contains { $0.id == id }, query)
        }
    }

    func testSelectionsRemainVisibleAndCustomNamesRoundTrip() throws {
        for catalog in [WritingCatalog.language, .script] {
            XCTAssertNil(catalog.choice(for: "  "))
            XCTAssertNil(catalog.choice(for: "one\ntwo"))
            let custom = try XCTUnwrap(catalog.choice(for: "  My archive: 甲  "))
            let selected = [custom.id, catalog.entries.last!.id]
            XCTAssertEqual(catalog.entry(custom.id)?.name, "My archive: 甲")
            XCTAssertEqual(catalog.results(for: "", selected: selected).prefix(2).map(\.id), selected)
            XCTAssertEqual(catalog.results(for: "甲", selected: selected), [custom])
            XCTAssertEqual(catalog.choice(for: "my archive: 甲", selected: selected), custom)
        }
        XCTAssertEqual(WritingCatalog.language.choice(for: " German ")?.id, "de")
        XCTAssertEqual(WritingCatalog.script.choice(for: "greek")?.id, "greek")
        XCTAssertEqual(WritingCatalog.script.choice(for: "Kuzushiji")?.id, "japanese")
        XCTAssertEqual(WritingCatalog.language.choice(for: "فارسی")?.id, "fa")
    }

    func testLanguageGuidanceUsesTheAppsMeasuredExamples() {
        for code in WritingCatalog.language.measured {
            XCTAssertNotNil(WritingCatalog.language.entry(code), code)
            XCTAssertNotEqual(WritingCatalog.languageGuidanceTier(for: code), .unbenchmarked, code)
        }
        for code in ["en", "de"] {
            XCTAssertEqual(WritingCatalog.languageGuidanceTier(for: code), .broaderExamples, code)
        }
        for code in ["he", "grc", "fa", "ko"] {
            XCTAssertEqual(WritingCatalog.languageGuidanceTier(for: code), .limitedExamples, code)
        }
        for code in ["custom-Port dialect", "custom-en", "chr", "nav", "dak", "bal"] {
            XCTAssertEqual(WritingCatalog.languageGuidanceTier(for: code), .unbenchmarked, code)
        }
    }

    func testLanguagesWithoutAppEvidenceAlwaysGetPilotAdvice() throws {
        for language in ["ka", "syc", "bo", "yo"] {
            let summary = try XCTUnwrap(WritingCatalog.languageGuidanceSummary(for: [language]))
            XCTAssertFalse(WritingCatalog.language.measured.contains(language))
            XCTAssertEqual(WritingCatalog.languageGuidanceTier(for: language), .unbenchmarked, language)
            XCTAssertTrue(summary.caveat?.contains("five representative pages") == true, language)
        }
    }

    func testLanguageSummaryNamesTheLanguagesThatNeedAPilot() throws {
        XCTAssertNil(WritingCatalog.languageGuidanceSummary(for: []))
        XCTAssertNil(WritingCatalog.languageGuidanceSummary(for: ["en", "de"])?.caveat)

        let mixed = try XCTUnwrap(WritingCatalog.languageGuidanceSummary(for: ["en", "he", "no", "en", "HE"]))
        XCTAssertEqual(mixed.broader, ["English"])
        XCTAssertEqual(mixed.limited, ["Hebrew"])
        XCTAssertEqual(mixed.unbenchmarked, ["Norwegian"])
        let note = try XCTUnwrap(mixed.caveat)
        XCTAssertTrue(note.contains("limited language-specific examples for Hebrew"))
        XCTAssertTrue(note.contains("no language-specific guidance for Norwegian"))
        XCTAssertFalse(note.contains("English"))
        XCTAssertEqual(note.components(separatedBy: "five representative pages").count, 2)

        let custom = try XCTUnwrap(WritingCatalog.languageGuidanceSummary(for: ["custom-Local dialect"]))
        XCTAssertEqual(custom.unbenchmarked, ["Local dialect"])
        XCTAssertTrue(custom.caveat?.contains("Local dialect") == true)
    }
}
