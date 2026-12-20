# Gemini 4 Hydrogen Low on 1899 (historical printed Serbian book, ijekavian orthography) Serbian Historical printed Serbian book (short stories (literary prose), 1899) (N92)

20261220 · N92 · Serbian (`Cyrl`) · 1899 (historical printed Serbian book, ijekavian orthography) · Historical printed Serbian book (short stories (literary prose), 1899) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen N92 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **96.51% strict NES** (95% CI 95.86%–97.05%, median **97.06%**, range 90.00%–98.66%), **91.95% strict word F1** (95% CI 91.15%–92.71%), **96.37% chrF**, and **3.64% CER**. [Aggregate data](ext-n92-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **96.51%** (95.86%–97.05%) | **91.95%** (91.15%–92.71%) | 96.37% | 3.64% |

## Measurement card

- **Truth and selection:** All 40 frozen N92 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 3707e71d7c51da5a9cedeafb25218b3cb8381c5064dd609c2b8e00b815b273b2`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 16.64s/page, 36,440 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -1.2%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
