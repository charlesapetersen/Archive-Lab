# stanford-oval/churro-3B on extension pack `indom-ch-hands-b-20261222` (N106, N110, N63, N64, N68, N69, N84)

Reader: `CHURRO-3B (Colab T4)` · Runtime: `Google Colab T4 High-RAM, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0` · [Aggregate data](ext-indom-ch-hands-b-churro-3b-20261222.json).

| Stratum | Pages | With text | Cap | Err | Strict NES (95% CI) | Word F1 (95% CI) | Non-cap NES | GT tier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| N106 | 40 | 40/40 | 0 | 0 | **92.89%** (92.13%–93.59%) | **77.64%** (76.30%–79.01%) | 92.89% | Tier 2 |
| N110 | 21 | 14/21 | 7 | 0 | **28.89%** (19.49%–37.87%) | **0.70%** (0.24%–1.26%) | 43.34% | Tier 1 |
| N63 | 28 | 16/28 | 12 | 0 | **37.42%** (25.29%–49.49%) | **22.36%** (14.30%–30.70%) | 65.48% | Tier 1 |
| N64 | 20 | 11/20 | 9 | 0 | **28.80%** (16.79%–41.14%) | **9.14%** (4.40%–14.75%) | 52.37% | Tier 1 |
| N68 | 40 | 39/40 | 1 | 0 | **65.04%** (59.52%–70.19%) | **29.30%** (22.98%–36.00%) | 66.70% | Tier 1 |
| N69 | 20 | 17/20 | 3 | 0 | **34.32%** (24.94%–43.89%) | **23.87%** (18.33%–28.75%) | 40.37% | Tier 1 |
| N84 | 32 | 1/32 | 30 | 0 | **0.03%** (0.00%–0.09%) | **0.00%** (0.00%–0.00%) | 0.47% | Tier 1 |

## Measurement card

- **Truth and selection:** 201 frozen pages across 7 extension strata in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`input_manifest_sha256: ef54b33dc3b744d7de4f6c310289150bb92bce9274b34c884f93923b237925e0`).
- **Reader and settings:** `stanford-oval/churro-3B` (revision `ca2150ea465d5a3d67818c50e234b9422619c75d`), adapter `vllm`, greedy `True`, `max_new_tokens=8192`, `max_model_len=16384`, `reduce=churro`, `prompt_sha256: 13592f5580805cf12d2aa14c963b872e3a4e6a5834e5d2afd7b86effd42a8b4d`.
- **Scoring and intervals:** Scored offline with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) profile `extension-v1` (equal page weights). 95% CIs use 10,000 page-level bootstrap samples (seed 52).
- **Runtime and spend:** Google Colab T4 High-RAM, vLLM 0.31.0, torch 2.13.0, transformers 5.17.0; load `144.2` s, wall `10050.9` s; real API spend `$0`.
- **Tier-2 GT disclosure:** N106 uses `external-human-unreviewed` (Tier 2, unreviewed/single-reader) ground truth; treat narrow deltas cautiously and pair with Tier-1 strata.
- **Tier-1 GT strata:** N110, N63, N64, N68, N69, N84 (`external-human-verified`).

- **Comparison.** Each comparator used the same complete frozen draw and the strict extension scoring profile. Eligible readers run on device or have deployable weights. Their original inference settings and hardware are recorded in the linked reports. Hosted subscription scores, other CHURRO-3B runs and recall-diagnostic rows are outside this comparison.
- **Noise.** The intervals above describe CHURRO alone. The comparison reports supply aggregate scores, and these checks have no paired interval or measured rerun floor. The ledger applies its preset 50% NES floor and five-point tolerance to the point estimates. Capped pages count in strict NES.
- **Scope.** These results concern the listed extension draws and the tested whole-page configuration. The 895-page baseline and private truth set are outside this transfer check. General-reader training exposure may be unknown.
- **Source exclusions.** N63 and N68 exclude readers trained on their source datasets. N64 excludes Geniza specialist readers without verified shelfmark separation. N69 excludes Agapet and other readers trained on the same manuscript. N84 excludes readers trained on the draw’s image–text pairs, and N106 excludes readers trained on its edition. N110 excludes nepOCR and its derivatives. None of those source-specific comparators enters the table.
- **Run receipt.** The original job stopped after its three-page pilot. The retry (job `20261222-234411204-W52.bench-indomain-transfer-score-7a373b`) completed 201 pages, with 62 at the token cap. The fetch wrapper exited after copying all 209 artifacts because the job had no owner hold to release. The offline scorer verified the frozen manifest, output/image binding and local truth before computing the figures.

| Stratum | Best eligible other reader | Strict NES | Transfer verdict |
| --- | --- | ---: | --- |
| N106 | [PaddleOCR-VL-1.6 (Colab T4 Standard)](ext-mc75-paddle-r100-20261222-n108-n111-l76-l73-n106-n109.md) | 82.79% | Verified |
| N110 | [LightOnOCR-3-4B (Sherlock L40S)](ext-l75-n107-n110-lighton-r100-20261222-sherlock.md) | 27.68% | Did not hold up |
| N63 | [PaddleOCR-VL-1.6 (Colab T4)](ext-mc11-paddle-r300-20261219.md) | 21.37% | Did not hold up |
| N64 | [Apple Vision](ext-vision-sweep-20261223.md) | 2.20% | Did not hold up |
| N68 | [PaddleOCR-VL-1.6 (Colab T4)](ext-b122-b123-paddle-n68-20261219.md) | 44.44% | Verified |
| N69 | [Apple Vision](ext-vision-sweep-20261223.md) | 79.02% | Did not hold up |
| N84 | [Apple Vision](ext-vision-sweep-20261223.md) | 2.34% | Did not hold up |
