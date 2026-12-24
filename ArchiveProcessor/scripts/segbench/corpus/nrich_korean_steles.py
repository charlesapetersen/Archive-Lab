#!/usr/bin/env python3
"""Stage 10 ancient Korean stone inscriptions (501–654 CE) from pinned NRICH sources.

Combines museum rubbings, a 3D digital rubbing, and museum stone photographs from
the National Research Institute of Cultural Heritage (NRICH) 2020 monograph
*한국의 석비-고대(국보·보물)* and NRICH Korean Epigraphy portal records, paired with
pinned scholarly readings (`판독문`).
"""

from __future__ import annotations

import argparse
import hashlib
import html
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

import extension_manifest as ext


PDF_URL = "https://portal.nrich.go.kr/kor/originalUsrView.do?info_idx=8628&menuIdx=502"
PDF_SHA256 = "1358fc844f349ad4aa87fc23721b9cf9b64fca0688c0847727af0f668f236e4c"
EDITION = (
    "National Research Institute of Cultural Heritage (NRICH), "
    "한국의 석비-고대(국보·보물) (2020) and NRICH Korean Epigraphy Portal"
)

CONVENTION = (
    "One ancient stone face per image (rubbing, 3D digital rubbing, or museum photograph). "
    "Use the pinned NRICH scholarly original-script reading (판독문) in logical reading order, "
    "one vertical inscription column per line. NFKC-normalize compatibility ideographs, retain "
    "only Hanja/CJK ideographs, and drop lacuna placeholders (□/▨/▧), face labels, footnotes, "
    "and whitespace. Ignore non-ideograph marks and punctuation when scoring."
)

HTML_PINS = {
    "nrich-9097-reading-10792.html": "5a2a6f02405fb810be1910f1fc38e753a565defe2649605d3417a4561034a24d",
    "nrich-2754-reading-2020.html": "336ded9eff4c68e754704af703277c1cad466c929d002419b555a5377b998e6e",
    "nrich-2755-reading-2036.html": "e2c02cbec7885a761efb383729cad9f3b03f964ca44e7eda9bea2775c9d8ead9",
    "nrich-2757-reading-17386.html": "90838032544122b8d20fe9198767a93a65b39b79b65f1eaa5e04aaa8676a7e64",
    "nrich-2761-reading-2085.html": "33019e8e01639e1006428cd204d59e85e857b278b62495188111b5ff6e5b8dc9",
    "nrich-2762-reading-2093.html": "54aa504207f04026ff07a49449e49c98f6768dfb6ae86931eb5815542e0b0ff6",
    "nrich-2766-reading-2135.html": "f884633dde5ef26153a8fcae238f4ea5e8e42192aecfce4bf445c504ccd5fc2c",
    "nrich-2776-reading-2201.html": "35269483bd60360affc6ddb1da0492e10b80dcca4e9f147aa0c05e2cfd27f438",
}

IMAGE_PINS = {
    "nrich-2762-213285.jpg": "d07df5452a4d29ef19f6dead2c5a1a0acb907f9aaa61ec755887972202662e7d",
    "nrich-2766-701338.jpg": "af2c1126085062c24b6b746aa58bd51535232362e57baa76bd466c02d474a67d",
    "nrich-2776-697674.jpg": "5384d3ffe7c7013b962169c9cf6e30d789a20e2a6440d4f8d8e2deae06adfe36",
}


def sha256_file(path: Path) -> str:
    with path.open("rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def is_cjk(ch: str) -> bool:
    cp = ord(ch)
    return (
        0x3400 <= cp <= 0x4DBF
        or 0x4E00 <= cp <= 0x9FFF
        or 0x20000 <= cp <= 0x2A6DF
        or 0x2A700 <= cp <= 0x2B73F
    )


def normalize_line(raw: str) -> str:
    text = unicodedata.normalize("NFKC", raw)
    out = []
    for ch in text:
        if is_cjk(ch):
            out.append(ch)
        elif ch in "□▨▧\u3000" or ch.isspace():
            continue
        else:
            raise ValueError(f"unexpected non-ideograph character U+{ord(ch):04X} ({ch!r}) in line: {raw!r}")
    return "".join(out)


def extract_html_lines(path: Path, *, mode: str = "all") -> list[str]:
    content = path.read_text(encoding="utf-8", errors="replace")
    m = re.search(r'<p[^>]*id="leftContent"[^>]*>(.*?)</p>', content, re.S)
    if not m:
        raise ValueError(f"{path.name}: missing leftContent reading element")
    block = re.sub(r"<br\s*/?>", "\n", m.group(1), flags=re.I)
    if "<img" in block.lower():
        raise ValueError(f"{path.name}: unexpected inline glyph image in reading")
    plain = html.unescape(re.sub(r"<[^>]+>", "", block))
    raw_lines = [line.strip() for line in plain.splitlines() if line.strip()]
    if mode == "naengsu_front":
        start = raw_lines.index("(前 面)") + 1
        end = raw_lines.index("(後 面)")
        raw_lines = raw_lines[start:end]
    elif mode == "jeokseong":
        if raw_lines[0] != "전면":
            raise ValueError("jeokseong: expected leading face header '전면'")
        raw_lines = [line for line in raw_lines[1:] if not line.startswith("※")]
    out = []
    for raw in raw_lines:
        norm = normalize_line(raw)
        if not norm:
            raise ValueError(f"{path.name}: empty normalized line from {raw!r}")
        out.append(norm)
    return out


def extract_pdf_grid(pdf: Path, page_num: int, max_col: int) -> list[str]:
    xml = subprocess.check_output(
        ["pdftotext", "-f", str(page_num), "-l", str(page_num), "-bbox", str(pdf), "-"],
        text=True,
        stderr=subprocess.DEVNULL,
    )
    xml = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", xml)
    root = ET.fromstring(xml)
    ns = {"x": "http://www.w3.org/1999/xhtml"}
    words = []
    for w in root.findall(".//x:word", ns):
        x0 = float(w.attrib["xMin"])
        y0 = float(w.attrib["yMin"])
        x1 = float(w.attrib["xMax"])
        y1 = float(w.attrib["yMax"])
        t = (w.text or "").strip()
        if t:
            words.append(((x0 + x1) / 2, (y0 + y1) / 2, t, x0, y0, x1, y1))
    num_tokens = [w for w in words if re.fullmatch(r"\d{1,2}", w[2])]
    best_hdr = []
    for ref in num_tokens:
        row = [w for w in num_tokens if abs(w[1] - ref[1]) < 4.0]
        vals = {int(w[2]): w for w in row}
        if 1 in vals and 2 in vals:
            seq = []
            k = 1
            while k in vals:
                if seq and vals[k][0] >= seq[-1][0] - 3:
                    break
                seq.append(vals[k])
                k += 1
            if len(seq) > len(best_hdr):
                best_hdr = seq
    if len(best_hdr) < max_col:
        raise ValueError(f"p.{page_num}: expected {max_col} column headers, found {len(best_hdr)}")
    best_hdr = best_hdr[:max_col]
    hy = best_hdr[0][1]
    xs = [w[0] for w in best_hdr]
    diffs = [xs[i] - xs[i + 1] for i in range(len(xs) - 1)]
    dx = sorted(diffs)[len(diffs) // 2]
    x_hi = max(xs) + dx
    footer_ys = [
        w[4]
        for w in words
        if w[1] > hy + 20 and ("출전" in w[2] or "주:" in w[2]) and w[0] <= x_hi + 80
    ]
    y_cut = min(footer_ys) - 3.0 if footer_ys else 720.0
    lines = []
    for col_w in best_hdr:
        cx = col_w[0]
        items = [
            (w[1], w[2])
            for w in words
            if hy + 4 < w[1] < y_cut and abs(w[0] - cx) <= dx * 0.48 and not re.fullmatch(r"\d{1,2}", w[2])
        ]
        items.sort(key=lambda pair: pair[0])
        lines.append(normalize_line("".join(t for _, t in items)))
    return lines


def extract_pdf_image(pdf: Path, page_num: int, xref: int) -> bytes:
    inv = subprocess.check_output(
        ["pdfimages", "-f", str(page_num), "-l", str(page_num), "-list", str(pdf)],
        text=True,
        stderr=subprocess.DEVNULL,
    )
    matches = [
        int(row[1])
        for row in (line.split() for line in inv.splitlines()[2:])
        if len(row) >= 12 and row[2] == "image" and int(row[10]) == xref
    ]
    if len(matches) != 1:
        raise ValueError(f"p.{page_num}: expected one image for xref {xref}, found {matches}")
    with tempfile.TemporaryDirectory(prefix="nrich-stele-") as td:
        prefix = Path(td) / "img"
        subprocess.run(
            ["pdfimages", "-f", str(page_num), "-l", str(page_num), "-all", str(pdf), str(prefix)],
            check=True,
            stderr=subprocess.DEVNULL,
        )
        found = sorted(Path(td).glob(f"img-{matches[0]:03d}.*"))
        if len(found) != 1:
            raise ValueError(f"p.{page_num}: expected one extracted file for img #{matches[0]}")
        with Image.open(found[0]) as im:
            out = BytesIO()
            im.convert("RGB").save(out, "JPEG", quality=92)
            return out.getvalue()


def render_naengsu_front_3d_rubbing(pdf: Path) -> bytes:
    with tempfile.TemporaryDirectory(prefix="nrich-naengsu-") as td:
        prefix = Path(td) / "p60"
        subprocess.run(
            ["pdftoppm", "-png", "-r", "200", "-f", "60", "-l", "60", "-singlefile", str(pdf), str(prefix)],
            check=True,
            stderr=subprocess.DEVNULL,
        )
        with Image.open(prefix.with_suffix(".png")) as im:
            w, h = im.size
            crop = im.crop((int(w * 0.18), int(h * 0.07), int(w * 0.82), int(h * 0.44)))
            out = BytesIO()
            crop.convert("RGB").save(out, "JPEG", quality=92)
            return out.getvalue()


def crop_jeokseong_rubbing(raw_jpeg: bytes) -> bytes:
    with Image.open(BytesIO(raw_jpeg)) as im:
        w, h = im.size
        # Trim the wide white scan margin and the small printed citation stub at lower-left.
        crop = im.crop((int(w * 0.18), int(h * 0.05), int(w * 0.86), int(h * 0.92)))
        out = BytesIO()
        crop.convert("RGB").save(out, "JPEG", quality=92)
        return out.getvalue()


def stage_pages(cache: Path):
    pdf = cache / "nrich-ancient-steles-2020.pdf"
    if sha256_file(pdf) != PDF_SHA256:
        raise ValueError("nrich-ancient-steles-2020.pdf checksum mismatch")
    for fname, expected in HTML_PINS.items():
        if sha256_file(cache / fname) != expected:
            raise ValueError(f"{fname} checksum mismatch")
    for fname, expected in IMAGE_PINS.items():
        if sha256_file(cache / fname) != expected:
            raise ValueError(f"{fname} checksum mismatch")

    daegu_lines = extract_pdf_grid(pdf, 160, 9)
    # On PDF p.160 column 1 row 4, the stacked ligature 十一 is omitted from pdftotext.
    if daegu_lines[0] != "戊戌年月朔十四日另冬里村高塢作記之此成在":
        raise ValueError(f"daegu_musul_578: unexpected col 1 text {daegu_lines[0]!r}")
    daegu_lines[0] = "戊戌年十一月朔十四日另冬里村高塢作記之此成在"

    sataek_lines = extract_pdf_grid(pdf, 36, 4)
    if sum(len(line) for line in sataek_lines) != 56:
        raise ValueError(f"buyeo_sataek_654: expected 56 ideographs, got {sum(len(l) for l in sataek_lines)}")

    specs = [
        (
            "pohang-jungseong-501",
            "Pohang Jungseong-ri Silla stele (501 CE)",
            "501 CE",
            extract_pdf_image(pdf, 46, 220),
            extract_html_lines(cache / "nrich-9097-reading-10792.html"),
            "https://portal.nrich.go.kr/kor/ksmUsrView.do?ksm_idx=9097&menuIdx=584",
            "https://portal.nrich.go.kr/kor/ksmPandokView.do?ksm_idx=9097&pan_idx1=10792",
            "KOGL Type 1 (NRICH monograph / portal; images kept private)",
        ),
        (
            "pohang-naengsu-503",
            "Pohang Naengsu-ri Silla stele, front face (503 CE)",
            "503 CE",
            render_naengsu_front_3d_rubbing(pdf),
            extract_html_lines(cache / "nrich-2754-reading-2020.html", mode="naengsu_front"),
            "https://portal.nrich.go.kr/kor/ksmUsrView.do?ksm_idx=2754&menuIdx=584",
            "https://portal.nrich.go.kr/kor/ksmPandokView.do?ksm_idx=2754&pan_idx1=2020",
            "KOGL Type 1 (NRICH monograph 3D digital rubbing; images kept private)",
        ),
        (
            "uljin-bongpyeong-524",
            "Uljin Bongpyeong-ri Silla stele (524 CE)",
            "524 CE",
            extract_pdf_image(pdf, 74, 2545),
            extract_html_lines(cache / "nrich-2755-reading-2036.html"),
            "https://portal.nrich.go.kr/kor/ksmUsrView.do?ksm_idx=2755&menuIdx=584",
            "https://portal.nrich.go.kr/kor/ksmPandokView.do?ksm_idx=2755&pan_idx1=2036",
            "KOGL Type 1 (NRICH monograph / portal; images kept private)",
        ),
        (
            "danyang-jeokseong-545",
            "Danyang Jeokseong Silla stele (545–551 CE)",
            "545–551 CE",
            crop_jeokseong_rubbing(extract_pdf_image(pdf, 88, 400)),
            extract_html_lines(cache / "nrich-2757-reading-17386.html", mode="jeokseong"),
            "https://portal.nrich.go.kr/kor/ksmUsrView.do?ksm_idx=2757&menuIdx=584",
            "https://portal.nrich.go.kr/kor/ksmPandokView.do?ksm_idx=2757&pan_idx1=17386",
            "KOGL Type 1 (NRICH monograph / portal; images kept private)",
        ),
        (
            "imshin-oath-552",
            "Imshin oath stone (552 or 612 CE)",
            "552 or 612 CE",
            (cache / "nrich-2776-697674.jpg").read_bytes(),
            extract_html_lines(cache / "nrich-2776-reading-2201.html"),
            "https://portal.nrich.go.kr/kor/ksmUsrView.do?ksm_idx=2776&menuIdx=584",
            "https://portal.nrich.go.kr/kor/ksmPandokView.do?ksm_idx=2776&pan_idx1=2201",
            "KOGL Type 1 (NRICH portal museum photo; images kept private)",
        ),
        (
            "bukhansan-jinheung-555",
            "Bukhansan King Jinheung royal tour stele (555–568 CE)",
            "555–568 CE",
            extract_pdf_image(pdf, 117, 526),
            extract_html_lines(cache / "nrich-2761-reading-2085.html"),
            "https://portal.nrich.go.kr/kor/ksmUsrView.do?ksm_idx=2761&menuIdx=584",
            "https://portal.nrich.go.kr/kor/ksmPandokView.do?ksm_idx=2761&pan_idx1=2085",
            "KOGL Type 1 (NRICH monograph / portal; images kept private)",
        ),
        (
            "hwangchoryeong-jinheung-568",
            "Hwangchoryeong King Jinheung royal tour stele (568 CE)",
            "568 CE",
            (cache / "nrich-2762-213285.jpg").read_bytes(),
            extract_html_lines(cache / "nrich-2762-reading-2093.html"),
            "https://portal.nrich.go.kr/kor/ksmUsrView.do?ksm_idx=2762&menuIdx=584",
            "https://portal.nrich.go.kr/kor/ksmPandokView.do?ksm_idx=2762&pan_idx1=2093",
            "KOGL Type 4 (NRICH portal rubbing; images kept private)",
        ),
        (
            "daegu-musul-578",
            "Daegu Musul-year reservoir stele (578 CE)",
            "578 CE",
            extract_pdf_image(pdf, 159, 725),
            daegu_lines,
            f"{PDF_URL}#page=159",
            f"{PDF_URL}#page=160",
            "KOGL Type 1 (NRICH monograph 2020; images kept private)",
        ),
        (
            "namsan-no2-591",
            "Gyeongju Namsan construction stele no. 2 (591 CE)",
            "591 CE",
            (cache / "nrich-2766-701338.jpg").read_bytes(),
            extract_html_lines(cache / "nrich-2766-reading-2135.html"),
            "https://portal.nrich.go.kr/kor/ksmUsrView.do?ksm_idx=2766&menuIdx=584",
            "https://portal.nrich.go.kr/kor/ksmPandokView.do?ksm_idx=2766&pan_idx1=2135",
            "KOGL Type 1 (NRICH portal museum photo; images kept private)",
        ),
        (
            "buyeo-sataek-654",
            "Buyeo Sataek Jijeok Baekje stele (654 CE)",
            "654 CE",
            extract_pdf_image(pdf, 35, 170),
            sataek_lines,
            f"{PDF_URL}#page=35",
            f"{PDF_URL}#page=36",
            "KOGL Type 1 (NRICH monograph 2020; images kept private)",
        ),
    ]

    for page_id, title, date_note, image, lines, item_url, ref_url, licence in specs:
        yield ext.StagedPage(
            page_id=page_id,
            image=image,
            truth="\n".join(lines),
            fields={
                "title": title,
                "date_note": date_note,
                "work_url": item_url,
                "item_url": item_url,
                "reference_url": ref_url,
                "source_pdf_sha256": PDF_SHA256,
                "licence": licence,
            },
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    ext.stage_stratum(
        args.out,
        stage_pages(args.cache),
        fields={
            "stratum": args.stratum,
            "source": "nrich_korean_steles",
            "collection": EDITION,
            "kind": "Carved ancient Korean stone inscription (rubbing, 3D rubbing, or museum photo)",
            "language": "Classical Chinese / Old Korean (Hanja / Idu)",
            "era": "6th–7th centuries CE",
            "script": "Hani",
            "publication_country": "South Korea",
            "licence_permits_images": False,
            "over_cap": False,
            "convention": CONVENTION,
            "contamination": (
                "Published National Research Institute of Cultural Heritage (NRICH) monograph "
                "and portal records. Famous monuments may appear in general web text; model "
                "exposure is unknown."
            ),
        },
    )


if __name__ == "__main__":
    main()
