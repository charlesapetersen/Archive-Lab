# OvisOCR3 comparison across seven frozen extension strata

Staged `l75-l77-n107-n108-n110-n111-n112-ovis-r300-20261222` in the private local Colab staging area. The batch planner grouped seven rank-300 OvisOCR3 gaps into one T4 High-RAM pack, so the seven comparisons can share a single model load.

| Stratum | Material | Pages |
| --- | --- | ---: |
| L75 | Early modern Dutch correspondence | 20 |
| L77 | English Civil War petitions | 20 |
| N107 | Irish–English letterpress periodical | 20 |
| N108 | Finnish legal handwriting | 40 |
| N110 | Nepali documentary handwriting | 21 |
| N111 | Slovenian beekeeping manuscript | 40 |
| N112 | Coptic documentary papyri | 21 |

The pack holds 182 scans (371,882,546 image bytes). All staged scans and all locally held references matched the frozen hashes. The remote manifest matched the frozen population exactly and contained zero reference files. The 12 batch-planner tests passed. The selected frozen manifest SHA-256 is `04569f3f13cd619d7df6dc90fdddfb5bdd8eb6748f2efa1f39057db1425f6863`. The candidate configuration SHA-256 is `f770d3da5f12c98d8fe143f5cb69f7afb7fadac1b135f72e141b89e0c0dc3ceb`, using OvisOCR3 revision `5b252386ba615bd464a5a26597560eaba87dae5c` with the existing T4 settings. The three pilots are near-median reference lengths for Dutch correspondence, Nepali handwriting and Coptic papyrus. The remote manifest carries page IDs, scan paths, strata and image hashes. Reference text stays local.

The saved-results audit found no newly complete active stratum–reader pair. The only uncovered complete draw was N70, which had been withdrawn from the benchmark. The consolidation dry run found no eligible queued packs. The live lane had one running and 51 queued jobs for this item, with higher-priority work running on T4. Staging used zero Colab units and incurred no API spend.

Keep the staged pack and the matching `ArchiveSuiteRehearsal/W52.bench-lang-script-expand-l75-l77-n107-n108-n110-n111-n112-ovis-r300-20261222` directory. Before submission, recheck the live planner for overlapping OvisOCR3 coverage. Use priority 3, rank 300, T4 High-RAM, ten-minute snapshots and a bounded 60-minute remote slice (roughly 2.17 compute units at the recorded hourly rate, plus setup and transfer time). Resume from saved replies if the slice ends before all pages finish. Submission, GPU pilots and scoring are pending.
