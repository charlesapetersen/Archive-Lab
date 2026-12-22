import Foundation

/// Per-CLI configuration that drives the guided Local Agent onboarding wizard (`LocalAgentWizard`) —
/// Each subscription CLI supplies its setup and sign-in instructions. The wizard shares the Settings validator.
struct LocalAgentSpec: Identifiable, Sendable {
    var id: String { tool.rawValue }
    let tool: LocalAgentTool
    var displayName: String { tool.displayName }

    let blurb: String                 // plain-language what/why, shown on the intro step
    let installURL: URL               // deep link to install the CLI
    let docsURL: URL?                 // deeper docs (auth / entitlement)
    let entitlementNote: String       // the common "signed in but not authorized" gotcha

    var billingNote: String? {
        tool == .claude ? "If Claude Code uses an API key, it bills that key." : nil
    }

    /// Model and thinking choices shown during Antigravity setup (`W52.proc-gemini-helium-no-default-routing`,
    /// re-audited in `W46.p26-gemini-routing-latency-and-effort`).
    static let geminiModelGuidance =
        "Choose between Gemini Helium and Gemini Hydrogen by material — there is no single fixed default. "
        + "Use Gemini Helium for modern typed or mixed Latin pages, Fraktur print, and measured print scripts where "
        + "it ties or leads Hydrogen (Chinese, Thai, Cyrillic, Greek, Arabic, Devanagari); use Gemini Hydrogen for "
        + "general Latin print, Japanese, Korean, Burmese, and Persian print, Hebrew, handwritten registers, and "
        + "harder or unmeasured non-Latin scripts. Keep Low for most pages and use Medium only for hard historical "
        + "Hebrew handwriting. Avoid High, which takes longer and can read some scripts less accurately."

    /// Concise thinking-effort guidance for Settings › Advanced (`W52.proc-gemini-helium-language-routing`, updated by `W46.p26-gemini-routing-latency-and-effort`).
    static let geminiThinkingGuidance =
        "Keep Low as the default, and use Medium selectively for hard historical Hebrew handwriting. In Gemini tests through Antigravity, High used about 33–35× as many output tokens, took 6–13× as long, and read most hard scripts less accurately."

    // MARK: - Specs

    static let claude = LocalAgentSpec(
        tool: .claude,
        blurb: "Use your existing Claude subscription (Pro/Max, or a Team/Enterprise seat with Claude Code enabled) to read your archive photos — no API key and no per-token cost. Requires the Claude Code CLI installed and signed in.",
        installURL: URL(string: "https://docs.claude.com/en/docs/claude-code/setup")!,
        docsURL: URL(string: "https://docs.claude.com/en/docs/claude-code/overview")!,
        entitlementNote: "A personal Pro/Max subscription works directly. A Team/Enterprise seat must have Claude Code enabled by the workspace admin."
    )

    static let gemini = LocalAgentSpec(
        tool: .gemini,
        blurb: "Use Google's Antigravity CLI (agy) to read your archive photos with Gemini under your Google sign-in. Google replaced the Gemini CLI's personal sign-in with Antigravity.",
        installURL: URL(string: "https://antigravity.google")!,
        docsURL: nil,
        entitlementNote: "Sign in with a Google account that can use Antigravity. For a work or school account, your administrator may need to enable access."
    )

    static let codex = LocalAgentSpec(
        tool: .codex,
        blurb: "Use your ChatGPT account to read your archive photos through Codex CLI.",
        installURL: URL(string: "https://developers.openai.com/codex/cli/")!,
        docsURL: URL(string: "https://developers.openai.com/codex/auth/")!,
        entitlementNote: "Use a ChatGPT account with Codex access."
    )

    static let onboardable: [LocalAgentSpec] = [.claude, .gemini, .codex]
}
