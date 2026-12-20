# Gemini 4 Hydrogen Low on 20th century (1912, Parisian daily newspaper) French Newspaper / gazette (1912 newsprint column clippings) (E28)

20261219 · E28 · French (`Latn`) · 20th century (1912, Parisian daily newspaper) · Newspaper / gazette (1912 newsprint column clippings) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **39/40** frozen E28 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **95.55% strict NES** (95% CI 90.29%–98.49%, median **98.57%**, range 0.00%–99.18%), **90.98% strict word F1** (95% CI 85.99%–93.81%), **94.90% chrF**, and **4.55% CER**. [Aggregate data](ext-e28-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 39/40 | **95.55%** (90.29%–98.49%) | **90.98%** (85.99%–93.81%) | 94.90% | 4.55% |

## Measurement card

- **Truth and selection:** All 40 frozen E28 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 486f822e7c3ff170274f89ba9bde5ab67c9de3f27a965e40ec0ab650217dc5c4`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 15.45s/page, 50,411 output tokens; quota checks: 2, delta: weekly -0.6%, 5h -1.6%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
