import Foundation

/// How much language-specific reading evidence the app can show for the selected language.
public enum LanguageGuidanceTier: CaseIterable, Hashable, Sendable {
    case broaderExamples
    case limitedExamples
    /// The app has no example or documented pilot for this language.
    case unbenchmarked

    public var pickerSectionTitle: String {
        switch self {
        case .broaderExamples: "Several measured examples"
        case .limitedExamples: "Some measured examples"
        case .unbenchmarked: "Other languages"
        }
    }
}

public struct LanguageGuidanceSummary: Equatable, Sendable {
    public let broader: [String]
    public let limited: [String]
    public let unbenchmarked: [String]

    public var caveat: String? {
        var notes: [String] = []
        if !limited.isEmpty {
            notes.append("The app has limited language-specific examples for \(limited.joined(separator: ", ")).")
        }
        if !unbenchmarked.isEmpty {
            notes.append("The app has no language-specific guidance for \(unbenchmarked.joined(separator: ", ")).")
        }
        guard !notes.isEmpty else { return nil }
        notes.append("Try five representative pages before reading the full batch.")
        return notes.joined(separator: " ")
    }
}

extension WritingCatalog {
    // English has print, typescript and handwriting examples in ArchiveOCRBench (L1–L4, L9 and
    // the Owner-96 set). German has distinct handwriting and print examples (L6 and L8).
    private static let languagesWithBroaderExamples: Set<String> = ["en", "de"]

    public static func languageGuidanceTier(for code: String) -> LanguageGuidanceTier {
        let normalized = code.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        if languagesWithBroaderExamples.contains(normalized) { return .broaderExamples }
        if language.measured.contains(normalized) { return .limitedExamples }
        return .unbenchmarked
    }

    /// Summarizes the app's measured examples and pilots for the chosen language IDs.
    public static func languageGuidanceSummary(for languages: [String]) -> LanguageGuidanceSummary? {
        var groups: [LanguageGuidanceTier: [String]] = [:]
        var seen = Set<String>()
        for code in languages {
            let trimmed = code.trimmingCharacters(in: .whitespacesAndNewlines)
            let id = trimmed.hasPrefix("custom-") ? trimmed : trimmed.lowercased()
            guard !id.isEmpty, seen.insert(id).inserted else { continue }
            let name = language.entry(id)?.name ?? trimmed
            groups[languageGuidanceTier(for: id), default: []].append(name)
        }
        guard !groups.isEmpty else { return nil }
        return LanguageGuidanceSummary(broader: groups[.broaderExamples] ?? [],
                                       limited: groups[.limitedExamples] ?? [],
                                       unbenchmarked: groups[.unbenchmarked] ?? [])
    }
}
