# Gemini 4 Hydrogen Low on 19th-century Mexico (1869) Nahuatl / Spanish Printed bilingual Indigenous grammar and exercise primer (L48)

20261219 · L48 · Nahuatl / Spanish (`Latn`) · 19th-century Mexico (1869) · Printed bilingual Indigenous grammar and exercise primer (29 pages)

Gemini 4 Hydrogen Low returned parseable text on **27/29** frozen L48 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **89.53% strict NES** (95% CI 79.16%–97.13%, median **97.80%**, range 0.00%–99.35%), **84.31% strict word F1** (95% CI 74.52%–91.32%), **89.44% chrF**, and **10.63% CER**. [Aggregate data](ext-l48-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 27/29 | **89.53%** (79.16%–97.13%) | **84.31%** (74.52%–91.32%) | 89.44% | 10.63% |

## Measurement card

- **Truth and selection:** All 29 frozen L48 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 3f256663bc5e8e76a4bcaa6b76eb34aa427069f6b2c1c7f80036ccab5b4e6fc0`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 29 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 29 OCR requests (0 cached reused, 29 new, 0 transport retries, 0 image-read retries, median 17.39s/page, 30,165 output tokens; quota checks: 2, delta: weekly -0.4%, 5h -1.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
