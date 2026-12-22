# Gemini 4 Hydrogen Low on 1603–1784 (17th–18th-century Baroque & Enlightenment German Fraktur print) German Typeset 17c–18c Early Modern German Fraktur printed book pages (15 non-canonical works) (L68)

20261221 · L68 · German (`Latn`) · 1603–1784 (17th–18th-century Baroque & Enlightenment German Fraktur print) · Typeset 17c–18c Early Modern German Fraktur printed book pages (15 non-canonical works) (33 pages)

Gemini 4 Hydrogen Low returned parseable text on **33/33** frozen L68 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **90.38% strict NES** (95% CI 87.39%–92.87%, median **93.64%**, range 60.29%–96.89%), **75.15% strict word F1** (95% CI 73.40%–76.67%), **80.75% chrF**, and **10.01% CER**. [Aggregate data](ext-l68-hydrogen-20261221.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 33/33 | **90.38%** (87.39%–92.87%) | **75.15%** (73.40%–76.67%) | 80.75% | 10.01% |

## Measurement card

- **Truth and selection:** All 33 frozen L68 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: 7207566de4068117b626649a7973ac51f68e668f549b5295f602c6929d287274`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 33 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 33 OCR requests (0 cached reused, 33 new, 0 transport retries, 0 image-read retries, median 15.81s/page, 39,407 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -0.3%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
