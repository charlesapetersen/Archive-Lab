# LightOnOCR comparison for English petitions and Coptic papyri

Queued `l77-n112-lighton-r100-20261222` on the owner's private L4 lane as job
`20261222-152213358-W52.bench-lang-script-expand-f46f01` at priority 3, rank 100.
The pack pairs 20 English Civil War petition pages (L77) with 21 Coptic
papyrus faces (N112). The planner found two remaining first Colab reads in
this reader and rank grouping. L77 already has Apple Vision and Mac PaddleOCR
measurements. N112 adds Coptic handwriting on papyrus to the Colab comparison.

All 41 staged scans and locally held references matched their frozen hashes.
The remote manifest holds scan paths, page IDs, strata and image hashes.
Reference text stays on the Mac. The pack contains 38,995,717 image bytes.
The three pilot pages include one median-length L77 reference and two N112
references, one near the median and one longer. The pinned LightOnOCR-3-4B
revision is `b71010f095dc3735de7ee6b9969bff8f8f50b39a`. The candidate SHA-256
is `0fa67b469d09db4eee2aa9c7f2f5adb2d13d83a2676cf3a51d894c47afa75f4e`.
The selected manifest SHA-256 is
`ab77ee985ca166355319d2504abd47fbdfeddc8789dc9a4568030990d70c170d`.

The 12 Colab batch-planner tests passed. The queue had no matching active job
before submission and the dry run found no eligible packs to consolidate.
The job takes snapshots every ten minutes and limits remote execution to
one hour, or about 2.73 units at the recorded L4 rate plus setup and transfer
time. Staging and submission used zero units and zero paid API calls.

GPU pilots, collection and scoring are pending. Keep the staged private
pack and its matching `ArchiveSuiteRehearsal/W52.bench-lang-script-expand-l77-n112-lighton-r100-20261222`
work directory for the selected manifest and reproduction.
