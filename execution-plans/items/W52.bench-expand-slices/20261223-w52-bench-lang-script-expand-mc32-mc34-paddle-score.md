# Score the remaining PaddleOCR strata in mc32–mc34

Scored 440 saved replies from three completed Google Colab T4 runs of PaddleOCR-VL-1.6. The offline scorer verified the staged manifest against the frozen manifest, checked input and reference hashes and matched each reply to its image hash. The scores include 206 capped replies, 0 errors and 0 empty replies.

| Measurement card | Colab job suffix | Strata | Pages | Capped |
| --- | --- | --- | ---: | ---: |
| [mc32](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc32-paddle-r400-20261220-remaining.md) | `23ad8d` | E7, E9, L13 | 103 | 34 |
| [mc33](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc33-paddle-r400-20261220-remaining.md) | `55137f` | E16, L10, N33 | 120 | 69 |
| [mc34](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc34-paddle-r400-20261220-remaining.md) | `4f27e0` | L16, L38, N23, N29, N67, N94 | 217 | 103 |

Strict normalized edit similarity ranges from 0.19% on N94 to 96.32% on L10.

The existing cards cover the other seven strata in these packs. These new cards complete the scoring for all three packs. This slice used existing replies and had zero API spend. No queued Colab jobs were eligible for consolidation.
