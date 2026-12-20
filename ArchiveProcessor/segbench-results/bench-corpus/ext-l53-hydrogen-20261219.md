# Gemini 4 Hydrogen Low on Early Modern Brazil / Lisbon imprint (c. 1621 / 1628) Old Tupi (Tupinambá) / Portuguese Printed bilingual Indigenous grammar (L53)

20261219 · L53 · Old Tupi (Tupinambá) / Portuguese (`Latn`) · Early Modern Brazil / Lisbon imprint (c. 1621 / 1628) · Printed bilingual Indigenous grammar (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen L53 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **84.92% strict NES** (95% CI 81.97%–87.59%, median **89.55%**, range 61.96%–93.48%), **75.07% strict word F1** (95% CI 72.74%–77.46%), **83.65% chrF**, and **16.27% CER**. [Aggregate data](ext-l53-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **84.92%** (81.97%–87.59%) | **75.07%** (72.74%–77.46%) | 83.65% | 16.27% |

## Measurement card

- **Truth and selection:** All 40 frozen L53 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: d3aa1f9789844951472e201ff99f5feb1b6fbfe8dda1084a64778f61297b999d`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 15.38s/page, 42,070 output tokens; quota checks: 2, delta: weekly -0.6%, 5h -0.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
