# Gemini 4 Hydrogen Low on 1905–1914 (historical printed Finnish books) Finnish Historical printed Finnish book (printed novel (children's literature), 1914) (N88)

20261219 · N88 · Finnish (`Latn`) · 1905–1914 (historical printed Finnish books) · Historical printed Finnish book (printed novel (children's literature), 1914) (38 pages)

Gemini 4 Hydrogen Low returned parseable text on **38/38** frozen N88 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **98.70% strict NES** (95% CI 98.57%–98.82%, median **98.70%**, range 97.46%–99.32%), **93.71% strict word F1** (95% CI 93.20%–94.20%), **98.19% chrF**, and **1.32% CER**. [Aggregate data](ext-n88-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 38/38 | **98.70%** (98.57%–98.82%) | **93.71%** (93.20%–94.20%) | 98.19% | 1.32% |

## Measurement card

- **Truth and selection:** All 38 frozen N88 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 693436e7af3cc102fb9d36e8bbe6a210de351ed75b7d6713c8a429b0d0103e0f`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 38 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 38 OCR requests (0 cached reused, 38 new, 0 transport retries, 0 image-read retries, median 53.52s/page, 49,575 output tokens; quota checks: 2, delta: weekly -0.6%, 5h -2.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
