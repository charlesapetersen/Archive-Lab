# Gemini 4 Hydrogen Low on 1620–1621 (17th-century Early Modern German council minutes) German Handwritten 17c Early Modern German Kanzleischrift / early Kurrent council minutes (Stadtarchiv Bozen / Bolzano) (L65)

20261221 · L65 · German (`Latn`) · 1620–1621 (17th-century Early Modern German council minutes) · Handwritten 17c Early Modern German Kanzleischrift / early Kurrent council minutes (Stadtarchiv Bozen / Bolzano) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen L65 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **60.23% strict NES** (95% CI 57.34%–63.19%, median **59.59%**, range 38.25%–80.50%), **34.97% strict word F1** (95% CI 32.72%–37.18%), **43.17% chrF**, and **41.39% CER**. [Aggregate data](ext-l65-hydrogen-20261221.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **60.23%** (57.34%–63.19%) | **34.97%** (32.72%–37.18%) | 43.17% | 41.39% |

## Measurement card

- **Truth and selection:** All 40 frozen L65 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 6bc70ea9387b387a1aec22e0bc6fc5ddbcf5527ca8b1b22fdf5097aaba189869`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 15.50s/page, 27,775 output tokens; quota checks: 2, delta: weekly -1.1%, 5h -4.3%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
