# Gemini 4 Hydrogen Low on Medieval (13th century) Arabic (Christian Arabic) Handwritten hagiographical manuscript (N81)

20261219 · N81 · Arabic (Christian Arabic) (`Arab`) · Medieval (13th century) · Handwritten hagiographical manuscript (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen N81 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **91.80% strict NES** (95% CI 90.76%–92.81%, median **92.08%**, range 82.68%–97.29%), **82.73% strict word F1** (95% CI 81.03%–84.43%), **85.29% chrF**, and **8.68% CER**. [Aggregate data](ext-n81-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **91.80%** (90.76%–92.81%) | **82.73%** (81.03%–84.43%) | 85.29% | 8.68% |

## Measurement card

- **Truth and selection:** All 40 frozen N81 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 1dd937869e06cc6a983b9ddc27657841526aa57d9f7a69c38e2c8b6aaca84048`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (1 cached reused, 39 new, 0 transport retries, 0 image-read retries, median 16.61s/page, 47,075 output tokens; quota checks: 2, delta: weekly +0.3%, 5h +18.6%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
