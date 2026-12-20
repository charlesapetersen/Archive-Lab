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

    func testLanguageGuidanceTiersCoverScholarlyAndBasicPlansWithoutOverlap() {
        XCTAssertTrue(WritingCatalog.tier1LanguageCodes.isDisjoint(with: WritingCatalog.tier2LanguageCodes))
        for code in WritingCatalog.tier1LanguageCodes.union(WritingCatalog.tier2LanguageCodes) {
            XCTAssertNotNil(WritingCatalog.language.entry(code), "Expected \(code) in WritingCatalog.language")
        }
        // Tier 1.a & 1.b scholarly languages + historical variants
        for code in ["en", "de", "fr", "es", "la", "grc", "el", "ar", "he", "arc", "jrb", "zh", "lzh",
                     "ja", "fa", "tr", "ota", "sa", "hi", "hy", "syc", "bo", "ur", "ta", "vi", "ko", "gez", "am", "cop", "th"] {
            XCTAssertEqual(WritingCatalog.languageGuidanceTier(for: code), .tier1FullScholarly, code)
        }
        // Tier 2 Top 40 (non-Tier 1) + UN national languages
        for code in ["mr", "te", "tl", "fil", "ha", "jv", "gu", "my", "fi", "no", "nb", "nn", "hr",
                     "si", "mg", "mi", "sr", "km", "zu", "xh", "cy", "qu"] {
            XCTAssertEqual(WritingCatalog.languageGuidanceTier(for: code), .tier2Basic, code)
        }
        // Outside Tier 1 & Tier 2 and custom entries
        for code in ["custom-Port dialect", "custom-en", "chr", "nav", "dak", "bal"] {
            XCTAssertEqual(WritingCatalog.languageGuidanceTier(for: code), .unbenchmarked, code)
        }
    }

    func testLanguageGuidanceSummaryReflectsConfidenceLevels() throws {
        XCTAssertNil(WritingCatalog.languageGuidanceSummary(for: []))

        let t1 = try XCTUnwrap(WritingCatalog.languageGuidanceSummary(for: ["de", "grc"]))
        XCTAssertEqual(t1.lowestConfidenceTier, .tier1FullScholarly)
        XCTAssertFalse(t1.isMixed)
        XCTAssertTrue(t1.headline.contains("Tier 1"))
        XCTAssertTrue(t1.headline.contains("Higher confidence"))
        XCTAssertNil(t1.caveat)

        let t2 = try XCTUnwrap(WritingCatalog.languageGuidanceSummary(for: ["no", "fi"]))
        XCTAssertEqual(t2.lowestConfidenceTier, .tier2Basic)
        XCTAssertFalse(t2.isMixed)
        XCTAssertTrue(t2.headline.contains("Tier 2"))
        XCTAssertTrue(t2.headline.contains("Basic confidence"))
        XCTAssertTrue(t2.caveat?.contains("Tier 2") == true)
        XCTAssertTrue(t2.caveat?.contains("Norwegian") == true)

        let mixed = try XCTUnwrap(WritingCatalog.languageGuidanceSummary(for: ["en", "no", "en"]))
        XCTAssertEqual(mixed.tier1, ["English"])
        XCTAssertEqual(mixed.tier2, ["Norwegian"])
        XCTAssertTrue(mixed.isMixed)
        XCTAssertEqual(mixed.lowestConfidenceTier, .tier2Basic)
        XCTAssertTrue(mixed.headline.contains("Tier 1"))
        XCTAssertTrue(mixed.headline.contains("Tier 2"))
        XCTAssertTrue(mixed.compactNote.contains("mixed"))
        XCTAssertTrue(mixed.caveat?.contains("Norwegian") == true)

        let unbenchmarked = try XCTUnwrap(WritingCatalog.languageGuidanceSummary(for: ["custom-Local dialect"]))
        XCTAssertEqual(unbenchmarked.lowestConfidenceTier, .unbenchmarked)
        XCTAssertEqual(unbenchmarked.unbenchmarked, ["Local dialect"])
        XCTAssertTrue(unbenchmarked.caveat?.contains("No language-specific benchmark coverage") == true)
    }
}
