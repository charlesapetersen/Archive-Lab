# Prepare the first Colab reads for Latvian blackletter and Irish periodical print

The batch planner prioritized first local-scale reads for N106, a 40-page Latvian blackletter set from a Riga agricultural pamphlet printed in 1800, and N107, a 20-page bilingual Irish and English letterpress set from the Dublin *Gaelic Journal*. N107 uses a separate PaddleOCR pack because the planner’s other PaddleOCR target, L73, already has a verified local pack awaiting submission. The two readers have pinned revisions. Each pack has three pilot pages selected across the range of reference lengths.

| Local pack | Extension set | Pages | Reader | Proposed slot |
| --- | --- | ---: | --- | --- |
| `n106-lighton-r100-20261221` | N106 | 40 | LightOnOCR-3-4B | L4, priority 3, rank 100 |
| `n107-paddle-r100-20261221` | N107 | 20 | PaddleOCR-VL-1.6 | T4 Standard, priority 3, rank 100 |

| Extension set | Frozen selection SHA-256 | Candidate configuration SHA-256 |
| --- | --- | --- |
| N106 | `3743358b3580cc87950d5152e471f6439aaef945a53d270be164a0ce2b24230b` | `0fa67b469d09db4eee2aa9c7f2f5adb2d13d83a2676cf3a51d894c47afa75f4e` |
| N107 | `2959de4399d9220f5492a491d34150b88b169b81052c1326faa7f9935ebc515c` | `fb0e9c8f2154730af49ca777303fbd6a456445b9146e43c34f15956d4088cd14` |

All 60 staged scans matched their frozen hashes. The local reference files also matched all 60 frozen reference hashes, and inspection confirmed that the staged packs contain no references. N106 contains 11,923,112 image bytes and N107 contains 18,990,401. The 12 batch-planner tests passed. The 895-page baseline manifest is unchanged. This local staging pass used no Colab compute units or paid API calls.

Both packs are in the private Mac `ArchiveSuite-Colab/packs/` folder, with their selected manifests in the matching `ArchiveSuiteRehearsal/W52.bench-lang-script-expand-<pack>` work directories. The Colab lane was already running queued work. Before submission, recheck the live planner for duplicates and resolve the earlier automatic approval requirement for archival scan transfer to personal Colab. GPU pilots and scores are pending.
