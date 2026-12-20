# Gemini 4 Hydrogen Low on 18th century (1786, Swedish long-s Antiqua letterpress) Swedish Early/special print (18th-c. long-s letterpress) (L51)

20261219 · L51 · Swedish (`Latn`) · 18th century (1786, Swedish long-s Antiqua letterpress) · Early/special print (18th-c. long-s letterpress) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen L51 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **94.76% strict NES** (95% CI 94.19%–95.33%, median **94.58%**, range 90.77%–97.20%), **83.21% strict word F1** (95% CI 80.44%–86.05%), **90.82% chrF**, and **5.44% CER**. [Aggregate data](ext-l51-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **94.76%** (94.19%–95.33%) | **83.21%** (80.44%–86.05%) | 90.82% | 5.44% |

## Measurement card

- **Truth and selection:** All 40 frozen L51 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: eedb6629dc5e3149d35645947214b6ac092a77fa08644135a5e33204c7adc1ce`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 15.61s/page, 56,439 output tokens; quota checks: 2, delta: weekly -0.6%, 5h -1.6%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
