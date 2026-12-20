# Gemini 4 Hydrogen Low on 9th century CE (3rd quarter, c. 850–875 CE) Latin Non-scriptural Roman law treatise (Mosaicarum et Romanarum Legum Collatio) (N78)

20261219 · N78 · Latin (`Latn`) · 9th century CE (3rd quarter, c. 850–875 CE) · Non-scriptural Roman law treatise (Mosaicarum et Romanarum Legum Collatio) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen N78 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **82.24% strict NES** (95% CI 80.93%–83.50%, median **82.90%**, range 70.48%–90.33%), **61.51% strict word F1** (95% CI 56.05%–66.59%), **69.01% chrF**, and **17.77% CER**. [Aggregate data](ext-n78-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **82.24%** (80.93%–83.50%) | **61.51%** (56.05%–66.59%) | 69.01% | 17.77% |

## Measurement card

- **Truth and selection:** All 40 frozen N78 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 764460019b3127c218c48ea5bdabb580c446d8278a5c61d9c423cc2388cc6a66`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 18.49s/page, 63,861 output tokens; quota checks: 2, delta: weekly -0.6%, 5h -1.6%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
