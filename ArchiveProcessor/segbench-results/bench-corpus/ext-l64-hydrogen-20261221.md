# Gemini 4 Hydrogen Low on 1587–1683 (16th–17th century Lisbon Inquisition) Portuguese Handwritten 16c–17c Lisbon Inquisition trial process records (Torre do Tombo, PT-TT-TSO-IL-28) (L64)

20261221 · L64 · Portuguese (`Latn`) · 1587–1683 (16th–17th century Lisbon Inquisition) · Handwritten 16c–17c Lisbon Inquisition trial process records (Torre do Tombo, PT-TT-TSO-IL-28) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen L64 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **86.01% strict NES** (95% CI 82.49%–89.01%, median **89.44%**, range 48.08%–98.15%), **75.01% strict word F1** (95% CI 71.12%–78.54%), **77.41% chrF**, and **15.39% CER**. [Aggregate data](ext-l64-hydrogen-20261221.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **86.01%** (82.49%–89.01%) | **75.01%** (71.12%–78.54%) | 77.41% | 15.39% |

## Measurement card

- **Truth and selection:** All 40 frozen L64 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: abf8d01347cb2e38d8ee240f07698d2d1329e92ee29511ab708d9c240d89d9d1`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 16.38s/page, 47,705 output tokens; quota checks: 2, delta: weekly -1.1%, 5h -4.3%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
