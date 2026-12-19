# Gemini 4 Hydrogen Low on 1899 Greek Polytonic printed short stories (E8)

20261219 · E8 · Greek (`Grek`) · 1899 · Polytonic printed short stories (35 pages)

Gemini 4 Hydrogen Low returned parseable text on **35/35** frozen E8 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **97.29% strict NES** (95% CI 96.65%–97.88%, median **97.35%**, range 91.91%–99.87%), **94.27% strict word F1** (95% CI 93.26%–95.28%), **96.12% chrF**, and **2.80% CER**. [Aggregate data](ext-e8-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 35/35 | **97.29%** (96.65%–97.88%) | **94.27%** (93.26%–95.28%) | 96.12% | 2.80% |

## Measurement card

- **Truth and selection:** All 35 frozen E8 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 8505443bf3e7f3e2638453536db7bfd735dc6a2848232e139672e8e4a345348c`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 35 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 35 OCR requests (0 cached reused, 35 new, 0 transport retries, 0 image-read retries, median 17.66s/page, 47,427 output tokens; quota checks: 2, delta: weekly -0.3%, 5h -1.3%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
