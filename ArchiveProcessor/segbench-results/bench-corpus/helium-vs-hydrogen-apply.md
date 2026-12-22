# Recommendations: Applying Helium vs. Hydrogen & Thinking-Effort Findings (`W52.bench-helium-vs-hydrogen-apply`)

2026-12-18 (updated 2026-12-19 by `W46.p25-helium-quota-and-default`; updated 2026-12-20 by `W52.proc-gemini-helium-no-default-routing`) · **Update:** per owner's 2026-12-18 and 2026-12-19 calls, **there is no single fixed Gemini default on `agy`**. Clean paired Low-vs-Low Antigravity quota checks ([`p25-helium-quota-and-drift.md`](p25-helium-quota-and-drift.md)) measured `~1.22×` weekly quota savings for Helium Low on the quietest paired `4.00×` `E11` window (meaningful where Helium ties Hydrogen, even though below the earlier `2–3.5×` claim), and a paired 2026-12-20 Owner-96 latency re-check ([`helium-owner96-latency-recheck.md`](../helium-owner96-latency-recheck.md)) proved `gemini-helium-low` (`17.11 s/p`) matches `gemini-4-hydrogen-low` (`17.17 s/p`, `0.997×`), showing the Dec 19 `29.71 s/p` run was transient server latency and that Helium Low fits default 1,000-page / 8-hour wizard batches cleanly. Preserve per-material / per-stratum routing: `gemini-helium-low` for clean/modern Latin and paired-measured print-only non-Latin; `gemini-4-hydrogen-low` for Hebrew, registers/tabular handwriting, low-resource or unidentified non-Latin, and unmeasured handwritten non-Latin (`gemini-4-hydrogen-medium` for Best quality + hard historical paleography, never High).

Sources reviewed:
- [`helium-vs-hydrogen-effort.md`](helium-vs-hydrogen-effort.md) (paired 24-stratum / 260-page extension map + 96 owner pages + 210-run `Low`/`Medium`/`High` ablation; `$0.0000` paid API spend)
- [`docs/HISTORICAL_OCR_GUIDE.md`](../../../docs/HISTORICAL_OCR_GUIDE.md#L284-L290)
- Current Archive Processor code: `ProviderModels.swift` (`LLMModel.hydrogenID`), `GeminiClient.swift` (`thinkingConfig`, `hydrogenOCROutputLimit`), `GeneralInterviewView.swift` (`subscriptionRoute(.gemini)`), `PageKindRouting.swift` (`agentCandidates(.gemini)`), `LocalAgentConfig.swift`, `SettingsSubscriptionsTab.swift`, `LocalAgentWizard.swift`, `OCRRefusalFallback.swift`

---

## 1. Benchmarking Work Recommendations

| Sweep / Role | Recommended Route | Rationale & Trade-offs |
| --- | --- | --- |
| **Clean / ceiling (`≥ 90%`) & routine print / typescript / East–SE Asian print sweeps** | **`gemini-helium-low`** (optional) or **`gemini-4-hydrogen-low`** | Ties Hydrogen Low on Owner 96 (`97.47%` vs. `97.49%`), beats it on English handwriting (`+0.57` pts, *p* = 0.036), edges ahead on ceiling strata (`+0.29` pts, *p* = 0.054) and East/SE Asian print (`+0.73` pts; `N7` `+1.67` pts, *p* = 0.031). **Quota caveat (2026-12-19):** the earlier `~2.5–3.5×` discount claim was not confirmed on clean paired `4.00×` Low-vs-Low windows (`~1.22×` on the quietest `E11` pair; [`p25-helium-quota-and-drift.md`](p25-helium-quota-and-drift.md)). |
| **Mid-difficulty archival strata (`70–90%`)** | **`gemini-helium-low`** (or `gemini-4-hydrogen-low` when Armenian word F1 / Persian `[illegible]` matters) | Statistical tie across 10 mid-tier strata (`−0.29` pts, *p* = 0.284). Prefer Hydrogen when exact-word F1 on Armenian (`N61` `+3.48` WF1) or fewer `[illegible]` bail-outs on faint Persian (`N8`) is the priority. |
| **Hard sweeps (`< 70%`), Hebrew manuscripts (`N51, N55`), multi-column handwritten tables (`L34`), low-resource non-Latin MS (`N41, N42`)** | **`gemini-4-hydrogen-low`** | Hydrogen leads significantly on the 7 hard strata (`+3.61` pts, *p* = 0.010), Hebrew (`+7.21` pts, *p* = 0.038), `L34` (`+5.56` pts, *p* = 0.030), and `N41` (`+2.10` pts). Avoids Helium's `[illegible]` flooding and column-order flips. |
| **Thinking-effort default for sweeps** | **`Low` always**; add **`Medium`** only on hard paleography | Raising effort to `High` burns **~48k extra thinking tokens/page (~33–35× output tokens, 6–13× wall time)** yet **lowers** strict NES on 5/6 hard strata (`−1.18` Hydrogen, `−1.47` Helium) via `[illegible]` self-censorship (`+195.5/p` on `N55`) and column flips (`−9.33` pts on `L34`). `Medium` helps on `N55` (`Hydrogen Medium` `+10.09` pts); on `N54` Jawi (`n = 5`, exact sign-flip floor *p* = 0.0625), `Helium Medium` led directionally (`+2.90` NES / `+9.13` WF1) — treat as directional, not conclusive. |

### Comparator / Measurement Gaps Before Promoting Helium
- **Do NOT promote `gemini-helium-low` into `ArchiveOCRBench` main tables/charts yet:** no full-stratum 40-page extension draws, no frozen 895-page public baseline, and no published paid API list price (Antigravity subscription preview only).
- **Recommended small follow-up measurement (`$0`, subscription):** run an **app-request parity check** equivalent to `ocr_hydrogen_app_request.py` using `gemini-helium-low` on the Owner 96 via `agy`. The paired study used `ocr_panel.PROMPT`, whereas the app's Setup Wizard measures `gemini4-hydrogen-app` (`hydrogen-app-request-96.md`, 96.26% NES, 11.47 s/p).
- **Optional prompt-design note (low priority):** under `ocr_panel.PROMPT`'s explicit `[illegible]` instruction, `High` effort over-abstains on cursive Hebrew (`+195.5/p`). If a future paleography prompt experiment runs, test softer `[illegible]` wording separately rather than launching a `High` sweep.

---

## 2. Archive Processor (App) Recommendations

1. **Direct API default (`LLMModel.hydrogenID` = `gemini-4-hydrogen`) — NO CHANGE:**
   - Keep `gemini-4-hydrogen` at `Low` (`GeminiClient.thinkingConfig` defaults `nil` → `.low`, `hydrogenOCROutputLimit = 8192`). Helium has no AI Studio / paid API endpoint or published price yet.
2. **Setup Wizard (`GeneralInterviewView.subscriptionRoute(.gemini)`) & `settings_routes.py`:**
   - **Decision (2026-12-20, `W52.proc-gemini-helium-no-default-routing`):** **no single fixed Gemini default** on `agy`. Route clean/modern Latin and positively identified paired-measured print-only non-Latin to `("gemini-helium-app", "gemini-helium-low")` (`~1.22×` weekly quota savings where Helium ties Hydrogen; paired Owner-96 latency `17.11 s/p` vs. Hydrogen `17.17 s/p`, fitting default 1,000-page / 8-hour batches); route Hebrew, registers/tabular handwriting, low-resource or unidentified non-Latin, and unmeasured handwritten non-Latin to `("gemini4-hydrogen-app", "gemini-4-hydrogen-low")` (or `gemini-4-hydrogen-medium` under Best quality + hard historical paleography, never High).
3. **Settings (`SettingsSubscriptionsTab.swift` / `LocalAgentWizard.swift`) & User Guidance:**
   - Plain-language guidance beside the `agy` model override explaining the per-material regimes (no single fixed default):
     - **`gemini-helium-low`** — for clean print, typescripts, modern English/European archives, and paired-measured print-only non-Latin (including East/SE Asian print); saves `~1.22×` weekly quota where it ties Hydrogen at matched paired latency (`17.11 s/p`).
     - **`gemini-4-hydrogen-low`** — for Hebrew, handwritten multi-column tables/registers, low-resource or unidentified non-Latin scripts, and unmeasured handwritten non-Latin.
     - **`Medium` (`gemini-4-hydrogen-medium` / `gemini-helium-medium`)** — *Hard paleography only* (4–6× tokens, ~33–45 s/page; `Hydrogen Medium` for cursive Hebrew; `Helium Medium` directional on `N54` Jawi calligraphy, `n = 5`, sign-flip floor *p* = 0.0625).
   - **Explicitly warn against `High` thinking** in Settings/help text (~33–35× tokens, 6–13× wall time, worse strict NES on 5/6 hard strata due to `[illegible]` over-emission and column-order flips).
4. **Page-Kind / Difficulty Routing (`PageKindRouting.swift`):**
   - Keep `PageKindRouting.agentCandidates(.gemini)` returning `[]` for now (CLI IDs in `agy models` do not match API IDs).
   - Only after app-request parity passes, consider an optional `agy`-native allowlist for automatic routing: clean/Latin/East–SE Asian print → `gemini-helium-low`; Hebrew/tabular/hard non-Latin → `gemini-4-hydrogen-low` (with optional `Medium` escalation for calligraphy/early-modern cursive, never `High`).
5. **Refusal Fallback (`OCRRefusalFallback.swift`):**
   - Keep `agentRefusalRoutes` enabled for both models: both `gemini-4-hydrogen-low` and `gemini-helium-low` emitted the identical false-positive copyright refusal on `N60` (`tsdavo-0425cda8-0aef-4c01-a241-1c66e73a2153`).

---

## 3. Caveats & Open Risks
- **App-request parity (updated 2026-12-21, Pass 26):** the Owner-96 app-request parity check has since run ([`helium-app-request-96.md`](../helium-app-request-96.md), where Helium tied overall `96.26%` vs `96.42%` but trailed Hydrogen on the 28 printed pages `95.24%` vs `96.26%`, `p = 0.039`, `"behind"`).
- **Shared-account quota noise (updated 2026-12-21, Pass 26):** the earlier `~2.5–3.5×` discount claim was **refuted** by [`p25-helium-quota-and-drift.md`](p25-helium-quota-and-drift.md), which also proved `ratio ≈ 4.00` does not isolate concurrent sibling sessions (`5.63×` spread on identical `E11` Helium repeats). The `~1.22×` figure above rests on a single `n=10` Yiddish pair (`0.0150%` vs `0.0122%`, where Hydrogen had `1.59×` more uncached input tokens) and is unverified; removing unverified quota-discount claims and re-auditing print/effort routing against all 159 paired `ext-*.json` strata is queued in `W46.p26-gemini-routing-latency-and-effort`.
- **Preview status & API pricing:** Helium is currently an Antigravity subscription preview with no published paid API list price.
- **Owner 96 drafter overlap:** Owner 96 truth was drafted by Gemini 3.8 Flash (a relative of both Hydrogen and Helium) outside the 16 owner-checked handwritten pages.

---

## 4. Decisions Needed From Owner (Historical — Superseded 2026-12-19..21)
*(Historical 2026-12-18 decision prompts; owner-96 parity ran in `helium-app-request-96.md`, quota/drift ran in `p25-helium-quota-and-drift.md`, paired latency ran in `helium-owner96-latency-recheck.md`, and remaining routing/latency/quota reconciliation is queued in `W46.p26-gemini-routing-latency-and-effort`.)*

## Measurement card

- **Truth.** Synthesis memo; does not introduce new measurements. Inherits truth caveats from `helium-vs-hydrogen-effort.md`, `helium-app-request-96.md`, `p25-helium-quota-and-drift.md`, and `helium-owner96-latency-recheck.md`.
- **Selection.** Synthesizes the 24-stratum paired study (`helium-vs-hydrogen-effort.md`, now superseded in coverage by 159 paired `ext-*.json` strata) plus Owner-96 parity and latency re-checks.
- **Comparison.** See source reports; Pass 26 (2026-12-21) flagged cross-date latency skew (`11.47` vs `17.11 s/p`), unverified single-window `~1.22×` quota savings, and mixed print/effort evidence (`W46.p26-gemini-routing-latency-and-effort`).
- **Noise.** Inherited from source reports (`N54` `n=5` directional; `p25` quota single-window `n=10` noisy).
- **Scope.** App and benchmark policy recommendations for Antigravity (`agy`) and direct Gemini API routes; no new paid API spend.
