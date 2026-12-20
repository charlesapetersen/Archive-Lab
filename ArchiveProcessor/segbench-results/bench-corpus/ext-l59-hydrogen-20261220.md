# Gemini 4 Hydrogen Low on 1870–1935 German Printed multi-column Fraktur newspaper front pages (L59)

20261220 · L59 · German (`Latn`) · 1870–1935 · Printed multi-column Fraktur newspaper front pages (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen L59 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **90.29% strict NES** (95% CI 85.48%–94.36%, median **96.52%**, range 51.87%–99.27%), **96.11% strict word F1** (95% CI 95.55%–96.67%), **94.74% chrF**, and **9.72% CER**. [Aggregate data](ext-l59-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **90.29%** (85.48%–94.36%) | **96.11%** (95.55%–96.67%) | 94.74% | 9.72% |

## Measurement card

- **Truth and selection:** All 40 frozen L59 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 1883a70e0bbc0c5aa050e050ff89f94670682023486477b70004dd0442bc33e5`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 44 OCR requests (23 cached reused, 17 new, 0 transport retries, 0 image-read retries, median 47.17s/page, 382,064 output tokens; quota checks: 2, delta: weekly -0.2%, 5h -0.5%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
