# Gemini 4 Hydrogen Low on 1st–4th century CE (Roman documentary Latin papyri, Old/New Roman Cursive) Latin Documentary Latin papyrus (Das Edikt (vielleicht von Nero) bezieht sich auf eine Verfügung eines vorangehen) (N90)

20261220 · N90 · Latin (`Latn`) · 1st–4th century CE (Roman documentary Latin papyri, Old/New Roman Cursive) · Documentary Latin papyrus (Das Edikt (vielleicht von Nero) bezieht sich auf eine Verfügung eines vorangehen) (34 pages)

Gemini 4 Hydrogen Low returned parseable text on **34/34** frozen N90 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **18.58% strict NES** (95% CI 17.20%–20.10%, median **19.02%**, range 7.60%–35.91%), **3.31% strict word F1** (95% CI 0.00%–7.79%), **13.34% chrF**, and **133.35% CER**. [Aggregate data](ext-n90-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 34/34 | **18.58%** (17.20%–20.10%) | **3.31%** (0.00%–7.79%) | 13.34% | 133.35% |

## Measurement card

- **Truth and selection:** All 34 frozen N90 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 10c50a3a312120a5ac8f206b5b3d944055327d3ea5f5250b101e7076189217fb`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 34 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 34 OCR requests (0 cached reused, 34 new, 0 transport retries, 0 image-read retries, median 15.23s/page, 16,810 output tokens; quota checks: 2, delta: weekly -0.7%, 5h -0.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
