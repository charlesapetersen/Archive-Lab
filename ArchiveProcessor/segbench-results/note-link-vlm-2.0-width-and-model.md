# Note-link localizer edge cases for 2.0

**The measured evidence favors frozen v2 at 4 bits.** Both v2 widths found 46 of
47 non-symbol edge markers on the original crops and 64 of 65 markers on the
80-crop contrast panel, with zero false markers on either targeted slice.
Across all 268 non-symbol crops, 8-bit added two false markers and recovered
no extra centers. It used about 2.0 GB more process memory. On the 1A-1
checkpoint, both wider builds found one more marker on the non-symbol edge
set, while the 8-bit build also introduced false markers under reduced
contrast. The 6-bit v2 artifact requires recovery of the original adapter.

Constrained decoding repaired malformed replies and recovered real missed
markers. It also created valid responses with false markers, so the
experimental evaluator flag is suitable for offline measurements.

## Original crops

| Checkpoint and width | Non-symbol edges matched / truth | All non-symbol matched / truth | Non-symbol negative strips with false markers | Symbol matched / truth | Symbol negative strips with false markers |
|---|---:|---:|---:|---:|---:|
| v2 4-bit | 46/47 | 142/144 | 0/133 | 102/131 | 15/52 |
| v2 8-bit | 46/47 | 142/144 | 1/133 | 106/131 | 17/52 |
| 1A-1 4-bit | 44/47 | 139/144 | 1/133 | 104/131 | 18/52 |
| 1A-1 6-bit | 45/47 | 141/144 | 3/133 | 96/131 | 17/52 |
| 1A-1 8-bit | 45/47 | 140/144 | 3/133 | 107/131 | 17/52 |

The v2 8-bit arm added two false markers on a non-symbol hard negative whose 4-bit reply was rejected by the parser. It gained four symbol centers on crops whose 4-bit replies had already parsed. It also added one false marker each on two symbol hard negatives. At 4 bits, one returned an empty list and the parser rejected the other. The paired 95% interval for the v2 symbol F1 gain was −0.007 to +0.042. On non-symbol crops the interval was −0.024 to 0.000. The 1A-1 width results compare builds of the same checkpoint. The 1A-1 6-bit arm lost ten marker centers on one malformed dagger-rich reply. [Archived v3 comparison](note-link-v3-mlx-bitwidth.md)

| v2 width | Weight bundle | Peak physical footprint | Median seconds per crop |
|---|---:|---:|---:|
| 4-bit | 2.89 GiB | 4.80 GB | 1.42 |
| 8-bit | 4.77 GiB | 6.82 GB | 1.84 |

A same-parent v2 6-bit build needs the original adapter. The Archive Test and local caches held the two converted builds. The private Drive check through Colab required interactive account consent at mount and downloaded nothing. The temporary CPU session terminated. The 6-bit comparisons in this report therefore apply to 1A-1.

## Reduced contrast on the same crops

The panel consists of the 48 edge crops and 32 anchor controls. The two
middle columns show strict matches on the same 47 annotated edge markers
before and after lowering contrast. False markers include misplaced boxes and
wrong labels as well as markers on otherwise empty crops.

| Checkpoint and width | Original edges | Reduced-contrast edges | Reduced-contrast full panel matched / truth | False markers on full panel | Empty crops with false markers |
|---|---:|---:|---:|---:|---:|
| v2 4-bit | 46/47 | 46/47 | 64/65 | 0 | 0/19 |
| v2 8-bit | 46/47 | 46/47 | 64/65 | 0 | 0/19 |
| 1A-1 4-bit | 44/47 | 44/47 | 62/65 | 1 | 0/19 |
| 1A-1 6-bit | 45/47 | 45/47 | 63/65 | 1 | 0/19 |
| 1A-1 8-bit | 45/47 | 45/47 | 63/65 | 3 | 1/19 |

Each arm retained its original matched-marker count on the edge crops.
The lower contrast exposed two 1A-1 8-bit false markers on one hard-negative
footnote crop. The broader 80-crop panel also gained one false marker for
1A-1 at each of 6 and 8 bits on positive crops. The paired bootstrap interval
for the full-panel F1 change against 1A-1 4-bit was 0.000 to +0.027 for
6-bit and −0.021 to 0.000 for 8-bit.

## Model output retries

The evaluator's experimental `--constrain-marker-json` flag uses the same model,
prompt and image. It constrains generated JSON to an array of marker objects
with four integer coordinates, while preserving the strict parser for labels and
bounds. A retry was scored only where the original reply was malformed JSON.
Neither v2 arm produced an eligible reply. The v2 4-bit rejects were schema
validation failures on negative crops.

| 1A-1 width | Valid retries / malformed replies | Recovered centers | Added false markers |
|---|---:|---:|---:|
| 4-bit | 3/3 | 3/3 | 0 |
| 6-bit | 2/2 | 10/10 | 10 |
| 8-bit | 1/1 | 0 eligible centers | 10 |

The 4-bit retries all came from positive crops. The 6-bit and 8-bit false markers
were two runs of the same hard negative. A separate retrospective replay replaced
only the malformed coordinate separator without changing any digits or labels.
That recovered the same ten true centers and exposed nine wrong markers on the
hard negative at each wider width. These results favor keeping malformed output
as an abstention until the localizer has reliable evidence that the candidate
mark is a note reference. JSON constraints remain available for offline
experiments. The tokenizer and grammar probe passed six synthetic cases,
including bounds and label rejection by the strict parser.

## Measurement card

- **Truth.** The v3 validation set contains 400 image strips with 161 distinct source work keys in the frozen manifest. Codex and Claude independently labeled the strips, which then received a visual review. The tested localizers did not draft the labels. The owner did not review them. The prior Mac comparison verified no work overlap with v2 training or validation on the 268 non-symbol strips. The historical v2 image pack is incomplete, so the 132 symbol crops are diagnostic for v2. [Validation set](note-link-v3-1a1-train.md#measurement-card) · [Prior Mac comparison](note-link-v3-mac-eval.md#measurement-card)
- **Selection.** The original crops use the full frozen manifest (`47b3ea23569e…`). The secondary panel (`91b67f34c17a…`) uses all 48 non-symbol edge crops and 16 positive and 16 hard-negative anchors. Anchor selection used distinct works within each group and ascending SHA-256 of `w52-width-low-contrast-v1:` plus strip ID. The brightness transformation maps each oriented RGB channel value `x` to `102 + floor((3x + 2)/5)`. It preserves source dimensions and marker coordinates. This test isolates contrast loss. Natural wear can also involve blur, clipping and missing ink.
- **Comparison.** The v2 4- and 8-bit builds share adapter `508460cdefb4…`. The 1A-1 4-, 6- and 8-bit builds share adapter `47e7871cea93…`. All use affine quantization with group size 64, the same model revision, greedy decoding, a 512-token cap and pinned 3,136–500,192 pixel bounds. Each width sees identical images within a panel. A correct localization requires the right label and a unique center match within 7 horizontal and 5 vertical PDF points. The JSON constraint controls the generated structure, with the ordinary bounds and label checks still in effect.
- **Noise.** The 4-bit v2 rerun reproduced the projected markers and parse status for all 268 archived non-symbol strips. Intervals use 2,000 paired bootstrap draws grouped by source work key. Each width uses one trained checkpoint per model. The Mac heavy scheduler paused the original-crop run. Per-process memory peaks and median strip latency describe the evaluation process, and elapsed wall time and shared host swap cannot establish an isolated deployment budget.
- **Scope.** These are body-marker localization results. The downstream reader and matcher, click accuracy, and combined app and worker memory need whole-book measurements. The synthetic panel uses the original labels and can test robustness to the chosen contrast reduction. The candidate retry was tested on replies selected for invalid JSON. It needs a fresh evaluation before app integration.

## Reproduction records

The original validation pack is beside the 1A-1 model in
`~/Models/archive-suite/note-link-v3-1a1-localizer-4b/pack/`.
The derived crops and their manifest are in that folder's
`width-and-model-2.0-low-contrast/` subfolder. The per-crop receipts,
aggregate results, test log and scripts are in `receipts/width-and-model-2.0/`
beside the same model. The corresponding model folders in
`/Volumes/Archive Test/Models/archive-suite/` contain checksum-verified
copies of all 82 derived-pack files and 32 receipt and supporting files.
The local inference runs used no paid API.
