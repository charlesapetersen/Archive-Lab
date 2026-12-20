# Gemini 4 Hydrogen Low on Undated (historical palm-leaf manuscript) Khmer Handwritten palm-leaf manuscript (sleuk rith) (N94)

20261220 · N94 · Khmer (`Khmr`) · Undated (historical palm-leaf manuscript) · Handwritten palm-leaf manuscript (sleuk rith) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen N94 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **53.46% strict NES** (95% CI 48.54%–57.84%, median **55.04%**, range 1.30%–76.81%), **0.00% strict word F1** (95% CI 0.00%–0.00%), **54.87% chrF**, and **54.03% CER**. [Aggregate data](ext-n94-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **53.46%** (48.54%–57.84%) | **0.00%** (0.00%–0.00%) | 54.87% | 54.03% |

## Measurement card

- **Truth and selection:** All 40 frozen N94 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 849e8be54fde38ab5328cb1ac11bfa7b87dbfabcf3f02014bea7ce70a6f306b3`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 15.23s/page, 43,444 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -0.2%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
