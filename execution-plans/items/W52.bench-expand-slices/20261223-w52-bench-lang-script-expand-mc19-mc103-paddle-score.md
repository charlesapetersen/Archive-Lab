# Score four more PaddleOCR batches

Scored 450 replies across 15 frozen strata from four completed Colab T4 jobs
with PaddleOCR-VL-1.6 (revision `c5630abae1d940eafe0697512a0325494b02ab42`).
The offline scorer matched every reply to its frozen image hash. The strict
scores include 88 capped replies; none were empty or errored. No new model
calls, uploads or API spend.

| Measurement card | Job suffix | Strata | Pages | Capped |
| --- | --- | --- | ---: | ---: |
| [L129–N162](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l129-l130-n161-n162-paddle-r100-20261223.md) | `5e382f` | L129, L130, N161, N162 | 91 | 8 |
| [mc38, N97 and N99](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc38-paddle-r300-20261220-n97-n99.md) | `c17768` | N97, N99 | 80 | 25 |
| [mc103](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc103-paddle-r300-20261223.md) | `a1ad8f` | L81, N100, N104, N113 | 117 | 9 |
| [mc19](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc19-paddle-n86-n88-l55-l56-20261219.md) | `637bc8` | L55, L56, N86, N87, N88 | 162 | 46 |

The mc38 card covers only the two strata not already scored (L63 and L65 have
their own card). Its recorded load and wall times are for the whole 160-page pack.

Mean normalized edit similarity runs from 0.94% to 98.55%. N104, L55 and N88
are near 98%. N97 and N99 (Greek documentary texts) score under 5% and their
replies are almost all Latin letters. N86 (Armenian print) scores 4.51%, with
38 of 40 replies capped and no Armenian among the common output scripts.

The ArchiveOCRBench build and its 116 tests passed. The published copy is
behind until an interactive session republishes it.
