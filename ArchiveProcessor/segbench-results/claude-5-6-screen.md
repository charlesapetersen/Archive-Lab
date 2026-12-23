# Claude Sonnet 5.6 screen (W46.claude-5-6-bench-screen, 2026-12-22)

A first look at whether `claude-sonnet-5-6` moves the benchmark baselines. Every call went through the signed-in
Claude subscription (`claude -p`, $0 spent). Replies are in the bench cache; no page text is in this file.

## Summary

| Leg | Pages or documents | Sonnet 5.6 | Comparator | Verdict |
|---|---:|---:|---:|---|
| OCR, owner's 96 pages (NES) | 96 | 96.38 | Sonnet 5.5 95.96 | tie (+0.42, CI −1.41 to +2.20) |
| OCR, N8 Qajar Persian (NES) | 37 | 91.75 | Sonnet 5.5 81.24 | better (+10.51, CI +4.29 to +17.85) |
| Segmentation, Lincoln `c1` (pages exact) | 261 | 97.32% | Sonnet 5.5 90.42% | tie (+6.90, CI −3.88 to +22.66) |
| Metadata, text only (item fields right) | 90 cells, 37 docs | 76 | Fable 5.1 text 77, Haiku 4.5 text 68 | ties Fable 5.1; above Haiku 4.5 |

On the owner's own material Sonnet 5.6 reads about as well as Sonnet 5.5. The clear gain is on the Persian
newspaper and firman pages, where Sonnet 5.5 often returned only part of the page.

## 1. OCR, owner's 96 pages

`ocr_cloud_full.py` settings (`Read` tool on the page image, `ocr_panel.PROMPT`), scored with
`ocr_panel_score.score` against the current truth. Sonnet 5.5's cached replies are rescored against the same truth,
which gives 95.96 NES (the queue entry quotes an earlier 96.48).

| Route | NES % | chrF2 % | Words missed % | Words added % | Kind right % |
|---|---:|---:|---:|---:|---:|
| `claude-sonnet-5-5` | 95.96 | 97.70 | 0.71 | 1.01 | 95.8 |
| `claude-sonnet-5-6` | 96.38 | 97.60 | 0.48 | 1.07 | 95.8 |

- Paired NES +0.42 points (95% interval −1.41 to +2.20; 40 wins, 24 losses, 32 ties). Inside the 0.49-point rerun
  floor (`ocr-rerun-noise.md`). chrF2 −0.10 (−1.37 to +1.04).
- Page swings are large both ways: p062 −45.1, p023 −34.0, p082 −25.3; p034 +49.5, p053 +25.0, p013 +21.2.
- The three handwritten letters scored by agreement only: NES 77.80 to 82.38.
- 10.3 s and 916 output tokens a page (Sonnet 5.5: 816 tokens); list price $0.081 a page, unbilled.

## 2. OCR, N8 Qajar Persian public screen

37 pages, `ocr_panel.PROMPT`, `extension-v1` scoring. Sonnet 5.5 had no earlier reading here, so it was read in the
same session.

| Route | NES % | Word F1 % | chrF % |
|---|---:|---:|---:|
| `claude-sonnet-5-6` | 91.75 | 80.71 | 89.40 |
| `claude-sonnet-5-5` | 81.24 | 68.16 | 73.82 |
| Gemini 4 Hydrogen (same prompt) | 91.91 | 81.93 | 85.21 |
| GPT-6.2 Sol | 87.28 | 80.21 | not compared |

- Against Sonnet 5.5: NES +10.51 (+4.29 to +17.85, p=0.0012), word F1 +12.55 (+5.93 to +19.42), chrF +15.58
  (+9.75 to +22.30); 22 pages better, 15 worse.
- Against Hydrogen: NES −0.16 (−2.96 to +3.80) and word F1 −1.22 (−6.50 to +4.34) are ties; chrF +4.19
  (+1.60 to +7.76).
- Most of the gain over 5.5 is a few pages where 5.5 reported success but returned a fraction of the text (for
  example 404 characters where 5.6 returned 2,138).
- 14.6 s and 1,754 output tokens a page (5.5: 11.7 s, 1,158); list $3.34 for the 37 pages (5.5: $2.67).

## 3. Segmentation, Lincoln `c1`

`method_window.py` settings: 88 windows of 7 pages, stride 3, 261 pages; inputs checked against Sonnet 5.5's cached
window keys (88 of 88 identical).

| Route | Pages exact % | False splits | False merges | Boundaries found | PQ | Kappa |
|---|---:|---:|---:|---:|---:|---:|
| `claude-sonnet-5-5` | 90.42 | 2 | 0 | 77/77 | 0.983 | 0.982 |
| `claude-sonnet-5-6` | 97.32 | 2 | 1 | 76/77 | 0.952 | 0.972 |

- Pages exact +6.90 points, document bootstrap interval −3.88 to +22.66: a tie. `seg-lincoln-cloud.md` puts the
  rerun floor at 1.4 to 3.2 points and treats a difference of a gap or two as a tie.
- The routes differ at five page gaps: 5.6 is wrong where 5.5 was right at 118|119 and 194|195, right where 5.5 was
  wrong at 240|241, and 76|77 and 230|231 are marked unsure in the truth. The higher pages-exact figure comes with
  lower PQ and kappa, so it is not evidence that 5.6 segments better.
- 13.7 s and 1,359 output tokens a window; list $12.61, unbilled.

## 4. Unified metadata, text-only pilot

The `metadata-unified-lead` request on 50 documents (37 base, 10 clippings, 3 handwritten): the first 50 in the
order the Fable 5.1 text arm completed them. The request hash matches the frozen one on all 50; effort low; no
image. All 50 replies parsed. No Sonnet 5.5 arm exists on this panel.

| Arm | Input | Sender F1 | Recipient F1 | Place F1 | Year right (46) | False years | Month right (33) | Item cells right (90) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Sonnet 5.6 | text | 0.898 | 0.897 | 0.880 | 37 | 2 | 27 | 76 |
| Fable 5.1 | text | 0.920 | 0.897 | 0.880 | 37 | 1 | 27 | 77 |
| GPT-6.2 Astra | text | 0.880 | 0.897 | 0.880 | 37 | 4 | 27 | 77 |
| Haiku 4.5 | text | 0.833 | 0.877 | 0.833 | 36 | 5 | 28 | 68 |
| Opus 5.5 | text + image | 0.939 | 0.881 | 0.880 | 37 | 4 | 29 | 88 |
| Gemini 4 Hydrogen | text + image | 1.000 | 0.951 | 0.880 | 40 | 4 | 30 | 87 |
| Haiku 4.5 | text + image | 0.939 | 0.881 | 0.769 | 37 | 6 | 28 | 70 |

Paired differences, Sonnet 5.6 minus the arm (document bootstrap, 95%):

| Arm | Sender F1 | Item cells (share) |
|---|---:|---:|
| Fable 5.1 text | −0.022 (−0.120 to +0.051) | −0.011 (−0.049 to +0.025) |
| Astra text | +0.018 (0.000 to +0.058) | −0.011 (−0.035 to 0.000) |
| Haiku 4.5 text | +0.065 (0.000 to +0.174) | +0.089 (+0.034 to +0.154) |
| Opus 5.5 image | −0.041 (−0.108 to 0.000) | −0.133 (−0.219 to −0.060) |
| Hydrogen image | −0.102 (−0.244 to 0.000) | −0.122 (−0.222 to −0.040) |
| Haiku 4.5 image | −0.041 (−0.148 to +0.038) | +0.067 (−0.070 to +0.211) |

The gap to the Opus and Hydrogen image arms mixes model and input, so it says nothing about Sonnet 5.6 against
those models. 6.7 s and 715 output tokens a document; list $1.26, unbilled.

## Original pages (96, excluding the agreement-only letters)

The row `ArchiveOCRBench` reads. The cost is an estimate at the Sonnet 5.5 list rate with 5.6's measured output
tokens (4,815 input tokens a page were counted for 5.5, not 5.6); nothing was billed.

| route | completed / attempted / 96 | NES % | chrF2 % | words missed % | words added % | kind right % | cost / page |
|---|---:|---:|---:|---:|---:|---:|---:|
| claude-sonnet5.6 · Claude subscription | 96/96/96 | 96.38 | 97.60 | 0.48 | 1.07 | 95.8 | $0.01879 (estimate: the Sonnet 5.5 rate; $0 billed) |

## Measurement card

- **Truth.** Owner-96: the owner's adjudicated transcriptions (three letters are agreement only). N8: the frozen
  external edition text of the stratum. Lincoln: the locked boundary truth used by `seg-lincoln-cloud.md`, with
  unsure gaps. Metadata: entity truth (25 of the 50 documents), the owner's Finder-tag dates, and owner-checked item
  fields only. No Claude model drafted the N8 text.
- **Selection.** All 96 owner pages, the whole N8 stratum and all of Lincoln. The metadata 50 are the Fable arm's
  completion order, which follows the frozen seeded lead order; no tested route or ABBYY text chose them.
- **Comparison.** OCR and segmentation use the same images, prompt and windows as the comparator, both read by
  `claude -p`. Metadata text arms share one request and effort; image arms add JPEGs and are context only.
- **Noise.** One run per arm. Owner-96 has a measured rerun floor (0.49 NES); Lincoln's is 1.4 to 3.2 points of
  pages exact. There is no Claude-specific floor for the Persian pages or the metadata panel.
- **Scope.** This screen does not cover the 895-page public set, CREST or the owner-box segmentation, images on the
  metadata panel, or any change to the app's routes or model IDs. N8 is one language and period. The session that
  wrote this report was itself running on Sonnet 5.6; the figures come from the scoring code, not from its judgement.
