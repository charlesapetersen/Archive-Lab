# Gemini 4 Hydrogen Low on Late 19th century (1889, Tiflis printed cookbook/domestic manual, classical orthography) Armenian Cookbook/domestic manual (1889 Eastern Armenian printed book, classical orthography) (N86)

20261219 · N86 · Armenian (`Armn`) · Late 19th century (1889, Tiflis printed cookbook/domestic manual, classical orthography) · Cookbook/domestic manual (1889 Eastern Armenian printed book, classical orthography) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen N86 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **97.09% strict NES** (95% CI 96.89%–97.28%, median **97.11%**, range 94.66%–98.16%), **92.87% strict word F1** (95% CI 92.27%–93.50%), **94.24% chrF**, and **2.96% CER**. [Aggregate data](ext-n86-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **97.09%** (96.89%–97.28%) | **92.87%** (92.27%–93.50%) | 94.24% | 2.96% |

## Measurement card

- **Truth and selection:** All 40 frozen N86 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: d141dd5d702358a8366e7699d4f8b733b17ec5c6abcb1d1ebba92ef674a3968c`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 17.79s/page, 79,191 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -0.7%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
