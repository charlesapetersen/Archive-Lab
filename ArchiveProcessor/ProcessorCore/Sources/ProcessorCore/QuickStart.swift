public enum QuickStartChoice: String, CaseIterable, Identifiable, Sendable {
    case fastFree
    case higherAccuracyMac
    case subscription
    case cloudAPI

    public var id: String { rawValue }
}

/// User priority for Gemini model and thinking-effort routing in the Setup Wizard.
public enum GeminiRoutingPreference: String, CaseIterable, Equatable, Sendable {
    case bestMeasured
    case lowerCost
    case lessTime
}

/// Thinking effort chosen by the Setup Wizard for Gemini routes.
/// Never `.high`: High uses ~33-35x output tokens, runs 6-13x slower, and lowers strict NES on most hard scripts.
public enum GeminiEffort: String, CaseIterable, Equatable, Sendable {
    case low = "Low"
    case medium = "Medium"
}

/// The historical comparison sets used for setup and detailed comparisons.
/// The dates describe the samples, not a hard cutoff for recognizing a script.
public struct WritingProfile: Equatable, Sendable {
    public let languages: [String]
    public let scripts: Set<String>
    public let midpoint: Double?
    public let handSamples: [String]
    public let earlyPrint: Bool
    public let vertical: Bool
    public let nonLatin: Bool

    public init(languages: [String], midpoint: Double?, kurrent: Bool, fraktur: Bool,
                vertical: Bool, nonLatin: Bool, scripts: Set<String> = []) {
        self.languages = languages
        self.scripts = fraktur ? scripts.union(["fraktur"]) : scripts
        self.midpoint = midpoint
        var hands: [String] = []
        if let midpoint, midpoint < 1600 { hands.append("L7") }
        if let midpoint, (1600...1850).contains(midpoint),
           !Set(languages).isDisjoint(with: ["nl", "es", "pt"]) { hands.append("L5") }
        if kurrent || (languages.contains("de") && midpoint.map { (1500...1900).contains($0) } == true) {
            hands.append("L6")
        }
        handSamples = hands
        earlyPrint = fraktur || (midpoint.map { $0 < 1700 } == true)
        self.vertical = vertical
        self.nonLatin = nonLatin
    }

    /// Measured Antigravity CLI (`agy`) subscription route + model + effort for Gemini, driven by user preference,
    /// historical era, and language/script/material mix (`W52.proc-wizard-preference-effort-routing`).
    public struct GeminiSubscriptionRoute: Equatable, Sendable {
        public let routeID: String
        public let modelID: String
        public let effort: GeminiEffort

        public init(routeID: String, modelID: String, effort: GeminiEffort = .low) {
            self.routeID = routeID
            self.modelID = modelID
            self.effort = effort
        }

        public static let helium = Self(routeID: "gemini-helium-app", modelID: "gemini-helium-low", effort: .low)
        public static let hydrogen = Self(routeID: "gemini4-hydrogen-app", modelID: "gemini-4-hydrogen-low", effort: .low)
        public static let hydrogenMedium = Self(routeID: "gemini4-hydrogen-app", modelID: "gemini-4-hydrogen-medium", effort: .medium)
        /// Direct Gemini API default until a Helium API endpoint ships.
        public static let paidAPIDefaultModelID = "gemini-4-hydrogen"

        public var displayName: String {
            switch modelID {
            case "gemini-helium-low": return "Gemini Helium (Low)"
            case "gemini-4-hydrogen-low": return "Gemini 4 Hydrogen (Low)"
            case "gemini-4-hydrogen-medium": return "Gemini 4 Hydrogen (Medium)"
            default: return modelID
            }
        }
    }

    private static let hebrewLanguages: Set<String> = [
        "he", "yi", "lad", "jpr", "jrb", "arc", "sam", "hbo"
    ]
    private static let hebrewScripts: Set<String> = ["hebrew", "Hebr", "Samr"]
    private static let latinScripts: Set<String> = ["latin", "kurrent", "fraktur", "Latn"]
    private static let nonLatinStrata: Set<String> = ["N1", "N2", "N3", "N4", "N5", "N6"]
    /// Non-Latin scripts with paired Helium-vs-Hydrogen parity or lead across all 159 paired `ext-*.json`
    /// strata on **print** only (not handwriting): Chinese (`N65` +0.74, `E12` -0.39), Thai (`N23` +0.12),
    /// Cyrillic (`E7` +5.84 strict + 5 ties), Greek (`E8` +0.12, `N93` +0.62, `N97` +0.00, `N73` -0.53),
    /// Arabic (`N44` +4.25, `E6` -0.11, `N49` -0.55), and Devanagari (`N89` +4.73 strict).
    /// Excluded (`W46.p26-gemini-routing-latency-and-effort`): unmeasured `Laoo`/`Khmr` print and
    /// Helium-trailing print regimes where Hydrogen leads (`japanese`/`Jpan` `E18` -3.17 / `N7` -1.05,
    /// `korean`/`Kore` `N9` -2.28, `Mymr` `N24` -1.46, `persianOttomanUrdu` `N8` -1.83).
    /// Handwritten material in these scripts and all other non-Latin scripts always route to Hydrogen.
    private static let heliumPrintOnlyNonLatinScripts: Set<String> = [
        "chinese", "Hani", "Hans", "Hant",
        "Thai",
        "cyrillic", "Cyrl", "greek", "Grek", "arabic", "Arab", "devanagari", "Deva"
    ]

    private func isHebrew(effectiveScripts: Set<String>, strata: [String: Double]) -> Bool {
        let lowerLangs = Set(languages.map { $0.lowercased() })
        return !lowerLangs.isDisjoint(with: Self.hebrewLanguages)
            || !effectiveScripts.isDisjoint(with: Self.hebrewScripts)
            || (strata["N4"] ?? 0) > 0
    }

    private func hasNonLatinMaterial(effectiveScripts: Set<String>, strata: [String: Double]) -> Bool {
        nonLatin
            || effectiveScripts.contains(where: { !Self.latinScripts.contains($0) })
            || strata.contains(where: { Self.nonLatinStrata.contains($0.key) && $0.value > 0 })
    }

    /// True when the collection includes hard historical Hebrew handwriting where measured evidence
    /// supports stepping Gemini effort up from Low to Medium under Best Measured preference (never High):
    /// `N55` 17th-c. Hebrew cursive (`+10.09 pp`, `n=10`, `p=0.0545`).
    /// Registers (`L34` `-2.46 pp`), non-Latin handwriting (`N42` `-1.45 pp`), and unmeasured pre-1850
    /// Latin/European handwriting stay at Low (`W46.p26-gemini-routing-latency-and-effort`).
    public func isHardHistoricalPaleography(mix: [String: Double] = [:],
                                            strata: [String: Double] = [:],
                                            hasRegisters: Bool = false) -> Bool {
        if hasRegisters || (mix["registers"] ?? 0) > 0 {
            return false
        }
        let hasExplicitHandwriting = (mix["handwritten"] ?? 0) > 0 || (mix["mixed"] ?? 0) > 0
        guard hasExplicitHandwriting else {
            return false
        }
        let effectiveScripts = scripts.union(WritingCatalog.typicalScripts(for: languages))
        return isHebrew(effectiveScripts: effectiveScripts, strata: strata)
    }

    /// Choose Gemini thinking effort (Low vs Medium; never High) consistently for both Antigravity subscription
    /// and direct Gemini API routes from user preference, historical era, and script/material mix.
    public func geminiEffort(preference: GeminiRoutingPreference = .bestMeasured,
                             mix: [String: Double] = [:],
                             strata: [String: Double] = [:],
                             hasRegisters: Bool = false) -> GeminiEffort {
        guard preference == .bestMeasured else { return .low }
        return isHardHistoricalPaleography(mix: mix, strata: strata, hasRegisters: hasRegisters) ? .medium : .low
    }

    /// Choose the Gemini model and effort on Antigravity subscription (`agy`) from user preference, historical era,
    /// language/script, and material mix (`W52.proc-gemini-helium-no-default-routing`,
    /// `W52.proc-wizard-preference-effort-routing`, re-audited in `W46.p26-gemini-routing-latency-and-effort`) —
    /// no single fixed Gemini default:
    /// - Best quality + historical Hebrew handwriting -> `gemini-4-hydrogen-medium` (never High).
    /// - Otherwise (Low effort across routine `bestMeasured`, `lowerCost`, and `lessTime`):
    ///   - `gemini-helium-low` on modern Latin typewritten/mixed batches, Fraktur print (`L59` +3.37 pp),
    ///     and positively identified paired-measured print-only non-Latin scripts where Helium ties or leads
    ///     Hydrogen (matched paired Owner-96 latency: 17.11 s/p vs 17.17 s/p; no confirmed weekly quota discount).
    ///   - `gemini-4-hydrogen-low` for general Latin print (Owner-96 app-request printed 96.26% vs Helium 95.24%,
    ///     p=0.039), Helium-trailing non-Latin print (Japanese, Korean, Burmese, Persian/Ottoman/Urdu), Hebrew,
    ///     registers/tabular handwriting, low-resource or unidentified non-Latin scripts, and unmeasured
    ///     handwritten non-Latin scripts.
    /// Pass `hasRegisters` when the mix already groups registers with forms for scoring.
    public func geminiSubscriptionRoute(preference: GeminiRoutingPreference = .bestMeasured,
                                        mix: [String: Double] = [:],
                                        strata: [String: Double] = [:],
                                        hasRegisters: Bool = false) -> GeminiSubscriptionRoute {
        if geminiEffort(preference: preference, mix: mix, strata: strata, hasRegisters: hasRegisters) == .medium {
            return .hydrogenMedium
        }

        let effectiveScripts = scripts.union(WritingCatalog.typicalScripts(for: languages))
        if isHebrew(effectiveScripts: effectiveScripts, strata: strata) {
            return .hydrogen
        }

        let hasFormsOrTables = (mix["forms"] ?? 0) > 0 || (strata["L4"] ?? 0) > 0
        let hasHandwriting = (mix["handwritten"] ?? 0) > 0 || (mix["mixed"] ?? 0) > 0 || !handSamples.isEmpty
        if hasRegisters || (mix["registers"] ?? 0) > 0 || (hasFormsOrTables && hasHandwriting) {
            return .hydrogen
        }

        if effectiveScripts.contains(where: { !Self.latinScripts.contains($0) && !Self.heliumPrintOnlyNonLatinScripts.contains($0) }) {
            return .hydrogen
        }

        let isNonLatin = hasNonLatinMaterial(effectiveScripts: effectiveScripts, strata: strata)
        let isPrintOnly = (mix["printed"] ?? 0) > 0 && !mix.contains { $0.key != "printed" && $0.value > 0 }
        if isNonLatin {
            if !isPrintOnly || hasHandwriting || effectiveScripts.isEmpty {
                return .hydrogen
            }
            return .helium
        }

        // A language can suggest several scripts. Fraktur print requires an explicit choice.
        if isPrintOnly && !scripts.contains("fraktur") {
            return .hydrogen
        }

        return .helium
    }

    /// Choose only a batch reader included in the same storage plan shown by Settings.
    public func batchReader(in plan: LocalAIPlan, installed: Set<LocalAIPlan.Model>,
                            handwritten: Bool) -> LocalAIPlan.Model? {
        let order: [LocalAIPlan.Model]
        if vertical || nonLatin { order = [.qwenVL, .qwen9, .lightOn] }
        else if handwritten || !handSamples.isEmpty { order = [.lightOn, .qwenVL, .qwen9] }
        else { order = [.qwen9, .qwenVL, .lightOn] }
        return order.first(where: installed.contains) ?? order.first(where: plan.selected.contains)
    }
}
