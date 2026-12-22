# Gemini 4 Hydrogen Low on 1846 (historical printed Slovak treatise, Štúr orthography) Slovak Historical printed Slovak treatise (1846) (N100)

20261221 · N100 · Slovak (`Latn`) · 1846 (historical printed Slovak treatise, Štúr orthography) · Historical printed Slovak treatise (1846) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen N100 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **98.31% strict NES** (95% CI 98.21%–98.42%, median **98.32%**, range 97.70%–99.07%), **92.46% strict word F1** (95% CI 91.89%–93.01%), **96.23% chrF**, and **1.70% CER**. [Aggregate data](ext-n100-hydrogen-20261221.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **98.31%** (98.21%–98.42%) | **92.46%** (91.89%–93.01%) | 96.23% | 1.70% |

## Measurement card

- **Truth and selection:** All 40 frozen N100 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 84aef298ccf1f48f19fdea860c51d2edd3d57a0fa6d1c12c68936bf7ec75b027`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 41 OCR requests (0 cached reused, 41 new, 0 transport retries, 1 image-read retries, median 18.02s/page, 77,739 output tokens; quota checks: 2, delta: weekly -0.4%, 5h -0.7%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
