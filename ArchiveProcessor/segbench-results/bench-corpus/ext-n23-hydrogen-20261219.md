# Gemini 4 Hydrogen Low on Early 20th century (1923) Thai Printed diplomatic records (N23)

20261219 · N23 · Thai (`Thai`) · Early 20th century (1923) · Printed diplomatic records (37 pages)

Gemini 4 Hydrogen Low returned parseable text on **37/37** frozen N23 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **95.54% strict NES** (95% CI 95.00%–95.99%, median **95.93%**, range 90.76%–97.34%), **41.25% strict word F1** (95% CI 36.97%–45.87%), **96.86% chrF**, and **4.59% CER**. [Aggregate data](ext-n23-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 37/37 | **95.54%** (95.00%–95.99%) | **41.25%** (36.97%–45.87%) | 96.86% | 4.59% |

## Measurement card

- **Truth and selection:** All 37 frozen N23 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: e2d3caeb5115cbf1aa97edbd312197aaae34f8b849d1979c3bd0db5ba62e5fb2`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 37 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 37 OCR requests (0 cached reused, 37 new, 0 transport retries, 0 image-read retries, median 18.32s/page, 46,514 output tokens; quota checks: 2, delta: weekly -0.4%, 5h -1.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
