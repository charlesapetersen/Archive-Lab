# Score the resumed OvisOCR3 comparison across four strata

Pack `mc02-ov-r100-20261219` resumed with 89 of 152 page records saved. Job `20261221-212244063-W52.bench-lang-script-expand-60ce82` completed on Colab T4 High-RAM. The launcher recovered the full pack after a connection loss and recorded all three pilot pages as passed. The account balance fell by 0.72 compute units during the resume while other jobs were active. Offline scoring incurred no API spend.

| Stratum | Material | Pages | Output limit | Errors |
| --- | --- | ---: | ---: | ---: |
| L42 | Dutch Caribbean archival manuscripts | 32 | 21 | 9 |
| N73 | Byzantine Greek anthology manuscripts | 40 | 40 | 0 |
| N79 | Ukrainian historical memoir in print | 40 | 0 | 0 |
| N81 | Sinai Arabic hagiography manuscripts | 40 | 1 | 0 |

The [measurement card](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc02-ov-r100-20261219.md) gives the full-page averages, including capped replies and errors. Keep the staged pack, its frozen inputs and fetched OCR records for reproducing the comparison. The standing item remains open for the queued jobs and the four earlier packs awaiting Colab submission approval.
