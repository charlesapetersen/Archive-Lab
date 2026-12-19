# Gemini 4 Hydrogen Low on 1878 German Antiqua print (collected essays) (E5)

20261219 · E5 · German (`Latn`) · 1878 · Antiqua print (collected essays) (27 pages)

Gemini 4 Hydrogen Low returned parseable text on **25/27** frozen E5 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **91.35% strict NES** (95% CI 80.36%–98.80%, median **98.38%**, range 0.00%–99.68%), **90.01% strict word F1** (95% CI 79.15%–97.38%), **91.75% chrF**, and **8.67% CER**. [Aggregate data](ext-e5-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 25/27 | **91.35%** (80.36%–98.80%) | **90.01%** (79.15%–97.38%) | 91.75% | 8.67% |

## Measurement card

- **Truth and selection:** All 27 frozen E5 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: bbdfe8c3c459c24970f89dc1a89592c51786c843cbbd00b421d1000d8bedf33d`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 27 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 27 OCR requests (0 cached reused, 27 new, 0 transport retries, 0 image-read retries, median 15.42s/page, 36,546 output tokens; quota checks: 2, delta: weekly -0.3%, 5h -1.3%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
