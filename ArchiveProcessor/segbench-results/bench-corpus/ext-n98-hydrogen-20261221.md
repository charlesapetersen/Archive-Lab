# Gemini 4 Hydrogen Low on 1915 (historical printed Icelandic play) Icelandic Historical printed Icelandic play (1915) (N98)

20261221 · N98 · Icelandic (`Latn`) · 1915 (historical printed Icelandic play) · Historical printed Icelandic play (1915) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **38/40** frozen N98 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **93.35% strict NES** (95% CI 85.86%–98.50%, median **98.92%**, range 0.00%–99.63%), **90.04% strict word F1** (95% CI 82.47%–95.61%), **93.95% chrF**, and **6.71% CER**. [Aggregate data](ext-n98-hydrogen-20261221.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 38/40 | **93.35%** (85.86%–98.50%) | **90.04%** (82.47%–95.61%) | 93.95% | 6.71% |

## Measurement card

- **Truth and selection:** All 40 frozen N98 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 4bfd52f92ae9464bfaa3e38e145c0c14df67dd0dabc9a6cf2b569b71b22ac734`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 21.07s/page, 35,545 output tokens; quota checks: 2, delta: weekly -1.1%, 5h -4.3%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
