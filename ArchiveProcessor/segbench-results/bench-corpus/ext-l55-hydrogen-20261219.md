# Gemini 4 Hydrogen Low on 19th century (1820) Māori / English print (L55)

20261219 · L55 · Māori / English (`Latn`) · 19th century (1820) · print (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen L55 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **97.41% strict NES** (95% CI 96.62%–98.10%, median **97.92%**, range 88.74%–99.91%), **97.26% strict word F1** (95% CI 96.23%–98.14%), **97.96% chrF**, and **2.68% CER**. [Aggregate data](ext-l55-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **97.41%** (96.62%–98.10%) | **97.26%** (96.23%–98.14%) | 97.96% | 2.68% |

## Measurement card

- **Truth and selection:** All 40 frozen L55 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: f17c950d2c298b380bec6bb1d201d69e77874941d3dd03ac684a14da7da5fc7e`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 38.82s/page, 43,173 output tokens; quota checks: 2, delta: weekly -0.6%, 5h -2.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
