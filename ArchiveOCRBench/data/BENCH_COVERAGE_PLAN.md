# ArchiveOCRBench Coverage Plan Overview

Readable companion to [`bench_coverage_plan.json`](bench_coverage_plan.json). Tracks all active strata from first principles under the owner-approved **70% Tier 1 / 15% Tier 2 / 15% Tier 3** effort split (horizon-free, paleographically grounded across Tier 1.a and Tier 1.b; revised 2026-12-20).

- **Primary material axis:** Handwriting vs. Type (prioritizing distinct paleographic hands, regional scripts, and genuinely distinct print/typography traditions rather than box-ticking clean modern books).
- **Rollover order:** `1.a → 1.b → 2 → 3` (each Tier 1.a language rolls forward only once its full paleographic & print plan is complete; it is fine if Tier 1.a takes most of the effort).
- **Scoped hard-script stop rule:** when a specific script/hand is demonstrably hard (e.g., Hellenistic Greek papyri, early Arabic papyrus/Genizah, Edo literary kuzushiji), stop adding redundant strata of that exact hand without blocking unrelated eras or hands in the same language.
- **Exclusions:** ledgers/forms/tables deferred to 2.0 (legacy `L4` baseline retained only); scripture excluded (Check 1); `W52.bench-expand-showcase` deferred behind `W50.v2-release`; `N70` withdrawn.
- **Live status & next-slot selection:** `python3 ArchiveProcessor/scripts/segbench/corpus/bench_progress.py --summary`

## Tier 1.a — Core Major Scholarly Languages (18 languages · 61/178 slots covered)

| Language | Scripts | Covered / Total Slots | Hard Stop | Open Gaps |
|---|---|---|---|---|
| English | Latn | 7/13 | No | 16c–17c Tudor–Stuart blackletter & long-s printed book; 14c–15c Middle English vernacular bookhand (Anglicana / Secretary); 14c–18c English legal / Court Hand (Chancery & Common Pleas); 16c–17c Early Modern English Secretary & Italic hand; Late 17c–18c early Round Hand & colonial archival correspondence; 20c everyday English cursive (letters, diaries & field notes) |
| German | Latn | 6/11 | No | 17c–18c Baroque/Enlightenment Fraktur printed book; 14c–15c Late Medieval German vernacular Bastarda / Kursive codex; 16c–17c Early Modern German Kanzleischrift & early Kurrent; Early–mid 20c Sütterlin & late Kurrent correspondence/diaries; 19c–20c German Lateinschrift (Latin-script) correspondence |
| French | Latn | 5/10 | No | 16c–18c monolingual Early Modern French printed book; 13c–15c Old/Middle French vernacular manuscript (textualis / bâtarde); 15c–16c Renaissance gothique cursive / financière / ronde archival hand; 19c French cursive correspondence, diaries & administrative drafts; Mid-20c everyday French cursive notebooks & letters |
| Spanish | Latn | 3/10 | No | 16c–17c Golden Age printed book (long-s/ligatures); 19c–early 20c Spanish or Latin American multi-column newspaper; 12c–14c Medieval Castilian manuscript (gótica / albalaes); 15c Letra cortesana / precortesana royal & municipal archival hand; 16c–early 17c Letra procesal / encadenada legal & notarial manuscript; 18c–19c Peninsular Spanish administrative & private cursive; 20c everyday Spanish / Latin American cursive |
| Italian | Latn | 2/9 | No | 19c Italian newspaper or pre-unification print; 19c Italian private correspondence/diaries; 15c–17c Renaissance/Early Modern Italian printed book (Aldine/Venetian); 13c–15c Mercantesca vernacular commercial & chronicle hand; 13c–15c Italian Notarile / Bastarda archival charters; 17c–18c Baroque/Enlightenment state, ecclesiastical & Inquisition cursive; 20c everyday Italian cursive correspondence & notebooks |
| Latin | Latn | 5/11 | No | Late antique uncial / half-uncial Latin MS; 15c Latin incunable (blackletter/gothic type with scribal abbreviations); 8c–12c Pre-Caroline / national hand (Beneventan or Visigothic non-scriptural); 13c–15c formal Gothic Textualis scholarly bookhand; 15c–16c Humanistic minuscule & papal/chancery italic manuscript; 16c–18c Early Modern Neo-Latin scholarly correspondence & registers |
| Greek (Ancient / Byzantine / Modern) | Grek | 3/9 | Yes (scoped) | 20c Modern Greek newspaper (Katharevousa/Demotic); 16c–18c Early Modern Greek printed book (Venetian/Aldine ligatures); 4c–9c CE Late Antique Greek Majuscule / Uncial non-scriptural codex; 13c–15c Late Byzantine Fettaugen & Palaeologan scholarly cursive; 16c–18c Post-Byzantine / Cretan–Venetian & Ottoman-era Greek cursive; 19c–20c Modern Greek correspondence, Independence-era & archival cursive |
| Russian | Cyrl, Cyrs | 3/10 | No | 19c–early 20c Russian civil cursive letters; Post-1918 Soviet-era degraded print/typescript; 17c–18c early civil-script (grazhdanka) or early Church Slavonic print; Late 19c–early 20c Russian multi-column newspaper (pre-1918 orthography); 14c–16c Muscovite Poluustav (semi-uncial) chronicle/legal bookhand; 15c–17c Muscovite Skoropis chancery & archival manuscript; 20c Soviet-era post-1918 everyday cursive notebooks & letters |
| Arabic | Arab | 6/15 | Yes (scoped) | 19c Bulaq / early movable-type Arabic printed book; 19c–early 20c Arabic lithographed book (stone-printed Naskh/Maghrebi/Nastaʿlīq); Early–mid 20c multi-column Arabic newspaper (Nahda / Cairo–Beirut press); 9c–11c CE Early Abbasid / New Style ('Broken Kufic') non-scriptural MS; 12c–19c Classical & Ottoman-era Mashriqi Islamic Naskh scholarly MS; 13c–16c Mamluk/Ayyubid chancery Tawqīʿ / Riqāʿ & Thuluth-family documents; 17c–19c West African / Sūdānī (Timbuktu / Sahelian) Arabic manuscript; 15c–19c Persianate / Indo-Islamic Arabic scholarly MS (Nastaʿlīq / Bihārī); 17c–19c Ottoman-era Arab provincial court/chancery Dīwānī & Ruqʿa (sijillāt) |
| Hebrew (+ Aramaic / Judaeo-Arabic) | Hebr | 4/10 | No | Early modern / 19c Rashi script commentary print; Late 19c–early 20c Hebrew multi-column newspaper (Haskalah / Yishuv press); 12c–16c Medieval Ashkenazi or Sephardi Semi-cursive (Rabbinic bookhand) MS; 14c–16c Italian Hebrew regional book & archival hand; 18c–19c Sephardic Solitreo (or Oriental/Maghrebi) cursive manuscript/letters; 19c–early 20c Ashkenazi / modern Hebrew cursive correspondence & notebooks |
| Chinese (Classical / Modern) | Hans, Hant, Hani | 3/11 | No | Ming/Qing woodblock classical Chinese (xylograph); Qing/Republican semi-cursive Chinese manuscript/letters; Republican-era (1912–1949) dense multi-column vertical Traditional newspaper; Tang–Song / Dunhuang non-scriptural manuscript bookhand (xiejingti / early kaishu); Ming/Qing formal regular-script (kaishu) archival memorials & copied books; Running/grass-script (caoshu) archival letters, diaries & drafts; Ming–Qing vernacular/commercial deeds, contracts & popular jianzi MSS; 20c modern fountain-pen/ballpoint Chinese cursive (Republican/PRC) |
| Japanese | Jpan | 3/9 | Yes (scoped) | Edo/early-Meiji woodblock print with furigana/hentaigana; Mid-20c Japanese mimeograph (gariban) / postwar horizontal degraded print; Pre-Edo (Heian–Muromachi) kanbun or classical kana manuscript; Medieval–Early Modern documentary komonjo / sōrōbun archival deeds; Meiji–Taishō (1870–1925) brush/pen correspondence, diaries & sōrōbun drafts; Shōwa / postwar (1925–1975) modern pen cursive (vertical & horizontal) |
| Persian | Arab, Aran | 1/9 | No | 19c–early 20c Persian lithograph or early press; 20c printed Persian book (Naskh/Zar font); Pre-Qajar classical Nastaliq manuscript; Early–mid 20c Persian multi-column newspaper (Constitutional / Pahlavi era); 11c–15c Medieval Persian Naskh or chancery Taʿlīq manuscript; 16c–19c South Asian / Mughal Indo-Persian Nastaʿlīq & Shikasta MS; 19c–early 20c Qajar/Pahlavi administrative & petition cursive; 20c Modern Persian everyday pen-written Tahriri letters & notebooks |
| Ottoman / Turkish | Arab, Latn | 1/9 | No | Ottoman Turkish Arabic-script print (pre-1928); Ottoman Turkish handwritten rika/divani manuscript; Mid-20c Turkish newspaper (Latin script); Late Ottoman Arabic-script multi-column newspaper/periodical (1860–1928); 15c–19c Ottoman Nesih literary & chronicle bookhand manuscript; 16c–19c Ottoman imperial & provincial chancery Dīvānī documents; 16c–19c Ottoman Taʿlīk religious-court (kadı/fetva) & literary manuscript; 20c Republican Turkish Latin-script handwritten letters & diaries |
| Bengali | Beng | 1/6 | No | 19c–20c Bengali handwritten manuscript/letters; Early 20c Bengali newspaper/periodical; Early 19c Serampore / Battala early movable-type Bengali print; Pre-19c / early 19c Bengali puthi manuscript (reed-pen hand); 19c Colonial archival / administrative Bengali cursive |
| Sanskrit / Hindi (Devanagari) | Deva, Guru, Kthi, Modi | 2/9 | No | Sanskrit Devanagari handwritten pothi manuscript; 19c–20c Hindi handwritten letters/essays; 19c–early 20c Sanskrit scholarly printed edition with commentary/apparatus; Early–mid 20c Hindi Devanagari newspaper/periodical; Pre-modern Sanskrit manuscript in regional script (Grantha / Śāradā / Newari / Jaina); 19c–early 20c North Indian Kaithi administrative & legal cursive Hindi MS; 19c–early 20c Mahajani / Modi regional commercial-archival cursive (prose) |
| Portuguese | Latn | 3/8 | No | 16c–18c monolingual Portuguese printed book (long-s, archaic orthography); 13c–15c Medieval Portuguese Gothic documentary/chronicle hand; 16c–17c Letra processual / Chanceleresca (Inquisition & colonial archives); 18c–19c European Portuguese correspondence & archival cursive; 20c Lusophone everyday cursive (letters & notebooks) |
| Dutch | Latn | 3/9 | No | 17c–18c Dutch blackletter/gothic print; 19c–early 20c Dutch multi-column newspaper; 14c–15c Middle Dutch Littera cursiva / Bastarda manuscript; 16c–17c Dutch Oud-schrift / Gothisch cursief (Staten & VOC archives); 18c–19c domestic Dutch Franse hand correspondence & diaries; 20c everyday Dutch cursive letters & notebooks |

## Tier 1.b — Secondary Scholarly Traditions (21 languages · 29/108 slots covered)

| Language | Subgroup | Scripts | Covered / Total Slots | Open Gaps |
|---|---|---|---|---|
| Armenian | owner_specified | Armn | 2/6 | 9c–12c Medieval Erkat'agir (uncial) non-scriptural Armenian manuscript; 17c–19c Armenian Notrgir (notarial/chancery cursive) chronicles & letters; 19c–20c Armenian Shghagir everyday cursive correspondence & diaries; 17c–18c early Armenian movable-type print or 19c–early 20c newspaper |
| Classical Syriac | owner_specified | Syrc | 0/5 | 6c–12c Classical Syriac Estrangela non-scriptural manuscript; 19c–20c printed Classical Syriac scholarly text; 10c–19c West Syriac (Serto) non-scriptural manuscript; 13c–19c East Syriac (Madnhaya) vocalized non-scriptural manuscript; 17c–19c Garshuni / Syriac archival & correspondence cursive |
| Tibetan | owner_specified | Tibt | 1/5 | Tibetan umé (cursive) manuscript or xylograph print; 18c–20c Tibetan Khyugyig rapid cursive administrative decrees & letters; Traditional Tibetan woodblock (xylograph / par ma) pecha print; 20c modern movable-type Tibetan book or newspaper |
| Urdu | owner_specified | Aran | 1/5 | 19c–20c Urdu handwritten Nastaliq letters/drafts; Early–mid 20c Urdu multi-column lithographed/calligraphed newspaper; 18c–19c classical Urdu / Dakani Nastaʿlīq literary manuscript; 19c–early 20c Urdu Shikasta / colonial court & petition administrative cursive |
| Tamil | owner_specified | Taml, Taml+Latn | 1/6 | 19c–early 20c monolingual Tamil printed book; Tamil palm-leaf manuscript (ōlai); Early–mid 20c Tamil newspaper/periodical; Pre-modern Tamil Vatteluttu or Manipravalam (Tamil-Grantha) manuscript; 19c–20c Tamil paper cursive letters, petitions & colonial archival documents |
| Polish | owner_specified | Latn | 2/6 | 19c–20c Polish handwritten correspondence/diaries; 16c–18c Old Polish blackletter/szwabacha & early antiqua printed book; 16c–18c Polish-Lithuanian chancery & bastarda/italic archival manuscript; Mid-20c Polish everyday cursive (WWII/postwar letters & notebooks) |
| Vietnamese (Quốc ngữ & Chữ Nôm) | owner_specified | Latn, Hani | 2/6 | 20c Vietnamese handwritten letters/notes; Early–mid 20c Quốc ngữ multi-column newspaper/periodical; 18c–19c Chữ Nôm & Nguyễn-dynasty brush-written archival MS (Châu bản / kaishu); 18c–19c Chữ Nôm semi-cursive (xingshu) manuscript or village document |
| Indonesian / Malay (incl. Jawi) | owner_specified | Latn, Arab | 2/6 | Early 20c clean Indonesian/Malay Latin book; 17c–19c Malay Jawi handwritten hikayat / syair literary manuscript; 18c–19c Malay Jawi diplomatic, royal & mercantile archival letters (surat); 20c Indonesian/Malay Latin-script handwritten letters & archival drafts |
| Swahili (incl. Ajami) | owner_specified | Latn, Arab | 2/4 | Early–mid 20c Swahili Latin-script newspaper/periodical; 20c Swahili Latin-script handwritten letters, petitions & notebooks |
| Korean | recommended_scholarly | Kore, Hang, Hani | 1/6 | Joseon-era (16c–19c) Hangul / mixed Eonhae woodblock print; Early–mid 20c Korean vertical newspaper; Joseon-era Korean Hanja semi-cursive (haengseo/choseo) archival MSS & diaries; Joseon-era Hangul brush manuscript (Gungche & vernacular letters / eon'gan); 20c modern Korean pen-written Hangul/mixed correspondence & notebooks |
| Yiddish | recommended_scholarly | Hebr | 1/5 | 20c Eastern Yiddish printed book/newspaper; Early–mid 20c Eastern Yiddish multi-column newspaper; 16c–18c Old/Early Modern Western Yiddish cursive manuscript/letters; 19c–20c Eastern Yiddish handwritten correspondence, memoirs & notebooks |
| Georgian | recommended_scholarly | Geor | 0/5 | 19c–early 20c Georgian Mkhedruli printed book; 9c–14c Medieval Georgian Nuskhuri (ecclesiastical minuscule, non-scriptural) MS; 13c–18c Medieval–early modern Mkhedruli charter & literary manuscript; 19c–20c Modern Georgian Mkhedruli cursive correspondence & notebooks; Early–mid 20c Georgian newspaper/periodical |
| Ukrainian | recommended_scholarly | Cyrl | 2/5 | 19c–early 20c pre-Soviet Ukrainian printed book/periodical; 16c–18c Ruthenian / Cossack Skoropys chancery & archival manuscript; 19c Ukrainian literary & personal cursive correspondence |
| Czech | recommended_scholarly | Latn | 1/5 | 19c–early 20c Czech Antiqua printed book/periodical; 16c–18c Czech Schwabacher / Fraktur printed book (old Czech diacritics); 16c–18c Early Modern Czech novogotické / Kurrent-style archival manuscript; 19c–20c Czech cursive correspondence & diaries |
| Hungarian | recommended_scholarly | Latn | 1/5 | 19c–early 20c Hungarian printed book; 16c–18c Early Modern Hungarian printed book; 16c–18c Early Modern Hungarian chancery & archival cursive; 19c–20c Hungarian correspondence & diaries |
| Romanian | recommended_scholarly | Latn, Cyrl | 1/4 | Pre-1860 Romanian Cyrillic print (optional); 16c–early 19c Romanian Cyrillic archival/chancery manuscript; Late 19c–20c Romanian Latin-script cursive correspondence & drafts |
| Swedish | recommended_scholarly | Latn | 2/5 | 17c–18c Swedish nystil / Gothic cursive (tysk stil) parish & court MSS; 19c Swedish cursive correspondence, diaries & emigration letters; 20c Swedish everyday cursive notebooks & letters |
| Danish | recommended_scholarly | Latn | 2/5 | 18c–19c Danish Fraktur printed book or newspaper; 19c Danish correspondence, diaries & transition to Latin cursive; 20c Danish everyday cursive letters & notebooks |
| Classical Ethiopic (Ge'ez) / Amharic | recommended_scholarly | Ethi | 2/5 | 20c Amharic printed book; 14c–16c Early/medieval Ge'ez parchment codex (Gunda Gunde / early hand); 19c–early 20c Amharic royal, diplomatic & archival paper letters/decrees |
| Coptic | recommended_scholarly | Copt | 2/4 | 6c–9c CE Coptic documentary papyri/ostraca (cursive deeds & letters); 13c–19c Bohairic Coptic paper manuscript (non-scriptural / bilingual) |
| Thai | recommended_scholarly | Thai | 1/5 | 19c–20c Thai handwritten manuscript/folding book (samut thai); Early–mid 20c Thai newspaper/periodical; Pre-modern Khom Thai (or Tai Tham / Lanna) scholarly manuscript; 20c modern Thai handwritten letters & administrative drafts |

## Tier 2 — World's 40 Largest Languages & UN National Languages

- **World's 40 Largest Languages:** 36/40 covered.
- **Other UN-recognized national/official languages (not in Top 40 / Tier 1):** 13/39 covered.

### Remaining Open Top-40 Languages

- #31 **Yoruba** (Latn, Africa) — Open: Open: Nigerian historical Yoruba newspapers / Lagos imprints / Internet Archive
- #32 **Igbo** (Latn, Africa) — Open: Open: Igbo archival pamphlets / British Library EAP / Internet Archive
- #38 **Uzbek** (Cyrl/Latn/Arab, Central Asia) — Open: Open: Chagatai/early Uzbek printed books / Soviet-era Uzbek Cyrillic Wikisource
- #39 **Pashto** (Arab, Central & South Asia) — Open: Open: Internet Archive / Library of Congress Pashto monographs

### Covered Non-Tier-1 UN National Languages

- **Finnish** (Finland) — N88
- **Norwegian** (Norway) — N56
- **Estonian** (Estonia) — N82
- **Belarusian** (Belarus) — N76
- **Croatian** (Croatia, Bosnia and Herzegovina) — N72
- **Sinhala** (Sri Lanka) — N38
- **Malagasy** (Madagascar) — L37
- **Māori** (New Zealand) — L55
- **Serbian / Montenegrin / Bosnian** (Serbia, Montenegro, Bosnia and Herzegovina) — N92
- **Macedonian** (North Macedonia) — N91
- **Khmer** (Cambodia) — N94
- **Southern Bantu official (Zulu/Xhosa/Sotho/Tswana)** (South Africa, Lesotho, Botswana) — L17, L57
- **Welsh (sub-national official UK)** (United Kingdom (Wales)) — N34

## Tier 3 — Smaller & Very Small World Languages (Global Breadth)

- **Active Tier 3 strata:** 27
- **Unique languages:** 23
- **Distinct countries/territories:** 15
- **Distinct scripts:** Arab, Bali, Cher, Latn, Newa
