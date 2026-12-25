#!/usr/bin/env python3
"""Stage 12 13th-century Arabic documentary business letters & shipping notes (N339).

Source:
  - Andreas Kaplony, *Fünfundzwanzig arabische Geschäftsdokumente aus dem
    Rotmeer-Hafen al-Quṣayr al-Qadīm (7./13. Jh.) [P.QuseirArab. ii]*
    (Leiden | Boston: Brill, 2014; Islamic History and Civilization, vol. 109),
    ISBN 978-90-04-27960-5 (e-book). All rights reserved (`publish_image=false`).
  - Cached PDF:
    `~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/t4-brill-quseir-arabic-docs/9789004279605-26297.pdf`
  - Documentary corpus: 7th/13th-century CE Red Sea port paper documents
    (business letters, wheat/oil/flour shipping notes, delivery lists) from
    al-Quṣayr al-Qadīm (Egypt).

Selection & GT policy:
  - 12 crisp, single-sided manuscript plates extracted natively via `pdfimages`.
    Plates with modern museum number tags (`Tf. 19`) or scale bars (`Tf. 23a`)
    are cropped cleanly to remove all non-document artifacts.
  - Diplomatic logical RTL Unicode Arabic transcriptions verified line-by-line
    against both the rendered Brill edition pages and the manuscript images.
    All Amiri PUA ligatures and Arabic Presentation Forms are decoded to standard
    Unicode Arabic (`U+0600-U+06FF`, NFC). Editorial brackets (`[...]`, `»...«`,
    `⟨...⟩`, `{...}`, `(...)`), line numbers, registration marks (`لى`),
    apparatus lines, and German commentary are stripped.

Requires `Pillow` and `pdfimages`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

from PIL import Image

STRATUM = "N339"
SOURCE = "brill-kaplony-2014-quseir-arabic-docs"
DEFAULT_PDF = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/t4-brill-quseir-arabic-docs"
    / "9789004279605-26297.pdf"
)
DEFAULT_OUT = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-n339-stage"

LICENCE = (
    "All rights reserved — Andreas Kaplony, Fünfundzwanzig arabische Geschäftsdokumente "
    "aus dem Rotmeer-Hafen al-Quṣayr al-Qadīm (7./13. Jh.) [P.QuseirArab. ii] "
    "(Leiden: Brill, 2014; ISBN 978-90-04-27960-5). "
    "Private benchmark evaluation use only; publish_image=false."
)

# (page_id, pdf_img_page, pdf_ed_page, crop_box_frac (x0,y0,x1,y1) or None, title, lines)
PAGES: list[tuple[str, int, int, tuple[float, float, float, float] | None, str, list[str]]] = [
    (
        "N339-01",
        23,
        22,
        None,
        "Nr. 1 recto (Tf. 1a) — Business letter from son in Qinā to family on the coast",
        [
            "الذي اعلم به الوالد وفقه الله توفيق",
            "العارفين وكان له حافضا وامين واشركه",
            "في دعا الصالحين محمد واله اجمعين وسوي ذلك",
            "يا والدي اني لحي بخير بكل نعمة لم نعدم",
            "من الله غير النظر اليك فالله تعالي",
            "يقرب الاجتماع بك بعد قضي الحوايج انه",
            "علي ما يشا قدير ويومي ذلك",
            "دخل الي قنا وكذب علينا وقال انا قد",
            "جبت لكم السمن والجبنة وهو في المركب",
        ],
    ),
    (
        "N339-02",
        35,
        34,
        None,
        "Nr. 2 recto (Tf. 2a) — Announcement of wheat shipment from Naṣr b. ʿAlī",
        [
            "بسم الله ولدها نصر بن علي",
            "اعلم الشيخ طائع بن فضل وفقه الله توفيق العارفين",
            "وخار له في الدنيا والدين وكان له حافضا وامين",
            "وسوى ذلك ياخي فاني سيرت اليك غلتي فالله",
            "الله اجعلها وحدها فهى ستة احمال قمح ونصف",
            "فاعمي ما يحتاج وصية في غلتي واجعلها وحدها",
            "وادري انها باقية جميعهم فقد طمنت",
        ],
    ),
    (
        "N339-03",
        44,
        44,
        None,
        "Nr. 3 recto (Tf. 3a) — Greetings and recommendation of the bearer",
        [
            "شرف الدين فوصيتك به",
            "القعدة وهو في خير وعافية ووصيتك",
            "به وما تحتاج الى وصية فى حقه وتعرف",
            "ايوب واهله وكل آل بيت جمال الدين",
            "تقرئهم عني السلام كثير وفارس الدولة تقرئ عنى السلام",
        ],
    ),
    (
        "N339-04",
        74,
        74,
        None,
        "Nr. 8 recto (Tf. 8a) — Instructions on transport of 1,000 irdabb of wheat",
        [
            "خلد الله ملكه اطلق لى على ديوان قوص الف اردب غله وشحن",
            "به قنبار فصر به وانا اطلب اكتري على الالف الاردب",
            "والله العظيم ان اوفيتك تجد الغله التى له ومع عبد",
            "الله فادفع لك اجرة حماليها",
        ],
    ),
    (
        "N339-05",
        92,
        92,
        None,
        "Nr. 11 (Tf. 11) — Shipping note for chickpeas and flour to Abū Mufarriǧ",
        [
            "يتسلم الشيخ ابو مفرج من عند محمد بن شريف الاطصاوي",
            "صحبة علي الشنقري حمل حمص ودقيق",
        ],
    ),
    (
        "N339-06",
        107,
        106,
        None,
        "Nr. 14 recto (Tf. 14a) — Shipping note for two deliveries of wheat and oil",
        [
            "يتسلم الشيخ محمد بن جعفر وفقه الله تعالى",
            "من سقر بن عياش من العشارية",
            "ثمانية ارادب وويبة قمح طيب ومرينة زيت",
            "وهي لبو الكرم بن نصر والسلم",
            "وصحبت عبد الله بن احمد العشاري",
            "ستة ارادب وويبة ومرينة زيت",
            "والعبرة اربعين والكرا ستة امداد والقمح",
            "طيب والسلم وهي من غلة ابو الكرم",
            "بن نصر والسلم وحضر حسين بن زكري",
            "وهو يسلم عليك وعلى الرشيد هرون",
            "وعلي خلف وعلى عمر بن ابو الحسن",
            "وعلي الشيخ يوسف بن قاسم وتعرفه اني",
            "قد سيرت له جملة غلتي اتنين وتلاتين",
            "اردب وويبه والزكائب والمراني",
            "والسلم عليك ورحمة الله وبركاته",
            "والكرا ستة امداد والعبرة اربعين",
        ],
    ),
    (
        "N339-07",
        115,
        114,
        None,
        "Nr. 14 verso (Tf. 14b) — Business letter of Muḥammad b. Ǧaʿfar",
        [
            "مملوكه",
            "بسم الله الرحمن الرحيم محمد بن جعفر",
            "اعلم السيد الشيخ بو مفرج وفقه الله لطاعته",
            "وجعله من اهل درايته ان وصلني المطرين",
            "والبطة وقد وصل جملة المرينة سالمين",
            "فلله الحمد على ذلك والسعر غير متحرك",
            "سوى القمح دنارين الا قراطين والدقيق",
            "دينارين الا ثمن الاردب والغله وصل",
            "اولم والسيد عدل الى الفرع والسيد",
            "ابو غالي جا يبيع وتعرف ابو علي حسين",
            "ان الزكيبتين وصلتا الى هرون",
            "وقد باع هرون زكيبة فجل دنارين",
            "الاردب ولم نبيع شي قلنا لعل نبايع وبنعمة",
            "الله اكتري على غلتك ولا توقف عن اشتغالك",
            "بذلك جا اولم وما ندري ايش ثبت",
            "معهم من الاسعار ونحن نبيع ما نتوقف",
            "والسلم عليك وعلى الشيخ ابو على حسين السلم",
        ],
    ),
    (
        "N339-08",
        125,
        124,
        None,
        "Nr. 15 (Tf. 15) — Shipping note to shipowner and treasurer Abū Ṯābit",
        [
            "بسم الله الرحمن الرحيم",
            "يتسلم الاخ الناخدا والد ثابت",
            "الجهبذ خمسة يتسلمهم من رضوان",
            "القنباري قد دفعته",
            "كتان واربعة حصر وكاس",
            "من رضوان ولا",
            "سراجه ولا عند",
            "حمه فنحن متوكلين على الله",
            "والسلام عليكم ورحمة الله وبركاته",
        ],
    ),
    (
        "N339-09",
        136,
        136,
        None,
        "Nr. 18 (Tf. 18) — List of two deliveries to Abū Mufarriǧ",
        [
            "يسلم الى الشيخ ابو مفرج",
            "من باجي حملين ونصف وعديلتين",
            "من حمولة السواري",
            "وايضا من معين نصف حمل",
        ],
    ),
    (
        "N339-10",
        141,
        140,
        (0.0, 0.0, 1.0, 0.80),
        "Nr. 19 (Tf. 19) — Two shipping notes to Abū Mufarriǧ",
        [
            "يسلم الي الشيخ ابو مفرج من خانع",
            "حمل وثمانيه ويبات وعديلة زيت",
            "من حمولة احمارك السواري",
            "يسلم الي الشيخ ابو مفرج من",
            "مقبل حمل وربع وعديلة زيت",
            "من حمولة السواري",
        ],
    ),
    (
        "N339-11",
        173,
        172,
        (0.0, 0.0, 1.0, 0.86),
        "Nr. 23 recto (Tf. 23a) — Letter on delivery of grain and provisions",
        [
            "اخوه مرتضى بن الكعبي",
            "الذي اعلمه الاخ هبة ادام الله عزه سيرت اليك",
            "نصف حمل حضر الغله اثنين وعشرين مطر",
            "صغير وثمانية بادنجان ورضل دقيق",
            "وقفة تفاح وثلاث وزات وبطيحة خضرا تبيعها",
            "فهي سالمة وفيها زلت كثير وان راه الاخ لفعله ولا يبطئ",
            "في البيع وانا خلف هذه الحمولة والسلام",
        ],
    ),
    (
        "N339-12",
        181,
        180,
        None,
        "Nr. 24 verso (Tf. 24b) — Shipping note to Ibrāhīm and ʿUmar b. Rašīd",
        [
            "يتسلم ابراهيم وعمر بن رشيد من عند المولى القاضي الاجل",
            "النجيب تقي الدين بن هبة ادام الله ايامه صحبة يوسف بن البحار",
            "حمل ونصف دقيق وصحبة محمد حمل دقيق",
            "الجملة حملين ونصف وما ترا ان النصف حمل الدقيق",
            "ابرع شملة في منزله وسير الشملة صحبة الحمالين",
        ],
    ),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def assert_clean_arabic(page_id: str, text: str) -> None:
    bad = re.findall(r"[\uE000-\uF8FF\uFB50-\uFDFF\uFE70-\uFEFF\U000F0000-\U000FFFFD]", text)
    if bad:
        raise ValueError(f"{page_id}: PUA or presentation form chars found: {bad[:10]}")
    ed = re.findall(r"[\[\]»«⟨⟩{}()?…]", text)
    if ed:
        raise ValueError(f"{page_id}: editorial marker chars found: {ed[:10]}")


def trim_white_margin(im: Image.Image, thresh: int = 248, pad: int = 8) -> Image.Image:
    gray = im.convert("L")
    mask = gray.point(lambda p: 255 if p < thresh else 0)
    bbox = mask.getbbox()
    if bbox is None:
        return im
    x0, y0, x1, y1 = bbox
    x0 = max(0, x0 - pad)
    y0 = max(0, y0 - pad)
    x1 = min(im.width, x1 + pad)
    y1 = min(im.height, y1 + pad)
    return im.crop((x0, y0, x1, y1))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", type=Path, default=DEFAULT_PDF)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()

    if not args.pdf.is_file():
        raise FileNotFoundError(f"PDF not found: {args.pdf}")

    pdf_sha = sha256_file(args.pdf)
    out_pages = args.out / "pages"
    out_pages.mkdir(parents=True, exist_ok=True)
    pairs_path = args.out / "source-pairs.jsonl"

    rows: list[dict] = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for page_id, pdf_img_page, pdf_ed_page, crop_frac, title, lines in PAGES:
            gt_text = unicodedata.normalize("NFC", "\n".join(lines).strip()) + "\n"
            assert_clean_arabic(page_id, gt_text)

            prefix = tmp_dir / page_id
            subprocess.check_call(
                ["pdfimages", "-f", str(pdf_img_page), "-l", str(pdf_img_page), "-png", str(args.pdf), str(prefix)]
            )
            extracted = sorted(tmp_dir.glob(f"{page_id}-*.png"))
            if not extracted:
                raise RuntimeError(f"No image extracted from PDF page {pdf_img_page}")
            im = Image.open(extracted[0]).convert("RGB")
            if crop_frac is not None:
                x0, y0, x1, y1 = crop_frac
                im = im.crop((int(im.width * x0), int(im.height * y0), int(im.width * x1), int(im.height * y1)))
            im = trim_white_margin(im)

            img_name = f"{SOURCE}__{page_id}.png"
            txt_name = f"{SOURCE}__{page_id}.txt"
            img_path = out_pages / img_name
            txt_path = out_pages / txt_name

            im.save(img_path, format="PNG", optimize=True)
            txt_path.write_text(gt_text, encoding="utf-8")

            img_sha = sha256_file(img_path)
            txt_sha = sha256_file(txt_path)
            rows.append(
                {
                    "collection": "Quseir al-Qadim excavations (Andreas Kaplony, P.QuseirArab. ii, Brill 2014).",
                    "contamination": "Verified via pinned CHURRO-DS cbeaba69 audit (metadata, passage, exact image SHA-256, held-out perceptual).",
                    "convention": "Logical RTL Unicode Arabic (U+0600-U+06FF, NFC) diplomatic transcription from Kaplony (2014), preserving original documentary orthography. All Amiri PUA ligatures and presentation forms decoded; editorial brackets, line numbers, registration marks, apparatus lines, and commentary stripped.",
                    "doc_type": "handwriting",
                    "document_date": "13th century CE (7th c. AH)",
                    "edition_url": "https://brill.com/display/title/26297",
                    "era": "Ayyubid/early Mamluk Red Sea port (13th c. CE Arabic documentary business letters & shipping notes)",
                    "gt_origin": "external-human-unreviewed",
                    "height": im.height,
                    "image": f"pages/{img_name}",
                    "image_sha256": img_sha,
                    "image_url": f"https://brill.com/display/title/26297#pdf-page-{pdf_img_page}",
                    "item_url": f"https://brill.com/display/title/26297#pdf-page-{pdf_img_page}",
                    "kind": f"13th c. CE Quseir al-Qadim Arabic business document ({title})",
                    "language": "Arabic",
                    "licence": LICENCE,
                    "licence_permits_images": False,
                    "page_id": page_id,
                    "publication_city": "Leiden",
                    "publication_country": "Netherlands",
                    "publish_image": False,
                    "reference_url": f"https://brill.com/display/title/26297#pdf-page-{pdf_ed_page}",
                    "script": "Arab",
                    "source": SOURCE,
                    "source_filename": img_name,
                    "source_page": f"pdf img p. {pdf_img_page} / ed p. {pdf_ed_page}",
                    "source_pdf_sha256": pdf_sha,
                    "source_work": f"Kaplony 2014, P.QuseirArab. ii — {title}",
                    "stratum": STRATUM,
                    "tier4_track": "forms-mixed-ephemera",
                    "truth": f"pages/{txt_name}",
                    "truth_chars": len(gt_text.strip()),
                    "truth_lines": len(lines),
                    "truth_sha256": txt_sha,
                    "width": im.width,
                }
            )
            print(f"staged {page_id}: {im.width}x{im.height}, {len(lines)} lines, {len(gt_text.strip())} chars")

    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"DONE: {len(rows)} pages, {sum(r['truth_lines'] for r in rows)} lines, {sum(r['truth_chars'] for r in rows)} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
