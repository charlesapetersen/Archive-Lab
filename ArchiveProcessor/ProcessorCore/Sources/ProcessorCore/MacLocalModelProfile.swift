import Foundation

/// W52.proc-mac-adaptive-ram-profiles (owner, 2026-12-19): adapts on-Mac local-model limits and item-field request
/// sizing to each user's available Mac unified memory (`ProcessInfo.processInfo.physicalMemory`) instead of tuning a
/// single hard-coded 18 GB profile.
///
/// Measured worker peaks (`segbench-results/item-fields-peak-tradeoff.md`, `segbench-results/processor-round5-memory.md`):
/// - `< 16 GB` (`.belowMinimum`): cleanly gated off (`supportsLocalModels == false`, `memoryCeilingGB == 0`).
/// - `16–18 GB` (`.compact`): `10.0 GiB` admission ceiling; item fields use `1024 px`, `4 + 2` pages (`~8.6 GB`
///   decimal / `8.04 GiB` worker peak, `~12.8 s/doc` median; ties `1280 px` at `p = 1.0` on filled fields `kind` and
///   `byline` while avoiding swap on smaller Macs).
/// - `24 GB` (`.standard`): `16.0 GiB` admission ceiling (8 GiB headroom); item fields use `1280 px`, `8 + 2` pages
///   (`~10.6 GB` decimal / `9.87 GiB` worker peak, `~15.5 s/doc` median; matches the gateway cap without truncation).
/// - `32+ GB` (`.spacious`): `min(memoryGB - 10, floor(memoryGB * 0.75))` GiB admission ceiling (22 GiB at 32 GB,
///   26 GiB at 36 GB, 36 GiB at 48 GB, 48 GiB at 64 GB, 96 GiB at 128 GB; stays within macOS Metal's ~75% wired limit);
///   item fields use `1280 px`, `8 + 2` pages.
public struct MacLocalModelProfile: Equatable, Sendable {
    public enum Tier: String, Equatable, Sendable, CaseIterable {
        /// Below 16 GB: local 4B–12B models are gated off; Apple Vision is the local choice.
        case belowMinimum
        /// 16–18 GB: compact sizing (`1024 px`, `4 + 2` item-field pages, `10 GiB` ceiling) to stay comfortable without swap.
        case compact
        /// 24 GB: fuller settings (`1280 px`, `8 + 2` item-field pages, `16 GiB` ceiling) with 8 GiB headroom.
        case standard
        /// 32+ GB: spacious ceiling (up to 75% of RAM, at least 10 GiB headroom) and full `1280 px`, `8 + 2` item fields.
        case spacious
    }

    public static let minimumMemoryGB: Double = 16
    public static let standardMemoryGB: Double = 24
    public static let spaciousMemoryGB: Double = 32

    /// Compact-tier (16–18 GB) item-field request constants (`item_fields_peak.py` arms `side1024` + `pages6`).
    public static let compactItemFieldHeadPages = 4
    public static let compactItemFieldImageLongSide = 1024

    /// Standard/spacious-tier (24+ GB) item-field request constants (`item_fields_mac.py` + `item_fields_retruth.py`).
    public static let fullItemFieldHeadPages = 8
    public static let fullItemFieldImageLongSide = 1280

    /// Compact-tier (16–18 GB) admission ceiling in binary GiB.
    public static let compactMemoryCeilingGB: Double = 10.0
    /// Standard-tier (24 GB) admission ceiling in binary GiB.
    public static let standardMemoryCeilingGB: Double = 16.0

    public let memoryGB: Double
    public let tier: Tier
    /// Maximum allowed `model.peakGB` (binary GiB) for managed local models on this Mac. Zero below 16 GB.
    public let memoryCeilingGB: Double
    /// First-N page cap for on-Mac item-field requests (paired with `ItemFieldExtractor.tailPages`, i.e., +2).
    public let itemFieldHeadPages: Int
    /// Long-edge pixel cap for on-Mac item-field image requests.
    public let itemFieldImageLongSide: Int

    public var supportsLocalModels: Bool { tier != .belowMinimum }
    /// Whether a user on this Mac should be advised to close other apps before local model runs.
    public var advisesClosingOtherApps: Bool { tier == .compact && memoryGB < 18 }

    /// This Mac's unified memory as Apple sells it (binary GiB, rounded to nearest integer).
    public static func physicalMemoryGB(bytes: UInt64 = ProcessInfo.processInfo.physicalMemory) -> Double {
        (Double(bytes) / 1_073_741_824).rounded()
    }

    /// Profile for the current host Mac's physical memory.
    public static var current: MacLocalModelProfile {
        forMemoryGB(physicalMemoryGB())
    }

    /// Builds the adaptive profile for a given Mac RAM size (in binary GiB, e.g. 8, 16, 18, 24, 32, 64).
    public static func forMemoryGB(_ memoryGB: Double) -> MacLocalModelProfile {
        let normalized = max(0, memoryGB)
        if normalized < minimumMemoryGB {
            return MacLocalModelProfile(
                memoryGB: normalized,
                tier: .belowMinimum,
                memoryCeilingGB: 0,
                itemFieldHeadPages: compactItemFieldHeadPages,
                itemFieldImageLongSide: compactItemFieldImageLongSide
            )
        }
        if normalized < standardMemoryGB {
            return MacLocalModelProfile(
                memoryGB: normalized,
                tier: .compact,
                memoryCeilingGB: compactMemoryCeilingGB,
                itemFieldHeadPages: compactItemFieldHeadPages,
                itemFieldImageLongSide: compactItemFieldImageLongSide
            )
        }
        if normalized < spaciousMemoryGB {
            return MacLocalModelProfile(
                memoryGB: normalized,
                tier: .standard,
                memoryCeilingGB: standardMemoryCeilingGB,
                itemFieldHeadPages: fullItemFieldHeadPages,
                itemFieldImageLongSide: fullItemFieldImageLongSide
            )
        }
        let ceiling = max(standardMemoryCeilingGB, min(normalized - 10.0, (normalized * 0.75).rounded(.down)))
        return MacLocalModelProfile(
            memoryGB: normalized,
            tier: .spacious,
            memoryCeilingGB: ceiling,
            itemFieldHeadPages: fullItemFieldHeadPages,
            itemFieldImageLongSide: fullItemFieldImageLongSide
        )
    }

    /// Human-readable item-field sizing/cost note for Settings help text, adapted to this profile.
    public var itemFieldCostNote: String {
        let tail = ItemFieldExtractor.tailPages
        switch tier {
        case .belowMinimum:
            return "Item fields on this Mac require at least 16 GB of memory (Apple Vision handles local OCR on smaller Macs)"
        case .compact:
            return "Item fields on this Mac (\(Int(memoryGB)) GB): 8B images ~12.8 s/document, ~8.6 GB peak (\(itemFieldImageLongSide) px, \(itemFieldHeadPages)+\(tail) pages); 4B text ~5.0 s/document, 4.8 GB peak"
        case .standard, .spacious:
            return "Item fields on this Mac (\(Int(memoryGB)) GB): 8B images ~15.5 s/document, ~10.6 GB peak (\(itemFieldImageLongSide) px, \(itemFieldHeadPages)+\(tail) pages); 4B text ~5.0 s/document, 4.8 GB peak"
        }
    }
}
