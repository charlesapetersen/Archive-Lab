# Gemini 4 Hydrogen Low on 20th century (1937, Lviv printed memoir, pre-Soviet orthography) Ukrainian Standard print (1937 Ukrainian historical memoir, pre-Soviet orthography) (N79)

20261219 · N79 · Ukrainian (`Cyrl`) · 20th century (1937, Lviv printed memoir, pre-Soviet orthography) · Standard print (1937 Ukrainian historical memoir, pre-Soviet orthography) (40 pages)

Gemini 4 Hydrogen Low returned parseable text on **40/40** frozen N79 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **98.33% strict NES** (95% CI 98.22%–98.45%, median **98.34%**, range 97.48%–99.28%), **92.62% strict word F1** (95% CI 92.03%–93.21%), **97.22% chrF**, and **1.69% CER**. [Aggregate data](ext-n79-hydrogen-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 40/40 | **98.33%** (98.22%–98.45%) | **92.62%** (92.03%–93.21%) | 97.22% | 1.69% |

## Measurement card

- **Truth and selection:** All 40 frozen N79 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: bc8a372bcd840b02aa2f4b41ccf576ecc355a582b6fd1ea758240f36dc7fb808`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 40 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 40 OCR requests (0 cached reused, 40 new, 0 transport retries, 0 image-read retries, median 16.02s/page, 58,863 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -0.6%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
