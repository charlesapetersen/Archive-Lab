# Gemini 4 Hydrogen Low on 19th century (1882) Māori / English print (L62)

20261220 · L62 · Māori / English (`Latn`) · 19th century (1882) · print (22 pages)

Gemini 4 Hydrogen Low returned parseable text on **21/22** frozen L62 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **94.00% strict NES** (95% CI 84.52%–99.15%, median **99.29%**, range 0.00%–99.80%), **94.56% strict word F1** (95% CI 85.35%–99.32%), **92.95% chrF**, and **6.00% CER**. [Aggregate data](ext-l62-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 21/22 | **94.00%** (84.52%–99.15%) | **94.56%** (85.35%–99.32%) | 92.95% | 6.00% |

## Measurement card

- **Truth and selection:** All 22 frozen L62 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 6945eed18699cdf848c6135150508dae2a91fcc755b09a7e6d7244c04be5e499`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 22 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 22 OCR requests (0 cached reused, 22 new, 0 transport retries, 0 image-read retries, median 20.00s/page, 18,951 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -0.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
