# Gemini 4 Hydrogen Low on Early 19th-century North America (1827) Lenni Lenape (Delaware) / English Printed bilingual Indigenous grammar (L56)

20261219 · L56 · Lenni Lenape (Delaware) / English (`Latn`) · Early 19th-century North America (1827) · Printed bilingual Indigenous grammar (23 pages)

Gemini 4 Hydrogen Low returned parseable text on **23/23** frozen L56 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **93.85% strict NES** (95% CI 90.66%–96.48%, median **97.27%**, range 71.61%–98.20%), **97.21% strict word F1** (95% CI 96.83%–97.59%), **98.17% chrF**, and **6.33% CER**. [Aggregate data](ext-l56-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 23/23 | **93.85%** (90.66%–96.48%) | **97.21%** (96.83%–97.59%) | 98.17% | 6.33% |

## Measurement card

- **Truth and selection:** All 23 frozen L56 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: e13adbb2754c756ddc55bc8b4676abcc0cb581d39ca8abba8455f921ad014fbd`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 23 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 23 OCR requests (0 cached reused, 23 new, 0 transport retries, 0 image-read retries, median 31.44s/page, 34,517 output tokens; quota checks: 2, delta: weekly -0.6%, 5h -2.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
