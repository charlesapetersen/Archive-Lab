# Score the last imported Sherlock packs

Scored 5,103 replies from 31 packs of the
[imported December 22 Sherlock batch](../W52.sherlock-weekly-vllm-batch.md#2026-12-23-mac-import-and-scoring-handoff),
covering 123 extension strata. The offline scorer checked every reply against its frozen image
and reference hashes. Strict scores include 1,171 capped and 36 errored replies; 308 replies had
no text. Every pack the previous slice listed as lacking a card now has one. `mc01d` stays a
recorded failure.

| Pack and measurement card | Reader | Strata | Replies | Capped | Errors | No text |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| [b156b-lo-n83-20261219](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b156b-lo-n83-20261219-sherlock.md) | LightOnOCR-3 | N83 | 23 | 9 | 0 | 0 |
| [b202d-ov-l59-20261220](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b202d-ov-l59-20261220-sherlock.md) | OvisOCR3 | L59 | 40 | 5 | 0 | 0 |
| [b51-ov-n55-n59-n65-20261219](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b51-ov-n55-n59-n65-20261219-sherlock.md) | OvisOCR3 | N55, N59, N65 | 64 | 24 | 0 | 0 |
| [b52-ov-e13-l16-l41-20261219](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-b52-ov-e13-l16-l41-20261219-sherlock.md) | OvisOCR3 | E13, L16, L41 | 120 | 28 | 0 | 0 |
| [l73-n106-n108-n111-n113-lighton-r400-20261222](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-l73-n106-n108-n111-n113-lighton-r400-20261222-sherlock.md) | LightOnOCR-3 | L73, N106, N108, N111, N113 | 188 | 42 | 0 | 0 |
| [mc01c-lo-n63-n77-n78-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc01c-lo-n63-n77-n78-20261221-sherlock.md) | LightOnOCR-3 | N63, N77, N78 | 88 | 66 | 0 | 0 |
| [mc37e-ov-l65-n99-rp105-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc37e-ov-l65-n99-rp105-20261221-sherlock.md) | OvisOCR3 | L65, N99 | 80 | 19 | 8 | 8 |
| [mc39-lo-r300-20261220](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc39-lo-r300-20261220-sherlock.md) | LightOnOCR-3 | L62, L64, N96, N98 | 126 | 6 | 0 | 19 |
| [mc41-lo-r100-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc41-lo-r100-20261221-sherlock.md) | LightOnOCR-3 | N100, N30, N33, N94, N95 | 183 | 40 | 0 | 34 |
| [mc42-lo-r300-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc42-lo-r300-20261221-sherlock.md) | LightOnOCR-3 | L59, L60, L61, N90 | 122 | 42 | 0 | 31 |
| [mc43-lo-r300-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc43-lo-r300-20261221-sherlock.md) | LightOnOCR-3 | L66, N101, N52, N61 | 122 | 21 | 0 | 11 |
| [mc44-ov-r300-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc44-ov-r300-20261221-sherlock.md) | OvisOCR3 | L17, N45, N58, N62, N89 | 200 | 64 | 0 | 0 |
| [mc45-ov-r300-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc45-ov-r300-r400-20261221-sherlock.md) | OvisOCR3 | E20, E23, E24, L23, L67 | 179 | 34 | 1 | 1 |
| [mc47-ov-r300-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc47-ov-r300-r400-20261221-sherlock.md) | OvisOCR3 | L36, L53, L64, L68, N35, N49 | 199 | 47 | 0 | 0 |
| [mc48-lo-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc48-lo-r400-20261221-sherlock.md) | LightOnOCR-3 | E1, E15, E18, E19, E21, E25 | 210 | 5 | 0 | 0 |
| [mc49-ov-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc49-ov-r400-20261221-sherlock.md) | OvisOCR3 | N44, N57, N63, N64, N69, N7, N8, N95 | 212 | 75 | 5 | 5 |
| [mc50-lo-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc50-lo-r400-20261221-sherlock.md) | LightOnOCR-3 | E26, E5, L12, L21, L31, L42 | 219 | 59 | 0 | 0 |
| [mc51-lo-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc51-lo-r400-20261221-sherlock.md) | LightOnOCR-3 | L43, L45, L46, L65, L67 | 200 | 8 | 0 | 0 |
| [mc52b-lo-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc52b-lo-r400-20261221-sherlock.md) | LightOnOCR-3 | L68, N40, N53, N55, N58, N62 | 195 | 86 | 0 | 0 |
| [mc53-lo-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc53-lo-r400-20261221-sherlock.md) | LightOnOCR-3 | E17, L39, L40, N73, N93 | 182 | 41 | 0 | 8 |
| [mc55-lo-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc55-lo-r400-20261221-sherlock.md) | LightOnOCR-3 | L54, N10, N14, N97, N99 | 200 | 59 | 0 | 30 |
| [mc56-lo-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc56-lo-r400-20261221-sherlock.md) | LightOnOCR-3 | L17, N15, N16, N24, N85 | 190 | 52 | 0 | 84 |
| [mc57-ov-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc57-ov-r400-20261221-sherlock.md) | OvisOCR3 | N26, N41, N52, N54, N60, N61 | 202 | 66 | 3 | 3 |
| [mc58-lo-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc58-lo-r400-20261221-sherlock.md) | LightOnOCR-3 | L69, N25, N32, N34, N74, N82 | 205 | 44 | 0 | 26 |
| [mc59-ov-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc59-ov-r400-20261221-sherlock.md) | OvisOCR3 | N100, N22, N30, N31, N67, N9 | 220 | 82 | 0 | 0 |
| [mc60-ov-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc60-ov-r400-20261221-sherlock.md) | OvisOCR3 | L34, N56, N91, N92, N98 | 194 | 28 | 9 | 9 |
| [mc61-lo-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc61-lo-r400-20261221-sherlock.md) | LightOnOCR-3 | L14, L20, L41, L44, L47, L63, N102 | 204 | 0 | 0 | 0 |
| [mc62-ov-r400-20261221](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc62-ov-r400-20261221-sherlock.md) | OvisOCR3 | L35, L52, L60, L61, L62, N42, N71 | 191 | 25 | 0 | 0 |
| [mc77-lo-r300-20261222](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc77-lo-r300-20261222-sherlock.md) | LightOnOCR-3 | L66, L74, N101, N105, N109, N52, N61 | 209 | 23 | 0 | 18 |
| [mc81-lo-r300-20261222](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc81-lo-r300-20261222-sherlock.md) | LightOnOCR-3 | N114, N68, N75, N76, N79 | 160 | 40 | 0 | 11 |
| [mc82-ov-r300-20261222](../../../ArchiveProcessor/segbench-results/bench-corpus/ext-mc82-ov-r300-20261222-sherlock.md) | OvisOCR3 | L59, L73, L76, L78, N106 | 176 | 31 | 10 | 10 |

Read low OvisOCR3 scores with care. The harness sets no image-size limit for this reader, so large
pages can fill the context and cap or error. L59 shows the size of it: 4.47% in
`mc82` (16,384 context, 30 capped, 10 errors) against 85.59% on the same 40 pages in
`b202d` (32,768 context). The public map keeps the run with more answered pages.
On L17, OvisOCR3 now ranks as the best local reader at 24.83% with all 40 pages capped.
The controlled test is already queued as `W52.ovis-max-pixels-probe`. The causes of other low results were not inspected.

The packs for mc37e and mc45 had no staged work directory, so the scorer read a temporary copy of
the matching frozen manifest rows. The OCR ran on Sherlock L40S. This slice scored existing replies
locally: no new model calls, uploads, API spend or Colab units. The scorer ran through
`uv run --with regex --with rapidfuzz --with sacrebleu==2.5.1` under the shared heavy lock.
The published ArchiveOCRBench copy is behind.
