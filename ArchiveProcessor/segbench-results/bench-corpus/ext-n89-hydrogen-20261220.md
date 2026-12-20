# Gemini 4 Hydrogen Low on Early 20th century (1910, Marathi printed economics textbook) Marathi Economics textbook (1910 Marathi printed book, historical orthography) (N89)

20261220 · N89 · Marathi (`Deva`) · Early 20th century (1910, Marathi printed economics textbook) · Economics textbook (1910 Marathi printed book, historical orthography) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **38/40** frozen N89 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **91.22% strict NES** (95% CI 83.90%–96.24%, median **96.31%**, range 0.00%–98.22%), **85.18% strict word F1** (95% CI 78.16%–90.25%), **90.38% chrF**, and **8.85% CER**. [Aggregate data](ext-n89-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 38/40 | **91.22%** (83.90%–96.24%) | **85.18%** (78.16%–90.25%) | 90.38% | 8.85% |

## Measurement card

- **Truth and selection:** All 40 frozen N89 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 0aabd6f820fa48187d19b7bb372100253b7b5c54421d3a8898c11463643c7767`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 26.45s/page, 63,742 output tokens; quota checks: 2, delta: weekly +0.4%, 5h -0.7%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
