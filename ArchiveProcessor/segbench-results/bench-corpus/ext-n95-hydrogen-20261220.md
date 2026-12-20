# Gemini 4 Hydrogen Low on 1095 CE Arabic Handwritten paper (official letter, administrative document) (N95)

20261220 · N95 · Arabic (`Arab`) · 1095 CE · Handwritten paper (official letter, administrative document) (23 pages)

Gemini 4 Hydrogen Low returned parseable text on **23/23** frozen N95 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **31.45% strict NES** (95% CI 21.80%–41.19%, median **23.20%**, range 2.15%–71.07%), **15.16% strict word F1** (95% CI 9.67%–20.79%), **21.24% chrF**, and **74.68% CER**. [Aggregate data](ext-n95-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 23/23 | **31.45%** (21.80%–41.19%) | **15.16%** (9.67%–20.79%) | 21.24% | 74.68% |

## Measurement card

- **Truth and selection:** All 23 frozen N95 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 393905c7535d8bc31eaf36e3de94de91b8634a18849014f945e79c7284c498de`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 23 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 23 OCR requests (0 cached reused, 23 new, 0 transport retries, 0 image-read retries, median 14.83s/page, 17,909 output tokens; quota checks: 2, delta: weekly +0.1%, 5h -0.7%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
