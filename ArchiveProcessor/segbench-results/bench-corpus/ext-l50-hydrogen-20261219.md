# Gemini 4 Hydrogen Low on 19th century (1878) Victorian Aboriginal languages / English print (L50)

20261219 · L50 · Victorian Aboriginal languages / English (`Latn`) · 19th century (1878) · print (26 pages)

Gemini 4 Hydrogen Low returned parseable text on **26/26** frozen L50 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **89.53% strict NES** (95% CI 83.95%–93.96%, median **94.42%**, range 42.91%–99.90%), **98.15% strict word F1** (95% CI 97.70%–98.54%), **92.84% chrF**, and **12.58% CER**. [Aggregate data](ext-l50-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 26/26 | **89.53%** (83.95%–93.96%) | **98.15%** (97.70%–98.54%) | 92.84% | 12.58% |

## Measurement card

- **Truth and selection:** All 26 frozen L50 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 2fc071492ed159a353586d5ac3cb0a902be7be9392996cd73ad6b046aac01167`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 26 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 26 OCR requests (0 cached reused, 26 new, 0 transport retries, 0 image-read retries, median 18.09s/page, 47,967 output tokens; quota checks: 2, delta: weekly -0.6%, 5h -1.6%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
