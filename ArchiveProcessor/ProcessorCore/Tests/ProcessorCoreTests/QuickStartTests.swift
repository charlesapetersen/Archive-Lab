import ProcessorCore
import XCTest

final class QuickStartTests: XCTestCase {
    private func writing(_ languages: [String] = [], year: Double? = nil, kurrent: Bool = false,
                         fraktur: Bool = false, vertical: Bool = false, nonLatin: Bool = false,
                         scripts: Set<String> = []) -> WritingProfile {
        WritingProfile(languages: languages, midpoint: year, kurrent: kurrent, fraktur: fraktur,
                       vertical: vertical, nonLatin: nonLatin, scripts: scripts)
    }

    func testGeminiSubscriptionPreferenceEraAndEffortRouting() {
        // No single fixed Gemini default (W52.proc-gemini-helium-no-default-routing):
        // Best Measured routes routine clean/modern Latin & paired-measured print-only non-Latin to Helium Low
        // (~1.22x weekly quota savings, matched paired Owner-96 latency), while keeping Hebrew, registers/tabular,
        // low-resource non-Latin, and unmeasured handwritten non-Latin on Hydrogen Low.
        XCTAssertEqual(writing().geminiSubscriptionRoute(), .helium)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(mix: ["handwritten": 16, "printed": 28, "typewritten": 50]), .helium)
        XCTAssertEqual(writing(["en"], year: 1920).geminiSubscriptionRoute(mix: ["handwritten": 100]), .helium)
        XCTAssertEqual(writing(["ja"], vertical: true, nonLatin: true, scripts: ["japanese"]).geminiSubscriptionRoute(mix: ["printed": 100]), .helium)
        XCTAssertEqual(writing(["he"]).geminiSubscriptionRoute(mix: ["printed": 100]), .hydrogen)
        XCTAssertEqual(writing(["en"], year: 1780).geminiSubscriptionRoute(mix: ["printed": 100]), .helium)

        // Best Measured + hard historical handwriting / paleography -> Hydrogen Medium (never High)
        XCTAssertEqual(writing(["he"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 100]), .hydrogenMedium)
        XCTAssertEqual(writing(["he"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["registers": 100]), .hydrogenMedium)
        XCTAssertEqual(writing(["he"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["forms": 100], hasRegisters: true), .hydrogenMedium)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["registers": 100]), .hydrogen)
        XCTAssertEqual(writing(["yi"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["mixed": 100]), .hydrogenMedium)
        XCTAssertEqual(writing(nonLatin: true, scripts: ["hebrew"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 50, "printed": 50]), .hydrogenMedium)
        XCTAssertEqual(writing().geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 100], strata: ["N4": 50]), .hydrogenMedium)
        XCTAssertEqual(writing(["en"], year: 1780).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 100]), .hydrogenMedium)
        XCTAssertEqual(writing(["de"], year: 1820, kurrent: true).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 100]), .hydrogenMedium)
        XCTAssertEqual(writing(kurrent: true).geminiSubscriptionRoute(preference: .bestMeasured), .hydrogenMedium)
        XCTAssertEqual(writing(["am"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 100]), .hydrogenMedium)
        XCTAssertEqual(writing(["ru"], nonLatin: true, scripts: ["cyrillic"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 100]), .hydrogenMedium)

        // Lower Cost / save quota: Helium Low on clean/modern Latin and paired-measured print-only non-Latin;
        // Hydrogen Low on Hebrew, tabular/registers handwriting, low-resource non-Latin, and unmeasured handwritten non-Latin.
        XCTAssertEqual(writing().geminiSubscriptionRoute(preference: .lowerCost), .helium)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["handwritten": 16, "printed": 28, "typewritten": 50]), .helium)
        XCTAssertEqual(writing(["ja"], vertical: true, nonLatin: true, scripts: ["japanese"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .helium)
        XCTAssertEqual(writing(["zh"], nonLatin: true, scripts: ["chinese"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .helium)
        XCTAssertEqual(writing(["my"], nonLatin: true, scripts: ["Mymr"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .helium)
        XCTAssertEqual(writing(["ru"], nonLatin: true, scripts: ["cyrillic"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .helium)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["forms": 100]), .helium)

        // Unmeasured handwritten Cyrillic, Greek, Arabic/Persian, Devanagari stay on Hydrogen even under Lower Cost (Pass 25 finding 3)
        XCTAssertEqual(writing(["ru"], nonLatin: true, scripts: ["cyrillic"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["handwritten": 100]), .hydrogen)
        XCTAssertEqual(writing(["el"], nonLatin: true, scripts: ["greek"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["handwritten": 100]), .hydrogen)
        XCTAssertEqual(writing(["ar"], nonLatin: true, scripts: ["arabic"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["handwritten": 100]), .hydrogen)
        XCTAssertEqual(writing(["fa"], nonLatin: true, scripts: ["persianOttomanUrdu"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["mixed": 100]), .hydrogen)
        XCTAssertEqual(writing(["hi"], nonLatin: true, scripts: ["devanagari"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["handwritten": 100]), .hydrogen)

        // Hebrew, registers/tabular handwriting, and hard low-resource non-Latin stay on Hydrogen Low under Lower Cost
        XCTAssertEqual(writing(["he"]).geminiSubscriptionRoute(preference: .lowerCost), .hydrogen)
        XCTAssertEqual(writing(["he"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["handwritten": 100]), .hydrogen)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["registers": 50, "printed": 50]), .hydrogen)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["forms": 50], hasRegisters: true), .hydrogen)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["forms": 50, "handwritten": 50]), .hydrogen)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["forms": 40, "mixed": 60]), .hydrogen)
        XCTAssertEqual(writing(["am"]).geminiSubscriptionRoute(preference: .lowerCost), .hydrogen)
        XCTAssertEqual(writing(["chr"]).geminiSubscriptionRoute(preference: .lowerCost), .hydrogen)
        XCTAssertEqual(writing(["hy"]).geminiSubscriptionRoute(preference: .lowerCost), .hydrogen)
        XCTAssertEqual(writing(nonLatin: true, scripts: ["Ethi"]).geminiSubscriptionRoute(preference: .lowerCost), .hydrogen)
        XCTAssertEqual(writing(nonLatin: true, scripts: ["Cher"]).geminiSubscriptionRoute(preference: .lowerCost), .hydrogen)
        XCTAssertEqual(writing(nonLatin: true, scripts: ["Tibt"]).geminiSubscriptionRoute(preference: .lowerCost), .hydrogen)
        XCTAssertEqual(writing(nonLatin: true, scripts: ["otherHistorical"]).geminiSubscriptionRoute(preference: .lowerCost), .hydrogen)
        // Non-Latin material without a positively identified eligible script stays on Hydrogen even under Lower Cost
        XCTAssertEqual(writing(nonLatin: true).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .hydrogen)
        XCTAssertEqual(writing().geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100], strata: ["N1": 100]), .hydrogen)

        // Less Time stays Low (never Medium) and preserves per-material Helium vs Hydrogen routing (paired 17.11 vs 17.17 s/p)
        XCTAssertEqual(writing().geminiSubscriptionRoute(preference: .lessTime), .helium)
        XCTAssertEqual(writing(["he"]).geminiSubscriptionRoute(preference: .lessTime, mix: ["handwritten": 100]), .hydrogen)
        XCTAssertEqual(writing(["en"], year: 1750).geminiSubscriptionRoute(preference: .lessTime, mix: ["handwritten": 100]), .helium)

        // Direct API effort helper matches subscription effort cleanly (Low vs Medium, never High)
        XCTAssertEqual(writing(["he"]).geminiEffort(preference: .bestMeasured, mix: ["handwritten": 100]), .medium)
        XCTAssertEqual(writing(["he"]).geminiEffort(preference: .lowerCost, mix: ["handwritten": 100]), .low)
        XCTAssertEqual(writing(["he"]).geminiEffort(preference: .lessTime, mix: ["handwritten": 100]), .low)
        XCTAssertEqual(writing(["he"]).geminiEffort(preference: .bestMeasured, mix: ["printed": 100]), .low)
        XCTAssertEqual(writing(["en"], year: 1800).geminiEffort(preference: .bestMeasured, mix: ["handwritten": 100]), .medium)
        XCTAssertEqual(writing(["en"], year: 1920).geminiEffort(preference: .bestMeasured, mix: ["handwritten": 100]), .low)

        XCTAssertEqual(WritingProfile.GeminiSubscriptionRoute.paidAPIDefaultModelID, "gemini-4-hydrogen")
    }

    func testHistoricalSamplesAndReaderPriority() {
        XCTAssertEqual(writing(["de"], year: 1550).handSamples, ["L7", "L6"])
        XCTAssertEqual(writing(["nl", "es"], year: 1850).handSamples, ["L5"])
        XCTAssertEqual(writing(["de"], year: 1901).handSamples, [])
        XCTAssertTrue(writing(year: 1699).earlyPrint)
        XCTAssertFalse(writing(year: 1700).earlyPrint)
        let all = LocalAIPlan(budgetMB: 24000, enabled: [.reading, .alternatives],
                              sizes: [.qwen9: 6000, .qwenVL: 5800, .lightOn: 5200], installed: [])
        for profile in [writing(kurrent: true), writing(["de"], year: 1890)] {
            XCTAssertEqual(profile.batchReader(in: all, installed: [], handwritten: false), .lightOn)
        }
        for profile in [writing(vertical: true), writing(nonLatin: true)] {
            XCTAssertEqual(profile.batchReader(in: all, installed: [], handwritten: false), .qwenVL)
        }
        XCTAssertEqual(writing().batchReader(in: all, installed: [], handwritten: false), .qwen9)
        XCTAssertEqual(writing().batchReader(in: all, installed: [], handwritten: true), .lightOn)
    }

    func testReaderUsesTheDisplayedBudgetAndReusesInstalledModels() {
        for gb in 0...25 {
            let plan = LocalAIPlan(budgetMB: gb * 1000, enabled: [.reading, .alternatives, .breaks],
                                   sizes: [.qwen9: 6000, .qwenVL: 5800, .ovis: 1700, .segmenter: 2700], installed: [])
            XCTAssertLessThanOrEqual(plan.downloadMB, gb * 1000)
            let reader = writing().batchReader(in: plan, installed: [], handwritten: true)
            XCTAssertEqual(reader != nil, plan.selected.contains(where: \.batchReader))
            if let reader { XCTAssertTrue(plan.selected.contains(reader) && reader.batchReader) }
        }
        let installed = LocalAIPlan(budgetMB: 0, enabled: [], sizes: [:], installed: [.qwenVL])
        XCTAssertEqual(writing().batchReader(in: installed, installed: [.qwenVL], handwritten: false), .qwenVL)
    }

    func testWizardOfferedOnceAcrossWindows() {
        var host = FirstLaunchOnboarding()
        XCTAssertEqual(host.takeNextSheet(needsGeneralInterview: true, needsKeyWizard: true), .generalInterview)
        XCTAssertNil(host.takeNextSheet(needsGeneralInterview: true, needsKeyWizard: true))
        host.sheetDidDismiss()
        XCTAssertNil(host.takeNextSheet(needsGeneralInterview: false, needsKeyWizard: true))
    }
}
