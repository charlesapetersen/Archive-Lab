# Gemini 4 Hydrogen Low on 1990–1991 (Polish post-communist daily newspaper) Polish Multi-column daily newspaper (L49)

20261219 · L49 · Polish (`Latn`) · 1990–1991 (Polish post-communist daily newspaper) · Multi-column daily newspaper (20 pages)

Gemini 4 Hydrogen Low returned parseable text on **20/20** frozen L49 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **79.56% strict NES** (95% CI 70.95%–87.66%, median **93.52%**, range 44.83%–97.62%), **81.12% strict word F1** (95% CI 76.17%–85.50%), **92.68% chrF**, and **29.26% CER**. [Aggregate data](ext-l49-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 20/20 | **79.56%** (70.95%–87.66%) | **81.12%** (76.17%–85.50%) | 92.68% | 29.26% |

## Measurement card

- **Truth and selection:** All 20 frozen L49 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: c05ff6e26ed3dfd46e15eb8dc1aeb4c4a94c7d668f1db855a9e4d479aeec88f8`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 20 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 20 OCR requests (0 cached reused, 20 new, 0 transport retries, 0 image-read retries, median 40.48s/page, 160,052 output tokens; quota checks: 2, delta: weekly -0.4%, 5h -1.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
