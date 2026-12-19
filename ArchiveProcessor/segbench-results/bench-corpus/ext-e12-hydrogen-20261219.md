# Gemini 4 Hydrogen Low on 1912 Chinese Gazette prose (E12)

20261219 · E12 · Chinese (`Hant`) · 1912 · Gazette prose (32 pages)

Gemini 4 Hydrogen Low returned parseable text on **32/32** frozen E12 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **74.57% strict NES** (95% CI 69.15%–79.22%, median **79.38%**, range 31.77%–90.59%), **94.14% strict word F1** (95% CI 92.60%–95.43%), **60.44% chrF**, and **27.72% CER**. [Aggregate data](ext-e12-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 32/32 | **74.57%** (69.15%–79.22%) | **94.14%** (92.60%–95.43%) | 60.44% | 27.72% |

## Measurement card

- **Truth and selection:** All 32 frozen E12 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 4be00c1061f9e4eb0102456d0e78fb9e640505793afab8f205fe836e5d982b99`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 32 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 32 OCR requests (0 cached reused, 32 new, 0 transport retries, 0 image-read retries, median 14.57s/page, 29,235 output tokens; quota checks: 2, delta: weekly -0.4%, 5h -1.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
