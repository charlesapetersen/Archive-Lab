# Add West African Arabic manuscript pages to the Qari batch

The 16 frozen N161 pages extend the pending Qari comparison to West African
Arabic handwriting. The replacement batch retains all 69 Arabic and Persian
manuscript pages from N151, N153, N154 and N159. Running them together saves a
separate GPU startup. The pack contains 85 images totaling 417,721,717 bytes
and uses existing Colab compute units. Paid API spend is $0.

Verified every image and reference against the frozen manifest in both
preserved copies. All 85 staged image hashes matched, the 69 previous manifest
rows and the pinned Qari v0.3 2B configuration were unchanged, and three
different strata supplied the pilot pages. The reference text stays local.
The selected frozen manifest SHA-256 is
`c7419fa9d43cbcb4989d48d70eed6850a574c01bcc57f3c4fce73a8b9524dca5`.
All 13 batch planner tests passed.

Agent Manager replaced job ending `eb75b8` with
`20261223-124555849-W52.bench-lang-script-expand-a6426c`.
The replacement pack is `n151-n161-qari-r200-20261223`, at priority 3 and
rank 200 on T4 High-RAM with L4 fallback in the owner's private Colab.
The pilot and scores are pending.

The planner also suggested Qari on N162. Hold that comparison until Qari's
training sources can be checked against the Qaṣr Ibrīm edition and the
Princeton Geniza Project text mirrors. N161 uses manual ALTO references
from Ajami HTR Dataset v2. Models trained on that release or its predecessor
are excluded, and Qari's full training membership is unknown.
[N161 source audit](20261223-W52.bench-expand-strata-africa-n161-arabic-creed-freeze.md) ·
[N162 source audit](20261223-W52.bench-expand-strata-africa-north-sahel-khan-nubia.md)

After import, verify all three pilots and match all 85 terminal replies to
the frozen pages before local scoring. Include capped, empty and failed
replies in the strict results and retain the reference-tier and exposure
caveats. Keep the staged pack and both input copies for collection and replay.
