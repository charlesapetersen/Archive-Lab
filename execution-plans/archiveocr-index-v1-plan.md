# ArchiveOCR-Index v1.0 — Condensed, ECI-Compatible AI Benchmark Plan

> **Single Source of Truth (Owner Approved, 2026-12-22; reviewed by Astra 6.3 and Opus 5.6).**
> Do not duplicate mutable rules from this plan into other guides; link here instead. All active child items are tracked in the `<!-- plan-manifest -->` below and mechanically verified by `ops/autonomous/check-plan-sync.sh`, `ops/autonomous/check-policy-coherence.sh`, `plan-edit.py` Gate 5, and weekly `W52.bench-expand-hygiene`.
>
> **Primary audience:** AI researchers, frontier labs, and composite capability indices (**Epoch Capabilities Index [ECI]**, Artificial Analysis Intelligence Index, Epoch Benchmark Reviews, HELM/VHELM).  
> **Separate track preserved unchanged:** Working historians retain the full **Global Scripts & Eras Atlas**, per-language/per-script tables, and existing coverage completion criteria in [`ArchiveOCRBench/README.md`](../ArchiveOCRBench/README.md) and [`ArchiveOCRBench/data/bench_coverage_plan.json`](../ArchiveOCRBench/data/bench_coverage_plan.json).

<!-- plan-manifest
plan: execution-plans/archiveocr-index-v1-plan.md
closeout: W52.bench-condensed-index
items:
  - P1-prompt: W52.bench-index-prompt-and-refusal-fix (DONE)
  - P2-meta: W52.bench-index-metadata-audit (OPEN)
  - P3-tables: W52.bench-index-tables-pilot (OPEN)
  - P4-release: W52.bench-condensed-index (OPEN, closeout gate)
  - H1-hygiene: W52.bench-expand-hygiene (STANDING)
-->

---

## 1. Strategic Goals & Core Validity Commitments

1. **One canonical prompt contract (blocking fix first):** Replace the current mixed prompt regime—where the default prompt (`ArchiveProcessor/scripts/segbench/ocr_truth.py:104`) describes a "US archive" and asks to keep page numbers, marginalia, and hyphenation while **80% of `manifest-ext-v1.jsonl` rows (4,994/6,269)** omit running heads, folios, or marginalia, and ~30 strata inject language/place/date hints—with **one standardized prompt template + controlled `convention_flags`** sent identically to every evaluated model (§4.1).
2. **Honest provenance + truly private contamination check:** Because `ArchiveProcessor/segbench-results/bench-corpus/manifest-ext-v1.jsonl` is tracked in git (carrying `item_url`, `reference_url`, page IDs, and hashes), describe the existing extension strata accurately as a **"publicly sourced evaluation set with unlisted website membership"** (never rewriting git history). Pair it with a **genuinely private validation set** (**12 independent source clusters = 2 per category, 120 pages**; 18 optional) stored strictly outside the public Git repository and outside the standing auto-scoring queue (`ext_cloud_hydrogen.py`), scored once at freeze to publish the empirical **public-vs-private score gap** (§5.1).
3. **Single ECI headline series by default:** Publish `ArchiveOCR-Index v1.0` as one raw `[0, 1]` composite series for ECI ingestion, with the six mutually exclusive document categories reported as diagnostics. Do not claim disjoint strata guarantee IRT local independence, and do not gate ECI submission on noisy small-sample residual correlations (§4.3).
4. **Exogenous categories with minimum difficulty floors:** Define all categories strictly by observable, timeless document properties—never binning holdout strata by model scores—with a simple minimum-count floor (`≥2` accessible, `≥3` challenging clusters per category, §3.1).
5. **Incentivize underrepresented languages & scripts rigorously:** Give **Underrepresented Languages & Scripts** equal category weight (`1/6` in a 6-category headline, or `1/5` in a 5-category fallback), defined strictly by a **pinned FineWeb-2 language–script threshold** (not coverage tiers or ad-hoc mixes), giving frontier labs a strong leaderboard incentive (+5.0 headline points for a +30-point gain) while 83% of the index tests broadly recognized document-perception challenges (§3.1).
6. **Conditional `Tables & Ledgers` with a bug-free 2D metric:** Launch a 3-source **Tables & Ledgers** pilot immediately using **Monotonically Aligned Nonempty-Cell F1** (fixing empty-cell and row-shift failures in standard GriTS and position-indexed F1), with a calendar cutoff so a validated 5-category transcription `v1.0` ships cleanly if Tables lags (§3.2, §4.2).
7. **Hard in-print material via Stanford libraries:** Use Stanford Library scans, Interlibrary Loan (ILL), and library databases (logged via `execution-plans/items/W52.bench-expand-clickthroughs/`) for hard paleographic and in-print strata that lack open-web scans.

---

## 2. Current Verified Inventory & Repo Defects

Verified against `ArchiveOCRBench/data/panel-data.json` and `ArchiveOCRBench/data/bench_coverage_plan.json` (2026-12-22):

- **Extension inventory:** **189 mapped extension strata (6,249 mapped pages; 193 live ext strata / 208 total)**, of which **155 are Tier 1 (`external-human-verified`)** (151 mapped to coverage tiers `1.a`=76, `1.b`=30, `2`=25, `3`=20; 4 without direct coverage-tier assignment).
- **Provisional saturation profile (mixed prompts — provisional until dev rescore under §4.1):** On Tier-1 direct strict scores (`best_cloud`, which takes the per-stratum max across readers and overstates single-model saturation): Print 32/47 (68%) ≥95% NES, Typescript 6/9 (67%), Newspaper 1/7 (14%), Handwriting 4/67 (6%).
- **Repo-verified defects to fix before freeze:**
  1. **Prompt/convention contradiction** (`ocr_truth.py:104`, ~30 bespoke stratum prompts vs. 80% manifest omit-conventions).
  2. **False-positive refusal zeroing** (`ArchiveProcessor/scripts/segbench/corpus/ext_cloud_hydrogen.py:136`): `REFUSAL_RE` matches `"copyrighted material"` / `"copyrighted works"` anywhere in a reply and scores the page `0`—so faithfully transcribing a printed copyright notice zeros the page. Must require a short reply with low reference overlap before classifying as refusal, with a regression test.
  3. **Strata ≠ source clusters:** Some strata combine distinct works/archives (e.g., `E9` draws on ~9 imprints; `E3` combines Lomax papers with Law Library reports). **`source_cluster_id` must be attached at the page level**, and sampling operates on independent source clusters, not stratum IDs.
  4. **Agent-CLI elicitation risk:** Current Gemini subscription runs wrap an agent CLI that calls `read_file` on images. Published `ArchiveOCR-Index v1.0` rows must use **direct APIs** (Sherlock/Colab vLLM for open models; Batch/Gateway APIs for proprietary anchors) or subscription runs backed by a documented dev-set CLI-vs-API parity check (§7).

---

## 3. Benchmark Architecture: Six Externally Defined Document Categories

> **Architecture statement:** *ArchiveOCR-Index measures historical document perception across externally defined document categories. Categories are mutually exclusive for aggregation (assigned by deterministic precedence) and may share underlying model capabilities. Equal weights express intended coverage priorities rather than assumed statistical orthogonality.*

### 3.1 Categories, Precedence & Difficulty Floors

- **Deterministic category precedence** (when a page-level source cluster spans multiple traits):  
  `3. Tables & Ledgers` → `6. Underrepresented Languages & Scripts` → `5. Pre-Modern Paleography` → `2. Degraded & Microfilm Sources` → `4. Historical Handwriting & Cursive` → `1. Historical Print & Complex Layout`.
- **Clean typescript & plain modern print exclusion:** Clean post-1850 single-column mainstream Latin movable-type books **and** clean typescripts are excluded from `ArchiveOCR-Index v1.0` (retained in the Historian Atlas) to prevent trivial saturation.
- **Difficulty floors:** Within each category, require **at least 2 accessible** and **at least 3 challenging** independent source clusters, assigned by a human using a 1-page observable rubric *before* model scoring (report the achieved score distribution afterward).

| # | Category | Core Capability Emphasized | Objective Inclusion Rules |
|---|---|---|---|
| **1** | **Historical Print & Complex Layout** | Archaic typography, multi-column reading order, vertical layouts, marginalia/commentaries | Clean-to-moderate scans of blackletter/Fraktur, long-`ſ` letterpress, East Asian vertical/woodblock print, archaic non-Latin movable type, dense multi-column newspapers, scholarly print with marginalia/apparatus, and historical spellings of high-resource languages. Excludes clean post-1850 single-column mainstream Latin books & clean typescripts. |
| **2** | **Degraded & Microfilm Sources** | Visual noise & reproduction-impairment robustness | Sources admitted by the **two-rater objective degradation protocol** (§3.3)—poor microfilm, heavy bleed-through, faded ink, broken/low-contrast impressions, mimeographs, faded carbon copies, stained newsprint (no handheld camera photos). High-/mid-resource scripts (via precedence, underrepresented scripts go to Category 6). Excludes physically missing/unrecoverable text unless rules explicitly handle it. |
| **3** | **Tables & Ledgers** *(Conditional — §3.2)* | 2D grid alignment & tabular cell extraction | Printed and handwritten historical tables, census sheets, financial/shipping ledgers, market tables, and weather/parish registers with verified cell-level GT. **Non-tabular forms deferred out of v1.0** to a separate future pilot. |
| **4** | **Historical Handwriting & Cursive** | Continuous cursive decoding & contextual disambiguation | Post-1500/early-modern & modern cursive across high-/mid-resource traditions (letters, diaries, Kurrent/Sütterlin, clerical/notarial hands, Arabic/Hebrew/CJK/Indic/Cyrillic/Greek cursive, historical orthographies of major languages, typed drafts with handwritten insertions). |
| **5** | **Pre-Modern Paleography** | Extreme out-of-distribution visual paleography, ligatures, abbreviations | Pre-1500/1600 charters, medieval bookhands, codices, and clean documentary papyri/tablets passing the reference-convention audit (§5.1). |
| **6** | **Underrepresented Languages & Scripts** | Pure visual-orthographic fidelity under weak LLM language priors | Strictly defined via **FineWeb-2 (`HuggingFaceFW/fineweb-2`, pinned revision)** language–script counts: any `(ISO-639-3, script)` pair below a preregistered threshold (**<100M words**; absent pairs count as below; English handled separately as high-resource since FineWeb-2 excludes it; Joshi et al. classes reported as sensitivity check). Historical spellings of high-resource languages stay in Categories 1/4; mixed-script pages enter Category 6 only when an included pair passes the threshold. |

### 3.2 Sample Allocation, Release Gates & Conditional Tables Fallback

Under realistic cluster correlation ($\rho \approx 0.3$), **`15 × 10` (150 pages/category)** achieves *tighter* standard error (`0.94× SE`) than `12 × 20` (240 pages/category) while cutting inference cost by **37.5%**. Archive strata still retain ≥20 distinct pages; the condensed index samples **10 pages per independent page-level source cluster** (fixed random seed).

| Category | Target clusters × pages | Normal minimum | Hard headline floor | Cap per script/hand family |
|---|---:|---:|---:|---:|
| 1. Historical Print & Complex Layout | 15 × 10 (150 pp) | 12 × 10 | 10 × 10 | ≤2 clusters |
| 2. Degraded & Microfilm Sources | 15 × 10 (150 pp) | 12 × 10 | 10 × 10 | ≤2 clusters |
| 3. Tables & Ledgers *(conditional)* | 15 × 10 (150 pp) | **12 × 10 + validated scorer** | **10 × 10 + validated scorer** | ≤2 clusters |
| 4. Historical Handwriting & Cursive | 15 × 10 (150 pp) | 12 × 10 | 10 × 10 | ≤2 clusters |
| 5. Pre-Modern Paleography | 15 × 10 (150 pp) | 12 × 10 | 10 × 10 | ≤2 clusters |
| 6. Underrepresented Languages & Scripts | 15 × 10 (150 pp) | 12 × 10 | 10 × 10 | ≤2 clusters |
| **Total (6-cat / 5-cat fallback)** | **900 pp / 750 pp** | **720 pp / 600 pp** | **600 pp / 500 pp** | — |

- **Conditional Tables gate + calendar cutoff:** Run `W52.bench-index-tables-pilot` immediately (3 independent Tier-1 sources: **TEI tables from TCP/DTA [disjoint works from `E1`] + HisClima ship logs + one verified ledger/rainfall source**; keep **POPP** for Public Dev only). Set a firm calendar cutoff at freeze readiness: if Category 3 misses scorer validation or the 10-cluster floor, **ship a 5-category transcription `ArchiveOCR-Index v1.0` (20% each)** plus an experimental Tables companion, promoting Tables in `v2.0` (rescoring the common model panel).

### 3.3 Objective Degradation Protocol (Simple, Script-Universal, Zero Script Expertise Needed)

1. **Provenance:** Record `acquisition_medium` (`microfilm | direct_scan | photocopy | carbon | stencil_mimeo | unknown`) from catalog/file metadata.
2. **Two-rater visual stroke impairment rating:** Two people (no script-reading expertise required) independently inspect 3 sampled pages per candidate source at fixed zoom and estimate the share of text strokes broken, filled, faded, or obscured: **`<5%`**, **`5–25%`**, or **`>25%`**.
3. **Admission rule:** Qualifies for Category 2 if both raters score `≥5%` on at least 2 of 3 pages (a third rater resolves disagreements; report inter-rater kappa). Never use OCR/VLM confidence to admit sources.
4. **Descriptive image diagnostics only:** Log grayscale ink–background separation, background unevenness, and pixels per text line on both raw and resized model inputs purely as descriptive metadata (optional small synthetic paired degradation diagnostic kept outside the headline).

---

## 4. Scoring, Prompt Contract & ECI Integration

### 4.1 Canonical Prompt Contract & Transcription Scoring (Categories 1, 2, 4, 5, 6)
- **Unified prompt template (zero leaks):** One neutral template ("Transcribe all visible text on this historical document page accurately…") parameterized strictly by explicit boolean `convention_flags` (`include_running_heads`, `include_folios`, `include_marginalia`, `include_footnotes`, `join_line_wrap_hyphens`, `expand_abbreviations`, `include_deletions`). **Strictly forbid** language, date, place, script, or work-title hints. Send identical text to every evaluated model.
- **Primary `[0, 1]` metric:** Macro-averaged **Strict NES** across independent page-level source clusters (equal cluster weight; model refusals, empty outputs, and token-cap loops = `0`; transient infra/API errors retried under a fixed policy). Primary NES (`ArchiveProcessor/scripts/segbench/ocr_panel_score.py:101`) already operates on Unicode grapheme clusters (`\X`); publish **code-point NES** as sensitivity analysis alongside NFC/bidi/whitespace conformance fixtures.
- **Nonzero NES floor disclosure:** Measure and publish each category's **random same-source page-pair NES floor** (do not rescale v1.0 scores).
- **Companion diagnostics (JSON/CSV only):** **`NES ≥ 0.90 rate`**, **`Word F1`**, **`1 − cMER`**, **Reading-Order Edit Distance**, **Answered Rate**, **Loop/Cap Rate**.
- **Pre-freeze code fix:** Narrow `REFUSAL_RE` in `ext_cloud_hydrogen.py:136` to require short reply length and low reference overlap, with unit tests covering pages containing literal printed copyright notices.

### 4.2 Tables & Ledgers Metric (Category 3 — Exact Formula & Numerical Fixtures)
- **Canonical GT:** Cell JSON `(row, col, rowspan, colspan, text, is_blank)`.
- **Model output:** Restricted HTML `<table>` with deterministic canonical parser.
- **Primary `[0, 1]` metric — Monotonically Aligned Nonempty-Cell F1:** Compute 2D monotonic row/column alignment (as in GriTS), assign **zero weight to blank–blank matches**, and score:

$$\text{F1}_{\text{cell}} = \frac{2 \sum_{(r,c) \in M} \text{NES}(\text{ref}_{r,c},\, \text{pred}_{r,c})}{|\text{nonempty ref cells}| + |\text{nonempty pred cells}|}$$

- **Mandatory numerical scorer fixtures (`test_table_scorer.py`, must pass before Category 3 freezes):**
  1. Correct grid, all populated cells empty → **exact `0.000`**
  2. One of 20 fully populated rows omitted mid-table → **exact `38/39 = 0.974`**
  3. Two adjacent columns of 8 swapped (distinct values) → **exact `0.875`**
  4. Identical cell values in equivalent valid HTML markup → **exact `1.000`**
  5. Hallucinated values in blank cells → **strictly penalized via denominator**
  6. Repeated headers, merged `rowspan`/`colspan`, ditto marks, and multi-table pages → **deterministic documented outputs**
- **Mandatory table diagnostics:** **`(row label, column header, value)` triple accuracy**, `GriTS-Topology`, full `TEDS`, exact numeric-cell accuracy, nonempty-cell recall.

### 4.3 ECI Integration & Statistical Uncertainty
- **ECI submission:** Submit **one headline series (`ArchiveOCR-Index v1.0`)** in raw `[0, 1]` to ECI (published ECI censoring range `[0.05, 0.95]`; internal target `0.10–0.90`). Report the six category scores as diagnostics and publish residual correlations / weight-sensitivity checks informatively (not as a multi-series ingestion gate).
- **Uncertainty reporting:** Paired **source-cluster bootstrap** (resampling independent clusters within each category, keeping sampled pages identical across compared models) **plus t-based confidence intervals**, **leave-one-cluster-out rank stability**, and separate **rerun variance (`rerun_noise`)**.

---

## 5. Reference Integrity, Two-Layer Audit, Private Validation & Public Dev Harness

### 5.1 Two-Layer 60-Source Human Audit (Non-Blocking for Ongoing Work)
Respecting the repo's zero-tolerance rule against LLM truth-checking **and** the reality that neither the owner nor colleagues read all 60 scripts, split the audit into two layers—**neither blocks ongoing acquisition, metadata, prompt, or pilot work** (Layer A gates only final v1.0 public release):

- **Layer A — Script-Agnostic Mechanical & Convention Audit (Release Gate; ~2–3 hrs for owner or student, zero foreign-script expertise required):** Inspect 60 randomly sampled pages across 60 distinct source clusters (10 per category) on the exact resized model input + canonical prompt contract for: (i) image-to-reference page alignment, (ii) `convention_flags` matching included/omitted heads, folios, footnotes, and marginalia, (iii) absence of `[lacuna]` editorial brackets / apparatus / truncation artifacts, and (iv) crop/resize legibility. Pass bar: **≤5 material defects in 60** (95% upper bound ~18%, below Epoch's 20% concern bar); repair systematic causes and report both page-defect rate and affected score share.
- **Layer B — Paleographic Content Spot-Check (Non-Blocking & Transparently Disclosed):** Owner/colleagues spot-check readable scripts (e.g., English/European pages) plus an optional 5-minute public call inviting specialist scholars to verify 1–2 pages via a private Google Apps Script link. Disclose both counts transparently (`60/60 mechanically audited; X/60 specialist-verified`). Do not publish guessed numerical `c_max` ceilings.

### 5.2 Out-of-Repo Private Validation Set & Confidential Reviewer Access
- **Private validation set (12 independent clusters = 2 per category, 120 pages; 18 optional):** Stored strictly outside the public Git repo (`~/Models/archive-suite/bench-corpus/private-val-v1/` + mirrored on `/Volumes/Archive Test/Models/archive-suite/bench-corpus/private-val-v1/`) and outside `manifest-ext-v1.jsonl` / standing auto-scoring queues (`ext_cloud_hydrogen.py`). Scored once at freeze to publish the empirical **public-vs-private score gap**, alongside overlap-excluded sensitivity scores on the main set.
- **Confidential reviewer access:** Document an NDA/controlled-access workflow letting Epoch Benchmark Reviewers inspect actual evaluation items, references, and per-page model replies.

### 5.3 Public Dev / Validation Harness (`ArchiveOCR-Dev v1.0`)
Ship an openly distributable **~100–120 page dev pack** (1–2 sources per category, strictly disjoint works/archives/hashes from `ArchiveOCR-Index v1.0`—**POPP** for Tables dev only; EEBO-TCP dev works strictly disjoint from `E1` and test clusters). Bundle CC0/CC-BY fetch + SHA-256 verification, canonical prompt template + flags, preprocessing pipeline, Unicode conformance fixtures, all 6 numerical table fixtures, and the exact evaluation script.

---

## 6. Lean Changes to Existing Strata Plan & Anti-Drift Controls

Keep `ArchiveOCRBench/data/bench_coverage_plan.json` as the **sole acquisition queue** with all historian-atlas completion criteria intact:
- Add a lightweight **`ai_index_targets` shortfall view** (acting strictly as a tie-breaker among open coverage-plan slots, except for the authorized 3-source `Tables & Ledgers` pilot).
- Add a lean **7-field versioned sidecar** (`ArchiveOCRBench/data/strata_index_meta.json`, keyed by page-level `source_cluster_id`):
  1. `source_cluster_id` *(page-level independent work/archive/writer cluster)*
  2. `category` *(deterministic primary category 1–6 or `excluded_atlas_only`)*
  3. `acquisition_medium` *(`microfilm | direct_scan | photocopy | carbon | stencil_mimeo | unknown`)*
  4. `degradation_rating` *(two-rater `<5% | 5–25% | >25%` or `pending`)*
  5. `convention_flags` *(structured flags driving the §4.1 prompt contract)*
  6. `exposure_status` *(`none_known | related_edition | suspected | known_overlap`)*
  7. `eligibility` *(`pending | eligible | excluded` + 1-line reason)*
- Use existing inventory pairs for matched-comparison diagnostics (acquire zero extra strata solely for matched pairs in v1.0).

### Anti-Drift Architecture (Enforced Mechanically, Not by Memory)

| Layer | Mechanism | What It Prevents |
|---|---|---|
| **1. Plan Manifest & Gate 5** | `<!-- plan-manifest -->` at top of this file + `ops/autonomous/check-plan-sync.sh` + `plan-edit.py` Gate 5 | Any child stage silently dropping out of `SUITE_TODO.md`, or closing `W52.bench-condensed-index` while a prep item is unfinished |
| **2. Policy Coherence Ratchet** | `ops/autonomous/check-policy-coherence.sh` (`archiveocr-index-v1-ssot` + `TARGETS`) | Prose drift, deleted pointers in `W52.bench-lang-script-expand.md`, or conflicting rules across docs |
| **3. Weekly Standing Audit** | `W52.bench-expand-hygiene` runs `check-plan-sync.sh` + checks `strata_index_meta.json` coverage | Newly frozen strata accumulating without sidecar metadata or stale `ai_index_targets` shortfall counts |
| **4. Per-Item Unit-Test Gates** | `test_prompt_contract.py` (P1), `test_strata_index_meta.py` (P2), `test_table_scorer.py` (P3), SHA-256 freeze lock (P4) | Prompt/hint regressions, false-positive copyright refusals, missing sidecar fields on new Tier-1 strata, or table-scorer regressions |
| **5. Tracker Sync** | `ops/autonomous/check-tracker-sync.sh` + `plan-edit.sh` | Divergence between `SUITE_TODO.md` and `.maintenance/AUTONOMOUS_PLAN.md` |

---

## 7. Model Evaluation Budget, Routing & 4-Step Pre-Freeze Gate

### 7.1 Model Matrix & Owner-Approved Routing (Owner, 2026-12-22)
- **Primary ECI-linking anchor matrix (~12–15 general multimodal models with existing ECI scores):**
  - **6–8 open-weight ECI-linked VLMs at `$0` via direct vLLM on Sherlock / Colab** (e.g., `Qwen3-VL 8B`, `Qwen3.5 9B/27B`, `Qwen3.6 27B/35B-A3B`, `Gemma 4 26B/31B`, `Mistral Small 24B`).
  - **5–7 proprietary ECI-linked models (Gemini, GPT, Claude):**
    - **Owner-approved budget (2026-12-22): `$25–$50` total direct-API budget** for `ArchiveOCR-Index v1.0`.
    - **December Stanford AI API Gateway opportunity:** Because the Stanford gateway has a monthly `$50/mo` PTA, once `W52.bench-index-prompt-and-refusal-fix` verifies the canonical prompt contract and `REFUSAL_RE` fix, it is authorized to run early, correctly-prompted gateway anchor/parity requests before Dec 31 (never running unverified prompts).
    - **Subscriptions preferred where possible, saved for late-stage or EOW surplus:** Run proprietary anchors via `$0` subscriptions late in the process or during final-24h end-of-week surplus quota (`W52.bench-expand-cloud-eow`), validated by a small (~100-page) matched CLI-vs-API parity check on the dev harness so route behavior is transparently documented.
- **Companion OCR-specialist table:** Report `Apple Vision`, `LightOnOCR-3-4B`, `PaddleOCR-VL`, `CHURRO-3B` (with overlap flagged), and script specialists separately alongside the ECI-linked matrix.

### 7.2 Streamlined 4-Step Pre-Freeze Gate (`W52.bench-condensed-index`)
1. **Freeze:** Lock canonical prompt contract, page-level `source_cluster_id` sampling rules, FineWeb-2 revision & `<100M` threshold, random seed, main holdout manifest, and private 12-cluster out-of-repo validation manifest (`SHA-256`).
2. **Release Audit:** Complete Layer A of the 60-source human audit (≤5 material defects; Layer B opportunistic/non-blocking) and resolve any systematic convention defects.
3. **Dev Harness Validation:** Pass Unicode conformance tests, `REFUSAL_RE` tests, (if Tables qualifies) all 6 numerical table fixtures, and dev-set prompt/resolution/output-cap + CLI-vs-API parity checks.
4. **Final Run & Release:** Complete the 12–15 ECI-linked general model matrix (main + 12-cluster private validation set) + companion OCR-specialist table, compute source-cluster bootstrap + t-intervals + NES floors + public–private gap, and publish `archiveocr-index-v1.json`/`.csv`, Benchmark Card, Public Dev Harness, and confidential Epoch reviewer-access procedure.
