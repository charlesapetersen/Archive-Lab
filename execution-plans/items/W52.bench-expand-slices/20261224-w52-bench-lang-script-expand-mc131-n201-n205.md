# PaddleOCR-VL-1.6 snapshot scores for N201 and N205

The first saved snapshot from Colab job `28cea4` contained terminal replies for every frozen page in N201 and N205. The offline scorer matched the two complete strata against the pinned manifest and checked the SHA-256 fingerprints of the source images and references. Both strata use independently verified human references.

| Stratum | Pages | Token-cap replies | Strict NES | Word F1 |
| --- | ---: | ---: | ---: | ---: |
| N201 | 35 | 3 | 42.34% | 11.11% |
| N205 | 30 | 1 | 85.92% | 63.43% |

All 65 pages returned text. The strict score includes the four capped replies. On replies below the cap, NES was 45.89% for N201 and 88.42% for N205. The score used the saved outputs and incurred $0 in new spend.
[Measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc131-paddle-r100-auto-20261224-n201-n205.md).

The mc131 manifest has 168 pages. After job `28cea4` finishes, score the other six strata (L147, N202, N203, N204, N206 and N207, 103 pages). The upkeep log confirms automatic submission of this pack. The queue check found no packs ready to submit or consolidate.

The completed N10 Urdu specialist retry `154456` ended at the three-page pilot with zero successful replies. Its T4 ran out of GPU memory even with the 2,048 px input limit. A further pilot needs a different memory configuration. The previous attempt and the retry have no full-draw score.

The on-disk Colab results and the staged manifest remain available for the next scoring pass. The temporary local scoring subset was deleted after scoring.
