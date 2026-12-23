# Add N161 to the waiting PaddleOCR first reads

Add the 16 West African Arabic manuscript pages in N161 to the waiting 75-page
PaddleOCR-VL-1.6 batch for L129, L130 and N162. The 91 pages share one GPU setup
and the same pinned model. This comparison gives N161 a general-purpose OCR
score alongside its queued Qari specialist read. Use T4 Standard with L4
fallback, priority 3 and rank 100. The run uses existing Colab compute units.
Paid API spend is zero.

Verified all 91 frozen image hashes and 91 reference hashes in each preserved
copy. Only the scans and execution files are staged for private Colab. The
references remain local for scoring. The runner takes three pilot pages. Keep
the existing pilots from the older Russian print and the Arabic correspondence
(L130 and N162) and add one N161 manuscript page. L129 remains in the full
run and has no dedicated pilot in this combined pack.

After import, verify all three pilots and match all 91 terminal replies to
the frozen page identities. Score locally with capped, empty and failed
replies included in the strict result. Keep the staged pack and frozen subset
manifest for collection.

Agent Manager queued `20261223-125817296-W52.bench-lang-script-expand-5e382f`
as `l129-l130-n161-n162-paddle-r100-20261223`. It atomically replaced waiting
job `20261223-125433587-W52.bench-lang-script-expand-62af0d`. The staged
72,010,036 image bytes match the frozen manifest. The original 75 rows,
candidate configuration and two retained pilots match the preceding pack.
The frozen subset SHA-256 is
`3e0dacde92b66bc06347afcd51942229e8afed6394bf98bd5936a486e68ab981`.
All 15 batch planner tests passed. Pilots and scores are pending.
