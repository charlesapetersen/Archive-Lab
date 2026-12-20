# Gemini Helium Low on Meiji (1905) Japanese Printed vertical book text (N7)

20261220 · N7 · Japanese (`Jpan`) · Meiji (1905) · Printed vertical book text (23 pages)

Gemini Helium Low returned parseable text on **23/23** frozen N7 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **94.17% strict NES** (95% CI 93.81%–94.50%, median **94.35%**, range 91.70%–95.58%), **98.47% strict word F1** (95% CI 98.16%–98.78%), **95.41% chrF**, and **6.11% CER**. [Aggregate data](ext-n7-helium-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini Helium (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 23/23 | **94.17%** (93.81%–94.50%) | **98.47%** (98.16%–98.78%) | 95.41% | 6.11% |

## Measurement card

- **Truth and selection:** All 23 frozen N7 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 117d0b854f9a4946c598293d3bc15643167248215d26e3eb2091c82d3c3de68c`).
- **Reader and prompt:** Exact `gemini-helium-low` via `agy-subscription` (`image_reads == 1` verified on all 23 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 23 OCR requests (0 cached reused, 23 new, 0 transport retries, 0 image-read retries, median 15.05s/page, 18,319 output tokens; quota checks: 2, delta: weekly -0.2%, 5h -0.9%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
