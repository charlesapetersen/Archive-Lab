# Gemini 4 Hydrogen Low on 19th century (1890–1893) isiZulu Newspaper (L57)

20261220 · L57 · isiZulu (`Latn`) · 19th century (1890–1893) · Newspaper (20 pages)

Gemini 4 Hydrogen Low returned parseable text on **20/20** frozen L57 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **76.68% strict NES** (95% CI 65.02%–86.62%, median **82.94%**, range 21.35%–98.70%), **74.36% strict word F1** (95% CI 61.58%–84.79%), **78.53% chrF**, and **26.18% CER**. [Aggregate data](ext-l57-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 20/20 | **76.68%** (65.02%–86.62%) | **74.36%** (61.58%–84.79%) | 78.53% | 26.18% |

## Measurement card

- **Truth and selection:** All 20 frozen L57 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 616843f5a9bf68c7b24761839f9c73b4a558a7595243add24f0e2667d1204ff1`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 20 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 20 OCR requests (0 cached reused, 20 new, 0 transport retries, 0 image-read retries, median 15.99s/page, 31,068 output tokens; quota checks: 0, delta: offline/cached); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
