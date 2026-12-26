# Click-Through Download Triage Summary

Generated: `2026-12-25` by `ArchiveProcessor/scripts/segbench/corpus/triage_clickthroughs.py`.

## Counts by Bucket

| Bucket | Count | Action |
|---|---:|---|
| `already_frozen` | 3 | Synced JSON `status` → `"frozen"` + `frozen_stratum` |
| `ready` | 12 | Immediately extractable (scans + target-script text present) — queue for regional freeze workers |
| `needs_pair` | 12 | Missing either ≥10 photographic plates/scans OR clean Unicode target-script text (check legacy font / pair edition) |
| `drop` | 7 | Unsuitable (<10-page floor, empty/corrupt, or transliteration-only without plates) |
| **Total triaged** | **34** | |

## Already Frozen (Status Synced) (3)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `el-zenodo-17909605-cod-dresden-a151` | — | N103 | Already frozen as N103 (30 pp. in manifest); manifest N103 (divergent-tibetan-newspapers-1951-1965) matches tokens [ground, truth, zenodo]. |
| `he-zenodo-3569694-pinkas-dataset` | — | N55 | Already frozen as N55 (22 pp. in manifest); manifest N55 shares exact URL (zenodo.org/records/3569694). |
| `yi-zenodo-11179901-yidtaknl` | — | E11 | Already frozen as E11 (40 pp. in manifest); manifest E11 (yidtaknl-amsterdam-1737) matches tokens [amsterdam, community, regulations, yidtaknl]. |

## Ready for Immediate Extraction (12)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `cat3-brill-erpenius-library-inventory` | Arabic, Hebrew, Greek & Latin (Arab+Hebr+Grek+Latn, 17c library inventory) | tier4:tables-ledgers (Cat 3 + Multi-script Inventory) | Scans/plates and target-script text present: 1 files (40.6 MB), 284 PDF pp. (54 pp. w/ 55 imgs), 0 img files, 400,769 text chars [Latin 95% (338,504), Arabic 4% (15,601), Modifier 0% (670)]. |
| `cat3-brill-sixty-five-papyri` | Greek & Coptic (Grek+Copt, documentary papyri & accounts) | tier4:tables-ledgers (Cat 3 + Cat 5 Greek/Coptic Papyri) | Scans/plates and target-script text present: 1 files (9.4 MB), 432 PDF pp. (77 pp. w/ 88 imgs), 0 img files, 823,715 text chars [Latin 97% (625,330), Greek 3% (17,506), Coptic 0% (930)]. |
| `cat3-htr-united-lectaurep-repertoires` | French (Latn, 19c-20c Parisian notary tabular repertoires) | tier4:tables-ledgers (Cat 3 Tabular Notary Repertoires) | Scans/plates and target-script text present: 670 files (803.3 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 225 img files, 536,552 text chars [Latin 100% (442,071)]. |
| `cat7-brill-literary-sinitic-glosses` | Classical Chinese / Japanese / Korean (Hani, kundoku/kugyol glosses) | tier4:complex-layout-marginalia (Cat 7 East Asian Glosses) | Scans/plates and target-script text present: 1 files (32.9 MB), 290 PDF pp. (32 pp. w/ 35 imgs), 0 img files, 536,219 text chars [Latin 97% (476,709), Han 3% (12,748), Kana 0% (1,904)]. |
| `cat7-brill-marginal-matters` | Arabic/Latin/European (Arab+Latn, manuscript marginalia) | tier4:complex-layout-marginalia (Cat 7 Marginalia) | Scans/plates and target-script text present: 1 files (106.5 MB), 433 PDF pp. (72 pp. w/ 165 imgs), 0 img files, 855,119 text chars [Latin 99% (755,226), Arabic 1% (4,427), Modifier 0% (2,463)]. |
| `cat7-zenodo-scadsai-german-fullpage` | German (Latn, historical full-page handwriting) | tier4:forms-mixed-ephemera (Cat 7 / Cat 4 German Full-Page HTR) | Scans/plates and target-script text present: 161 files (25.9 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 77 img files, 132,747 text chars [Latin 100% (107,619)]. |
| `cop-brill-938-nag-hammadi` | — | — | Scans/plates and target-script text present: 1 files (17.6 MB), 242 PDF pp. (242 pp. w/ 242 imgs), 0 img files, 333,636 text chars [Latin 100% (255,447)]. |
| `el-zenodo-17062972-transcriboquest-greek` | — | — | Scans/plates and target-script text present: 4 files (32.1 MB), 13 PDF pp. (13 pp. w/ 73 imgs), 0 img files, 5,515 text chars [Latin 94% (4,204), Greek 5% (243), Modifier 0% (11)]. |
| `rw-constitution-1978-kinyarwanda` | Kinyarwanda (Latn) | tier2:rw (Tier 2 UN National — Kinyarwanda, exhausted 3/3) | Scans/plates and target-script text present: 1 files (2.2 MB), 17 PDF pp. (17 pp. w/ 17 imgs), 0 img files, 60,005 text chars [Latin 100% (56,224)]. |
| `t4-brill-early-islamic-documents` | Arabic (Arab, early Islamic documentary receipts, letters & registers) | tier4:forms-mixed-ephemera (Index Cat 3 / Cat 7 Early Islamic documents & receipts) | Scans/plates and target-script text present: 1 files (5.5 MB), 327 PDF pp. (13 pp. w/ 15 imgs), 0 img files, 622,030 text chars [Latin 98% (535,782), Arabic 1% (6,579), Coptic 1% (3,340)]. |
| `t4-brill-european-genizah` | Hebrew (Hebr, European Genizah manuscript fragments & marginalia) | tier4:complex-layout-marginalia (Index Cat 7 Marginalia & Hebrew fragments) | Scans/plates and target-script text present: 1 files (8.7 MB), 367 PDF pp. (86 pp. w/ 109 imgs), 0 img files, 603,959 text chars [Latin 89% (476,022), Hebrew 11% (56,794), Modifier 0% (621)]. |
| `t4-brill-flori-jesuit-accounting-1636` | Italian (Latn, 1636 Jesuit household double-entry accounting treatise) | tier4:tables-ledgers (Index Cat 3 Tables & Ledgers) | Scans/plates and target-script text present: 1 files (5.7 MB), 214 PDF pp. (55 pp. w/ 301 imgs), 0 img files, 408,548 text chars [Latin 100% (381,988)]. |

## Needs Pair (Scans-Only, Text-Only, or Legacy Font) (12)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `africa-isixit-isigidimi-sama-xosa` | isiXhosa (Latin) | new (Southern Africa / 1870s isiXhosa Lovedale newspaper print) | Scan-only or minimal text layer (0 target chars); needs paired digital transcript: 41 files (21.3 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 40 img files, 0 text chars [none]. |
| `cat3-brill-jerusalem-waqf-1703` | Ottoman Turkish / Arabic (Arab, 1703-1831 Jerusalem waqf) | tier4:tables-ledgers (Cat 3 Ottoman Waqf Register) | Has >=10 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (18.9 MB), 527 PDF pp. (10 pp. w/ 12 imgs), 0 img files, 1,105,831 text chars [Latin 100% (978,872), Modifier 0% (2,958)]. |
| `cat3-brill-new-papyrological-primer` | Ancient Greek (Grek, documentary papyri, receipts & tax lists) | tier4:tables-ledgers (Cat 3 + Cat 5 Documentary Papyri) | Has >=10 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (23.8 MB), 340 PDF pp. (340 pp. w/ 367 imgs), 0 img files, 451,421 text chars [Latin 100% (348,287)]. |
| `cat3-brill-ottoman-palace-inventory-1503` | Ottoman Turkish & Arabic (Arab, 1502/3 Palace Library inventory) | tier4:tables-ledgers (Cat 3 + Cat 5 Ottoman/Arabic) | Scan-only or minimal text layer (61 target chars); needs paired digital transcript: 1 files (187.5 MB), 1532 PDF pp. (345 pp. w/ 445 imgs), 0 img files, 3,686,745 text chars [Latin 99% (3,120,436), Modifier 1% (26,056), Greek 0% (73)]. |
| `cat7-brill-aeschylus-scholia` | Ancient/Byzantine Greek (Grek, scholia on Aeschylus) | tier4:complex-layout-marginalia (Cat 7 Greek Scholia) | Has >=10 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (61.7 MB), 313 PDF pp. (80 pp. w/ 80 imgs), 0 img files, 145,630 text chars [Latin 100% (131,484)]. |
| `oceania-kusaiean-lee-1976` | Kosraean (Latin) with English definitions | unassigned | Text layer is machine OCR; needs a human-checked reference text: 1 files (20.7 MB), 340 PDF pp. (80 pp. w/ 240 imgs), 0 img files, 781,603 text chars [Latin 100% (689,839)]. |
| `sw-kresse-uwongozi-2016` | Swahili (Latn — early–mid 20c Swahili newspaper) | sw-type-20c-news (Tier 1.b) | Has target-script text (291,546 chars) but <10 photographic plate/scan pages (4 PDF img pp., 0 img files); needs paired scans: 1 files (0.8 MB), 202 PDF pp. (4 pp. w/ 4 imgs), 0 img files, 311,437 text chars [Latin 100% (291,546), Modifier 0% (147)]. |
| `syc-ibn-akfani-garshuni-2026` | Garshuni / Syriac (Syrc) | syc-hw-garshuni-archival (Tier 1.b) | Has target-script text (14,861 chars) but <10 photographic plate/scan pages (3 PDF img pp., 0 img files); needs paired scans: 1 files (2.4 MB), 305 PDF pp. (3 pp. w/ 6 imgs), 0 img files, 439,086 text chars [Latin 60% (225,508), Arabic 23% (84,775), Hebrew 11% (42,898)]. |
| `syriac-hatch-dated-mss-1946` | Syriac (Estrangela, Serto / West Syriac, East Syriac / Nestorian, Melkite) | unassigned | Has >=10 scan/plate pages but 0 Unicode target-script chars (legacy font or transliteration-only; needs Unicode transcript pair or drop): 1 files (631.2 MB), 500 PDF pp. (500 pp. w/ 1363 imgs), 0 img files, 368,106 text chars [Latin 97% (299,906), Halfwidth 2% (4,759), Fullwidth 1% (3,732)]. |
| `t4-brill-buddhist-print-culture` | Chinese/Japanese/Korean (Hani, historical Buddhist woodblock prints) | tier4:t1-t2-print-3x (Tier 4 / East Asian Buddhist woodblock print culture) | Has target-script text (28,527 chars) but <10 photographic plate/scan pages (8 PDF img pp., 0 img files); needs paired scans: 1 files (377.1 MB), 1069 PDF pp. (8 pp. w/ 11 imgs), 0 img files, 1,471,397 text chars [Latin 98% (1,237,876), Han 2% (27,958), Kana 0% (408)]. |
| `tenek-quiros-1711-hurch` | Tének (Huastec) / Spanish (Latin) | unassigned | Text layer is machine OCR; needs a human-checked reference text: 1 files (33.9 MB), 254 PDF pp. (252 pp. w/ 252 imgs), 0 img files, 235,319 text chars [Latin 100% (204,747)]. |
| `tr-afetinan-medeni-bilgiler-1969` | Turkish (Latin, post-1928 Republican handwriting) | tr-hw-republican-latn | Text layer is machine OCR; needs a human-checked reference text: 1 files (21.5 MB), 578 PDF pp. (578 pp. w/ 578 imgs), 0 img files, 631,951 text chars [Latin 100% (594,822)]. |

## Drop Candidates (<10 Pages or Unsuitable) (7)

| Lead ID | Language / Script | Stratum / Target | Triage Summary |
|---|---|---|---|
| `ar-gaspar-remiro-escrituras-granada-1907` | Arabic (Arab — 15c Nasrid/Mudejar Granada legal & archival deeds) | ar-hw-andalusi-iberian | Cache directory missing or empty (0 files). |
| `bl-ior-botany-htr-2024` | English (Latin) | en-hw-colonial-india-18c-19c | Cache directory missing or empty (0 files). |
| `cat7-zenodo-greetings-from-postcards` | Multilingual European (Latn, printed postcards w/ handwritten addresses) | tier4:forms-mixed-ephemera (Cat 7 Mixed Print+Handwriting Postcards) | Below 10-page floor (max capacity 5): 15 files (69.3 MB), 5 PDF pp. (5 pp. w/ 5 imgs), 5 img files, 136,780 text chars [Latin 100% (114,281)]. |
| `cat7-zenodo-schopenhauer-marginalia` | Spanish & German (Latn, 1659 Oraculo manual w/ Schopenhauer marginalia) | tier4:complex-layout-marginalia (Cat 7 Printed Book + Handwritten Marginalia) | Below 10-page floor (max capacity 0): 1 files (0.3 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 0 img files, 153,615 text chars [Latin 100% (147,398)]. |
| `he-ivrit-ai-handwriting-benchmark` | Hebrew (Hebr, modern/20c cursive) | he-hw-ashkenazi-19c-20c (Tier 1.a, retired) | Below 10-page floor (max capacity 0): 11 files (23.3 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 0 img files, 6,372 text chars [Latin 100% (5,095)]. |
| `jv-zenodo-12584280-manuscripts` | — | — | Below 10-page floor (max capacity 0): 13 files (2.5 MB), 0 PDF pp. (0 pp. w/ 0 imgs), 0 img files, 923,062 text chars [Javanese 100% (404,273)]. |
| `ta-desideri-tamil-papers-muse` | Tamil (Taml — historical paper manuscript) | ta-hw-paper-19c-20c (Tier 1.b, exhausted 3/3) | Transliteration-only and <10 plate pages: 1 files (2.0 MB), 21 PDF pp. (7 pp. w/ 9 imgs), 0 img files, 35,305 text chars [Latin 100% (31,408)]. |
