# Gemini 4 Hydrogen Low on 1688–1741 French Handwritten early modern archival marriage records (L58)

20261220 · L58 · French (`Latn`) · 1688–1741 · Handwritten early modern archival marriage records (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen L58 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **81.95% strict NES** (95% CI 78.05%–84.90%, median **84.54%**, range 23.26%–94.31%), **69.16% strict word F1** (95% CI 65.38%–72.63%), **65.12% chrF**, and **19.81% CER**. [Aggregate data](ext-l58-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **81.95%** (78.05%–84.90%) | **69.16%** (65.38%–72.63%) | 65.12% | 19.81% |

## Measurement card

- **Truth and selection:** All 40 frozen L58 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 50a1094ea5387b2119eb6150e950e2b1600be76839a54d39c55c25ff0f6ee3ce`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 16.47s/page, 35,350 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -1.2%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
