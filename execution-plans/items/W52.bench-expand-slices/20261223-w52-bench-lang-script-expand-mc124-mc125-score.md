# Score the mc124 and mc125 PaddleOCR batches

Both Colab T4 Standard jobs completed and imported their results locally.
The batches shared a warm runtime and used PaddleOCR-VL-1.6 revision
`c5630abae1d940eafe0697512a0325494b02ab42`.

| Pack | Agent Manager job suffix | Pages | Strata | Capped | Empty | Runner errors | Elapsed |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| mc124 | `36d410` | 156 | 8 | 33 | 10 | 0 | 28 min |
| mc125 | `5b6033` | 123 | 8 | 8 | 4 | 0 | 10 min |

Matched the staged and returned manifests by page ID, stratum and image
hash. All three pilots passed in each pack. Each terminal reply matched
its frozen page, and every selected stratum had its full frozen page set.
The manager observed account-balance decreases of 0.51 and 0.22 Colab
compute units while two jobs were active. It could not attribute those
decreases to individual jobs. Offline scoring cost $0.

The canonical offline scorer verified the local image and transcription
hashes and included all 279 pages in the strict means. Mean normalized
edit similarity, which measures how closely OCR text matches the
reference, ranged from 0.00% to 98.08%. N150 reached 98.08% on 23 pages.
N152 returned empty text on all 10 pages. On N147, 31 of 40 replies hit
the output limit and the strict score was 3.35%. On N155, four replies
were empty and three hit the limit, with a strict score of 1.00%.
The cards give per-stratum scores, intervals and reference quality.
[mc124 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc124-paddle-r100-20261223.md) ·
[mc125 measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc125-paddle-r100-20261223.md).

Keep the frozen inputs and imported replies in private storage for
reproduction. This slice used the completed Colab results and needed no
new uploads or inference. Continue with the remaining imported results,
including the three verified Sherlock rerun packs.
