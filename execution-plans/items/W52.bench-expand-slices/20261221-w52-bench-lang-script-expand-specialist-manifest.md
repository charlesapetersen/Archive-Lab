# Ethiopic and Japanese specialist pack repair

The saved Colab status for `b206-spec-surya-ethi-20261220` (N14, N67, N41) and `b208-honkoku-r200-20261220` (E13, E18, N7) shows both jobs stopped at a missing `page_id` field. The packer writes a stable scan identifier in `id` and an image fingerprint in `sha256`. Both readers now accept those fields and retain support for packs with the older fields. Honkoku writes the score-ready result layout, including the scan fingerprint and page timing. Cached pilot responses count toward the same threshold as fresh responses.

Synthetic runs exercised each runner's pilot and full run with the fields the packer emits. They verified output identity and successful resume, scan fingerprint mismatch rejection, and the Honkoku pilot gate with cached blank responses. No scans or reference text were transferred. Colab use and API spend were both zero for this checkpoint.

The old staged packs embed the earlier scripts. After submission is available, build new packs with the corrected runners, retain the pinned candidates and frozen inputs, and check each three-page pilot before scoring. No OCR measurement was added in this slice.
