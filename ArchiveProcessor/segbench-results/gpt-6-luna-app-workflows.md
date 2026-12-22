# GPT-6 Luna across Archive Suite non-OCR app workflows (W46.gpt-6-luna-app-workflows)

Generated on 2026-12-21 by [`scripts/segbench/gpt_6_luna_workflows.py`](../scripts/segbench/gpt_6_luna_workflows.py) and [`scripts/segbench/gpt_app_gaps.py`](../scripts/segbench/gpt_app_gaps.py) (aggregate JSON: [`gpt-6-luna-app-workflows.json`](gpt-6-luna-app-workflows.json)). Reuses the non-OCR GPT workflow inventory in [`gpt-app-benchmark-gaps.md`](gpt-app-benchmark-gaps.md). Page OCR is measured separately in [`gpt-6-luna-subscription-ocr.md`](gpt-6-luna-subscription-ocr.md).

## Route, settings, and subscription usage

- **Model & route:** Exact `gpt-6-luna` (verified via Codex `model/list`, `inputModalities: ["text", "image"]`) at **`low`** reasoning effort through the signed-in ChatGPT/Codex subscription (`codex app-server`, `edu_pro`, `credits.hasCredits = false`, `included_only = True`).
- **Total calls & cost:** **1,702 new calls** across **6 locally runnable non-OCR workflows (8 benchmark arms)**:
  - Box/folder photo recognition: 478 photos
  - Public-strata rotation: 480 turns (120 pages × 4 turns)
  - Owner held-out rotation: 61 requests (119 pages / 476 turns)
  - Printed note-link VLM detection: 81 dev pages
  - Unified cloud metadata: 300 calls (150 text-only + 150 text+1,600 px images)
  - Document boundaries (`c3`): 302 windows (179 locked boxes + 123 owner test boxes)
  - **API spend:** **$0.00**. **Weekly Codex subscription usage:** **15% → 16%** (+1 percentage point).

## Executive summary

Consistent with [`gpt-6-luna-subscription-ocr.md`](gpt-6-luna-subscription-ocr.md) (where `gpt-6-luna` trailed `gpt-6.2-sol` by −23.49 pp on public OCR and −2.98 pp on owner OCR), **`gpt-6-luna` (low) underperforms `gpt-6.1-terra` and `gpt-6.2-sol` across every measured non-OCR workflow** while offering little or no latency advantage over `gpt-6.1-terra`:

| Workflow / arm | Frozen input & truth | GPT-6 Luna (low) | Current GPT / app baseline | Missing / invented / unparsed | Luna median s (vs baseline) | Verdict |
|---|---|---|---|---|---|---|
| **Document boundaries (`c3`) — 3 locked boxes** | 179 windows, 509 known gaps (`Sasha`, `IllustratedReview`, `SC0122`) | **485/509 (95.28%)** (`Sasha` 93.14%, `IllusRev` 93.15%, `SC0122` 98.94%) | **GPT-6.2 Sol** 500/509 (**98.23%**); **GPT-6.2 Astra** 496/509 (**97.45%**) | **0/179** invalid; 17 false splits, 7 false merges | **8.82 s** (Sol 8.9 s, Astra 10.4 s) | Clears W47 floor, but −2.95 pp behind Sol at same speed |
| **Document boundaries (`c3`) — 2 owner test boxes** | 123 windows, 313 known gaps (`Stanton`, `RG165`) | **279/313 (89.14%)** gap acc; pages exact no-review: `Stanton` **70.78%**, `RG165` **85.37%** | **GPT-6.2 Sol** pages exact no-review: `Stanton` **87.24%**, `RG165` **92.68%** | **0/123** invalid; 33 false splits (30 on `Stanton`), 1 false merge | **9.90 s** (Sol 9.5 s) | Heavy over-splitting on `Stanton`; keep Sol |
| **Box/folder photo recognition** | 478 held-out test photos (256 px, seed 7) | **387/478 (80.96%)** 3-class; **132/197 (67.01%)** container recall (`box` 87.50%, `folder` 44.30%) | **GPT-6.2 Sol** 87.87% / 74.62%; **GPT-6.1 Terra** 86.82% / 70.56%; **Core ML** 99.49% recall | **0/478** unparsed; 65 missed containers (5 box, 60 folder); **2/281 (0.71%)** doc false alarms | **2.91 s** (Terra 2.97 s, Sol 2.95 s) | Misses >55% of folder labels; keep Core ML router |
| **Deployed rotation — owner held-out** | 61 requests / 119 pages / 476 turns | **49/61** exact, **36/45** escalations, **115/119** pages all-4 exact | **Terra / Astra / Gemini 3.7 & 3.8**: all **50/61**, **38/45**, **116/119** | **0/61** abstentions; 6 axis, 6 flip (4/119 pages wrong) | **3.02 s** (Terra 3.07 s, Astra 6.1 s) | Slightly behind Terra/Gemini at identical speed |
| **Deployed rotation — public charters & non-Latin** | 120 frozen pages × 4 turns = 480 turns (`L1,L4,L7,N1,N4,N5`) | **447/480 (93.12%, CI 89.38–96.25%)**; **447/472 (94.70%)** w/o 2 `N1` | **GPT-6.1 Terra** 468/480 (**97.50%**); **Gemini 3.7** 467/480 (**97.29%**) | **0/480** abstentions; 19 axis, 14 flip (`L7` 78.75%, `N4` 92.50%) | **3.33 s** (Terra 4.07 s) | −4.17 pp vs Gemini 3.7 (CI −7.08 to −1.67); weak on charters (`L7`) |
| **Unified cloud metadata (text+1,600 px images)** | 150 frozen docs (110 base, 30 clippings, 10 handwritten) | **112/135** exact years, **70/85** exact titles (`ed2` 72/85, `too close`), **0.857** sender / **0.866** recip F1 | **GPT-6.1 Terra+img** 122/135 yr, 71/85 title (`fill`), 0.875 / 0.940 F1; **Astra+img** 121/135 yr, 73/85 title, 0.906 / 0.925 F1 | **0/150** unparsed; 9 false years; titles: 2 missed, 1 invented, 6 wrong; entities: 2 sender / 1 recip invented | **7.05 s** (Terra 7.00 s, Astra 9.44 s) | −10 exact years & −0.074 recip F1 vs Terra at identical speed |
| **Unified cloud metadata (text-only)** | Same 150 frozen docs, Vision text only | **108/135** exact years, **45/85** exact titles (`below the bar`), **0.738** sender / **0.822** recip F1 | **GPT-6.1 Terra text** 115/135 yr, 52/85 title, 0.746 / 0.891 F1; **Astra text** 116/135 yr, 59/85 title, 0.762 / 0.892 F1 | **0/150** unparsed; 8 false years; titles: 12 missed, 0 invented, 22 wrong; entities: 2 sender / 0 recip invented | **6.05 s** (Terra 6.08 s, Astra 8.66 s) | Trails both Terra and Astra on every field |
| **Printed note-link VLM detection** | 81 frozen dev pages, 144 reference markers | **134/144 (93.06%)** marker recall; **75/84 (89.29%)** backmatter; **103/144** replay link matches | **Astra / Gemini 4 Neon** 144/144 (**100.0%**); **Terra** 143/144 (**99.31%**) | **1/81** unparseable reply; 10 missed markers (9 backmatter); **0 wrong links** | **4.27 s** (Terra 4.09 s, Astra 6.20 s) | Slower and −6.25 pp less recall than Terra |

**Recommendation:** Do **not** route any Archive Suite workflow to `gpt-6-luna`. Keep `gpt-6.1-terra` as the fast/cost-efficient GPT tier and `gpt-6.2-sol` as the segmentation/OCR workhorse.

---

## Detailed results by workflow

### 1. Document boundaries (`c3`) — 3 locked boxes & 2 owner test boxes

**3 locked boxes (179 windows, 527 photographed pages, 509 known gaps; `seg_kit_c3_chatgpt.py` pack):**

| Box | Known gaps | GPT-6 Luna (low) | Luna false splits / merges | Luna pages exact | GPT-6.2 Sol (low) | GPT-6.2 Astra (low) |
|---|---:|---:|---:|---:|---:|---:|
| `Sasha` | 175 | **163/175 (93.14%)** | 6 / 6 | 49.43% | 172/175 (98.29%) | 170/175 (97.14%) |
| `IllustratedReview` | 146 | **136/146 (93.15%)** | 9 / 1 | 80.27% | 141/146 (96.58%) | 140/146 (95.89%) |
| `SC0122` | 188 | **186/188 (98.94%)** | 2 / 0 | 90.50% | 187/188 (99.47%) | 186/188 (98.94%) |
| **Pooled** | **509** | **485/509 (95.28%)** | **17 / 7** | — | **500/509 (98.23%)** | **496/509 (97.45%)** |

- **Parse / failures / usage:** 179/179 valid on first attempt (**0** invalid attempts, **0** failed windows); median **8.82 s** (p95 13.27 s, max 25.16 s); 4,440,982 input tokens (1,704,448 cached), 47,029 output tokens; `$0.00`.

**2 owner test boxes (`Stanton` + `RG165`, 123 windows, 313 known gaps; `seg_magazine_c3_chatgpt.TEST`):**

| Box | Known gaps | GPT-6 Luna gap acc | Luna false splits / merges | Luna pages exact (no-review) | GPT-6.2 Sol pages exact (no-review) |
|---|---:|---:|---:|---:|---:|
| `Stanton` | 238 | **207/238 (86.97%)** | 30 / 1 | **70.78%** | 87.24% |
| `RG165` | 75 | **72/75 (96.00%)** | 3 / 0 | **85.37%** | 92.68% |
| **Pooled** | **313** | **279/313 (89.14%)** | **33 / 1** | — | 88.62% |

- **Parse / failures / usage:** 123/123 valid on first attempt (**0** invalid attempts, **0** failed windows); median **9.90 s** (p95 15.34 s, max 20.21 s); 4,177,928 input tokens (1,267,456 cached), 31,745 output tokens; `$0.00`.

---

### 2. Box/folder photo recognition (478 held-out test photos, 256 px, seed 7)

| Model / route | Unparsed | 3-class exact (95% Wilson) | Container recall (box+folder) | Box exact (n=48) | Folder exact (n=149) | Missed containers | Doc false alarms (n=281) | Median / p95 s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **GPT-6 Luna** (low, Codex) | 0/478 | **387/478 (80.96%, 77.20–84.23)** | **132/197 (67.01%, 60.17–73.19)** | 42/48 (87.50%) | **66/149 (44.30%)** | **65** (5 box, 60 folder) | **2/281 (0.71%, 0.20–2.56)** | 2.91 / 14.01 |
| **GPT-6.2 Sol** (low, Codex) | 0/478 | **420/478 (87.87%, 84.63–90.50)** | **147/197 (74.62%, 68.11–80.19)** | **46/48 (95.83%)** | 95/149 (63.76%) | 50 (2 box, 48 folder) | 2/281 (0.71%) | 2.95 / 55.90 |
| **GPT-6.1 Terra** (low, Codex) | 0/478 | 415/478 (86.82%, 83.49–89.56) | 139/197 (70.56%, 63.85–76.48) | 41/48 (85.42%) | 95/149 (63.76%) | 58 (7 box, 51 folder) | 2/281 (0.71%) | 2.97 / 13.89 |
| **Core ML `BoxFolderDetector`** (0.03) | 0/478 | — *(binary router)* | **196/197 (99.49%)** | **48/48 (100.0%)** | **148/149 (99.33%)** | **1** (1 folder) | 67/281 (23.8%) | 0.02–0.056 |

- **Confusion matrix (Luna, truth → pred):** `box→box` 42, `box→folder` 1, `box→doc` 5; `folder→folder` 66, `folder→box` 23, `folder→doc` 60; `doc→doc` 279, `doc→box` 2, `doc→folder` 0.
- **Paired vs Core ML (0.03):** Core ML caught **64** containers Luna missed, with **0** Luna-only containers; Core ML had 65 doc false alarms Luna rejected, with 0 Luna-only false alarms.
- **Token usage:** 6,554,514 input (5,007,488 cached) / 3,480 output; `$0.00`.

---

### 3. Deployed rotation — public charters & non-Latin (480 turns) and owner held-out (61 requests)

**Public-strata comparative rotation (`L1, L4, L7, N1, N4, N5`; 120 frozen pages × 4 turns = 480 turns):**

| Stratum | Turns | GPT-6 Luna (low) (95% page CI) | Luna axis / flip / abstain | GPT-6.1 Terra (low) | Gemini 3.7 Flash (`gw-order0`) |
|---|---:|---:|---:|---:|---:|
| `L1` English handwriting | 80 | **80/80 (100.0%, 100.0–100.0)** | 0 / 0 / 0 | 80/80 (100.0%) | 80/80 (100.0%) |
| `L4` ledgers & tables | 80 | **80/80 (100.0%, 100.0–100.0)** | 0 / 0 / 0 | 80/80 (100.0%) | 80/80 (100.0%) |
| `L7` charters | 80 | **63/80 (78.75%, 65.0–90.0)** | 9 / 8 / 0 | 80/80 (100.0%) | 79/80 (98.75%) |
| `N1` Arabic | 80 | **71/80 (88.75%, 73.75–100.0)** | 9 / 0 / 0 | 72/80 (90.0%) | 71/80 (88.75%) |
| `N4` Hebrew | 80 | **74/80 (92.50%, 87.5–97.5)** | 0 / 6 / 0 | 76/80 (95.0%) | 79/80 (98.75%) |
| `N5` Chinese print | 80 | **79/80 (98.75%, 96.25–100.0)** | 1 / 0 / 0 | 80/80 (100.0%) | 78/80 (97.50%) |
| **Pooled public (as stored)** | **480** | **447/480 (93.12%, 89.38–96.25)** | **19 / 14 / 0** | **468/480 (97.50%)** | **467/480 (97.29%)** |
| **Without 2 possibly-turned `N1` pages** | **472** | **447/472 (94.70%, 91.53–97.25)** | **11 / 14 / 0** | **468/472 (99.15%)** | **467/472 (98.94%)** |
| **Cascade (Vision+PP-LCNet agree, else Luna)** | **480** | **445/480 (92.71%, 88.75–96.04)** | **23 / 12 / 0** (207 esc.) | **463/480 (96.46%)** | **462/480 (96.25%)** |

- **Paired vs Gemini 3.7 Flash (480 turns):** Luna got 5 turns right that Gemini missed; Gemini got 25 turns right that Luna missed (**−4.17 pp, 95% page-clustered CI −7.08 to −1.67 pp**).
- **Latency & usage:** median **3.33 s** (p95 14.50 s, max 17.06 s); 7,568,841 input (5,505,024 cached) / 2,400 output; `$0.00`.

**Owner held-out rotation (61 requests: 45 cascade escalations + 16 stored-turned checks; 119 pages / 476 turns):**

- **GPT-6 Luna (low):** **49/61 exact** (6 axis, 6 flip, 0 abstentions), **36/45 escalations**, **13/16 check-only**, **115/119 pages right at all 4 turns**, **4/119 pages wrong**; stored-turned owner check 4/5 (matching all comparators).
- **Paired vs Gemini 3.7 / 3.8 Flash / GPT-6.2 Astra / GPT-6.1 Terra** (all four tied at 50/61 exact, 38/45 escalations, 116/119 all-4 exact): Luna − baseline = −1 on asked (1 Luna-only, 2 baseline-only; 95% CI −9.84 to +4.69 pp), −2 on escalations (0 Luna-only, 2 baseline-only; CI −14.29 to 0.00 pp), −1 page on all-4 exact (CI −2.52 to 0.00 pp).
- **Latency & usage:** median **3.02 s**; 961,339 input (590,720 cached) / 305 output; `$0.00`.

---

### 4. Unified cloud metadata call (`W49.proc-metadata-unified-apply`, 150 frozen docs)

Scored on the exact same 150 frozen lead documents (110 base, 30 clippings, 10 handwritten; prompt SHA-256 verified byte-identical to `lead-gpt-6.1-terra-image`) with `metadata_unified_score.py`:

| Arm | Parsed | Year exact (n=135) | False years | Month exact (n=93) | Title exact / ed2 (n=85) | Title verdict (miss / inv / wrong) | Sender F1 (inv) | Recipient F1 (inv) | Median s |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| **GPT-6 Luna (text+image)** | 150/150 | **112 (82.96%)** | 9 | 79 (84.95%) | **70 / 72** | `too close` (2 / 1 / 6) | **0.857** (2) | **0.866** (1) | **7.05** |
| **GPT-6 Luna (text-only)** | 150/150 | **108 (80.00%)** | 8 | 74 (79.57%) | **45 / 45** | `below the bar` (12 / 0 / 22) | **0.738** (2) | **0.822** (0) | **6.05** |
| GPT-6.1 Terra (text+image) | 150/150 | **122 (90.37%)** | 7 | **85 (91.40%)** | 71 / 71 | **`fill`** (5 / 1 / 4) | 0.875 (1) | **0.940** (0) | 7.00 |
| GPT-6.1 Terra (text-only) | 150/150 | 115 (85.19%) | 10 | 77 (82.80%) | 52 / 53 | `below the bar` (12 / 0 / 14) | 0.746 (1) | 0.891 (1) | 6.08 |
| GPT-6.2 Astra (text+image) | 150/150 | 121 (89.63%) | 7 | **85 (91.40%)** | **73 / 73** | `too close` (1 / 1 / 6) | **0.906** (1) | 0.925 (0) | 9.44 |
| GPT-6.2 Astra (text-only) | 150/150 | 116 (85.93%) | 8 | 80 (86.02%) | 59 / 61 | `too close` (8 / 1 / 11) | 0.762 (1) | 0.892 (0) | 8.66 |

- **Additional owner item fields (text+image, exact / total docs; Pass 26 note: filled-truth denominators are smaller — e.g., `title` `n=79` filled [Astra 73/79], `byline` `n=21` filled [Astra 21/21]):** `kind` 30/39 (Terra 34/39, Astra 32/39), `byline` 17/25 (Terra 19/25, Astra 21/25), `publication` 27/39 (Terra 28/39, Astra 32/39), `publication_date` 15/28 (Terra 17/28, Astra 19/28), `recipient_place` 20/29 (Terra 19/29, Astra 19/29).
- **Token usage:** Luna text-only 2,522,044 in (1,150,720 cached) / 36,938 out; Luna text+image 3,267,388 in (1,182,720 cached) / 37,510 out; `$0.00`.

---

### 5. Printed note-link VLM detection (`W52`, 81 frozen dev pages, 144 reference markers)

| Model | Usable replies | Pooled markers matched (n=144) | Backmatter markers matched (n=84) | Pooled destination-kind matches / other links | Backmatter destination-kind matches / other links | Median s |
|---|---:|---:|---:|---:|---:|---:|
| **GPT-6 Luna** (low, Codex) | **80/81** | **134/144 (93.06%)** | **75/84 (89.29%)** | **103 / 0** | **73 / 0** | **4.27 s** |
| **GPT-6.1 Terra** (low, Codex) | 81/81 | 143/144 (99.31%) | 84/84 (100.0%) | 113 / 0 | 83 / 0 | 4.09 s |
| **GPT-6.2 Astra** (low, Codex) | 81/81 | **144/144 (100.0%)** | **84/84 (100.0%)** | **114 / 0** | **83 / 0** | 6.20 s |
| **Gemini 4 Neon** (low) | 81/81 | **144/144 (100.0%)** | **84/84 (100.0%)** | **114 / 0** | **83 / 0** | — |

- **Usage:** 81 pages, p95 6.20 s, max 13.01 s; 1,445,465 input (770,688 cached) / 2,966 output; `$0.00`.
- **Pass 26 replay correction (2026-12-21).** The legacy replay passed 45 sampled scans from a 214-scan book into the matcher. The matcher inferred consecutive scan positions and could no longer reconcile the printed folios with the note ranges. Preserving the original positions restored `38/39` destination-kind matches on `2-up endnotes` (`B78DWR9G`) for Neon, Astra and Terra, and yielded `28/39` for Luna. The pre-fix replay returned `0/39` for each arm. Marker recall came from the same cached replies, and link credit measures same-page versus cross-page destinations. Exact destination pages were outside the scoring contract.

---

## Uncovered arms and specific blockers

1. **Container label fields (`W47.ct-read`, 14 fields on 195 owner-adjudicated markers):** Blocked — `~/Library/Caches/ArchiveSuiteRehearsal/ct-truth/pool-jpeg` (the 195 upright JPEGs and `final/truth.jsonl`) is absent from local disk and `/Volumes/Archive Test`. Restore from owner backup was already requested in Daemon Report by `W46.gpt-app-benchmark-gaps` (`e34cdb8e6`).
2. **Dating image pass (Stage 08 fallback, 179 frozen owner requests):** Blocked — `~/Library/Caches/ArchiveSuiteRehearsal/date-route-pipeline/targets.jsonl` is absent from local disk (cleaned after earlier dating runs; only saved replies remain in `model-sweep-gemini-ultra-20261202/dating/`).
3. **Document boundaries (`c3`) — 2 public boxes (`CREST` + `Lincoln`, 132 windows):** Blocked — `~/Library/Caches/ArchiveSuiteRehearsal/W46.gpt-seg-crest-lincoln-c3/boxes/{CREST,Lincoln}/` is absent from local disk (cleaned after `W46.gpt-seg-crest-lincoln-c3` shipped; only receipts remain).
4. **Other non-OCR stages (`CollectionSegmenter` §3–4, `OCRPrompt.buildClassificationOnly` §2, Stages 03/05/06/10):** No frozen independent truth set exists for §2–4; Stages 03 (layout), 05 (placement), 06 (marks), and 10 (page kinds) do not deploy GPT.

---

## Measurement card

- **Truth.** Reused every frozen truth set from the existing committed baselines: `W47.wh-seg-kit-c3` (3 locked boxes, 509 known gaps), `seg_magazine_c3_chatgpt.TEST` (`Stanton` + `RG165`, 313 known gaps), `box-folder-detector_NoBackup/index.json` (478 held-out Phase 1 photos, unaudited corpus labels; note: shipped 4-turn `0.04` Core ML detector has `83/281 = 29.5%` document false alarms rather than the older 1-turn `0.03` `23.8%` cited in §2), `rotation-routes/pages.jsonl` (120 SHA-256-verified public pages × 4 turns, with the 2 possibly-turned Arabic `N1` pages reported separately), `model-sweep-gemini-ultra-20261202/rotation` (61 owner held-out rotation requests), `item-fields-retruth/truth-owner.jsonl` + `entities_truth` + owner date tags (150 frozen lead docs; **Pass 26 caveat:** entity reference was co-drafted by GPT-5.6 Luna from the same OpenAI family, `metadata-unified-lead-all-arms.md:141–152`), and `W49.note-link-vlm-pilot/truth-freeze.json` (81 frozen dev pages, 144 reference markers, drafted by Gemini 4 Hydrogen Low with no owner adjudication).
- **Selection.** 100% of each frozen evaluation split was collected with zero cherry-picking (1,702/1,702 requests).
- **Comparison.** Byte-identical prompts, image resolutions, and scoring scripts (`gpt_app_gaps.py`, `model_sweep_chatgpt_score.py`, `note_link_vlm_chatgpt_score.py`, `metadata_unified_score.py`, `seg_kit_c3_teacher.py`) against the saved `GPT-6.2 Sol`, `GPT-6.2 Astra`, `GPT-6.1 Terra`, `Gemini 3.7/3.8 Flash`, `Gemini 4 Neon`, and Core ML `BoxFolderDetector` baselines. Note: `gpt-6-luna` ran via `codex app-server` (`low` effort), whereas the historical `seg-kit-c3-chatgpt`, `seg-magazine-c3-chatgpt`, and `metadata-unified-lead` GPT baselines ran via `codex exec` (`low` effort); both use the same signed-in ChatGPT subscription and `low` effort. For owner held-out rotation, 2 of 61 requests (`replaced:28e1455b6dc8fa4c` turns 0° and 180°) differed in JPEG re-encoding bytes under Python 3.12 Pillow vs the Dec 2 Pillow build while matching the exact job and pixel layout.
- **Noise.** One pass per request (up to 2 attempts on `c3` parse failure; 0 retries were triggered). Page-clustered 95% bootstrap intervals (4,000 draws, seed 46) for rotation and 95% Wilson intervals for box/folder proportions. No repeat-run floor measured for Luna.
- **Scope.** Measures `gpt-6-luna` at `low` effort through the signed-in ChatGPT/Codex subscription (`$0`). Direct paid OpenAI API routes and the three missing-input arms above remain unmeasured.
