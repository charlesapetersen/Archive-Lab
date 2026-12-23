# Two Sherlock packs with three matched OCR comparisons

Scored 343 replies across eight frozen extension strata from the
[imported December 22 Sherlock batch](../W52.sherlock-weekly-vllm-batch.md#2026-12-23-mac-import-and-scoring-handoff).
The packs cover the full frozen draws and match the staged image hashes; the
imported replies are byte-identical to the fetched ones. All six pilots passed.
Strict scores include capped and errored replies.

| Pack and measurement card | Reader | Strata | Replies | Capped | Errors | Empty |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| [mc70-ov-r300-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc70-ov-r300-20261221-sherlock.md) | OvisOCR3 | L19, L69, L70, L71, N102, N103 | 176 | 80 | 16 | 16 |
| [mc71-lo-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc71-lo-r400-20261221-sherlock.md) | LightOnOCR-3 | L70, L71, N37, N45, N103 | 167 | 98 | 0 | 0 |

## Matched draws

Strict mean normalized edit similarity (NES) on the same frozen pages. The
intervals are each reader's own; paired intervals were not computed.

| Stratum | Pages | OvisOCR3 | LightOnOCR-3 | PaddleOCR-VL-1.6 (earlier Colab run) |
| --- | ---: | ---: | ---: | ---: |
| L70 | 24 | 99.34% | 98.84% | [99.22%](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b224d-paddle-l70-20261221.md) |
| L71 | 33 | 6.82% | 23.97% | [35.05%](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc72-paddle-r100-20261221-l71.md) |
| N103 | 30 | 5.62% | 12.62% | not scored |

L70 is effectively a tie. No reader is usable on L71 or N103 at these
settings. Neither OCR reader of this batch leads on every matched draw.

## Reading the low and missing figures

- N37 (Balinese script): all 40 LightOnOCR-3 replies finished normally at
  about 100 characters. The samples checked hold only the Latin-script header
  and folio numbers, so the 0.24% is the model skipping the Balinese text.
- N45: all 40 replies hit the output limit. N103: all 30 LightOnOCR-3 replies
  did. A card's "Non-cap NES 0.00%" there means there were no uncapped pages,
  not that uncapped pages scored zero.
- The 16 OvisOCR3 errors are blank replies with an empty error message (eight
  on L71, six on N103). The L71 pages inspected are about 5,700 by 4,000
  pixels; an earlier rerun ledger traced the same symptom to prompts over the
  16,384-token context. That cause was not rechecked for this pack.
  `W52.ovis-max-pixels-probe` covers the image limit.

The OCR ran on Sherlock L40S. This slice scored existing replies locally: no
new model calls, uploads, API spend or Colab units. Private inputs and replies
are kept for reproduction.
