# Gemini 4 Hydrogen Low on 1977 English Handwritten ethnographic fieldnotes (L67)

20261221 · L67 · English (`Latn`) · 1977 · Handwritten ethnographic fieldnotes (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen L67 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **98.15% strict NES** (95% CI 97.63%–98.54%, median **98.54%**, range 90.41%–99.73%), **96.98% strict word F1** (95% CI 96.30%–97.59%), **94.89% chrF**, and **1.86% CER**. [Aggregate data](ext-l67-hydrogen-20261221.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **98.15%** (97.63%–98.54%) | **96.98%** (96.30%–97.59%) | 94.89% | 1.86% |

## Measurement card

- **Truth and selection:** All 40 frozen L67 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: c620e5b29da5cdd36b045e7886bc633ab6ec2893302d0504b966238fd9d96683`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 14.33s/page, 30,866 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -0.3%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
