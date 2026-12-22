# Restage the Urdu, Ethiopic and Japanese specialist comparisons

The December 20 Urdu Nastaliq, Surya and Honkoku jobs stopped at `KeyError: 'page_id'`. Their runners expected a field that the packer represents as `id`. The PEFT runner on main already had the correction from the Tibetan specialist work (`26f586b6d`). The Surya and Honkoku runners received their corrections in `5d0c5de5d`. Fresh pack names keep the failed snapshots available for inspection.

| Local pack | Reader | Strata | Pages | Scan bytes |
| --- | --- | --- | ---: | ---: |
| `b205b-urdu-n10-20261221` | Urdu Nastaliq Qwen3-VL-2B LoRA | N10 | 40 | 33,199,171 |
| `b206b-surya-ethi-20261221` | Surya Fidel/HHD Ethiopic | N14, N67, N41 | 100 | 140,947,314 |
| `b208b-honkoku-20261221` | Honkoku OCR | E13, E18, N7 | 103 | 64,582,711 |

All 243 staged image hashes matched the frozen selection, and the preflight verified the corresponding local reference hashes. For each pack, the candidate configuration, remote manifest and three pilot pages were byte-identical to the prior pack. Each staged runner matched the corrected checkout. All 26 extension-runner tests and all 12 batch-planner tests passed. The packs contain images and runner metadata. Reference transcriptions stay on the Mac.

Keep these packs in the local `ArchiveSuite-Colab/packs/` folder and their matching `ArchiveSuiteRehearsal/W52.bench-lang-script-expand-<pack>` work directories for the pilots and subsequent scoring. Submission to the private Colab runtime and all three GPU pilots remain pending. Check the live queue for duplicate runs before submission. Each pack reuses the original L4 priority-3/rank-200 route. Plan for roughly 15–60 minutes per pack, or 2.05–8.19 compute units total at 2.73 CU/hour, subject to the scheduler's reserve. This staging pass used zero compute units and incurred no API spend. The public895 baseline remains frozen.
