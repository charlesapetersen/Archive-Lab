# Gemini 4 Hydrogen Low on 1903 (historical printed Macedonian book, Misirkov orthography) Macedonian Historical printed Macedonian book (printed book, 1903) (N91)

20261220 · N91 · Macedonian (`Cyrl`) · 1903 (historical printed Macedonian book, Misirkov orthography) · Historical printed Macedonian book (printed book, 1903) (34 pages)

Gemini 4 Hydrogen Low returned parseable text on **34/34** frozen N91 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **97.74% strict NES** (95% CI 97.47%–97.96%, median **97.89%**, range 94.36%–98.82%), **90.53% strict word F1** (95% CI 89.16%–91.61%), **94.74% chrF**, and **2.28% CER**. [Aggregate data](ext-n91-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 34/34 | **97.74%** (97.47%–97.96%) | **90.53%** (89.16%–91.61%) | 94.74% | 2.28% |

## Measurement card

- **Truth and selection:** All 34 frozen N91 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 2c1fd8407952d8ef477bcb70670d3d304ffb48fdb3330bf11f85c08547f710b4`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 34 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 34 OCR requests (0 cached reused, 34 new, 0 transport retries, 0 image-read retries, median 18.35s/page, 60,468 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -1.2%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
