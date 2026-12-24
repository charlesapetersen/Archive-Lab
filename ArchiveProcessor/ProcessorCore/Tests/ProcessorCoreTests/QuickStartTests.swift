import ProcessorCore
import XCTest

final class QuickStartTests: XCTestCase {
    private func writing(_ languages: [String] = [], year: Double? = nil, kurrent: Bool = false,
                         fraktur: Bool = false, vertical: Bool = false, nonLatin: Bool = false,
                         scripts: Set<String> = [], historicalHebrewHandwriting: Bool = false) -> WritingProfile {
        WritingProfile(languages: languages, midpoint: year, kurrent: kurrent, fraktur: fraktur,
                       vertical: vertical, nonLatin: nonLatin, scripts: scripts,
                       hasHistoricalHebrewHandwriting: historicalHebrewHandwriting)
    }

    func testGeminiSubscriptionDistinguishesExplicitFrakturFromGermanLanguage() {
        let printOnly: [String: Double] = ["printed": 100]
        XCTAssertEqual(writing(["da"], fraktur: true).geminiSubscriptionRoute(mix: printOnly), .helium)
        XCTAssertEqual(writing(fraktur: true).geminiSubscriptionRoute(mix: printOnly), .helium)
        XCTAssertEqual(writing(["de"], year: 1980).geminiSubscriptionRoute(mix: printOnly), .hydrogen)
        XCTAssertEqual(writing(["en"], year: 1650).geminiSubscriptionRoute(mix: printOnly), .hydrogen)
    }

    func testGeminiSubscriptionPreferenceEraAndEffortRouting() {
        // No single fixed Gemini default (W52.proc-gemini-helium-no-default-routing, re-audited in
        // W46.p26-gemini-routing-latency-and-effort): Best Measured routes modern Latin typewritten/mixed,
        // Fraktur print, and paired-measured print-only non-Latin where Helium ties/leads Hydrogen
        // (Chinese, Thai, Cyrillic, Greek, Arabic, Devanagari) to Helium Low, while keeping general Latin
        // print (Owner-96 app-request printed -1.02 pp, p=0.039), Helium-trailing non-Latin print
        // (Japanese, Korean, Burmese, Persian/Ottoman/Urdu), unmeasured print (Lao, Khmer), Hebrew,
        // registers/tabular, low-resource non-Latin, and unmeasured handwritten non-Latin on Hydrogen Low.
        XCTAssertEqual(writing().geminiSubscriptionRoute(), .helium)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(mix: ["handwritten": 16, "printed": 28, "typewritten": 50]), .helium)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(mix: ["typewritten": 100]), .helium)
        XCTAssertEqual(writing(["en"], year: 1920).geminiSubscriptionRoute(mix: ["handwritten": 100]), .helium)
        XCTAssertEqual(writing(["de"], fraktur: true, scripts: ["fraktur"]).geminiSubscriptionRoute(mix: ["printed": 100]), .helium)
        XCTAssertEqual(writing(["en"], year: 1780).geminiSubscriptionRoute(mix: ["printed": 100]), .hydrogen)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(mix: ["printed": 100]), .hydrogen)
        XCTAssertEqual(writing(["he"]).geminiSubscriptionRoute(mix: ["printed": 100]), .hydrogen)

        // Best Measured + historical Hebrew handwriting -> Hydrogen Medium (never High).
        // Registers (L34 -2.46 pp), non-Latin handwriting (N42 -1.45 pp), and unmeasured pre-1850 Latin
        // handwriting do NOT auto-escalate to Medium (Pass 26 finding 4).
        XCTAssertEqual(writing(["he"], year: 1650, historicalHebrewHandwriting: true).geminiSubscriptionRoute(mix: ["handwritten": 100]), .hydrogenMedium)
        XCTAssertEqual(writing(["he"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["registers": 100]), .hydrogen)
        XCTAssertEqual(writing(["he"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["forms": 100], hasRegisters: true), .hydrogen)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["registers": 100]), .hydrogen)
        XCTAssertEqual(writing(["yi"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["mixed": 100]), .hydrogen)
        XCTAssertEqual(writing(nonLatin: true, scripts: ["hebrew"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 50, "printed": 50]), .hydrogen)
        XCTAssertEqual(writing().geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 100], strata: ["N4": 50]), .hydrogen)
        XCTAssertEqual(writing(["en"], year: 1780).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 100]), .helium)
        XCTAssertEqual(writing(["de"], year: 1820, kurrent: true).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 100]), .helium)
        XCTAssertEqual(writing(kurrent: true).geminiSubscriptionRoute(preference: .bestMeasured), .helium)
        XCTAssertEqual(writing(["am"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 100]), .hydrogen)
        XCTAssertEqual(writing(["chr"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 100]), .hydrogen)
        XCTAssertEqual(writing(["ru"], nonLatin: true, scripts: ["cyrillic"]).geminiSubscriptionRoute(preference: .bestMeasured, mix: ["handwritten": 100]), .hydrogen)

        // Lower Cost: Helium Low on modern Latin typewritten/mixed, Fraktur print, and paired-measured
        // print-only non-Latin where Helium ties/leads Hydrogen (Chinese, Thai, Cyrillic, Greek, Arabic, Devanagari);
        // Hydrogen Low on general Latin print, Helium-trailing print (Japanese, Korean, Burmese, Persian/Ottoman/Urdu),
        // unmeasured print (Lao, Khmer), Hebrew, tabular/registers handwriting, low-resource non-Latin, and unmeasured hands.
        XCTAssertEqual(writing().geminiSubscriptionRoute(preference: .lowerCost), .helium)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["handwritten": 16, "printed": 28, "typewritten": 50]), .helium)
        XCTAssertEqual(writing(["zh"], nonLatin: true, scripts: ["chinese"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .helium)
        XCTAssertEqual(writing(["th"], nonLatin: true, scripts: ["Thai"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .helium)
        XCTAssertEqual(writing(["ru"], nonLatin: true, scripts: ["cyrillic"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .helium)
        XCTAssertEqual(writing(["el"], nonLatin: true, scripts: ["greek"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .helium)
        XCTAssertEqual(writing(["ar"], nonLatin: true, scripts: ["arabic"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .helium)
        XCTAssertEqual(writing(["hi"], nonLatin: true, scripts: ["devanagari"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .helium)
        XCTAssertEqual(writing(["en"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["forms": 100]), .helium)

        // Helium-trailing print scripts & unmeasured print scripts route to Hydrogen (Pass 26 finding 3)
        XCTAssertEqual(writing(["ja"], vertical: true, nonLatin: true, scripts: ["japanese"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .hydrogen)
        XCTAssertEqual(writing(["ko"], nonLatin: true, scripts: ["korean"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .hydrogen)
        XCTAssertEqual(writing(["my"], nonLatin: true, scripts: ["Mymr"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .hydrogen)
        XCTAssertEqual(writing(["fa"], nonLatin: true, scripts: ["persianOttomanUrdu"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .hydrogen)
        XCTAssertEqual(writing(["lo"], nonLatin: true, scripts: ["Laoo"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .hydrogen)
        XCTAssertEqual(writing(["km"], nonLatin: true, scripts: ["Khmr"]).geminiSubscriptionRoute(preference: .lowerCost, mix: ["printed": 100]), .hydrogen)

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
        let identified = writing(["he"], historicalHebrewHandwriting: true)
        XCTAssertEqual(identified.geminiEffort(), .medium)
        XCTAssertEqual(identified.geminiEffort(preference: .lowerCost), .low)
        XCTAssertEqual(identified.geminiEffort(preference: .lessTime), .low)
        XCTAssertEqual(identified.geminiEffort(hasRegisters: true), .low)
        XCTAssertEqual(identified.geminiSubscriptionRoute(mix: ["registers": 100]), .hydrogen)
        // S-416: historicalHebrewHandwriting alone without Hebrew in the profile must never force Medium
        let englishPrinted = writing(["en"], historicalHebrewHandwriting: true)
        XCTAssertEqual(englishPrinted.geminiEffort(), .low)
        XCTAssertEqual(englishPrinted.geminiSubscriptionRoute(mix: ["printed": 100]), .hydrogen)
        let untaggedHand = writing(historicalHebrewHandwriting: true)
        XCTAssertEqual(untaggedHand.geminiEffort(), .low)
        XCTAssertEqual(untaggedHand.geminiSubscriptionRoute(mix: ["handwritten": 100]), .helium)
        // Hebrew script (without language) or N4 stratum still qualifies when explicitly identified
        let hebrewScript = writing(nonLatin: true, scripts: ["hebrew"], historicalHebrewHandwriting: true)
        XCTAssertEqual(hebrewScript.geminiEffort(), .medium)
        XCTAssertEqual(hebrewScript.geminiSubscriptionRoute(mix: ["handwritten": 100]), .hydrogenMedium)
        XCTAssertEqual(untaggedHand.geminiSubscriptionRoute(mix: ["handwritten": 100], strata: ["N4": 100]), .hydrogenMedium)
        XCTAssertEqual(writing(["he"]).geminiEffort(), .low)
        XCTAssertEqual(writing(["he"], year: 2020).geminiEffort(), .low)
        XCTAssertEqual(writing(["he"], year: 1650).geminiEffort(), .low)
        XCTAssertEqual(writing(["en"], year: 1800).geminiEffort(), .low)
        XCTAssertEqual(writing(["chr"]).geminiEffort(), .low)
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
