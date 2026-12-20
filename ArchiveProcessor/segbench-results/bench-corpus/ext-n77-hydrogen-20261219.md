# Gemini 4 Hydrogen Low on Undated West African manuscript (Arewa House, Modibbo Ahmadu Fufure Collection) Hausa Handwritten Ajami poetry manuscript (N77)

20261219 · N77 · Hausa (`Arab`) · Undated West African manuscript (Arewa House, Modibbo Ahmadu Fufure Collection) · Handwritten Ajami poetry manuscript (20 pages)

Gemini 4 Hydrogen Low returned parseable text on **20/20** frozen N77 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **38.52% strict NES** (95% CI 35.39%–41.15%, median **39.99%**, range 22.81%–46.48%), **1.91% strict word F1** (95% CI 0.83%–3.33%), **26.73% chrF**, and **64.64% CER**. [Aggregate data](ext-n77-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 20/20 | **38.52%** (35.39%–41.15%) | **1.91%** (0.83%–3.33%) | 26.73% | 64.64% |

## Measurement card

- **Truth and selection:** All 20 frozen N77 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 41acb35d59d4d4c888d1c0dd81b534d18c527304f159444cd5e6dbd34d7f4e5d`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 20 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 20 OCR requests (0 cached reused, 20 new, 0 transport retries, 0 image-read retries, median 21.61s/page, 39,007 output tokens; quota checks: 2, delta: weekly -0.3%, 5h -1.0%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
