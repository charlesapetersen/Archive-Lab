# First laptop-scale OCR comparison for N108, N111 and L76

Prepared one private local pack, `n108-n111-l76-paddle-r100-20261222`, with 40 frozen pages each of Finnish legal handwriting (N108), Slovenian technical handwriting (N111) and Muisca–Spanish manuscript vocabulary (L76). These were the three first-read gaps that could share the planner's rank-100 PaddleOCR-VL-1.6 T4 Standard batch without repeating the separately staged L73 pack. Each stratum contributes one pilot page from the middle of its reference-length range.

The pack contains 394,826,312 image bytes and uses the pinned model revision `c5630abae1d940eafe0697512a0325494b02ab42`. The selected frozen manifest SHA-256 is `3e95567a92cbf3c6efe0be27e2ccfbaa1c9aea0f7bfad159906fb8c61516ae23`. The candidate configuration SHA-256 is `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14`. All 120 staged scan hashes and 120 locally kept reference hashes matched the frozen manifest. The pack contains no reference text. The baseline and extension manifests were untouched.

The batch planner passed all 12 tests. Five pack tests passed. The unattended fetch guard stopped the sixth, which exercises a fixture fetch. The collection audit found no additional fully returned active, unscored stratum. The recovered Urdu runner was already reconciled in `7e1b38511`.

The pack is in the private Mac `ArchiveSuite-Colab/packs/` folder. Keep the matching `ArchiveSuiteRehearsal/W52.bench-lang-script-expand-<pack>` work directory for its selected manifest. At staging, the Colab lane already had jobs in flight and scan transfer approval was pending. Local staging used zero Colab units and no paid API calls.

## Colab submission, 2026-12-22

Reverified all 120 frozen scan and local reference pairs, the pinned candidate configuration, the staged image inventory and one pilot per stratum. The queue had no overlapping PaddleOCR-VL-1.6 job. Submitted private Colab job `20261222-081529576-W52.bench-lang-script-expand-e60e77` on T4 Standard at priority 3, rank 100. The job uses ten-minute snapshots and a 90-minute remote execution limit. At the recorded T4 Standard rate of 1.32 compute units per hour, 90 minutes of execution would use about 1.98 units, plus setup and transfer time. Submission used $0 in paid APIs.

The queue confirmed receipt and the planner recognized all three in-flight comparisons. After the job runs, collect the pilot summary and saved replies, verify coverage against the frozen manifest and score each complete stratum.
