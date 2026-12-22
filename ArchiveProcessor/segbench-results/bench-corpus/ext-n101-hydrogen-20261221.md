# Gemini 4 Hydrogen Low on 4th–5th century CE (Late Antique documentary Greek papyri) Greek (Ancient) Documentary Greek papyrus (Kaufvertrag) (N101)

20261221 · N101 · Greek (Ancient) (`Grek`) · 4th–5th century CE (Late Antique documentary Greek papyri) · Documentary Greek papyrus (Kaufvertrag) (21 pages)

Gemini 4 Hydrogen Low returned parseable text on **21/21** frozen N101 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **13.17% strict NES** (95% CI 7.41%–20.96%, median **6.51%**, range 1.20%–69.98%), **6.66% strict word F1** (95% CI 0.74%–14.78%), **7.80% chrF**, and **98.87% CER**. [Aggregate data](ext-n101-hydrogen-20261221.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 21/21 | **13.17%** (7.41%–20.96%) | **6.66%** (0.74%–14.78%) | 7.80% | 98.87% |

## Measurement card

- **Truth and selection:** All 21 frozen N101 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 765412f95b00cab8441c5da03f1284692cc2ca5e3610dc455fc15a57ab82bf96`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 21 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 21 OCR requests (0 cached reused, 21 new, 0 transport retries, 0 image-read retries, median 18.73s/page, 15,481 output tokens; quota checks: 2, delta: weekly -0.4%, 5h -0.7%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
