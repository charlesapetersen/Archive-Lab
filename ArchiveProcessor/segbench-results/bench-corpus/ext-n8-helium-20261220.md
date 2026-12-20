# Gemini Helium Low on Qajar (1831) Persian Shikasta Nastaliq manuscript (N8)

20261220 · N8 · Persian (`Arab`) · Qajar (1831) · Shikasta Nastaliq manuscript (37 pages)

Gemini Helium Low returned parseable text on **37/37** frozen N8 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **91.56% strict NES** (95% CI 85.76%–94.98%, median **93.83%**, range 0.70%–99.21%), **80.67% strict word F1** (95% CI 74.50%–85.48%), **84.90% chrF**, and **8.47% CER**. [Aggregate data](ext-n8-helium-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini Helium (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 37/37 | **91.56%** (85.76%–94.98%) | **80.67%** (74.50%–85.48%) | 84.90% | 8.47% |

## Measurement card

- **Truth and selection:** All 37 frozen N8 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: a470910924c1968223630f355c700add8d3a5853df920b6b5cf8919a7ab89895`).
- **Reader and prompt:** Exact `gemini-helium-low` via `agy-subscription` (`image_reads == 1` verified on all 37 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 37 OCR requests (0 cached reused, 37 new, 0 transport retries, 0 image-read retries, median 17.50s/page, 49,847 output tokens; quota checks: 2, delta: weekly -0.2%, 5h -0.9%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
