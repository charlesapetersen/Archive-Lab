# Click-Through Download Triage Summary

Generated: `2026-12-25` by `ArchiveProcessor/scripts/segbench/corpus/triage_clickthroughs.py`.

## Counts by Bucket

| Bucket | Count | Action |
|---|---:|---|
| `already_frozen` | 0 | Synced JSON `status` → `"frozen"` + `frozen_stratum` |
| `ready` | 1 | Immediately extractable (scans + target-script text present) — queue for regional freeze workers |
| `needs_pair` | 6 | Missing either ≥10 photographic plates/scans OR clean Unicode target-script text (check legacy font / pair edition) |
| `drop` | 2 | Unsuitable (<10-page floor, empty/corrupt, or transliteration-only without plates) |
| **Total triaged** | **9** | |

## Already Frozen (Status Synced) (0)

_None._

## Ready for Immediate Extraction (1)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `t4-brill-jazzar-library-register` | Arabic & Ottoman Turkish (Arab, 18c manuscript inventory register/catalogue) | tier4:tables-ledgers (Tier 4 / 18c Ottoman-Arabic library inventory register) | Scans/plates and target-script text present: 1 files (73.3 MB), 642 PDF pp. (106 pp. w/ 155 imgs), 0 img files, 1,618,107 text chars [Latin 90% (1,266,727), Arabic 9% (128,108), Modifier 1% (7,250)]. |

## Needs Pair (Scans-Only, Text-Only, or Legacy Font) (6)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `africa-isixit-isigidimi-sama-xosa` | isiXhosa (Latin) | new (Southern Africa / 1870s isiXhosa Lovedale newspaper print) | Scan-only or minimal text layer (0 target chars); needs paired digital transcript: 41 files (21.3 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 40 img files, 0 text chars [none]. |
| `oceania-kusaiean-lee-1976` | Kosraean (Latin) with English definitions | unassigned | Text layer is machine OCR; needs a human-checked reference text: 1 files (20.7 MB), 340 PDF pp. (80 pp. w/ 240 imgs), 0 img files, 781,603 text chars [Latin 100% (689,839)]. |
| `syc-ibn-akfani-garshuni-2026` | Garshuni / Syriac (Syrc) | syc-hw-garshuni-archival (Tier 1.b) | Has target-script text (14,861 chars) but <10 photographic plate/scan pages (3 PDF img pp., 0 img files); needs paired scans: 1 files (2.4 MB), 305 PDF pp. (3 pp. w/ 6 imgs), 0 img files, 439,086 text chars [Latin 60% (225,508), Arabic 23% (84,775), Hebrew 11% (42,898)]. |
| `syriac-hatch-dated-mss-1946` | Syriac (Estrangela, Serto / West Syriac, East Syriac / Nestorian, Melkite) | unassigned | Has >=10 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (631.2 MB), 500 PDF pp. (500 pp. w/ 1363 imgs), 0 img files, 368,106 text chars [Latin 97% (299,906), Halfwidth 2% (4,759), Fullwidth 1% (3,732)]. |
| `tenek-quiros-1711-hurch` | Tének (Huastec) / Spanish (Latin) | unassigned | Text layer is machine OCR; needs a human-checked reference text: 1 files (33.9 MB), 254 PDF pp. (252 pp. w/ 252 imgs), 0 img files, 235,319 text chars [Latin 100% (204,747)]. |
| `tr-afetinan-medeni-bilgiler-1969` | Turkish (Latin, post-1928 Republican handwriting) | tr-hw-republican-latn | Facsimile plates ready (~190 pp., native 150 ppi 785x1183 px, MİLLET 12p inspected clean), but embedded text layer is noisy Adobe Acrobat Pro DC 19 Paper Capture OCR (~6-8% CER) and TTK printed text is lightly edited/normalized vs handwritten drafts; needs clean external human diplomatic transcription before freezing. |

## Drop Candidates (<10 Pages or Unsuitable) (2)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `he-ivrit-ai-handwriting-benchmark` | Hebrew (Hebr, modern/20c cursive) | he-hw-ashkenazi-19c-20c (Tier 1.a, retired) | Below 10-page floor (max capacity 0): 11 files (23.3 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 0 img files, 6,372 text chars [Latin 100% (5,095)]. |
| `ta-desideri-tamil-papers-muse` | Tamil (Taml — historical paper manuscript) | ta-hw-paper-19c-20c (Tier 1.b, exhausted 3/3) | Transliteration-only and <10 plate pages: 1 files (2.0 MB), 21 PDF pp. (7 pp. w/ 9 imgs), 0 img files, 35,305 text chars [Latin 100% (31,408)]. |
