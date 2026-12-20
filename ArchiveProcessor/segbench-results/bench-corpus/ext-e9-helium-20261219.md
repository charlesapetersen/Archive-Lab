# Gemini Helium Low on 1872 Hebrew Printed book (E9)

20261219 · E9 · Hebrew (`Hebr`) · 1872 · Printed book (35 pages)

Gemini Helium Low returned parseable text on **35/35** frozen E9 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **95.92% strict NES** (95% CI 94.73%–96.86%, median **96.60%**, range 81.82%–99.33%), **95.27% strict word F1** (95% CI 94.15%–96.19%), **93.67% chrF**, and **4.21% CER**. [Aggregate data](ext-e9-helium-20261219.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini Helium (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 35/35 | **95.92%** (94.73%–96.86%) | **95.27%** (94.15%–96.19%) | 93.67% | 4.21% |

## Measurement card

- **Truth and selection:** All 35 frozen E9 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 280fd7c2bdb78600bbecf217107bee83ad4b3e4e068f7a0b86ff457ff956ee0e`).
- **Reader and prompt:** Exact `gemini-helium-low` via `agy-subscription` (`image_reads == 1` verified on all 35 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 35 OCR requests (0 cached reused, 35 new, 0 transport retries, 0 image-read retries, median 18.92s/page, 68,745 output tokens; quota checks: 2, delta: weekly -0.7%, 5h -1.9%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
