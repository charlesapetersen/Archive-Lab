# ArchiveOCR-Index v1.0 — Condensed, ECI-Compatible AI Benchmark Plan

> **Single Source of Truth (Owner Approved, 2026-12-22; reviewed by Astra 6.3 and twice by Opus 5.6 — methodology + Agent Manager execution audit).**
> Do not duplicate mutable rules from this plan into other guides; link here instead. **All work in this plan lives in 1.0 — nothing here sits behind `W50.v2-release` (owner, 2026-12-22).** All active child items are tracked in the `<!-- plan-manifest -->` below and mechanically verified by `ops/autonomous/check-plan-sync.sh`, `ops/autonomous/check-policy-coherence.sh`, `plan-edit.py` Gate 5, and weekly `W52.bench-expand-hygiene`.
>
> **Primary audience:** AI researchers, frontier labs, and composite capability indices (**Epoch Capabilities Index [ECI]**, Artificial Analysis Intelligence Index, Epoch Benchmark Reviews, HELM/VHELM).  
> **Separate track preserved unchanged:** Working historians retain the full **Global Scripts & Eras Atlas**, per-language/per-script tables, and existing coverage completion criteria in [`ArchiveOCRBench/README.md`](../ArchiveOCRBench/README.md) and [`ArchiveOCRBench/data/bench_coverage_plan.json`](../ArchiveOCRBench/data/bench_coverage_plan.json).

<!-- plan-manifest
plan: execution-plans/archiveocr-index-v1-plan.md
closeout: W52.bench-condensed-index
items:
  - P1-prompt: DONE (W52.bench-index-prompt-and-refusal-fix, 481ddaaa4)
  - P2-meta: DONE (W52.bench-index-metadata-audit, a7ce1985f)
  - P3-tables-pilot: DONE (W52.bench-index-tables-pilot, this commit)
  - I00-sherlock-early: DONE (W52.bench-index-sherlock-early-plan, 2026-12-23)
  - I00a-vllm-shakeout: W52.bench-index-vllm-shakeout (OPEN)
  - I01-dev-parity: DONE (W52.bench-index-dev-parity, 2026-12-22)
  - I02-guards: DONE (W52.bench-index-guards, 34b93946c)
  - I03-cluster-audit: DONE (W52.bench-index-cluster-audit, 9ed4247a2)
  - I04-progress-view: DONE (W52.bench-index-progress-view, 6bd810b0e)
  - I05-table-prompt: DONE (W52.bench-index-table-prompt, 2026-12-22)
  - I06-tables-scaleup: DONE (W52.bench-index-tables-scaleup, this commit)
  - I07-gap-fill: DONE (W52.bench-index-gap-fill, daefc8fea)
  - I08-private-guard: DONE (W52.bench-index-private-val-guard, 2e2616b82)
  - I09-private-acquire: DONE (W52.bench-index-private-val-acquire, 2026-12-22)
  - I10-deg-prep: W52.bench-index-degradation-sheet-prep (OPEN)
  - I11-deg-fold: W52.bench-index-degradation-fold (OPEN)
  - I12-dev-harness: DONE (W52.bench-index-dev-harness, 2026-12-22)
  - I13-freeze: W52.bench-index-freeze (OPEN)
  - I14-layer-a-prep: W52.bench-index-layer-a-sheet-prep (OPEN)
  - I15-layer-a-fold: W52.bench-index-layer-a-fold (OPEN)
  - I16a-eval-sherlock-wave1: W52.bench-index-eval-sherlock-wave1 (OPEN)
  - I16-eval-sherlock: W52.bench-index-eval-sherlock (OPEN)
  - I17-eval-colab: W52.bench-index-eval-colab (OPEN)
  - I18-eval-final: W52.bench-index-eval-final (OPEN)
  - I19-release: W52.bench-condensed-index (OPEN, closeout gate)
  - H1-hygiene: W52.bench-expand-hygiene (STANDING)
-->

---

## 1. Strategic Goals & Core Validity Commitments

1. **One canonical prompt contract (shipped in `481ddaaa4`, extended for HTML tables in `I05`):** Use one neutral prompt template (`ArchiveProcessor/scripts/segbench/corpus/prompt_contract.py`) parameterized strictly by verified boolean `convention_flags` (zero `"US archive"` wording, zero language/place/date/title hints), plus a dedicated HTML `<table>` mode (`W52.bench-index-table-prompt`) so Category 3 models are never told "plain text only".
2. **Honest provenance + truly private contamination check:** Because `ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl` is tracked in git, describe the existing extension strata accurately as a **"publicly sourced evaluation set with unlisted website membership"** (never rewriting git history). Pair it with a **genuinely private validation set** (`PV-01`..`PV-12`, 12 independent clusters = 2 per category, 120 pages) stored strictly outside the public Git repo and outside `manifest-ext-v1.jsonl` / auto-scoring queues, protected by a pre-commit/plan denylist guard (`W52.bench-index-private-val-guard`) and scored once at freeze to publish the empirical **public-vs-private score gap** (§5.2).
3. **Single ECI headline series by default:** Publish `ArchiveOCR-Index v1.0` as one raw `[0, 1]` composite series for ECI ingestion, with the six mutually exclusive document categories reported as diagnostics. Do not claim disjoint strata guarantee IRT local independence, and do not gate ECI submission on small-sample residual correlations (§4.3).
4. **Exogenous categories with minimum difficulty floors:** Define all categories strictly by observable, timeless document properties—never binning holdout strata by model scores—with a simple minimum-count floor (`≥2` accessible, `≥3` challenging clusters per category, §3.1).
5. **Incentivize underrepresented languages & scripts rigorously:** Give **Underrepresented Languages & Scripts** equal category weight (`1/6` in a 6-category headline, or `1/5` under a calendar contingency), defined strictly by a **pinned FineWeb-2 language–script threshold** (`<100M` words, HF revision pinned in `fineweb2_counts_pinned.json`), giving frontier labs a clear leaderboard incentive without skewing the benchmark (§3.1).
6. **All work in 1.0 (zero `W50.v2-release` gate):** `Tables & Ledgers` (pilot + 10–15 cluster scale-up), `Degraded & Microfilm`, marginalia/commentaries, typed drafts with handwritten insertions, mixed-script pages, and the 12-cluster private validation set all execute inside **1.0**.
7. **Hard in-print material via Stanford libraries (public pool vs. private pool kept strictly separate):** Log difficult in-print paleographic/historical editions for the **publicly sourced** extension pool in `execution-plans/items/W52.bench-expand-clickthroughs/` for Stanford Library scans, ILL, or library database retrieval. **Never** log leads for the private validation set (`PV-01`..`PV-12`) in `W52.bench-expand-clickthroughs/` or any tracked repo file (§5.2).

---

## 2. Live Inventory Reference & Runtime Invariants

Do **not** hardcode mutable manifest page/stratum counts here—quote live script output from `bench_progress.py --summary` and `ArchiveOCRBench/data/ai_index_targets.json` at each checkpoint.

**Verified runtime constraints governing Agent Manager execution (Opus 5.6 audit, 2026-12-22):**
1. **Results storage path (NEVER `ext-*.json`):** `extension_manifest.py:108–120` raises an error on partial page counts for `ext-*.json` files. Store all `ArchiveOCR-Index` scores, ledgers, and receipts under **`ArchiveProcessor/segbench-results/archiveocr-index/`**.
2. **`gt_integrity.py` / `gt_review.json` pinning:** Every non-test Python module under `ArchiveProcessor/scripts/segbench/corpus/` (including `bench_progress.py`, `prompt_contract.py`, `table_scorer.py`, and new converters) requires an updated `gt_review.json` pin in the same source commit unless listed in `NON_GT_MODULES`. Never mix generated `ArchiveOCRBench` outputs with source commits (`rebuild_generated.py --guard`).
3. **One owner gate per item (`ops/agent/hooks.py:416–425`):** `hooks.py` surfaces a HOLD gate only when it is the item's *sole* unmet blocker; putting two open owner gates on one item hides both. Therefore every human step uses a 3-part pattern (`prep` → single `HOLD gate` → tiny `fold`), and `W52.bench-strata-plan-complete` gates `W52.bench-index-freeze` only.
4. **Sherlock hold syntax (`plan-edit.py:645–648`):** `plan-edit.sh hold --sherlock` only accepts an item marked `(cluster: colab)`. For `W52.bench-index-eval-sherlock` (already marked `(cluster: sherlock)`), use plain `plan-edit.sh hold` with a `"ready to submit: ..."` note.
5. **No bare word "standing" in finite queue lines:** `hooks.py:48` treats items containing `"standing"` as never-ending; keep finite index queue lines free of that word.
6. **Budget & routing discipline (owner, 2026-12-22):** Estimated `$25–$50` direct-API spend is fine for `ArchiveOCR-Index v1.0`, preferring the monthly Stanford AI API Gateway budget (including clean, verified December requests in `W52.bench-index-dev-parity` before Dec 31) and `$0` subscriptions (saved for late in the process or end-of-week surplus) wherever possible, tracked in `ArchiveProcessor/segbench-results/archiveocr-index/spend-ledger.json`. Below-Opus model ceiling holds unless explicitly waived later.

---

## 3. Benchmark Architecture: Six Externally Defined Document Categories

> **Architecture statement:** *ArchiveOCR-Index measures historical document perception across externally defined document categories. Categories are mutually exclusive for aggregation (assigned by deterministic precedence) and may share underlying model capabilities. Equal weights express intended coverage priorities rather than assumed statistical orthogonality.*

### 3.1 Categories, Precedence & Difficulty Floors

- **Deterministic category precedence** (when a page-level `source_cluster_id` spans multiple traits):  
  `3. Tables & Ledgers` → `5. Pre-Modern Paleography` → `6. Underrepresented Languages & Scripts` → `2. Degraded & Microfilm Sources` → `7. Marginalia, Glosses & Mixed Print+Handwriting` → `4. Historical Handwriting & Cursive` → `1. Historical Print & Complex Layout`.  
  *(Owner, 2026-12-23 walkthrough: Category 5 goes before Category 6. `build_strata_index_meta.py` applies this order. `ai_index_targets.json` reports the live counts and the counterfactual under the former Category 6-first order. Category 6 was at its normal minimum of 12 when the order changed. Report any drop below that minimum.)*  
  *(2026-12-23: `N126` was withdrawn as Syriac New Testament scripture (Check 1). Category 5 fell from 14 to 13 capped clusters, still above the normal minimum of 12 and now 2 short of the 15-cluster target; Category 6 stayed at 12. Replacement need: one non-scriptural pre-modern source cluster of at least 10 pages, preferably Syriac or another script family with room under the 2-per-family cap.)*
  *(2026-12-24, `W46.p28-index-meta-exposure-and-cat5`: `earliest_year_from_era()` ignores Hijri `AH` dates so 1970s Hausa offset lithographs `N120` and `N193` move from Cat 5 to Cat 6; `modality="print"` incunables such as `L123` are excluded from Cat 5 and routed to Cat 1. Live `ai_index_targets.json` capped 10+ page counts: Cat 1 = 26 [ready], Cat 2 = 0 [9 pending], Cat 3 = 0 [2 pending], Cat 4 = 14 [meets normal min], Cat 5 = 15 [ready], Cat 6 = 15 [ready]. Pre-freeze hygiene: `N158` carries `external-human-verified` in `gt_review.json` based on Zenodo 8288817 named transcriber/supervisors with no per-page review record—confirm at `W52.bench-index-freeze`; 6 strata lack committed `*-churro-audit.json` receipts on `main` (`L141`, `L142`, `N210`, `N213`, `N215`, `N227`)—run/commit receipts before freeze.)*
- **Epigraphy clustering rule (2026-12-24):** For epigraphy/inscription corpora served via IIIF Image API URLs (e.g. I.Sicily `N125`, `N137`, `N215`), each distinct inscription/object identifier extracted ahead of `/{region}/{size}/{rotation}/{quality}.{format}` forms its own independent `source_cluster_id` rather than collapsing on `/default.jpg`.
- **Clean typescript & plain modern print exclusion:** Clean post-1850 single-column mainstream Latin movable-type books **and** clean typescripts stay in the Historian Atlas and are excluded from `ArchiveOCR-Index v1.0`.
- **Difficulty floors:** Within each category, require **at least 2 accessible** and **at least 3 challenging** independent source clusters, assigned by a human using a 1-page observable rubric *before* model scoring.

| # | Category | Core Capability Emphasized | Objective Inclusion Rules |
|---|---|---|---|
| **1** | **Historical Print & Complex Layout** | Archaic typography, multi-column reading order, vertical layouts, marginalia/commentaries | Clean-to-moderate scans of blackletter/Fraktur, long-`ſ` letterpress, East Asian vertical/woodblock print, archaic non-Latin movable type, dense multi-column newspapers, scholarly print with marginalia/apparatus, and historical spellings of high-resource languages. Excludes clean post-1850 single-column mainstream Latin books & clean typescripts. |
| **2** | **Degraded & Microfilm Sources** | Visual noise & reproduction-impairment robustness | Sources admitted by the **two-rater objective degradation protocol** (§3.3)—poor microfilm, heavy bleed-through, faded ink, broken/low-contrast impressions, mimeographs, faded carbon copies, stained newsprint (no handheld camera photos). High-/mid-resource scripts. Excludes physically missing/unrecoverable text unless rules explicitly handle it. |
| **3** | **Tables & Ledgers** *(1.0 — §3.2)* | 2D grid alignment & tabular cell extraction | Printed and handwritten historical tables, census sheets, financial/shipping ledgers, market tables, and weather/parish registers with verified cell-level GT. All acquisition runs in **1.0** (no `W50.v2-release` gate); non-tabular forms remain outside Category 3's grid metric. |
| **4** | **Historical Handwriting & Cursive** | Continuous cursive decoding & contextual disambiguation | Post-1500/early-modern & modern cursive across high-/mid-resource traditions (letters, diaries, Kurrent/Sütterlin, clerical/notarial hands, Arabic/Hebrew/CJK/Indic/Cyrillic/Greek cursive, historical orthographies of major languages, typed drafts with handwritten insertions). |
| **5** | **Pre-Modern Paleography** | Extreme out-of-distribution visual paleography, ligatures, abbreviations | Pre-1500/1600 charters, medieval bookhands, codices, and clean documentary papyri/tablets passing the reference-convention audit (§5.1). |
| **6** | **Underrepresented Languages & Scripts** | Pure visual-orthographic fidelity under weak LLM language priors | Strictly defined via pinned **FineWeb-2 (`HuggingFaceFW/fineweb-2`)** language–script counts: any `(ISO-639-3, script)` pair `<100M` words (absent pairs count as below; English handled separately as high-resource; Joshi et al. classes reported as sensitivity check). Historical spellings of high-resource languages stay in Categories 1/4; mixed-script pages enter Category 6 only when an included pair passes the threshold. |
| **7** | **Marginalia, Glosses & Mixed Print+Handwriting** *(conditional — 1.0)* | Non-linear 2D reading order & print↔handwriting modality switching | Marginalia, scholia, interlinear glosses, scholarly commentaries/apparatus criticus, pre-printed forms filled in by hand, and typed drafts with handwritten insertions. Both traits are tagged separately in `strata_index_meta.json` (`has_marginalia`, `has_mixed_print_hw`) for separate diagnostic sub-scores and ~50/50 internal balance. |

### 3.2 Sample Allocation, Release Gates & Tables Scale-Up (All in 1.0)

Archive strata retain ≥10 distinct pages (20–40 preferred when abundant; owner, 2026-12-23); the condensed index samples **10 pages per independent page-level `source_cluster_id`** (fixed random seed). Under realistic cluster correlation ($\rho \approx 0.3$), `15 × 10` (150 pages/category) achieves tighter SE (`0.94×`) than `12 × 20` at 37.5% lower inference cost.

| Category | Target clusters × pages | Normal minimum | Hard headline floor | Cap per script/hand family |
|---|---:|---:|---:|---:|
| 1. Historical Print & Complex Layout | 15 × 10 (150 pp) | 12 × 10 | 10 × 10 | ≤2 clusters |
| 2. Degraded & Microfilm Sources | 15 × 10 (150 pp) | 12 × 10 | 10 × 10 | ≤2 clusters |
| 3. Tables & Ledgers *(1.0)* | 15 × 10 (150 pp) | **12 × 10 + validated scorer** | **10 × 10 + validated scorer** | ≤2 clusters |
| 4. Historical Handwriting & Cursive | 15 × 10 (150 pp) | 12 × 10 | 10 × 10 | ≤2 clusters |
| 5. Pre-Modern Paleography | 15 × 10 (150 pp) | 12 × 10 | 10 × 10 | ≤2 clusters |
| 6. Underrepresented Languages & Scripts | 15 × 10 (150 pp) | 12 × 10 | 10 × 10 | ≤2 clusters |
| 7. Marginalia, Glosses & Mixed Print+Handwriting *(conditional)* | 15 × 10 (150 pp) | 12 × 10 | 10 × 10 | ≤2 clusters |
| **Total (7-cat / 6-cat / 5-cat contingency)** | **1,050 / 900 / 750 pp** | **840 / 720 / 600 pp** | **700 / 600 / 500 pp** | — |

- **Tables & Ledgers 1.0 track:** `W52.bench-index-tables-pilot` proves 3 independent Tier-1 sources (**TCP/DTA TEI tables [disjoint from `E1`] + HisClima + one ledger/rainfall source**; POPP reserved for Public Dev only) and the scorer + 6 numerical fixtures. Immediately after P3 lands, `W52.bench-index-table-prompt` adds HTML-table output mode to `prompt_contract.py` and `W52.bench-index-tables-scaleup` grows Category 3 directly to **10–15 independent clusters inside 1.0**. Only if the owner explicitly invokes a release-date cutoff before Category 3 reaches 10 clusters would `v1.0` ship as a 5-category transcription index plus a Tables companion.

### 3.3 Objective Degradation Protocol (Zero Script Expertise Required)

1. **Provenance:** Record `acquisition_medium` (`microfilm | direct_scan | photocopy | carbon | stencil_mimeo | unknown`).
2. **Two-rater visual stroke impairment rating:** Built via `W52.bench-index-degradation-sheet-prep` (private Apps Script web app, announced via `(needs you)` Daemon Report) *after* `W52.bench-index-gap-fill` so raters review existing and newly acquired candidates once. Two people independently inspect 3 sampled pages per candidate source at fixed zoom (no script-reading skill needed) and estimate the share of text strokes broken, filled, faded, or obscured: **`<5%`**, **`5–25%`**, or **`>25%`**.
3. **Admission & fold:** Qualifies for Category 2 if both raters score `≥5%` on ≥2/3 pages (3rd rater resolves ties; report kappa). Folded via `W52.bench-index-degradation-fold` once owner gate `W52.bench-index-degradation-ratings-done` is ticked. Never use OCR/VLM confidence to admit sources.
4. **Descriptive image diagnostics only:** Log grayscale ink–background separation, background unevenness, and pixels per text line on raw and resized inputs as descriptive metadata only.

---

## 4. Scoring, Prompt Contract & ECI Integration

### 4.1 Canonical Prompt Contract & Transcription Scoring (Categories 1, 2, 4, 5, 6)
- **Unified prompt template (`prompt_contract.py`):** Neutral template parameterized strictly by **verified** boolean `convention_flags` (`include_running_heads`, `include_folios`, `include_marginalia`, `include_footnotes`, `join_line_wrap_hyphens`, `expand_abbreviations`, `include_deletions`). Never silently default unmatched convention text to hardcoded booleans (`W52.bench-index-cluster-audit` fixes keyword-guess defaults). Strictly forbid language, date, place, script, or work-title hints.
- **Primary `[0, 1]` metric:** Macro-averaged **Strict NES** across independent page-level source clusters (equal cluster weight; model refusals via narrowed `is_refusal_reply()`, empty outputs, and token-cap loops = `0`; transient infra errors retried under a fixed policy). Primary NES (`ocr_panel_score.py:101`) already uses Unicode grapheme clusters (`\X`); publish **code-point NES** as sensitivity check.
- **Nonzero NES floor & companion diagnostics:** Publish each category's random same-source page-pair NES floor (no rescaling), plus **`NES ≥ 0.90 rate`**, **`Word F1`**, **`1 − cMER`**, **Reading-Order Edit Distance**, **Answered Rate**, and **Loop/Cap Rate**.

### 4.2 Tables & Ledgers Metric (Category 3)
- **Canonical GT:** Cell JSON `(row, col, rowspan, colspan, text, is_blank)`.
- **Model output:** Restricted HTML `<table>` (instructed via `W52.bench-index-table-prompt`) with deterministic canonical parser.
- **Primary `[0, 1]` metric — Monotonically Aligned Nonempty-Cell F1:** 2D monotonic row/column alignment with blank–blank matches weighted `0`:

$$\text{F1}_{\text{cell}} = \frac{2 \sum_{(r,c) \in M} \text{NES}(\text{ref}_{r,c},\, \text{pred}_{r,c})}{|\text{nonempty ref cells}| + |\text{nonempty pred cells}|}$$

- **Six mandatory numerical fixtures (`test_table_scorer.py`):** empty grid → `0.000`; 1/20 row omitted → `38/39 = 0.974`; 2/8 adjacent columns swapped (distinct values) → `0.875`; equivalent HTML → `1.000`; hallucinated blank cells penalized; spans/ditto/multi-table deterministic.
- **Diagnostics:** `(row label, column header, value)` triple accuracy, `GriTS-Topology`, full `TEDS`, exact numeric-cell accuracy, nonempty-cell recall.

### 4.3 ECI Integration & Statistical Uncertainty
- **ECI submission:** Submit **one headline series (`ArchiveOCR-Index v1.0`)** in raw `[0, 1]` (published ECI censoring `[0.05, 0.95]`; internal target `0.10–0.90`). Report the six category scores and residual correlations as diagnostics.
- **Uncertainty:** Paired **source-cluster bootstrap** (resampling independent clusters within each category, retaining sampled pages identically across compared models) **plus t-based CIs**, **leave-one-cluster-out rank stability**, and separate **rerun variance (`rerun_noise`)**.

---

## 5. Reference Integrity, Non-Blocking Human Audit, Private Validation & Public Dev Harness

### 5.1 Two-Layer 60-Source Human Audit (Non-Blocking for Acquisition & Open-Weight Eval)
Neither Layer A nor Layer B blocks strata acquisition, metadata work, tables scale-up, or open-weight Sherlock/Colab evaluation on the main set:
- **Layer A — Script-Agnostic Mechanical & Convention Audit (~2–3 hrs, zero foreign-script expertise required):** Prepared by `W52.bench-index-layer-a-sheet-prep` (private Apps Script web app, announced via `(needs you)` Daemon Report) after `W52.bench-index-freeze`. Inspects 60 randomly sampled pages across 60 distinct clusters (10/category) on the exact resized input + canonical prompt for: page alignment, `convention_flags` match, absence of `[lacuna]`/apparatus artifacts, and resize legibility. Pass bar: **≤5 material defects in 60** (95% upper bound ~18%, under Epoch's 20% concern bar). Folded via `W52.bench-index-layer-a-fold` once owner gate `W52.bench-index-layer-a-owner-ok` is ticked; gates only paid final runs (`W52.bench-index-eval-final`) and publication.
- **Layer B — Paleographic Content Spot-Check (Non-Blocking, No Gate):** Owner/colleagues spot-check readable scripts + optional 5-minute public call via private Apps Script link; transparently disclose `60/60 mechanically audited; X/60 specialist-verified`. No guessed numerical `c_max` ceilings.

### 5.2 Out-of-Repo Private Validation Set (`PV-01`..`PV-12`) — Strict Zero-Leak Rules
1. **Storage:** Builders, leads, manifest, pins, and hashes live **exclusively** in `~/Models/archive-suite/bench-corpus/private-val-v1/` and its `/Volumes/Archive Test/Models/archive-suite/bench-corpus/private-val-v1/` mirror (never in git).
2. **Opaque IDs:** Use **only** `PV-01`..`PV-12` in git, commit messages, trackers, `.maintenance/AUTONOMOUS_PLAN.md`, Daemon Reports, slice notes, and Sherlock/Colab pack names.
3. **Never in `W52.bench-expand-clickthroughs/`:** Private library/ILL leads stay in the private folder only.
4. **No builder under `corpus/`:** Never place a private builder under `ArchiveProcessor/scripts/segbench/corpus/` (its `gt_review.json` pin would expose sources).
5. **Denylist guard (`W52.bench-index-private-val-guard`):** Maintain a private denylist of titles, URLs, shelfmarks, page IDs, and hashes; hook/check staged content, paths, commit messages, and `plan-edit` text against it (redacted output; fail closed if the private folder exists without the denylist).
6. **Quiet builders & local overlap check:** Builders print counts and pass/fail only (never page text into agent transcripts); overlap check against public manifests runs locally and reports counts only.
7. **Single scoring run:** Scored once during `W52.bench-index-eval-final` via direct routes with zero training/retention; commit only the single private manifest `SHA-256` at freeze.

### 5.3 Public Dev Harness (`ArchiveOCR-Dev v1.0`) & Confidential Reviewer Access
- **`W52.bench-index-dev-harness`:** Openly distributable ~100–120 page CC0/CC-BY dev pack (1–2 sources/category, strictly disjoint works/archives/hashes from `ArchiveOCR-Index v1.0`—**POPP** for Tables dev only; EEBO-TCP dev disjoint from `E1` and test clusters), with deterministic fetch + SHA-256 check, canonical prose + table prompts, Unicode fixtures, 6 numerical table fixtures, and scorer.
- **Confidential Epoch reviewer access:** Document NDA/controlled-access workflow in the Benchmark Card for Epoch Benchmark Reviews inspection of representative actual evaluation items.

---

## 6. Sidecar Metadata, `bench_progress.py` Shortfalls & Anti-Drift Controls

- **Sidecar (`ArchiveOCRBench/data/strata_index_meta.json`, 7 fields, keyed by page-level `source_cluster_id`):** `source_cluster_id`, `category`, `acquisition_medium`, `degradation_rating`, `convention_flags`, `exposure_status`, `eligibility`.
- **`W52.bench-index-cluster-audit` fixes P2's draft flaws:** eliminates silent keyword-guess defaults on unmatched convention text, reads GT tier from source records rather than `panel-data.json` + hardcoded lists, handles new language–script pairs cleanly without raising `ValueError`, enforces the `≤2`-per-family cap and `≥2 accessible / ≥3 challenging` floors, and removes date drift from `--check`.
- **`W52.bench-index-progress-view` (`bench_progress.py`):** Because `pick_next` deterministically returns the first open coverage slot (no ties to break), display `ai_index_targets` shortfalls as a **separate acquisition hint panel** beside `--next` output without mutating `build_state` (which feeds the public site), and re-pin `bench_progress.py` in `gt_review.json`.
- **Anti-drift guards (`W52.bench-index-guards`):**
  1. Extend `plan_manifest.py` / `check-plan-sync.sh` to verify every manifest child also exists in `.maintenance/AUTONOMOUS_PLAN.md` (not just `SUITE_TODO.md`).
  2. Extend `check-policy-coherence.sh` to forbid stale `"tables.*deferred.*2.0"` / `"ledgers.*deferred.*2.0"` prose and include `ArchiveOCRBench/README.md` + `ArchiveOCRBench/data/BENCH_COVERAGE_PLAN.md` in `TARGETS`.
  3. Wire `test_prompt_contract.py` and `test_table_scorer.py` into the health gate; keep `test_strata_index_meta.py` in weekly `W52.bench-expand-hygiene` until `cluster-audit` hardens new-language handling.

---

## 7. Evaluation Matrix, Budget & Complete 1.0 Execution Blueprint

### 7.1 Model Matrix & Budget (Owner, 2026-12-22)
- **Primary ECI-linking anchor matrix (12–15 general multimodal models with existing ECI scores):**
  - **6–8 open-weight VLMs at `$0`** via direct vLLM on Sherlock (`W52.bench-index-eval-sherlock`) and Colab (`W52.bench-index-eval-colab`).
  - **5–7 proprietary models (Gemini, GPT, Claude — below Opus unless explicitly waived):** Estimated **`$25–$50`** direct-API spend is fine, preferring the monthly Stanford AI API Gateway budget (including clean, verified December requests in `W52.bench-index-dev-parity` before Dec 31) and `$0` subscriptions saved for late in the process or final-day EOW surplus (backed by the dev parity check), logged in `ArchiveProcessor/segbench-results/archiveocr-index/spend-ledger.json`.
- **Companion OCR-specialist table:** Report Apple Vision, LightOnOCR-3-4B, PaddleOCR-VL, CHURRO-3B (overlap flagged), and script specialists separately.

### 7.2 Complete Agent Manager Queue Map (All 1.0, TIER 5, Zero `W50.v2-release` Dependencies)

| Stage | Tag (all `W52.bench-index-*` except I19) | Size | Lane / Markers | Blocked On | Deliverable |
|---|---|---:|---|---|---|
| P1 | `W52.bench-index-prompt-and-refusal-fix` | S | `bench` | — | **DONE (`481ddaaa4`)** |
| P2 | `W52.bench-index-metadata-audit` | S-M | `bench` | — | **DONE (`a7ce1985f`)** |
| P3 | `W52.bench-index-tables-pilot` | M | `bench` | — | **DONE (this commit)** — 3-source pilot + Aligned Nonempty-Cell F1 + 6 fixtures |
| I00 | `W52.bench-index-sherlock-early-plan` | S-M | `bench,segbench-ocr` | — | **DONE (2026-12-23)** — 14-model ECI matrix, shakeout kit, Wave 1 placement |
| I00a | `W52.bench-index-vllm-shakeout` | XS | `bench,segbench-ocr` `(cluster: sherlock)` | — | Stage & hold 6-page `ArchiveOCR-Dev v1.0` vLLM shakeout pack (4 jobs, 8.25 GPU-h ceiling) |
| I01 | `W52.bench-index-dev-parity` | S | `bench` `(uses: light,paid)` | — | **DONE (2026-12-22)** — 77p Gateway parity read (`$2.24` conservative / `$0.92` gw) + `spend-ledger.json` |
| I02 | `W52.bench-index-guards` | S | `ops,bench` | `P3` | Live-queue check in `plan_manifest.py`, no-2.0-tables coherence rule, health-gate tests |
| I03 | `W52.bench-index-cluster-audit` | M | `bench` | — | Fix P2 draft bugs (flags, Tier-2 fallback, unmapped langs, date drift), apply caps & floors |
| I04 | `W52.bench-index-progress-view` | S | `bench` | `I03` | Show `ai_index_targets` shortfalls beside `bench_progress.py --next` + re-pin `gt_review.json` |
| I05 | `W52.bench-index-table-prompt` | XS | `bench` | `P3` | **DONE** — Add HTML `<table>` output mode to `prompt_contract.py` + tests + re-pin |
| I06 | `W52.bench-index-tables-scaleup` | M | `bench` | `P3` | Scale Category 3 to 10–15 independent Tier-1 `Tables & Ledgers` clusters in 1.0 |
| I07 | `W52.bench-index-gap-fill` | M | `bench` | `I03` | Acquire `Degraded & Microfilm` sources first + Category 5/1 (incl. marginalia) shortfalls |
| I08 | `W52.bench-index-private-val-guard` | S | `ops,bench` | — | Build & test private-set denylist guard (staged files, paths, commit msg, `plan-edit`) |
| I09 | `W52.bench-index-private-val-acquire` | M | `bench` | `I03`, `I08`, `P3` | **DONE** — 12 private clusters (`PV-01`..`PV-12`, 120 items, 0 overlaps, denylist populated) stored out-of-repo |
| I10 | `W52.bench-index-degradation-sheet-prep` | S | `bench` | `I03`, `I07` | Build private Apps Script two-rater degradation sheet + `(needs you)` Daemon Report |
| I11 | `W52.bench-index-degradation-fold` | XS | `bench` | `I10`, Gate A | Fold two-rater ratings and recompute shortfalls |
| I12 | `W52.bench-index-dev-harness` | M | `bench` | `I03`, `I05` | **DONE** — Build CC0/CC-BY `ArchiveOCR-Dev v1.0` pack (POPP dev tables) + fetch/hash checks |
| I13 | `W52.bench-index-freeze` | S | `bench` | `I01`, `I06`, `I09`, `I11`, `I12`, Strata Gate | Lock 15×10 clusters, canonical prompts, seed, main & private manifest SHA-256s |
| I14 | `W52.bench-index-layer-a-sheet-prep` | S | `bench` | `I13` | Build 60-page Layer A mechanical audit Apps Script sheet + `(needs you)` Daemon Report |
| I15 | `W52.bench-index-layer-a-fold` | XS | `bench` | `I14`, Gate B | Record defects (≤5/60) and repair systematic convention causes |
| I16a | `W52.bench-index-eval-sherlock-wave1` | S | `bench` `(cluster: sherlock)` | `I03` *(Wave 1b also `I00a`)* | Incremental pre-freeze Sherlock passes (Wave 1a proven 1-GPU models now; Wave 1b `4× H100` after `I00a`) on standard every-other-day Sherlock cadence over ready Cat 1/4/5/6 + Cat 2 candidates + Cat 3, keyed by `(image_sha256, prompt_sha256)` |
| I16 | `W52.bench-index-eval-sherlock` | S | `bench` `(cluster: sherlock)` | `I13` | Prep delta open-weight ECI-linked vLLM pack (skips `I16a` cached pairs); plain `plan-edit.sh hold` for Duo submit |
| I17 | `W52.bench-index-eval-colab` | S | `bench` `(cluster: colab)` `(uses: light,long-clock)` | `I13` | Run remaining open-weight & specialist models; write under `segbench-results/archiveocr-index/` |
| I18 | `W52.bench-index-eval-final` | M | `bench` `(uses: light,paid,long-clock)` | `I15`, `I16`, `I17` | Run proprietary ECI-linked models + single private-set pass (within `$25–$50` est. API / late-stage or EOW subscriptions) |
| I19 | `W52.bench-condensed-index` | M | `bench` | `I02`, `I04`, `I18` | Compute cluster-bootstrap + t-intervals + NES floors + public–private gap; publish Benchmark Card (`closes: execution-plans/archiveocr-index-v1-plan.md`) |

**Owner HOLD Gates (strictly one gate per item):**
- **`W52.bench-strata-plan-complete`** (existing, moved onto `I13` `W52.bench-index-freeze`) — owner confirms strata pool is ready for `v1.0` freeze.
- **Gate A: `W52.bench-index-degradation-ratings-done`** (on `I11` only) — owner/second rater finishes two-rater degradation sheet.
- **Gate B: `W52.bench-index-layer-a-owner-ok`** (on `I15` only) — owner/student finishes 60-page Layer A mechanical audit sheet.
