# Score six more imported Sherlock packs (mc13, mc14, mc26 to mc29)

Scored 1,477 replies across 42 frozen extension strata from the
[imported December 22 Sherlock batch](../W52.sherlock-weekly-vllm-batch.md#2026-12-23-mac-import-and-scoring-handoff).
The offline scorer checked every reply against its frozen image hash. Strict
scores include the 287 capped and 7 errored replies; 33 replies had no text.

| Pack and measurement card | Reader | Strata | Replies | Capped | Errors | No text |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| [mc13-lo-r400-20261219](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc13-lo-r400-20261219-sherlock.md) | LightOnOCR-3 | E12, E22, E28, L16, L37, L49, L50, L53, N12 | 282 | 2 | 0 | 0 |
| [mc14-lo-r400-20261219](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc14-lo-r400-20261219-sherlock.md) | LightOnOCR-3 | N39, N51, N59, N64, N65, N66, N69, N72, N80, N81 | 289 | 24 | 0 | 2 |
| [mc26-lo-r300-20261220](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc26-lo-r300-20261220-sherlock.md) | LightOnOCR-3 | E13, E16, E2, L19, L58, N35 | 239 | 54 | 0 | 20 |
| [mc27-lo-r300-20261220](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc27-lo-r300-20261220-sherlock.md) | LightOnOCR-3 | L27, N23, N29, N31, N9, N92 | 237 | 61 | 0 | 4 |
| [mc28-ov-r300-20261220](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc28-ov-r300-20261220-sherlock.md) | OvisOCR3 | E1, E9, L15, L21, L31, N33 | 235 | 78 | 7 | 7 |
| [mc29-ov-r300-20261220](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc29-ov-r300-20261220-sherlock.md) | OvisOCR3 | L14, L38, N16, N34, N94 | 195 | 68 | 0 | 0 |

Strict mean normalized edit similarity at or above 90%: L27 99.42% (LightOnOCR-3, 40 pages), E28 98.86% (LightOnOCR-3, 40 pages), N72 98.06% (LightOnOCR-3, 39 pages), L14 97.56% (OvisOCR3, 35 pages), N34 97.50% (OvisOCR3, 40 pages), N66 97.45% (LightOnOCR-3, 38 pages), N92 97.33% (LightOnOCR-3, 40 pages), L38 94.45% (OvisOCR3, 40 pages), E22 94.07% (LightOnOCR-3, 24 pages), N39 92.35% (LightOnOCR-3, 40 pages), N80 91.74% (LightOnOCR-3, 28 pages), E1 91.21% (OvisOCR3, 40 pages).

Below 10%: N94 0.24% (OvisOCR3, 40 pages), N16 2.53% (OvisOCR3, 40 pages), N31 3.71% (LightOnOCR-3, 40 pages), N35 4.57% (LightOnOCR-3, 40 pages), L15 8.21% (OvisOCR3, 40 pages), N29 8.76% (LightOnOCR-3, 40 pages).

The two readers share no stratum in these six packs, so this slice compares
neither. The causes of the capped, errored and low results were not inspected.

The OCR ran on Sherlock L40S. This slice scored existing replies locally: no
new model calls, uploads, API spend or Colab units. The scorer ran through
`uv run --with regex --with rapidfuzz --with sacrebleu==2.5.1`. The published
ArchiveOCRBench copy is behind.

Remaining imported packs without a Sherlock card: mc37e, mc39, mc41 to mc45,
mc47 to mc53 (mc52b), mc55 to mc62, mc77, mc81, mc82, mc01c, l73, b156b, b202d,
b51 and b52. mc01d stays a recorded failure. mc37e and mc45 lack a staged
work directory under the bench cache, so the scorer needs `--work-dir`.
