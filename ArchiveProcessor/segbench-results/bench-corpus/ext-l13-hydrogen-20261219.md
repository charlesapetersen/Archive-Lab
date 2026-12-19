# Gemini 4 Hydrogen Low on 1893 Spanish Scientific periodical prose (L13)

20261219 · L13 · Spanish (`Latn`) · 1893 · Scientific periodical prose (35 pages)

Gemini 4 Hydrogen Low returned parseable text on **35/35** frozen L13 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **97.40% strict NES** (95% CI 96.56%–98.12%, median **98.31%**, range 89.54%–99.64%), **95.23% strict word F1** (95% CI 94.72%–95.74%), **95.65% chrF**, and **2.62% CER**. [Aggregate data](ext-l13-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 35/35 | **97.40%** (96.56%–98.12%) | **95.23%** (94.72%–95.74%) | 95.65% | 2.62% |

## Measurement card

- **Truth and selection:** All 35 frozen L13 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 3c27c2e93858341454f03f4543493f4d7edb9d40237f60bf83214e40e5f7695e`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 35 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 37 OCR requests (0 cached reused, 37 new, 0 transport retries, 2 image-read retries, median 16.61s/page, 46,906 output tokens; quota checks: 2, delta: weekly -0.4%, 5h -1.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
