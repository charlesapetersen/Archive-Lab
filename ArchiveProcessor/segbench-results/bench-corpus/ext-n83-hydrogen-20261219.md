# Gemini 4 Hydrogen Low on Early-mid 20th c. composition (Serigne Muusaa Ka, 1889–1963; undated hand-copied pamphlet) Wolof Handwritten Ajami poetry manuscript (N83)

20261219 · N83 · Wolof (`Arab`) · Early-mid 20th c. composition (Serigne Muusaa Ka, 1889–1963; undated hand-copied pamphlet) · Handwritten Ajami poetry manuscript (23 pages)

Gemini 4 Hydrogen Low returned parseable text on **23/23** frozen N83 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **49.79% strict NES** (95% CI 47.96%–51.74%, median **49.61%**, range 42.91%–58.75%), **6.69% strict word F1** (95% CI 5.20%–8.40%), **33.46% chrF**, and **52.26% CER**. [Aggregate data](ext-n83-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 23/23 | **49.79%** (47.96%–51.74%) | **6.69%** (5.20%–8.40%) | 33.46% | 52.26% |

## Measurement card

- **Truth and selection:** All 23 frozen N83 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 2186a2eaad49503649ae5bdadde56cec679400a97dcf45bb1d4f859d47922d8d`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 23 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 23 OCR requests (0 cached reused, 23 new, 0 transport retries, 0 image-read retries, median 20.43s/page, 21,438 output tokens; quota checks: 2, delta: weekly +0.1%, 5h -0.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
