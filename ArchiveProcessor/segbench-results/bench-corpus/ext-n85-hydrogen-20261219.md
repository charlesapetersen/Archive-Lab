# Gemini 4 Hydrogen Low on Medieval to Early Modern (15th c.–present) Tibetan Handwritten pecha manuscript (Uchen) (N85)

20261219 · N85 · Tibetan (`Tibt`) · Medieval to Early Modern (15th c.–present) · Handwritten pecha manuscript (Uchen) (30 pages)

Gemini 4 Hydrogen Low returned parseable text on **30/30** frozen N85 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **93.13% strict NES** (95% CI 91.54%–94.45%, median **94.61%**, range 78.30%–97.29%), **60.59% strict word F1** (95% CI 53.13%–67.13%), **91.07% chrF**, and **6.98% CER**. [Aggregate data](ext-n85-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 30/30 | **93.13%** (91.54%–94.45%) | **60.59%** (53.13%–67.13%) | 91.07% | 6.98% |

## Measurement card

- **Truth and selection:** All 30 frozen N85 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 0f17b2a7001a7f62702a7a897c088298f8081603f393aaebb17b5b9927ce3fb6`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 30 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 30 OCR requests (0 cached reused, 30 new, 0 transport retries, 0 image-read retries, median 18.82s/page, 52,478 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -1.0%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
