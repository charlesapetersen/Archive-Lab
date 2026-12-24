#!/usr/bin/env python3
"""Freeze N234: 13 Mamluk chancery, decree, petition, and court documents (1276–1470 CE, APD + ONB IIIF / P.Haram II)."""
from __future__ import annotations

import argparse
from hashlib import sha256
import html as htmllib
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

import gt_integrity as gt

STRATUM = "N234"
SOURCE = "apd-onb-haram-mamluk-chancery"
APD_BASE = "https://www.apd.gwi.uni-muenchen.de/apd"
ASALI_IA_URL = "https://archive.org/details/2_20220514_20220514_1047"
COLLECTION = (
    "Mamluk Chancery, Decree, Petition, and Court Documents (1276–1470 CE, "
    "Austrian National Library Papyrussammlung & Haram al-Sharif Jerusalem / Arabic Papyrology Database)"
)

LICENCE = (
    "Transcriptions: The Arabic Papyrology Database (APD, LMU München, www.naher-osten.lmu.de/apd; "
    "published scholarly editions by Diem, Thung, and al-ʿAsalī [P.Haram II]). "
    "Digital images: (1) Österreichische Nationalbibliothek (ONB Vienna, Papyrussammlung, P.Vind.inv. A.Ch., "
    "IIIF v3 /full/max/0/default.jpg, 6 full-color leaves); (2) Kāmil Ǧamīl al-ʿAsalī, Waṯāʾiq maqdisiyya "
    "taʾrīḫiyya Vol. 2 (Amman, 1985; Internet Archive item 2_20220514_20220514_1047, 7 single-sheet plates "
    "rendered at 300 DPI). Research use only; bench images stay outside the published bench (publish_image: false)."
)
CONVENTION = (
    "Single documentary side (recto or verso, visually verified against ONB IIIF canvas contact sheets and "
    "printed plate pairs in al-ʿAsalī Vol. 2) of a Mamluk-period Arabic chancery, administrative, or judicial "
    "document dated 1276–1470 CE (6 ONB P.Vind.inv. A.Ch.* documents strictly disjoint from N95 + 7 Haram "
    "al-Sharif court documents from P.Haram II), paired with its published scholarly edition in the Arabic "
    "Papyrology Database (APD, papyrustext.jsp). Original-script Arabic Unicode only (NFC-normalized, bidi "
    "control characters stripped, HTML entities decoded, Arabic-only text cells extracted, internal whitespace "
    "collapsed to single spaces; zero transliteration, zero LLM edits). Strict cleanliness gate: zero lacunae "
    "(*), zero editorial brackets or punctuation, zero APD paleographic sigla (÷, ø, θ), zero Latin letters, "
    "zero non-Arabic code points, >= 4 lines, >= 100 non-space characters. ONB images fetched verbatim at "
    "IIIF v3 /full/max/0/default.jpg; P.Haram II plates rendered from the PDF at 300 DPI as JPEG (quality 92)."
)
CONTAMINATION = (
    "Not a CHURRO-DS source; see the N234 pre-freeze CHURRO-DS audit record. "
    "Excluded: any Arabic papyrology HTR/VLM model trained on ONB P.Vind.inv. A.Ch. or Haram al-Sharif "
    "P.Haram II images/transcriptions from the Arabic Papyrology Database."
)

BIDI_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
FORBIDDEN_CHARS = set("*[](){}<>⟦⟧?…/\\÷øθ")

# (papname, inv, date_label, era_bucket, kind, city, country, lat, lon, host, image_url_or_pdfpage, item_url, canvas_label)
PAGES = (
    (
        "Diem_Vind_III_480",
        "P.Vind.inv. A.Ch. 7328 recto",
        "1299–1309 CE",
        "1000_1500",
        "Petition (qiṣṣa / inhāʾ with chancery endorsement)",
        "al-Ušmūnayn",
        "Egypt",
        27.78144,
        30.80358,
        "onb",
        "https://api.onb.ac.at/iiif/image/v3/100874A9/uk4nGb4kQHe3msbC/full/max/0/default.jpg",
        "https://viewer.onb.ac.at/100874A9",
        "canvas-1",
    ),
    (
        "Diem_Vind_III_510ve",
        "P.Vind.inv. A.Ch. 25677 verso",
        "1299–1309 CE",
        "1000_1500",
        "Chancery decree (marsūm of Ǧamāladdīn Yūsuf al-ʾAzkā with ʿalāma)",
        "al-Ušmūnayn",
        "Egypt",
        27.78144,
        30.80358,
        "onb",
        "https://api.onb.ac.at/iiif/image/v3/100B076E/uk4nGb4kQHkbJhjU/full/max/0/default.jpg",
        "https://viewer.onb.ac.at/100B076E",
        "canvas-2",
    ),
    (
        "Diem_Vind_III_500ve",
        "P.Vind.inv. A.Ch. 12502 verso",
        "1299–1309 CE",
        "1000_1500",
        "Chancery decree (marsūm of Ǧamāladdīn Yūsuf al-ʾAzkā with ʿalāma)",
        "al-Ušmūnayn",
        "Egypt",
        27.78144,
        30.80358,
        "onb",
        "https://api.onb.ac.at/iiif/image/v3/10079B49/uk4nGb4kQHkbJhjU/full/max/0/default.jpg",
        "https://viewer.onb.ac.at/10079B49",
        "canvas-2",
    ),
    (
        "Diem_VindIII_100",
        "P.Vind.inv. A.Ch. 25002 b recto",
        "13th–14th c. CE",
        "1000_1500",
        "Chancery decree (tawqīʿ / amr mubārak)",
        "al-Ušmūnayn",
        "Egypt",
        27.78144,
        30.80358,
        "onb",
        "https://api.onb.ac.at/iiif/image/v3/1006B99D/uk4nGb4kQHe3msbC/full/max/0/default.jpg",
        "https://viewer.onb.ac.at/1006B99D",
        "canvas-1",
    ),
    (
        "Thung_CPR_110",
        "P.Vind.inv. A.Ch. 23050 recto",
        "1276 CE",
        "1000_1500",
        "Official court testimony and property-valuation protocol",
        "al-Ušmūnayn",
        "Egypt",
        27.78144,
        30.80358,
        "onb",
        "https://api.onb.ac.at/iiif/image/v3/1009ECCD/2MhDcsARXUHqFEDdTWZuZihbKpop/full/max/0/default.jpg",
        "https://viewer.onb.ac.at/1009ECCD",
        "canvas-1",
    ),
    (
        "Thung_CPR_450",
        "P.Vind.inv. A.Ch. 10440 recto",
        "1470 CE",
        "1000_1500",
        "Official legal receipt (iqrār bi-qabḍ)",
        "Cairo",
        "Egypt",
        30.06263,
        31.24967,
        "onb",
        "https://api.onb.ac.at/iiif/image/v3/1004C628/2MhDcsAJHE9yqiCcueWkuYhshJbp/full/max/0/default.jpg",
        "https://viewer.onb.ac.at/1004C628",
        "canvas-1",
    ),
    (
        "Asali_Haram_II_70",
        "Haram al-Sharif no. 467 (Asali II, doc. 7)",
        "1393 CE",
        "1000_1500",
        "Mamluk judicial estate inventory (ḥaṣr al-irth)",
        "Jerusalem",
        "Palestine",
        31.7781,
        35.2360,
        "archive-org-pdf",
        "pdf-page-43",
        ASALI_IA_URL,
        "pdf-page-43",
    ),
    (
        "Asali_Haram_II_230",
        "Haram al-Sharif no. 292 (Asali II, doc. 23)",
        "1382 CE",
        "1000_1500",
        "Mamluk judicial attestation (ishhād)",
        "Jerusalem",
        "Palestine",
        31.7781,
        35.2360,
        "archive-org-pdf",
        "pdf-page-79",
        ASALI_IA_URL,
        "pdf-page-79",
    ),
    (
        "Asali_Haram_II_300re",
        "Haram al-Sharif no. 186 recto (Asali II, doc. 30)",
        "1387 CE",
        "1000_1500",
        "Mamluk judicial acknowledgment (iqrār)",
        "Jerusalem",
        "Palestine",
        31.7781,
        35.2360,
        "archive-org-pdf",
        "pdf-page-95",
        ASALI_IA_URL,
        "pdf-page-95",
    ),
    (
        "Asali_Haram_II_300ve",
        "Haram al-Sharif no. 186 verso (Asali II, doc. 30)",
        "1387 CE",
        "1000_1500",
        "Mamluk judicial receipt endorsement (qabḍ)",
        "Jerusalem",
        "Palestine",
        31.7781,
        35.2360,
        "archive-org-pdf",
        "pdf-page-96",
        ASALI_IA_URL,
        "pdf-page-96",
    ),
    (
        "Asali_Haram_II_360",
        "Haram al-Sharif no. 192 (Asali II, doc. 36)",
        "1388 CE",
        "1000_1500",
        "Mamluk judicial receipt acknowledgment (iqrār bi-qabḍ)",
        "Jerusalem",
        "Palestine",
        31.7781,
        35.2360,
        "archive-org-pdf",
        "pdf-page-108",
        ASALI_IA_URL,
        "pdf-page-108",
    ),
    (
        "Asali_Haram_II_370",
        "Haram al-Sharif no. 183 (Asali II, doc. 37)",
        "1388 CE",
        "1000_1500",
        "Mamluk judicial receipt acknowledgment (iqrār bi-qabḍ)",
        "Jerusalem",
        "Palestine",
        31.7781,
        35.2360,
        "archive-org-pdf",
        "pdf-page-110",
        ASALI_IA_URL,
        "pdf-page-110",
    ),
    (
        "Asali_Haram_II_451",
        "Haram al-Sharif no. 706 (Asali II, doc. 45)",
        "1395 CE",
        "1000_1500",
        "Mamluk chancery/judicial protocol (maḥḍar on a mithāl)",
        "Jerusalem",
        "Palestine",
        31.7781,
        35.2360,
        "archive-org-pdf",
        "pdf-page-130",
        ASALI_IA_URL,
        "pdf-page-130",
    ),
)


def _extract_apd_lines(raw_html: bytes, papname: str) -> str:
    html = raw_html.decode("utf-8", "replace")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    lines: list[str] = []
    for r in rows:
        if 'class="six"' in r or "Please quote" in r or "Further name" in r or "TM Geo=" in r:
            continue
        tds = re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)
        ar_tds = [td for td in tds if re.search(r"[\u0600-\u06FF]", td)]
        if not ar_tds:
            continue
        t = re.sub(r"<[^>]+>", " ", ar_tds[0])
        t = htmllib.unescape(t)
        t = BIDI_RE.sub("", t).replace("\xa0", " ")
        t = re.sub(r"\s+", " ", t).strip()
        if t:
            lines.append(t)
    full = unicodedata.normalize("NFC", "\n".join(lines)) + "\n"
    for ch in full:
        if ch in FORBIDDEN_CHARS:
            raise ValueError(f"{papname}: forbidden char {ch!r}")
        if not (
            ch.isspace()
            or ("\u0600" <= ch <= "\u06FF")
            or ("\u0750" <= ch <= "\u077F")
            or ("\uFB50" <= ch <= "\uFDFF")
            or ("\uFE70" <= ch <= "\uFEFF")
        ):
            raise ValueError(f"{papname}: non-Arabic code point U+{ord(ch):04X} ({ch!r})")
    nchars = sum(1 for c in full if not c.isspace())
    if len(lines) < 4 or nchars < 100:
        raise ValueError(f"{papname}: too short (lines={len(lines)}, chars={nchars})")
    return full


def cmd_render_haram(pdf_path: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for row in PAGES:
        papname, host, ref = row[0], row[9], row[10]
        if host != "archive-org-pdf":
            continue
        pnum = int(ref.split("-")[-1])
        prefix = out_dir / f"_tmp_{papname}"
        subprocess.run(
            ["pdftoppm", "-png", "-r", "300", "-f", str(pnum), "-l", str(pnum), str(pdf_path), str(prefix)],
            check=True,
        )
        matches = sorted(out_dir.glob(f"_tmp_{papname}-*.png"))
        if len(matches) != 1:
            raise RuntimeError(f"Expected 1 rendered PNG for {papname} page {pnum}, got {matches}")
        im = Image.open(matches[0]).convert("RGB")
        im.save(out_dir / f"{papname}.jpg", format="JPEG", quality=92, optimize=False)
        matches[0].unlink()
        print(f"Rendered {papname}.jpg ({im.size[0]}x{im.size[1]})")


def cmd_stage(raw_dir: Path, stage_dir: Path) -> None:
    images_out = stage_dir / "images"
    truth_out = stage_dir / "truth"
    images_out.mkdir(parents=True, exist_ok=True)
    truth_out.mkdir(parents=True, exist_ok=True)

    entries = []
    seen_img: set[str] = set()
    seen_txt: set[str] = set()
    for (
        papname,
        inv,
        date_label,
        era_bucket,
        kind,
        city,
        country,
        lat,
        lon,
        host,
        img_url,
        item_url,
        clabel,
    ) in PAGES:
        img_path = raw_dir / "images" / f"{papname}.jpg"
        html_path = raw_dir / "truth_html" / f"{papname}.html"
        if not img_path.exists():
            raise FileNotFoundError(f"Missing image: {img_path}")
        if not html_path.exists():
            raise FileNotFoundError(f"Missing APD HTML: {html_path}")

        img_bytes = img_path.read_bytes()
        with Image.open(img_path) as im:
            width, height = im.size
        truth_text = _extract_apd_lines(html_path.read_bytes(), papname)
        truth_bytes = truth_text.encode("utf-8")

        img_sha = sha256(img_bytes).hexdigest()
        txt_sha = sha256(truth_bytes).hexdigest()
        if img_sha in seen_img:
            raise ValueError(f"Duplicate image SHA-256 on {papname}")
        if txt_sha in seen_txt:
            raise ValueError(f"Duplicate truth SHA-256 on {papname}")
        seen_img.add(img_sha)
        seen_txt.add(txt_sha)

        (images_out / f"{papname}.jpg").write_bytes(img_bytes)
        (truth_out / f"{papname}.txt").write_bytes(truth_bytes)

        entries.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": papname,
                "collection": COLLECTION,
                "language": "Arabic",
                "script": "Arab",
                "kind": f"Handwritten paper ({kind})",
                "era": date_label,
                "era_bucket": era_bucket,
                "publication_city": "al-Ušmūnayn, Cairo, and Jerusalem",
                "findspot": city,
                "publication_country": "Egypt / Palestine",
                "lat": lat,
                "lon": lon,
                "shelfmark": inv,
                "material": "paper",
                "host": host,
                "canvas_label": clabel,
                "width": width,
                "height": height,
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
                "truth_chars": len(truth_text.replace("\n", "")),
                "truth_lines": len(truth_text.splitlines()),
                "image_url": img_url,
                "item_url": item_url,
                "reference_url": f"{APD_BASE}/show2.jsp?papname={papname}&line=1",
                "gt_tier": "external-human-verified",
                "licence": LICENCE,
                "licence_permits_images": False,
                "publish_image": False,
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
            }
        )

    manifest_p = stage_dir / "manifest.jsonl"
    manifest_p.write_text(
        "".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in entries),
        encoding="utf-8",
    )
    digest = gt.draw_digest(entries)
    total_lines = sum(e["truth_lines"] for e in entries)
    total_chars = sum(e["truth_chars"] for e in entries)
    print(f"STAGED {STRATUM}: {len(entries)} pages, {total_lines} lines, {total_chars} chars, draw_digest={digest}")


def cmd_freeze(stage_dir: Path, manifest_ext: Path, kept_dir: Path) -> None:
    ext_rows = [json.loads(line) for line in manifest_ext.read_text(encoding="utf-8").splitlines() if line.strip()]
    new_rows = [
        json.loads(line) for line in (stage_dir / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    existing_imgs = {r["image_sha256"] for r in ext_rows if "image_sha256" in r}
    existing_txts = {r["truth_sha256"] for r in ext_rows if "truth_sha256" in r}
    existing_keys = {(r.get("source"), r.get("page_id")) for r in ext_rows}
    if any(r["stratum"] == STRATUM for r in ext_rows):
        raise ValueError(f"{STRATUM} already present in {manifest_ext}")
    for r in new_rows:
        if r["image_sha256"] in existing_imgs:
            raise ValueError(f"image_sha256 collision on {r['page_id']}")
        if r["truth_sha256"] in existing_txts:
            raise ValueError(f"truth_sha256 collision on {r['page_id']}")
        if (r["source"], r["page_id"]) in existing_keys:
            raise ValueError(f"(source, page_id) collision on {r['page_id']}")

    kept_dir.mkdir(parents=True, exist_ok=True)
    for r in new_rows:
        pid = r["page_id"]
        (kept_dir / f"{pid}.jpg").write_bytes((stage_dir / "images" / f"{pid}.jpg").read_bytes())
        (kept_dir / f"{pid}.txt").write_bytes((stage_dir / "truth" / f"{pid}.txt").read_bytes())

    manifest_ext.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in ext_rows + new_rows),
        encoding="utf-8",
    )
    print(f"FROZEN {STRATUM}: appended {len(new_rows)} rows (total={len(ext_rows) + len(new_rows)})")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    prh = sub.add_parser("render-haram")
    prh.add_argument("pdf_path", type=Path)
    prh.add_argument("out_dir", type=Path)
    ps = sub.add_parser("stage")
    ps.add_argument("raw_dir", type=Path)
    ps.add_argument("stage_dir", type=Path)
    pf = sub.add_parser("freeze")
    pf.add_argument("stage_dir", type=Path)
    pf.add_argument("manifest_ext", type=Path)
    pf.add_argument("kept_dir", type=Path)
    args = ap.parse_args()
    if args.cmd == "render-haram":
        cmd_render_haram(args.pdf_path, args.out_dir)
    elif args.cmd == "stage":
        cmd_stage(args.raw_dir, args.stage_dir)
    elif args.cmd == "freeze":
        cmd_freeze(args.stage_dir, args.manifest_ext, args.kept_dir)


if __name__ == "__main__":
    main()
