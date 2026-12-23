# Six Sherlock packs with four matched OCR comparisons

Scored 415 replies across 11 frozen extension strata from the
[imported December 22 Sherlock batch](../W52.sherlock-weekly-vllm-batch.md#2026-12-23-mac-import-and-scoring-handoff).
The six completed packs include four strata read by both LightOnOCR-3
and OvisOCR3. Verified the full frozen page sets, the staged image hashes,
and the imported replies byte for byte against the fetched replies.
All 18 pilots passed. The offline scorer verified the frozen images
and references. It included all 27 replies that hit the output limit
in the strict means. Every reply contained text and the runners
recorded zero page errors.

| Pack and measurement card | Reader | Strata | Replies | Capped | Empty | Strict NES range |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| [b237b-ov-l72-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b237b-ov-l72-20261221-sherlock.md) | OvisOCR3 | L72 | 40 | 0 | 0 | 94.81%–94.81% |
| [mc73-lo-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc73-lo-r400-20261221-sherlock.md) | LightOnOCR-3 | L72, N104 | 63 | 0 | 0 | 98.08%–98.89% |
| [mc90-lo-r400-20261222](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc90-lo-r400-20261222-sherlock.md) | LightOnOCR-3 | L76, L78, L80, L81, N83 | 145 | 8 | 0 | 17.39%–94.87% |
| [mc92-ov-r300-20261222](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc92-ov-r300-20261222-sherlock.md) | OvisOCR3 | L79, L80, L82 | 80 | 2 | 0 | 90.32%–91.19% |
| [mc93-lo-r400-20261222](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc93-lo-r400-20261222-sherlock.md) | LightOnOCR-3 | L79, L82 | 40 | 0 | 0 | 94.58%–96.06% |
| [n109-n105-ovis-r400-20261222](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-n109-n105-ovis-r400-20261222-sherlock.md) | OvisOCR3 | N105, N109 | 47 | 17 | 0 | 1.33%–4.59% |

Mean normalized edit similarity (NES) measures how closely the OCR
text matches the reference. LightOnOCR-3 scored 3.27 to 4.87 percentage
points higher on the four matched draws.

| Frozen stratum | Pages per reader | LightOnOCR-3 strict NES | OvisOCR3 strict NES |
| --- | ---: | ---: | ---: |
| L72 | 40 | 98.08% | 94.81% |
| L79 | 20 | 96.06% | 91.19% |
| L80 | 40 | 94.87% | 90.32% |
| L82 | 20 | 94.58% | 90.50% |

OvisOCR3 scored 4.59% on N105 and 1.33% on N109, with 2 of 22 and
15 of 25 replies hitting the output limit, respectively. LightOnOCR-3
scored 17.39% on N83, with 8 of 23 replies hitting the limit. These
figures describe the frozen draws and run settings in the cards.

The OCR ran on Sherlock L40S. This slice only scored existing replies
locally and used zero API dollars and zero Colab compute units. The
frozen inputs and original replies remain in private storage for
reproduction. Forty-two imported packs still await full scoring in
this batch, including packs with earlier partial scores.
