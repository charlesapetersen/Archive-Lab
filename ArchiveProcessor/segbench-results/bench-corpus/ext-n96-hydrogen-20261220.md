# Gemini 4 Hydrogen Low on 6th–7th century CE (Byzantine/Late Antique Egyptian documentary Greek papyri) Greek (Ancient) Documentary Byzantine Greek papyrus (Der Schreiber vertraut einer zweiten Person sein Haus und seine Geschäfte an, wä) (N96)

20261220 · N96 · Greek (Ancient) (`Grek`) · 6th–7th century CE (Byzantine/Late Antique Egyptian documentary Greek papyri) · Documentary Byzantine Greek papyrus (Der Schreiber vertraut einer zweiten Person sein Haus und seine Geschäfte an, wä) (24 pages)

Gemini 4 Hydrogen Low returned parseable text on **24/24** frozen N96 pages using `ocr_panel.PROMPT` (`2ab7ab03…`), scoring **8.59% strict NES** (95% CI 6.44%–11.86%, median **6.97%**, range 1.41%–38.50%), **1.48% strict word F1** (95% CI 0.00%–4.43%), **3.15% chrF**, and **114.60% CER**. [Aggregate data](ext-n96-hydrogen-20261220.json).

| Reader | Setting | With text | Strict NES (95% CI) | Word F1 (95% CI) | chrF | CER |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Gemini 4 Hydrogen (Low, Antigravity subscription)** | Panel prompt (matched to GPT-6.2 Sol), low effort | 24/24 | **8.59%** (6.44%–11.86%) | **1.48%** (0.00%–4.43%) | 3.15% | 114.60% |

## Measurement card

- **Truth and selection:** All 24 frozen N96 pages in [`manifest-ext-v1.jsonl`](manifest-ext-v1.jsonl) (`selected_manifest_sha256: f3ac7e932f9e1dcb432a375044da8d55cf9207f6b4c9354a59a8007cbc40cac7`).
- **Reader and prompt:** Exact `gemini-4-hydrogen-low` via `agy-subscription` (`image_reads == 1` verified on all 24 receipts), using `ocr_panel.PROMPT` (`prompt_sha256: 2ab7ab039a6e42db6734ad7c7e5a168a60856d3bfb27e02f6c2bef08137aee8d`) parsed with `ocr_truth.parse_draft`.
- **Scoring and intervals:** Scored with [`ocr_panel_score.py`](../../scripts/segbench/ocr_panel_score.py) under profile `extension-v1` (equal page weights). 95% intervals use 10,000 bootstrap samples (seed 52).
- **Collection and spend:** 24 OCR requests (0 cached reused, 24 new, 0 transport retries, 0 image-read retries, median 20.69s/page, 13,142 output tokens; quota checks: 2, delta: weekly -0.1%, 5h -0.4%); API spend **$0.0000**, 0 Colab CU, 0 Mac heavy lock.
