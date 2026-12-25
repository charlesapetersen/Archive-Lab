# W46.layout-by-reader-size — whole-page OCR against region OCR

## Clippings, tables, and handwriting

Gemini 3.8 Flash scored 96.3 whole and 90.2 in PP regions on the 96, a paired word-score loss of
6.0 points [2.6, 9.5]. The losses were 10.2 points [3.2, 20.2] on the 13 clippings and 18.4 points
[6.8, 32.8] on the 16 hand pages. The direction agrees with Gemini 3.7 Flash and the planned open-reader
comparisons. On the three-page public samples the clearest loss was L4 registers, 17.3 points [5.2, 39.3].

- On the 96, PP-DocLayoutV3 regions lower order-free accuracy for GLM-OCR, LightOnOCR-3 4B, and Qwen3.6-27B. The differences are −3.8, −5.9, and −6.4 points, respectively. The smallest reader loses fewer points than LightOnOCR or Qwen on this mix, and the size comparison varies across kinds.
- Keep the whole-page default for unclassified clippings. On the 13 owner clippings the three planned open readers show no PP region gain. On a different set of 19 photographed clippings, the app's PP partition improves strict character similarity for Mac PaddleOCR-VL 1.6 by 18.7 points [6.8, 31.8]. Seven whole-page requests hit the output limit in that benchmark, which used provisional reference text and lacked the app's repetition retry. The 13-page test uses raw crops, and the 19-page test uses the app's partition. The two results support testing for a dense clipping exception without generalizing it to all clippings. The app already uses page shape to route some dense clippings through the newspaper reader. The evidence is too small to expand that exception. [App partition comparison](layout-photo-newspapers.md) · [Page-shape evaluation](newspaper-shape-false-positives.md).
- Keep handwriting whole. Every planned open reader loses on the 16 owner hand pages. L1 historical handwriting shows a clear loss for LightOnOCR and Qwen. GLM's L1 interval spans zero.
- Page-level registers can depend on the reader. PP regions improve PaddleOCR-VL 1.5 on L4 by 11.2 order-free points [6.2, 16.2], while all three planned open readers lose. The [separate cell test](bench-corpus/regions-cells-20261025.md) scores individual table cells. The 12 owner table pages are too few for a general rule.

The paired tables and source figures are in [the score data](layout-by-reader-size.json). October figures come from the [saved order-free comparison](bench-corpus/regions-orderfree-20261030.md), which preserves the original whole-page and region requests. Δ is the region score minus the same reader's whole-page score, in percentage points.

## Periodical coverage

The small Colab pack (`w46-layout-size-periodicals-small`: GLM-OCR and LightOnOCR-3 4B on L4) completed all 463 verified requests (55 whole pages + 408 PP-DocLayoutV3 regions):

- **L13 (Spanish science periodical, *Revista del Jardín Zoológico*, 35 pages):** both small open readers show positive point estimates for PP regions, though both order-free 95% page-bootstrap intervals cross zero — GLM-OCR +1.6 points [−2.9, +8.1] (whole 93.4, regions 95.0; one whole-page request, `revista-jardin-zoologico-buenos-ayres__issue-iv-117`, hit the 8,192-token cap and scored 0 whole vs. full regions) and LightOnOCR-3 4B +5.9 points [−0.6, +14.4] (whole 87.7, regions 93.6; strict NES +4.1 [+0.8, +8.4]).
- **E27 (Dutch science periodical, *Album der Natuur*, 20 pages):** PP regions give no order-free gain for GLM-OCR (+0.3 [−0.3, +0.9]; strict NES −0.3 [−0.7, −0.1]) and a clear loss for LightOnOCR-3 4B (−2.2 [−2.8, −1.6]; strict NES −0.8 [−1.0, −0.6]).

The large Colab pack (`w46-layout-size-periodicals-large`: Qwen3.6-27B FP8 on A100/G4) is still pending after Dec 24 allocation refusals; its paired periodical rows will be added once that run completes.

## Paired results

The interval is a paired 95% page bootstrap. For the 96 and public L1, L3 and L4, the word score is
NewsBench bag-of-words F1. The periodical score uses Unicode words. Whole and region readings are retained even
when a request returned no text.

### Owner pages and the original public strata

| Page group | Reader | Pages | Whole word F1 | Region word F1 | Δ word F1 | Δ strict NES |
|---|---|---:|---:|---:|---:|---:|
| the 96 | Gemini 3.7 Flash | 96 | 98.3 | 90.7 | -7.5 [-10.8, -4.8] | -11.9 [-15.6, -8.5] |
| the 96 | Gemini 3.8 Flash | 96 | 96.3 | 90.2 | -6.0 [-9.5, -2.6] | -10.2 [-14.1, -6.6] |
| the 96 | GLM-OCR | 96 | 92.7 | 88.9 | -3.8 [-7.1, -0.3] | -6.0 [-9.7, -2.6] |
| the 96 | LightOnOCR-3 4B | 96 | 93.1 | 87.2 | -5.9 [-9.5, -2.5] | -8.9 [-12.8, -5.2] |
| the 96 | PaddleOCR-VL 1.5 | 96 | 85.2 | 87.0 | +1.7 [-3.0, +6.8] | -0.7 [-5.4, +4.2] |
| the 96 | Qwen3.6-27B FP8 | 96 | 96.6 | 90.2 | -6.4 [-9.8, -3.7] | -9.3 [-13.2, -5.9] |
| clippings | Gemini 3.7 Flash | 13 | 97.5 | 87.2 | -10.3 [-20.1, -3.2] | -16.0 [-26.9, -7.9] |
| clippings | Gemini 3.8 Flash | 13 | 97.5 | 87.3 | -10.2 [-20.2, -3.2] | -15.8 [-26.8, -7.8] |
| clippings | GLM-OCR | 13 | 89.9 | 85.7 | -4.2 [-12.8, +2.7] | -5.1 [-15.2, +3.0] |
| clippings | LightOnOCR-3 4B | 13 | 92.6 | 86.9 | -5.7 [-18.8, +5.2] | -11.7 [-25.5, -0.0] |
| clippings | PaddleOCR-VL 1.5 | 13 | 80.5 | 85.1 | +4.6 [-2.7, +14.2] | +1.3 [-6.2, +10.1] |
| clippings | Qwen3.6-27B FP8 | 13 | 95.1 | 87.3 | -7.7 [-17.3, -0.5] | -11.6 [-22.7, -3.8] |
| tables | Gemini 3.7 Flash | 12 | 99.3 | 90.6 | -8.7 [-18.1, -1.6] | -15.5 [-28.4, -4.7] |
| tables | Gemini 3.8 Flash | 12 | 99.9 | 94.2 | -5.7 [-11.9, -1.7] | -11.4 [-21.1, -3.9] |
| tables | GLM-OCR | 12 | 94.4 | 89.8 | -4.6 [-10.8, -0.2] | -9.1 [-18.3, -2.3] |
| tables | LightOnOCR-3 4B | 12 | 79.7 | 86.1 | +6.4 [-2.2, +15.9] | +5.1 [-4.3, +14.6] |
| tables | PaddleOCR-VL 1.5 | 12 | 89.6 | 89.4 | -0.3 [-9.9, +11.3] | -0.4 [-14.2, +13.7] |
| tables | Qwen3.6-27B FP8 | 12 | 96.2 | 91.0 | -5.3 [-11.7, -1.0] | -9.6 [-19.7, -2.1] |
| handwritten | Gemini 3.7 Flash | 16 | 97.3 | 79.8 | -17.6 [-32.1, -6.0] | -24.8 [-39.1, -12.4] |
| handwritten | Gemini 3.8 Flash | 16 | 97.5 | 79.1 | -18.4 [-32.8, -6.8] | -26.0 [-40.2, -13.2] |
| handwritten | GLM-OCR | 16 | 86.6 | 73.5 | -13.1 [-24.8, -3.8] | -15.5 [-28.4, -4.5] |
| handwritten | LightOnOCR-3 4B | 16 | 92.0 | 74.2 | -17.8 [-32.0, -6.1] | -21.1 [-35.5, -8.7] |
| handwritten | PaddleOCR-VL 1.5 | 16 | 68.5 | 67.7 | -0.8 [-15.9, +14.5] | -4.4 [-21.2, +11.6] |
| handwritten | Qwen3.6-27B FP8 | 16 | 91.9 | 76.3 | -15.6 [-29.6, -4.7] | -18.9 [-33.1, -7.1] |
| typed, no table or clipping | Gemini 3.7 Flash | 41 | 99.7 | 97.6 | -2.0 [-3.5, -0.9] | -3.4 [-5.7, -1.6] |
| typed, no table or clipping | Gemini 3.8 Flash | 41 | 99.8 | 97.7 | -2.1 [-3.5, -1.0] | -3.5 [-5.8, -1.7] |
| typed, no table or clipping | GLM-OCR | 41 | 95.0 | 96.9 | +1.9 [-1.8, +7.6] | +0.6 [-2.7, +4.4] |
| typed, no table or clipping | LightOnOCR-3 4B | 41 | 98.1 | 95.5 | -2.6 [-4.1, -1.2] | -5.2 [-8.0, -2.7] |
| typed, no table or clipping | PaddleOCR-VL 1.5 | 41 | 91.1 | 96.5 | +5.4 [-0.5, +12.9] | +3.4 [-1.7, +9.8] |
| typed, no table or clipping | Qwen3.6-27B FP8 | 41 | 99.0 | 97.5 | -1.5 [-2.7, -0.5] | -2.7 [-5.0, -0.9] |
| L1 | Gemini 3.7 Flash | 3 | 85.8 | 86.8 | +1.0 [-3.4, +6.3] | -3.8 [-8.9, +0.5] |
| L1 | Gemini 3.8 Flash | 3 | 84.1 | 60.2 | -23.9 [-71.1, +2.7] | -28.8 [-78.9, -1.4] |
| L1 | GLM-OCR | 80 | 74.9 | 71.9 | -3.0 [-7.9, +1.3] | -5.0 [-10.4, +0.1] |
| L1 | LightOnOCR-3 4B | 80 | 87.5 | 79.5 | -8.0 [-12.7, -4.1] | -9.7 [-14.9, -5.3] |
| L1 | PaddleOCR-VL 1.5 | 80 | 65.6 | 65.4 | -0.1 [-5.3, +5.0] | -1.2 [-6.9, +4.5] |
| L1 | Qwen3.6-27B FP8 | 80 | 86.1 | 77.5 | -8.6 [-13.1, -4.9] | -11.2 [-16.4, -6.8] |
| L3 | Gemini 3.7 Flash | 3 | 95.9 | 93.2 | -2.7 [-5.1, +0.0] | -6.1 [-9.8, -0.6] |
| L3 | Gemini 3.8 Flash | 3 | 95.0 | 93.2 | -1.9 [-5.2, +0.5] | -5.1 [-9.8, -0.5] |
| L3 | GLM-OCR | 80 | 94.5 | 90.7 | -3.8 [-8.6, +0.2] | -4.3 [-9.2, -0.2] |
| L3 | LightOnOCR-3 4B | 80 | 95.9 | 84.6 | -11.3 [-16.4, -7.1] | -14.5 [-19.9, -9.7] |
| L3 | PaddleOCR-VL 1.5 | 80 | 94.4 | 89.9 | -4.5 [-9.1, -0.8] | -5.5 [-10.2, -1.3] |
| L3 | Qwen3.6-27B FP8 | 80 | 97.2 | 90.9 | -6.3 [-11.0, -2.5] | -7.5 [-12.0, -3.8] |
| L4 | Gemini 3.7 Flash | 3 | 85.2 | 68.5 | -16.7 [-38.6, -5.0] | -12.4 [-24.2, -1.0] |
| L4 | Gemini 3.8 Flash | 3 | 86.4 | 69.1 | -17.3 [-39.3, -5.2] | -12.6 [-26.0, +2.7] |
| L4 | GLM-OCR | 80 | 61.5 | 52.0 | -9.4 [-12.8, -6.1] | -10.8 [-14.8, -6.8] |
| L4 | LightOnOCR-3 4B | 80 | 64.4 | 47.1 | -17.2 [-21.0, -13.6] | -17.3 [-21.1, -13.6] |
| L4 | PaddleOCR-VL 1.5 | 80 | 25.4 | 36.6 | +11.2 [+6.2, +16.2] | +9.0 [+3.4, +14.9] |
| L4 | Qwen3.6-27B FP8 | 80 | 69.9 | 59.7 | -10.2 [-16.1, -3.9] | -15.9 [-22.5, -8.8] |

Gemini 3.8 Flash settled 881 new requests for $1.7823. 5 had unusable replies.

### Periodicals (L13 and E27)

| Page group | Reader | Pages | Whole word F1 | Region word F1 | Δ word F1 | Δ strict NES |
|---|---|---:|---:|---:|---:|---:|
| L13 | GLM-OCR | 35 | 93.4 | 95.0 | +1.6 [-2.9, +8.1] | +2.3 [-2.7, +8.9] |
| L13 | LightOnOCR-3 4B | 35 | 87.7 | 93.6 | +5.9 [-0.6, +14.4] | +4.1 [+0.8, +8.4] |
| E27 | GLM-OCR | 20 | 98.1 | 98.4 | +0.3 [-0.3, +0.9] | -0.3 [-0.7, -0.1] |
| E27 | LightOnOCR-3 4B | 20 | 98.4 | 96.2 | -2.2 [-2.8, -1.6] | -0.8 [-1.0, -0.6] |

GLM-OCR ran 463 verified requests in 200.0 s (1 capped whole-page request on L13, 0 errors; answered 34/35 whole, 35/35 regions on L13, and 20/20 both arms on E27). LightOnOCR-3 4B ran 463 verified requests in 531.3 s (0 capped, 0 errors; answered 35/35 on L13 and 20/20 on E27). Qwen3.6-27B FP8 periodical rows are pending.

## Measurement card

- **Truth.** The 96 use the owner's panel references drafted by Claude Opus 5.5 and Gemini 3.8 Flash and adjudicated where they differed. Gemini is a drafter, so shared errors can favour it even in a paired comparison. The new Gemini run uses the current frozen text for both arms. Four owner references differ from those recorded in the old cloud region manifest. The original reader runs retain the reference versions in their published reports. L1, L3 and L4 use published transcriptions. L13 uses validated Spanish Wikisource and E27 uses the frozen Dutch science-periodical references. No additional owner checks were performed for this item.
- **Selection.** The complete 96 and each of the 80-page L1, L3 and L4 draws for the open readers. Gemini's public comparison uses the earlier stable-hash sample, three pages per stratum. The periodical rows use all 35 frozen pages of L13 and all 20 pages classified as Printed science periodical in E27. The 20 E27 lecture pages are outside the periodical sample. No reader output or ABBYY text determined inclusion.
- **Comparison.** Both arms start with the same frozen page for each reader. The region arm removes pictures and nested detections, pads the PP-DocLayoutV3 boxes, reads the crops and joins them in detector order. Missing text from capped or failed requests scores as empty, and a page with no regions stays in the region denominator. The new Gemini requests use Google Gemini 3.8 Flash Low through the pinned OpenRouter Google AI Studio endpoint. All 96 cached whole replies match its original image, prompt, cap, and request identity. New whole replies cover the nine public pages. Colab reads both periodical arms with the same model revision, prompt and generation settings per reader.
- **Noise.** Intervals use a page-paired bootstrap. The 0.49-point hosted rerun floor comes from Gemini 3.7 Flash and serves as a reference for the hosted word-score differences. Broad routing claims require independent documents. The 13 clippings, 12 tables, 16 handwriting pages, and three-page public cloud cells are descriptive. Periodical intervals describe pages in the two sampled titles. Adjacent pages and issues can share content and layout.
- **Scope.** NewsBench bag-of-words F1 credits repeated words according to their counts and ignores order. The periodical scorer also ignores order and preserves accents. The strict character-similarity difference shows the downstream effect of stitching in detector order. These are route comparisons with decoding and crop budgets as measured. The periodical arm uses raw detector crops, so an app partition, source photos, other titles, and table-cell OCR require their own measurements.
