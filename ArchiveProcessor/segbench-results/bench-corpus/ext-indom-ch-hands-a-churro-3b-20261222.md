# stanford-oval/churro-3B on extension pack `indom-ch-hands-a-20261222` (L58, L64, L65, L73, L75)

Reader: `CHURRO-3B (Colab T4)` · Runtime: `Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-indom-ch-hands-a-churro-3b-20261222.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| L58 (diagnostic only) | 40 | 40/40 | 0 | 0 | **76.66%** (72.14%–80.20%) | **59.65%** (55.56%–63.62%) | 76.66% | Tier 1 |
| L64 | 40 | 35/40 | 5 | 0 | **69.27%** (59.86%–77.53%) | **51.66%** (43.99%–58.46%) | 79.17% | Tier 1 |
| L65 | 40 | 40/40 | 0 | 0 | **82.37%** (79.92%–84.70%) | **66.56%** (64.66%–68.49%) | 82.37% | Tier 1 |
| L73 | 34 | 33/34 | 1 | 0 | **84.94%** (78.46%–89.65%) | **65.30%** (59.85%–69.97%) | 87.51% | Tier 1 |
| L75 | 20 | 11/20 | 9 | 0 | **40.92%** (24.30%–57.21%) | **27.25%** (16.02%–38.67%) | 74.40% | Tier 1 |

## Measurement card

- **Truth and selection:** 174 frozen pages across 5 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: 690062e60bc3ae3babf014ae0cf487d1b08ce6d04ba08e185da5be989450b12c`).
- **Reader and settings:** `stanford-oval/churro-3B` (revision `ca2150ea465d5a3d67818c50e234b9422619c75d`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=churro`, `prompt_sha256: 13592f5580805cf12d2aa14c963b872e3a4e6a5834e5d2afd7b86effd42a8b4d`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `153.3` s, wall `4487.9` s; real API spend `$0`.
- **Tier-1 GT strata:** L58, L64, L65, L73, L75 (`external-human-verified`).

- **Comparison.** Each comparator used the same complete frozen draw and the strict extension scoring profile. Eligible readers run on device or have deployable weights. Their original inference settings and hardware are recorded in the linked reports. Hosted subscription scores, other CHURRO-3B runs and recall-diagnostic rows are outside this comparison.
- **Noise.** The intervals above describe CHURRO alone. The comparison reports supply aggregate scores, and these checks have no paired interval or measured rerun floor. The ledger applies its preset 50% NES floor and five-point tolerance to the point estimates. Capped pages count in strict NES.
- **Scope.** These results concern the listed extension draws and the tested whole-page configuration. The 895-page baseline and private truth set are outside this transfer check. General-reader training exposure may be unknown.
- **Source exclusions.** L58 excludes CHURRO-3B, CHURRO-DS derivatives and readers trained on that edition. The pinned audit found no confirmed match, and the freeze still specifies the exclusion. The L58 score is retained here as diagnostic evidence. The L64 and L65 freezes exclude readers trained on their respective editions, including the named Transkribus training families. L73 excludes HTRogene/Italian-trained models. L75 excludes Prize Papers-trained readers, including the named Transkribus and Loghi routes. None of those source-specific comparators enters the table.

| Stratum | Best eligible other reader | Strict NES | Transfer verdict |
| --- | --- | ---: | --- |
| L58 | [PaddleOCR-VL-1.6 (Colab T4 Standard)](ext-mc33-paddle-r400-20261220-l19-l58-n11.md) | 58.05% | Unverified (diagnostic only) |
| L64 | [PaddleOCR-VL-1.6 (Colab T4)](ext-b207b-paddle-l64-20261220.md) | 56.19% | Verified |
| L65 | [Apple Vision](ext-apple-vision-fr-de-20261222.md) | 16.24% | Verified |
| L73 | [PaddleOCR-VL-1.6 (Colab T4 Standard)](ext-mc75-paddle-r100-20261222-n108-n111-l76-l73-n106-n109.md) | 68.06% | Verified |
| L75 | [LightOnOCR-3-4B (Sherlock L40S)](ext-l75-n107-n110-lighton-r100-20261222-sherlock.md) | 28.81% | Did not hold up |
