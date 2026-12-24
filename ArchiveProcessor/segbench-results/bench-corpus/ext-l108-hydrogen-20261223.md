# Gemini 4 Hydrogen Low on Eighteenth century K'iche' and Spanish Manuscript K'iche'-Spanish vocabulary (L108)

20261223 · L108 · K'iche' and Spanish (`Latn`) · Eighteenth century · Manuscript K'iche'-Spanish vocabulary (25 pages)

Gemini 4 Hydrogen Low returned parseable text on **25/25** frozen L108 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **87.66% strict NES** (95% CI 86.64%–88.69%, median **87.44%**, range 83.19%–94.28%), **61.48% strict word F1** (95% CI 57.53%–65.61%), **71.72% chrF**, and **12.45% CER**. [Aggregate data](ext-l108-hydrogen-20261223.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 25/25 | **87.66%** (86.64%–88.69%) | **61.48%** (57.53%–65.61%) | 71.72% | 12.45% |

## Measurement card

- **Truth and selection:** All 25 frozen L108 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 4e518078308ffb80e665e929211a6718ccff062d18357fcf1819c86f1d440bcd`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 25 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 25 OCR requests (0 cached reused, 25 new, 0 transport retries, 0 image-read retries, median 14.18s/page, 24,478 output tokens; quota checks: 2, delta: weekly -0.3%, 5h -1.1%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
- **Ground-truth tier:** **Tier 1** (`external-human-verified`).
