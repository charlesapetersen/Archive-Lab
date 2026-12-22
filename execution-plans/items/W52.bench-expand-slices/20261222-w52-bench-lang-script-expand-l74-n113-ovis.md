# First OvisOCR3 comparison for L74 and N113

Staged `l74-n113-ovis-r100-20261222` for the 40-page L74 Papiamentu–Dutch print draw and the 34-page N113 Reykjavík Evening Society minutes from 1861–1862. One priority-3, rank-100 T4 High-RAM job shares the model load across both first-read gaps. The combined pack reuses the pinned candidate configuration of the previously staged L74-only pack. Keep that older pack as evidence of its preflight and use the combined pack for queueing.

The 74 staged scan hashes and 74 local image/reference pairs match the frozen manifest. The pack contains 5,864,491 image bytes, three distinct pilots spanning both strata, and zero reference text files. N113 is evaluated on the 505-pixel-wide edition scans using human-edited Tier 2 references. The [N113 freeze record](20261222-W52.bench-expand-strata-europe-diaspora-icelandic-minutes.md) documents the source and its private handling.

- Frozen selection SHA-256 `3053be27deb3a49f09c0a96d241e23c0c8c22df8fd97e1b777f2022bc0063b1a`
- Candidate configuration SHA-256 `f770d3da5f12c98d8fe143f5cb69f7afb7fadac1b135f72e141b89e0c0dc3ceb`
- OvisOCR3 revision `5b252386ba615bd464a5a26597560eaba87dae5c`

The size estimate is 15–45 minutes including model setup, or about 0.54–1.63 Colab units at the recorded T4 High-RAM rate. The remote slice has a 60-minute ceiling and ten-minute snapshots. Staging and preflight consumed zero Colab units and cost $0 in API fees. Keep the private local pack and its matching `ArchiveSuiteRehearsal/W52.bench-lang-script-expand-l74-n113-ovis-r100-20261222` directory for scoring.

Automatic approval review rejected submission because it required explicit authorization in chat for these 74 scans and the private personal Google Colab destination. No job was created. Once authorized, recheck the live batch plan for overlapping work, submit the verified pack, then collect the pilots and score the saved replies. All 12 batch-planner tests passed.
