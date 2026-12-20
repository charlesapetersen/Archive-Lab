import XCTest
@testable import ProcessorCore

/// W52.proc-mac-adaptive-ram-profiles: verifies RAM-adaptive local-model ceilings, item-field request sizing,
/// and gating across simulated Mac hardware tiers (<16 GB, 16–18 GB, 24 GB, 32+ GB).
final class MacLocalModelProfileTests: XCTestCase {
    func testBelowMinimumTierCleanlyGatesLocalModels() {
        for gb in [0.0, 4, 8, 12, 15, 15.9] {
            let p = MacLocalModelProfile.forMemoryGB(gb)
            XCTAssertEqual(p.tier, .belowMinimum, "\(gb) GB")
            XCTAssertFalse(p.supportsLocalModels, "\(gb) GB")
            XCTAssertEqual(p.memoryCeilingGB, 0, "\(gb) GB")
            XCTAssertFalse(p.advisesClosingOtherApps, "\(gb) GB")
            XCTAssertEqual(p.itemFieldHeadPages, 4, "\(gb) GB")
            XCTAssertEqual(p.itemFieldImageLongSide, 1024, "\(gb) GB")
            XCTAssertTrue(p.itemFieldCostNote.contains("16 GB"), p.itemFieldCostNote)
            XCTAssertTrue(p.itemFieldCostNote.contains("Apple Vision"), p.itemFieldCostNote)
        }
    }

    func testCompactTierStaysComfortableWithoutSwap() {
        for gb in [16.0, 18, 20] {
            let p = MacLocalModelProfile.forMemoryGB(gb)
            XCTAssertEqual(p.tier, .compact, "\(gb) GB")
            XCTAssertTrue(p.supportsLocalModels, "\(gb) GB")
            XCTAssertEqual(p.memoryCeilingGB, 10.0, "\(gb) GB")
            XCTAssertEqual(p.itemFieldHeadPages, 4, "\(gb) GB")
            XCTAssertEqual(p.itemFieldImageLongSide, 1024, "\(gb) GB")
            XCTAssertEqual(p.advisesClosingOtherApps, gb < 18, "\(gb) GB")
            XCTAssertTrue(p.itemFieldCostNote.contains("1024 px"), p.itemFieldCostNote)
            XCTAssertTrue(p.itemFieldCostNote.contains("4+2 pages"), p.itemFieldCostNote)
            XCTAssertTrue(p.itemFieldCostNote.contains("~8.6 GB"), p.itemFieldCostNote)
        }
    }

    func testStandard24GBTierUnlocksFullItemFieldsAndHigherCeiling() {
        let p = MacLocalModelProfile.forMemoryGB(24)
        XCTAssertEqual(p.tier, .standard)
        XCTAssertTrue(p.supportsLocalModels)
        XCTAssertEqual(p.memoryCeilingGB, 16.0)
        XCTAssertEqual(p.itemFieldHeadPages, 8)
        XCTAssertEqual(p.itemFieldImageLongSide, 1280)
        XCTAssertFalse(p.advisesClosingOtherApps)
        XCTAssertTrue(p.itemFieldCostNote.contains("1280 px"), p.itemFieldCostNote)
        XCTAssertTrue(p.itemFieldCostNote.contains("8+2 pages"), p.itemFieldCostNote)
        XCTAssertTrue(p.itemFieldCostNote.contains("~10.6 GB"), p.itemFieldCostNote)
    }

    func testSpaciousTierScalesCeilingMonotonicallyWithHeadroom() {
        let expected: [(Double, Double)] = [
            (32, 22), (36, 26), (48, 36), (64, 48), (96, 72), (128, 96),
        ]
        var previousCeiling = MacLocalModelProfile.forMemoryGB(24).memoryCeilingGB
        for (gb, ceiling) in expected {
            let p = MacLocalModelProfile.forMemoryGB(gb)
            XCTAssertEqual(p.tier, .spacious, "\(gb) GB")
            XCTAssertTrue(p.supportsLocalModels, "\(gb) GB")
            XCTAssertEqual(p.memoryCeilingGB, ceiling, "\(gb) GB")
            XCTAssertGreaterThan(p.memoryCeilingGB, previousCeiling, "\(gb) GB")
            XCTAssertLessThanOrEqual(p.memoryCeilingGB, gb - 10.0, "\(gb) GB headroom")
            XCTAssertLessThanOrEqual(p.memoryCeilingGB, gb * 0.75, "\(gb) GB Metal wired limit")
            XCTAssertEqual(p.itemFieldHeadPages, 8, "\(gb) GB")
            XCTAssertEqual(p.itemFieldImageLongSide, 1280, "\(gb) GB")
            XCTAssertFalse(p.advisesClosingOtherApps, "\(gb) GB")
            previousCeiling = p.memoryCeilingGB
        }
    }

    func testPhysicalMemoryBytesConversion() {
        let gib: UInt64 = 1_073_741_824
        for gb in [8, 16, 18, 24, 32, 36, 48, 64, 128] {
            XCTAssertEqual(MacLocalModelProfile.physicalMemoryGB(bytes: UInt64(gb) * gib), Double(gb))
        }
    }

    func testItemFieldExtractorAdaptsCapAndPromptByProfile() {
        let eleven = Array(0..<11)
        let compact = MacLocalModelProfile.forMemoryGB(18)
        let spacious = MacLocalModelProfile.forMemoryGB(32)

        XCTAssertEqual(ItemFieldExtractor.macHeadPages(for: compact), 4)
        XCTAssertEqual(ItemFieldExtractor.macHeadPages(for: spacious), 8)
        XCTAssertEqual(ItemFieldExtractor.capped(eleven, head: compact.itemFieldHeadPages), [0, 1, 2, 3, 9, 10])
        XCTAssertEqual(ItemFieldExtractor.capped(eleven, head: spacious.itemFieldHeadPages), [0, 1, 2, 3, 4, 5, 6, 7, 9, 10])

        let compactPrompt = ItemFieldExtractor.macPrompt(marked: "TEXT", images: true, headPages: compact.itemFieldHeadPages)
        let spaciousPrompt = ItemFieldExtractor.macPrompt(marked: "TEXT", images: true, headPages: spacious.itemFieldHeadPages)
        XCTAssertTrue(compactPrompt.contains("for a long document the first 4 and the last 2)"))
        XCTAssertTrue(spaciousPrompt.contains("for a long document the first 8 and the last 2)"))
        XCTAssertEqual(spaciousPrompt, ItemFieldExtractor.template.replacingOccurrences(of: "{text}", with: "TEXT"))
    }
}
