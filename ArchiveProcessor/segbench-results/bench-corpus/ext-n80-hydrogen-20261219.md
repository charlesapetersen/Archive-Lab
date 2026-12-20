# Gemini 4 Hydrogen Low on 19th century (1870, St. Petersburg historical periodical, pre-reform orthography) Russian Historical periodical/journal (1870 pre-reform Russian Cyrillic) (N80)

20261219 · N80 · Russian (`Cyrl`) · 19th century (1870, St. Petersburg historical periodical, pre-reform orthography) · Historical periodical/journal (1870 pre-reform Russian Cyrillic) (28 pages)

Gemini 4 Hydrogen Low returned parseable text on **28/28** frozen N80 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **96.23% strict NES** (95% CI 95.99%–96.44%, median **96.37%**, range 94.22%–96.95%), **90.38% strict word F1** (95% CI 89.60%–91.10%), **96.82% chrF**, and **3.90% CER**. [Aggregate data](ext-n80-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 28/28 | **96.23%** (95.99%–96.44%) | **90.38%** (89.60%–91.10%) | 96.82% | 3.90% |

## Measurement card

- **Truth and selection:** All 28 frozen N80 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 0f43d6d560bd969d303d21c1feef1894620481521fc4c7958845c8aefb285375`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 28 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 28 OCR requests (0 cached reused, 28 new, 0 transport retries, 0 image-read retries, median 18.39s/page, 51,424 output tokens; quota checks: 2, delta: weekly -0.6%, 5h -0.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
