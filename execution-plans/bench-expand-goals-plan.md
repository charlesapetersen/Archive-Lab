# Bench-Expand Goals, Holistic Cleanup, Language Fill Plans & Progress UI (Medium-Term Horizon: 2027-01-15)

**Owner-approved 2026-12-19 (top of `TIER RC` queue; autonomous execution without pre-review of individual language fill plans).**
Establishes an objective, historically realistic goal and progress system for `bench-expand` through **2027-01-15**, fixes accumulated bugs and documentation fragmentation holistically, re-classifies all active strata from first principles, re-wires the autonomous engine to the owner's **70 / 15 / 15 Tier 1 / Tier 2 / Tier 3** effort split, adds a **Coverage Progress** tab to the `ArchiveOCRBench` Global Scripts & Eras page, and establishes a recurring Agent Manager maintenance cadence so the benchmark cannot drift back into disrepair. Long-term goals will be evaluated once the **2027-01-15** medium-term milestone is complete.

<!-- plan-manifest
plan: execution-plans/bench-expand-goals-plan.md
deadline: 2027-01-15
closeout: W52.bench-goals-close
items:
  - G1: W52.bench-goals-1-bugs-and-cleanup (OPEN)
  - G2: W52.bench-goals-2-language-plans-and-schema (OPEN)
  - G3: W52.bench-goals-3-docs-and-queue-unify (OPEN)
  - G4: W52.bench-goals-4-progress-ui-tab (OPEN)
  - G5: W52.bench-goals-5-maintenance-cadence (OPEN)
  - G6: W52.bench-goals-close (OPEN, closeout gate)
-->

---

## 1. Locked Owner Decisions (2026-12-19)

1. **Medium-term horizon = `2027-01-15`** (aligned with Colab 20x CU expiry and pre-1.0 readiness). Long-term goals will be reviewed after finishing the medium-term target.
2. **Tiered Division of Effort (70% / 15% / 15%) & Rollover:**
   - **Tier 1 (~70% of corpus effort) — "What can we credibly advise" for Major Scholarly Languages:**
     - **Tier 1.a (18 core major scholarly languages — complete first):**
       English, German, French, Spanish, Italian, Latin, Greek (Ancient / Byzantine / Modern), Russian, Arabic, Hebrew (+ Aramaic / Judaeo-Arabic where relevant), Chinese (Classical / Modern), Japanese, Persian, Ottoman / Turkish, Bengali, Sanskrit / Hindi (Devanagari), Portuguese, Dutch.
     - **Tier 1.b (secondary scholarly traditions — roll into automatically as Tier 1.a languages complete):**
       - *Owner-specified (9):* Armenian, Classical Syriac, Tibetan, Urdu, Tamil, Polish, Vietnamese, Indonesian / Malay (incl. Jawi), Swahili (incl. Ajami).
       - *Recommended scholarly additions (+12, expandable/adjustable later):* Korean, Yiddish, Georgian, Ukrainian, Czech, Hungarian, Romanian, Swedish, Danish, Classical Ethiopic (Ge'ez) / Amharic, Coptic, Thai.
     - **Stopping & rollover rule:** Stop adding strata to each **Tier 1.a** language once its language-specific fill plan is satisfied; roll spare Tier 1 capacity into **Tier 1.b**, and once Tier 1.b completes, roll into **Tier 2** and **Tier 3**.
   - **Tier 2 (~15% of corpus effort) — World's 40 Largest Languages:**
     - Chart progress across a canonical written-tradition list of the **world's 40 largest languages** (languages also in Tier 1.a/1.b count as covered automatically on the Top-40 tracker). Tier 2 worker slices specifically target the **non-Tier-1** Top-40 languages (e.g., Hausa, Yoruba, Igbo, Tagalog, Marathi, Telugu, Gujarati, Punjabi, Kannada, Malayalam, Odia, Javanese, Burmese, Uzbek, Pashto, Sindhi, Somali, Khmer, etc.).
   - **Tier 3 (~15% of corpus effort) — Smaller & Very Small World Languages (Global Breadth):**
     - Focus especially on regions, scripts, and language families **not** covered by Tier 1 and Tier 2. Chart progress by **number of languages included**, **geographies (regions & countries) covered**, and **distinct scripts covered**.
3. **First-Principles Re-evaluation (drop old Breadth/Depth artifact labels):**
   - Re-classify all existing active baseline (`manifest.jsonl`) and extension (`manifest-ext-v1.jsonl`) strata from first principles into Tier 1.a / 1.b / 2 / 3 and their per-language fill plans, rather than relying on which legacy queue slot froze them.
4. **Material Axis, Saturation & Historical Realism:**
   - **Primary split = Handwriting vs. Type.** Books, newspapers, and typescripts all serve as valid **Type** sources (do **not** drop newspapers or typescripts, and do **not** box-tick a separate book + newspaper + typescript per language when they behave similarly after pre-processing).
   - **No blanket handwriting-over-type rule:** let each language's specific strata-fill plan decide based on **saturation and genuine material diversity** — add more Handwriting where Type is already saturated by models; add more Type where Type scores poorly or varies materially across regions, periods, or typefaces/printing traditions (e.g., woodblock, Fraktur/blackletter, Nastaliq lithographs, Vaybertaytsh, vertical print, pre-reform orthography).
   - **Hard-script stopping rule:** if a script, language, or hand is demonstrably hard (models already score poorly), do **NOT** keep adding strata just to prove it is hard.
   - **Historical & source realism:** never set historically impossible cells (e.g., Pre-0 BCE South America) or unrealistic non-canonical human-GT script quotas. Use the rotating **20-lead human click-through sheet** (`W52.bench-expand-clickthroughs/`) for scholarly/library facsimile editions where open web deposits fall short (owner confirmed a 20-lead sheet is easy to work through).
5. **Explicit Scope Exclusions:**
   - **Ledgers, forms, and tables → deferred to 2.0** (out of scope for bench-expand now).
   - **`W52.bench-expand-showcase` → separate work item**, excluded from bench-expand goals, docs, and progress charts.
6. **Freezing, Local Scoring & Multi-Provider Cloud Scoring:**
   - **Freezing vs. Local:** it is **OK** if freezing outpaces Colab local or Mac-local scoring — do **NOT** throttle freezing for local lag (only ensure we never outpace *both* cloud and local). Maximize Colab throughput (prioritizing Tier 1 strata first within each rank tier). Keep Mac-local runs opportunistic whenever `heavy-lock` is free, with a focused 1–2 day Mac-local sprint closer to 1.0 release.
   - **Cloud Scoring (Gemini + Claude + Codex):** keep Gemini (`Helium` / `4 Hydrogen` Low) as the standing `$0` cloud reader so cloud stays ~100% caught up. **Also score with Claude (appropriate below-Opus model & effort, e.g. `Claude Sonnet 5.5` / `Haiku`) and Codex (`GPT-6.2 Sol` low / appropriate effort)** — prioritizing **strata where Gemini scores poorly/struggles** and Tier 1 coverage so Claude and ChatGPT users get real measured guidance. Run Claude/Codex sweeps primarily on the **final day of each subscription cycle** (`W52.bench-expand-cloud-eow`) using leftover quota (plus a targeted pre-release pass closer to 1.0 launch); do not burn active coding quota.
7. **Immediate Hygiene & Integrity Calls:**
   - **Withdraw `N70`** (Syriac Gospels `ÖNB Cod. Syr. 1`, frozen Dec 19) cleanly to keep Check 1 ("no scripture") strictly consistent.
   - **Close the 22 compliant/low-risk `BORDERLINE/CAVEAT` memorization flags** (7 published HTR datasets already compliant under model-scoped exclusions + 15 regional imprints low-risk under Option A Sealed Extension Holdout) and **retain documented caveats on the remaining 7** (`L14, E15, E17, N14, N26, N35, N37`).
   - **Remove the 6 ghost "retired" placeholders** (`E10, L22, N13, N21, N28, N36`) and unify all scattered docs into one clean authoritative source of truth.
8. **ArchiveOCRBench Progress Tab & Recurring Maintenance:**
   - Add a **Coverage Progress** tab to the **Global Scripts & Eras** page (`ArchiveOCRBench/public/global.html` + internal `site/`) following the History of Capitalism Archives scholarly design system (no KPI dashboard banner tiles; Option A Sealed Extension Holdout strictly preserved on `public/`): Tier 1 overall stats + **clickable languages** showing each language's stats and full coverage plan; Tier 2 charted across the **world's 40 largest languages**; Tier 3 charted by **number of languages included** and **geographies & scripts covered**.
   - Queue a **recurring maintenance item** (`W52.bench-expand-hygiene`) cycling through Agent Manager so docs, manifests, `build.py`, caches, and language plans never drift again.

---

## 2. Stages & Bounded Queue Items

| Stage | Tag | Scope & Definition of Done |
|---|---|---|
| **G1** | `W52.bench-goals-1-bugs-and-cleanup` | Withdraw `N70`; register all missing strata (`L54–L56, N86–N88`, etc.) in `build.py` & `world_era_provenance.json`; delete the 6 ghost placeholders (`E10, L22, N13, N21, N28, N36`) & stale scripts; fix `"Latin"`→`"Latn"`, `"undated"` eras, reader-name dedup, `test_world_era_provenance.py` repo-root import; fix `ext_colab_batch.py` (enforce `contamination` exclusions so `bdrc-tibetan-ocr` is never recommended on `N85`, fix Core-3 vs `all_local` counting, rotate GPUs on Rank 300/400, skip uncached strata ahead of ready ones, clean invalid keys, extend `--search`), `ext_cloud_hydrogen.py` (100% weekly floor, Colab/wave glob, Helium/Hydrogen routing, prompt-hash cache, `--allow-rerun`), `colab_cli_run.py` (usage EOF retry, timeout regex), and `gt_integrity.py` (scope SHA-256 script pinning to GT/manifest builders rather than eval helpers; **Tier-2 review required**); close 22 memorization flags & retain 7 caveats; recover/reconstruct missing local caches where available; rebuild `ArchiveOCRBench` so all tests pass 100%. |
| **G2** | `W52.bench-goals-2-language-plans-and-schema` | Author machine-readable `ArchiveOCRBench/data/bench_coverage_plan.json` (plus readable companion doc): first-principles classification of all active strata; historically grounded, non-box-ticking per-language strata-fill plans for all **18 Tier 1.a** and **21 Tier 1.b** languages (scripts, printing traditions, periods, paleographic hands, saturation status, hard-script stop rules, concrete open + clickthrough leads, no tables/ledgers); canonical **Tier 2 World's 40 Largest Languages** list; **Tier 3** breadth schema; Jan 15 targets. Build & unit-test `ArchiveProcessor/scripts/segbench/corpus/bench_progress.py` (`--summary`, `--next tier1\|tier2\|tier3`, `--next-cloud-eow claude\|codex`, `--audit`, `--json`). |
| **G3** | `W52.bench-goals-3-docs-and-queue-unify` | Unify the 12 scattered/contradictory docs into ONE clean authoritative charter (`execution-plans/items/W52.bench-lang-script-expand.md`, archiving/retiring stale tables & legacy sprawl; update `check-policy-coherence.sh`, `SUITE_TODO.md`, `ArchiveOCRBench/README.md`, `bench-corpus/README.md`, `script-specialist-catalog.md`). Re-wire `ops/agent/hooks.py` (+ unit tests) and standing `W52.bench-expand-*` queue items from `2:1 depth:breadth` to **70 / 15 / 15 Tier 1 / Tier 2 / Tier 3** rotation with automatic `1.a → 1.b → 2/3` rollover driven by `bench_progress.py`. Update `W52.bench-expand-cloud-eow` (and reusable Claude/Codex EOW runner) to prioritize weak-Gemini strata + Tier 1 gaps on Claude (`Sonnet 5.5` / `Haiku`) and Codex (`GPT-6.2 Sol` low) in final-24h spend-down; prioritize Tier 1 in `ext_colab_batch.py`; decouple `W52.bench-expand-showcase`. |
| **G4** | `W52.bench-goals-4-progress-ui-tab` | Export `bench_progress.py --json` into `ArchiveOCRBench/build.py` & `public_export.py` (preserving strict Option A sealed extension holdout on `public/`). Add the **Coverage Progress** tab to `ArchiveOCRBench/public/global-template.html` and `site/` using the History of Capitalism Archives scholarly aesthetic (no KPI tiles): Tier 1.a/1.b overall stats + clickable language detail panels showing each language's fill plan, covered vs. remaining items, and multi-provider/local scores; Tier 2 Top-40 chart/table; Tier 3 languages + geographies + scripts view. Verify tests + headless visual/DOM check + `rebuild_generated.py`. |
| **G5** | `W52.bench-goals-5-maintenance-cadence` | Wire standing recurring item **`W52.bench-expand-hygiene`** (7-day cadence via `W52.bench-expand-hygiene-due` in `## RECURRING` and `ops/agent/arch-review.py upkeep` + `bench-hygiene-done` CLI + unit tests in `test_arch_review.py`). Each weekly pass runs all bench checks, `bench_progress.py --audit`, refreshes `script-specialist-catalog.md`, reconciles completed Tier 1.a/1.b languages & saturation notes, rebuilds `ArchiveOCRBench` if stale, and fixes any drift before re-arming. |
| **G6** | `W52.bench-goals-close` | Parent closeout gate (`closes: execution-plans/bench-expand-goals-plan.md`): verify G1–G5 all shipped, run end-to-end checks (`bench_progress.py`, `build.py --check`, `check-plan-sync.sh`, `check-policy-coherence.sh`, `hooks.py queue`, `arch-review.py status`), and append a `(no decision)` summary to Daemon Report with the live Jan 15 baseline scorecard. |
