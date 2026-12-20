import Foundation

/// The benchmark coverage tier and guidance confidence Archive Processor can offer for a language,
/// aligned with ArchiveOCRBench (`ArchiveOCRBench/data/bench_coverage_plan.json`).
public enum LanguageGuidanceTier: Int, CaseIterable, Comparable, Sendable {
    /// Tier 1 — full scholarly coverage (major scholarly languages, Tier 1.a & 1.b):
    /// multi-period, multi-material benchmark coverage spanning print, typescript, and handwriting.
    case tier1FullScholarly = 1
    /// Tier 2 — basic coverage (World's 40 largest written-tradition languages and other
    /// UN-recognized national/official languages not in Tier 1): baseline benchmark coverage
    /// with fewer historical periods and hands.
    case tier2Basic = 2
    /// Outside Tier 1 and Tier 2 (smaller, regional, or custom languages):
    /// no language-specific benchmark tier; guidance falls back to script and general material estimates.
    case unbenchmarked = 3

    public static func < (lhs: Self, rhs: Self) -> Bool {
        lhs.rawValue < rhs.rawValue
    }

    public var pickerSectionTitle: String {
        switch self {
        case .tier1FullScholarly: "Tier 1 — Full scholarly coverage"
        case .tier2Basic: "Tier 2 — Basic coverage"
        case .unbenchmarked: "Other languages (no language-specific guidance)"
        }
    }

    public var pickerSectionSubtitle: String {
        switch self {
        case .tier1FullScholarly:
            "Higher confidence · multi-period print & handwriting coverage"
        case .tier2Basic:
            "Basic confidence · baseline coverage; spot-check older hands"
        case .unbenchmarked:
            "General estimate only · script & material fallback; pilot 5 pages"
        }
    }

    public var shortLabel: String {
        switch self {
        case .tier1FullScholarly: "Tier 1 · Full scholarly"
        case .tier2Basic: "Tier 2 · Basic"
        case .unbenchmarked: "No language-specific coverage"
        }
    }

    public var confidenceLabel: String {
        switch self {
        case .tier1FullScholarly: "Higher confidence"
        case .tier2Basic: "Basic confidence"
        case .unbenchmarked: "General estimate only"
        }
    }
}

/// Summarizes the coverage tiers and guidance confidence across a user's selected languages.
public struct LanguageGuidanceSummary: Equatable, Sendable {
    public let tier1: [String]
    public let tier2: [String]
    public let unbenchmarked: [String]

    public var lowestConfidenceTier: LanguageGuidanceTier {
        if !unbenchmarked.isEmpty { return .unbenchmarked }
        if !tier2.isEmpty { return .tier2Basic }
        return .tier1FullScholarly
    }

    public var isMixed: Bool {
        let nonEmpty = [!tier1.isEmpty, !tier2.isEmpty, !unbenchmarked.isEmpty].filter { $0 }.count
        return nonEmpty > 1
    }

    public var headline: String {
        if !isMixed {
            switch lowestConfidenceTier {
            case .tier1FullScholarly:
                return "Tier 1 — Full scholarly coverage · Higher confidence"
            case .tier2Basic:
                return "Tier 2 — Basic coverage · Basic confidence"
            case .unbenchmarked:
                return "No language-specific coverage · General estimate only"
            }
        }
        if unbenchmarked.isEmpty {
            return "Mixed coverage · Tier 1 (higher confidence) & Tier 2 (basic confidence)"
        }
        return "Mixed coverage · Includes languages without dedicated benchmark guidance"
    }

    public var detail: String {
        if !isMixed {
            switch lowestConfidenceTier {
            case .tier1FullScholarly:
                return "Backed by ArchiveOCRBench’s full scholarly coverage across multiple historical periods, scripts, and print or handwritten material. Still spot-check rare hands or damaged scans."
            case .tier2Basic:
                return "Backed by basic benchmark coverage (fewer historical periods and hands than Tier 1). Treat reader rankings and accuracy estimates as a starting point, and pilot five representative pages against your scans."
            case .unbenchmarked:
                return "Not in ArchiveOCRBench’s Tier 1 or Tier 2 language coverage. Recommendations fall back to script and general material estimates — pilot five representative pages before running a full batch."
            }
        }
        var parts: [String] = []
        if !tier1.isEmpty {
            parts.append("Tier 1 full scholarly (higher confidence): \(tier1.joined(separator: ", ")).")
        }
        if !tier2.isEmpty {
            parts.append("Tier 2 basic (basic confidence): \(tier2.joined(separator: ", ")).")
        }
        if !unbenchmarked.isEmpty {
            parts.append("No language-specific coverage (general estimate only): \(unbenchmarked.joined(separator: ", ")).")
        }
        parts.append("Pilot five representative pages for the lower-confidence language(s) before running a full batch.")
        return parts.joined(separator: " ")
    }

    public var compactNote: String {
        if !isMixed {
            switch lowestConfidenceTier {
            case .tier1FullScholarly:
                return "Language guidance: Tier 1 — full scholarly coverage (higher confidence)."
            case .tier2Basic:
                return "Language guidance: Tier 2 — basic coverage (basic confidence; pilot 5 pages for older hands)."
            case .unbenchmarked:
                return "Language guidance: no language-specific coverage (general estimate only; pilot 5 pages)."
            }
        }
        var parts: [String] = []
        if !tier1.isEmpty { parts.append("Tier 1 full scholarly: \(tier1.joined(separator: ", "))") }
        if !tier2.isEmpty { parts.append("Tier 2 basic: \(tier2.joined(separator: ", "))") }
        if !unbenchmarked.isEmpty { parts.append("unbenchmarked: \(unbenchmarked.joined(separator: ", "))") }
        return "Language guidance: mixed (\(parts.joined(separator: "; "))) — spot-check lower-confidence pages."
    }

    /// Actionable caveat for intake/sample notes when any selected language is below Tier 1.
    public var caveat: String? {
        guard lowestConfidenceTier != .tier1FullScholarly else { return nil }
        if !tier2.isEmpty && unbenchmarked.isEmpty {
            let names = tier2.joined(separator: ", ")
            let pronoun = tier2.count == 1 ? "this language" : "these languages"
            return "Basic language coverage (Tier 2): \(names). Archive Processor offers basic-confidence guidance for \(pronoun) — fewer historical periods and hands than Tier 1 full scholarly coverage. Pilot five representative pages against your scans, especially for handwriting or earlier periods."
        }
        if tier2.isEmpty && !unbenchmarked.isEmpty {
            let names = unbenchmarked.joined(separator: ", ")
            let pronoun = unbenchmarked.count == 1 ? "this language" : "these languages"
            return "No language-specific benchmark coverage: \(names). Recommendations for \(pronoun) fall back to script and general material estimates rather than Tier 1 or Tier 2 language data. Pilot five representative pages before running a full batch."
        }
        let t2 = tier2.joined(separator: ", ")
        let un = unbenchmarked.joined(separator: ", ")
        return "Lower-confidence language coverage: Tier 2 basic coverage (\(t2)) and no language-specific coverage (\(un)). Recommendations have less historical depth than Tier 1 full scholarly coverage — pilot five representative pages for each before running a full batch."
    }
}

extension WritingCatalog {
    /// Tier 1 — full scholarly coverage (ArchiveOCRBench Tier 1.a core + Tier 1.b secondary scholarly languages,
    /// including their historical ISO 639-3 variants present in `WritingCatalog.language`).
    public static let tier1LanguageCodes: Set<String> = [
        // Tier 1.a (18 core scholarly languages + historical variants)
        "en", "ang", "enm",
        "de", "goh",
        "fr", "fro", "frm",
        "es",
        "it",
        "la",
        "el", "grc",
        "ru",
        "ar",
        "he", "arc", "jrb",
        "zh", "lzh",
        "ja",
        "fa",
        "tr", "ota",
        "bn",
        "sa", "hi",
        "pt",
        "nl",
        // Tier 1.b (21 secondary scholarly languages)
        "hy", "syc", "bo", "ur", "ta", "pl", "vi", "id", "ms", "sw",
        "ko", "yi", "ka", "uk", "cs", "hu", "ro", "sv", "da", "gez", "am", "cop", "th"
    ]

    /// Tier 2 — basic coverage (World's 40 largest written-tradition languages not already in Tier 1,
    /// plus other national/official languages of UN-recognized polities not in Tier 1).
    public static let tier2LanguageCodes: Set<String> = [
        // Top 40 written-tradition languages outside Tier 1
        "mr", "te", "tl", "fil", "ha", "jv", "pa", "gu", "kn", "yo", "ig", "ml", "or", "my", "uz", "ps",
        // Other UN-recognized national/official languages outside Tier 1
        "fi", "no", "nb", "nn", "et", "be", "hr", "si", "mg", "mi", "lv", "lt", "is", "sk", "sl",
        "sr", "bs", "bg", "mk", "sq", "kk", "ky", "tg", "tk", "az", "mn", "lo", "km", "ne",
        "dz", "dv", "so", "rw", "rn", "ti", "st", "tn", "zu", "xh", "mt", "ga", "cy", "ht", "gn",
        "qu", "ay", "sm", "to", "fj"
    ]

    /// Returns the guidance tier for a canonical `WritingCatalog.language` identifier.
    /// Custom user-entered languages (`custom-*`) always return `.unbenchmarked`.
    public static func languageGuidanceTier(for code: String) -> LanguageGuidanceTier {
        if code.hasPrefix("custom-") { return .unbenchmarked }
        let normalized = code.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        if tier1LanguageCodes.contains(normalized) { return .tier1FullScholarly }
        if tier2LanguageCodes.contains(normalized) { return .tier2Basic }
        return .unbenchmarked
    }

    /// Builds a deduplicated coverage/confidence summary for selected `WritingCatalog.language` IDs.
    /// Returns `nil` when no languages are selected.
    public static func languageGuidanceSummary(for languages: [String]) -> LanguageGuidanceSummary? {
        guard !languages.isEmpty else { return nil }
        var tier1: [String] = []
        var tier2: [String] = []
        var unbenchmarked: [String] = []
        var seen = Set<String>()
        for code in languages {
            let trimmed = code.trimmingCharacters(in: .whitespacesAndNewlines)
            guard !trimmed.isEmpty, seen.insert(trimmed).inserted else { continue }
            let name = WritingCatalog.language.entry(trimmed)?.name ?? trimmed
            switch languageGuidanceTier(for: trimmed) {
            case .tier1FullScholarly: tier1.append(name)
            case .tier2Basic: tier2.append(name)
            case .unbenchmarked: unbenchmarked.append(name)
            }
        }
        guard !tier1.isEmpty || !tier2.isEmpty || !unbenchmarked.isEmpty else { return nil }
        return LanguageGuidanceSummary(tier1: tier1, tier2: tier2, unbenchmarked: unbenchmarked)
    }
}
