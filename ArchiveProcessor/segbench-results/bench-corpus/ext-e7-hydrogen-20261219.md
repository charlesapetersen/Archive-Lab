# Gemini 4 Hydrogen Low on 19th century (1893) Russian Pre-reform printed book (E7)

20261219 · E7 · Russian (`Cyrl`) · 19th century (1893) · Pre-reform printed book (33 pages)

Gemini 4 Hydrogen Low returned parseable text on **31/33** frozen E7 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **91.26% strict NES** (95% CI 82.37%–97.55%, median **97.49%**, range 0.00%–98.72%), **87.25% strict word F1** (95% CI 78.68%–93.19%), **91.78% chrF**, and **8.87% CER**. [Aggregate data](ext-e7-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 31/33 | **91.26%** (82.37%–97.55%) | **87.25%** (78.68%–93.19%) | 91.78% | 8.87% |

## Measurement card

- **Truth and selection:** All 33 frozen E7 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: d05439953763f9a5df5a41920d80b7dc412428ffb420bdb339f2f4e9653ab1fb`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 33 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 33 OCR requests (0 cached reused, 33 new, 0 transport retries, 0 image-read retries, median 16.13s/page, 47,194 output tokens; quota checks: 2, delta: weekly -0.3%, 5h -1.3%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
