# Recommendations: Applying Helium vs. Hydrogen & Thinking-Effort Findings (`W52.bench-helium-vs-hydrogen-apply`)

2026-12-18 · Updated 2026-12-23 by W46.p27-gemini-effort-evidence. Antigravity routing uses the material described in Setup. The paired Owner-96 recheck measured 17.11 s/page for Helium Low and 17.17 for Hydrogen Low. The shared-account meter did not establish a weekly quota discount. [Latency recheck](../helium-owner96-latency-recheck.md) · [Quota review](p25-helium-quota-and-drift.md).

Sources reviewed:
- [`helium-vs-hydrogen-effort.md`](helium-vs-hydrogen-effort.md) (paired 24-stratum / 260-page extension map + 96 owner pages + 210-run `Low`/`Medium`/`High` ablation; `$0.0000` paid API spend)
- [`docs/HISTORICAL_OCR_GUIDE.md`](../../../docs/HISTORICAL_OCR_GUIDE.md#choosing-between-gemini-helium-and-gemini-4-hydrogen--and-when-to-raise-thinking-effort)
- Current Archive Processor code: `ProviderModels.swift` (`LLMModel.hydrogenID`), `GeminiClient.swift` (`thinkingConfig`, `hydrogenOCROutputLimit`), `GeneralInterviewView.swift` (`subscriptionRoute(.gemini)`), `PageKindRouting.swift` (`agentCandidates(.gemini)`), `LocalAgentConfig.swift`, `SettingsSubscriptionsTab.swift`, `LocalAgentWizard.swift`, `OCRRefusalFallback.swift`

---

## 1. Benchmarking Work Recommendations

| Sweep / Role | Recommended Route | Rationale & Trade-offs |
| --- | --- | --- |
| **Clean / ceiling (`≥ 90%`) & routine print / typescript / East–SE Asian print sweeps** | **`gemini-helium-low`** (optional) or **`gemini-4-hydrogen-low`** | Ties Hydrogen Low on Owner 96 (`97.47%` vs. `97.49%`), beats it on English handwriting (`+0.57` pts, *p* = 0.036), edges ahead on ceiling strata (`+0.29` pts, *p* = 0.054) and East/SE Asian print (`+0.73` pts; `N7` `+1.67` pts, *p* = 0.031). The shared-account readings leave relative weekly quota use unknown ([`p25-helium-quota-and-drift.md`](p25-helium-quota-and-drift.md)). |
| **Mid-difficulty archival strata (`70–90%`)** | **`gemini-helium-low`** (or `gemini-4-hydrogen-low` when Armenian word F1 / Persian `[illegible]` matters) | Statistical tie across 10 mid-tier strata (`−0.29` pts, *p* = 0.284). Prefer Hydrogen when exact-word F1 on Armenian (`N61` `+3.48` WF1) or fewer `[illegible]` bail-outs on faint Persian (`N8`) is the priority. |
| **Hard sweeps (`< 70%`), Hebrew manuscripts (`N51, N55`), multi-column handwritten tables (`L34`), low-resource non-Latin MS (`N41, N42`)** | **`gemini-4-hydrogen-low`** | Hydrogen leads significantly on the 7 hard strata (`+3.61` pts, *p* = 0.010), Hebrew (`+7.21` pts, *p* = 0.038), `L34` (`+5.56` pts, *p* = 0.030), and `N41` (`+2.10` pts). Avoids Helium's `[illegible]` flooding and column-order flips. |
| **Thinking-effort default for sweeps** | **`Low`** for sweeps. Trial Hydrogen Medium on identified difficult historical Hebrew cursive | Raising effort to `High` burns **~48k extra thinking tokens/page (~33–35× output tokens, 6–13× wall time)** yet **lowers** strict NES on 5/6 hard strata (`−1.18` Hydrogen, `−1.47` Helium) via `[illegible]` self-censorship (`+195.5/p` on `N55`) and column flips (`−9.33` pts on `L34`). On `N55`, `Hydrogen Medium` gained `10.09` points of strict NES (`n = 10`, `p = 0.0545`). On `N54` Jawi (`n = 5`, exact sign-flip floor *p* = 0.0625), `Helium Medium` led directionally (`+2.90` NES / `+9.13` WF1) — treat as directional, not conclusive. |

### Comparator / Measurement Gaps Before Promoting Helium
- **Do NOT promote `gemini-helium-low` into `ArchiveOCRBench` main tables/charts yet:** no full-stratum 40-page extension draws, no frozen 895-page public baseline, and no published paid API list price (Antigravity subscription preview only).
- **Optional prompt-design note (low priority):** under `ocr_panel.PROMPT`'s explicit `[illegible]` instruction, `High` effort over-abstains on cursive Hebrew (`+195.5/p`). If a future paleography prompt experiment runs, test softer `[illegible]` wording separately rather than launching a `High` sweep.

---

## 2. Archive Processor (App) Recommendations

1. **Direct API default (`LLMModel.hydrogenID` = `gemini-4-hydrogen`) — NO CHANGE:**
   - Keep `gemini-4-hydrogen` at `Low` (`GeminiClient.thinkingConfig` defaults `nil` → `.low`, `hydrogenOCROutputLimit = 8192`). Helium has no AI Studio / paid API endpoint or published price yet.
2. **Setup Wizard (`GeneralInterviewView.subscriptionRoute(.gemini)`) & `settings_routes.py`:**
   - Use Helium Low for modern Latin typewritten and mixed batches, Fraktur print, and the paired print-only allowlist (Chinese, Thai, Cyrillic, Greek, Arabic and Devanagari). Use Hydrogen Low for general Latin print, other or unidentified non-Latin material, Hebrew, and registers.
   - With Best quality selected and registers absent, Setup offers Medium only when the user identifies difficult historical Hebrew handwriting in Writing. Hebrew language or script, approximate dates, and separate handwriting shares each leave the material uncertain. The N55 comparison supplies no date cutoff. The Antigravity choice uses Hydrogen Medium. Paid Setup offers Medium on supported Gemini models for manual selection. Setup keeps Medium accuracy and limits unverified and asks before saving. N55 used Antigravity and the benchmark prompt, so its figures give no paid-model accuracy, price or runtime estimate.
3. **Settings (`SettingsSubscriptionsTab.swift` / `LocalAgentWizard.swift`) & User Guidance:**
   - Plain-language guidance beside the `agy` model override explaining the per-material regimes (no single fixed default):
     - **`gemini-helium-low`** — for Fraktur print, typescripts, modern Latin mixed archives and the paired print-only allowlist above.
     - **`gemini-4-hydrogen-low`** — for Hebrew, handwritten multi-column tables/registers, low-resource or unidentified non-Latin scripts, and unmeasured handwritten non-Latin.
     - **`gemini-4-hydrogen-medium`** — Manual trial on material similar to N55. The five-page Helium Medium Jawi result remains directional.
   - **Explicitly warn against `High` thinking** in Settings/help text (~33–35× tokens, 6–13× wall time, worse strict NES on 5/6 hard strata due to `[illegible]` over-emission and column-order flips).
4. **Page-Kind / Difficulty Routing (`PageKindRouting.swift`):**
   - Keep `PageKindRouting.agentCandidates(.gemini)` returning `[]` for now (CLI IDs in `agy models` do not match API IDs).
   - Only after app-request parity passes, consider an optional `agy`-native allowlist for automatic routing: clean/Latin/East–SE Asian print → `gemini-helium-low`; Hebrew/tabular/hard non-Latin → `gemini-4-hydrogen-low`. A separate effort trial would need matched evidence for the material.
5. **Refusal Fallback (`OCRRefusalFallback.swift`):**
   - Keep `agentRefusalRoutes` enabled for both models: both `gemini-4-hydrogen-low` and `gemini-helium-low` emitted the identical false-positive copyright refusal on `N60` (`tsdavo-0425cda8-0aef-4c01-a241-1c66e73a2153`).

---

## 3. Caveats & Open Risks
- **App-request parity (updated 2026-12-21, Pass 26):** the Owner-96 app-request parity check has since run ([`helium-app-request-96.md`](../helium-app-request-96.md), where Helium tied overall `96.26%` vs `96.42%` but trailed Hydrogen on the 28 printed pages `95.24%` vs `96.26%`, `p = 0.039`, `"behind"`).
- **Shared-account quota noise:** The quietest `E11` Low-vs-Low pair had ten pages and different uncached input counts. Identical Helium repeats varied by 5.63×. Pass 26 removed the proposed discount from Setup and reviewed the print allowlist against 159 paired strata. [Quota and drift review](p25-helium-quota-and-drift.md).
- **Preview status & API pricing:** Helium is currently an Antigravity subscription preview with no published paid API list price.
- **Owner 96 drafter overlap:** Owner 96 truth was drafted by Gemini 3.8 Flash (a relative of both Hydrogen and Helium) outside the 16 owner-checked handwritten pages.

---

## 4. Decisions Needed From Owner (Historical — Superseded 2026-12-19..21)
*(Historical 2026-12-18 decision prompts; owner-96 parity ran in `helium-app-request-96.md`, quota/drift ran in `p25-helium-quota-and-drift.md`, paired latency ran in `helium-owner96-latency-recheck.md`, and W46.p26-gemini-routing-latency-and-effort reconciled route estimates and the print allowlist.)*

## Measurement card

- **Truth.** Synthesis memo; does not introduce new measurements. Inherits truth caveats from `helium-vs-hydrogen-effort.md`, `helium-app-request-96.md`, `p25-helium-quota-and-drift.md`, and `helium-owner96-latency-recheck.md`.
- **Selection.** Synthesizes the 24-stratum paired study (`helium-vs-hydrogen-effort.md`, now superseded in coverage by 159 paired `ext-*.json` strata) plus Owner-96 parity and latency re-checks.
- **Comparison.** See source reports; Pass 26 (2026-12-21) flagged cross-date latency skew (`11.47` vs `17.11 s/p`), unverified single-window `~1.22×` quota savings, and mixed print/effort evidence (`W46.p26-gemini-routing-latency-and-effort`).
- **Noise.** Inherited from source reports (`N54` `n=5` directional; `p25` quota single-window `n=10` noisy).
- **Scope.** App and benchmark policy recommendations for Antigravity (`agy`) and direct Gemini API routes; no new paid API spend.
