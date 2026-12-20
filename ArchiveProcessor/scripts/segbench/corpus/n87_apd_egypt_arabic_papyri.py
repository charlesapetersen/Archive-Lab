#!/usr/bin/env python3
"""Freeze N87: 21 early Egyptian Arabic documentary papyri & paper documents (701–1000 CE, APD + ONB/CUDL IIIF)."""
from __future__ import annotations

import argparse
from hashlib import sha256
import html as htmllib
from io import BytesIO
import json
from pathlib import Path
import re
import ssl
import time
import unicodedata
from urllib.request import Request, urlopen

from PIL import Image

import extension_manifest as ext
import gt_integrity as gt

STRATUM = "N87"
SOURCE = "apd-onb-cudl-egypt-arabic-papyri"
APD_BASE = "https://www.apd.gwi.uni-muenchen.de/apd"
COLLECTION = "Early Egyptian Arabic Documentary Papyri & Paper Documents (701–1000 CE, Austrian National Library & Cambridge University Digital Library / Arabic Papyrology Database)"

LICENCE = (
    "Transcriptions: The Arabic Papyrology Database (APD, LMU München, www.naher-osten.lmu.de/apd; "
    "published scholarly editions by Diem, Frantz-Murphy, Grohmann, Jahn, Karabacek, Khan, Khoury, Rāġib, Thung). "
    "Digital images: Österreichische Nationalbibliothek (ONB Vienna, Papyrussammlung, P.Vind.inv. A.P./A.Ch., IIIF v3) "
    "and Cambridge University Digital Library (CUDL, Michaelides Collection, P.Michael.inv., IIIF); "
    "research use only, bench images stay outside the published bench (publish_image: false)."
)
CONVENTION = (
    "Single documentary side (recto or verso, visually verified against the IIIF canvas) of an early Egyptian "
    "Arabic papyrus (12 items) or early paper document (9 items) dated 701–1000 CE (0_1000), paired with its "
    "published scholarly edition in the Arabic Papyrology Database (APD). Original-script Arabic Unicode only "
    "(NFC-normalized, bidi control characters stripped, HTML entities decoded, trailing line numbers stripped, "
    "internal whitespace collapsed to single spaces; zero transliteration, zero LLM edits). "
    "Strict cleanliness gate: zero lacunae (*), zero editorial brackets or punctuation, zero APD paleographic "
    "sigla (÷, ø, θ), zero Latin letters, zero non-Arabic code points, >= 4 lines, >= 100 non-space characters. "
    "Excludes canonical/scriptural protocol stamps (CPR III 278/325) and multi-side scans. "
    "ONB images fetched verbatim at IIIF v3 /full/max/0/default.jpg; CUDL images at /full/2000,/0/default.jpg."
)
CONTAMINATION = (
    "Not a CHURRO-DS source; see the N87 pre-freeze CHURRO-DS audit record. "
    "Excluded: any Arabic papyrology HTR/VLM model trained on ONB P.Vind.inv. A.P./A.Ch. or CUDL P.Michael.inv. "
    "images/transcriptions from the Arabic Papyrology Database."
)

BIDI_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]")
FORBIDDEN_CHARS = set("*[](){}<>⟦⟧?…/\\÷øθ")

# (papname, inv, material, date_label, kind, city, lat, lon, host, image_url, item_url, canvas_label)
PAGES = (
    ('Khoury_Chrest_I_190', 'P.Vind.inv. A.P. 659 recto', 'papyrus', '701 - 800 CE', 'Divorce document', 'Madīnat al-Fayyūm', 30.84285, 31.10665, 'onb', 'https://api.onb.ac.at/iiif/image/v3/100AF835/53FJVEzPxa5eWWrHvEU2YSHGA/full/max/0/default.jpg', 'https://viewer.onb.ac.at/100AF835', 'canvas-1'),
    ('Grohmann_World_p_162', 'P.Vind.inv. A.P. 88 recto', 'papyrus', '701 - 800 CE', 'Business letter', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/10075BD5/D2sFBSDjfe7xvcLvTFZuFC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/10075BD5', 'canvas-1'),
    ('Thung_CPR_360', 'P.Vind.inv. A.P. 726 verso', 'papyrus', '701 - 800 CE', 'Letter / guarantee', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1008F627/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1008F627', 'canvas-1'),
    ('Diem_CPR_16_21', 'P.Vind.inv. A.P. 1216 bis verso', 'papyrus', '801 - 900 CE', 'Business letter', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1009D077/uk4nGb4kQHkbJhjU/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1009D077', 'canvas-2'),
    ('Grohmann_TWAe_5', 'P.Vind.inv. A.P. 3375 recto', 'papyrus', '801 - 900 CE', 'Business letter; registration', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/10098C1E/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/10098C1E', 'canvas-1'),
    ('Khan_Development_3_verso', 'P.Michael.inv. A 767 verso', 'papyrus', '801 - 900 CE', 'Petition', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'cudl', 'https://images.lib.cam.ac.uk/iiif/MS-MICH-PAP-A-00767-000-00001.jp2/full/2000,/0/default.jpg', 'https://cudl.lib.cam.ac.uk/view/MS-MICH-PAP-A-00767/1', '1r'),
    ('Khoury_Chrest_II_180', 'P.Michael.inv. B 94 b recto', 'papyrus', '801 - 900 CE', 'Contract of sale', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'cudl', 'https://images.lib.cam.ac.uk/iiif/MS-MICH-PAP-B-00094-000-00005.jp2/full/2000,/0/default.jpg', 'https://cudl.lib.cam.ac.uk/view/MS-MICH-PAP-B-00094/5', '3r'),
    ('Khoury_Chrest_II_370', 'P.Vind.inv. A.P. 8718 verso', 'papyrus', '801 - 900 CE', 'Written obligation', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/10079BC0/uk4nGb4kQHkbJhjU/full/max/0/default.jpg', 'https://viewer.onb.ac.at/10079BC0', 'canvas-2'),
    ('Jahn_JBW_13', 'P.Vind.inv. A.P. 15841 verso', 'papyrus', '801 - 900 CE', 'Private letter; deed', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1006D814/uk4nGb4kQHkbJhjU/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1006D814', 'canvas-2'),
    ('Khoury_Chrest_II_70', 'P.Vind.inv. A.P. 10489 recto', 'papyrus', '889 CE', 'Written obligation', 'al-Ušmūnayn', 27.78144, 30.80358, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1006D8C6/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1006D8C6', 'canvas-1'),
    ('Ragib_Vente_50', 'P.Michael.inv. B 152 recto', 'papyrus', '896 CE', 'Contract of sale', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'cudl', 'https://images.lib.cam.ac.uk/iiif/MS-MICH-PAP-B-00152-000-00001.jp2/full/2000,/0/default.jpg', 'https://cudl.lib.cam.ac.uk/view/MS-MICH-PAP-B-00152/1', '1r'),
    ('Diem_VindIII_230', 'P.Vind.inv. A.Ch. 28034 recto', 'paper', '901 - 1000 CE', 'Official letter', 'Anṣinā', 27.80869, 30.87586, 'onb', 'https://api.onb.ac.at/iiif/image/v3/100506F0/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/100506F0', 'canvas-1'),
    ('Diem_Vind_III_190', 'P.Vind.inv. A.Ch. 14207 verso', 'paper', '901 - 1000 CE', 'Order for payment or delivery', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/10095162/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/10095162', 'canvas-1'),
    ('Diem_Vind_II_191', 'P.Vind.inv. A.Ch. 1587 verso', 'paper', '901 - 1000 CE', 'Private letter', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1007D996/uk4nGb4kQHkbJhjU/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1007D996', 'canvas-2'),
    ('Khoury_Chrest_II_790', 'P.Vind.inv. A.Ch. 6765 recto', 'paper', '901 - 1000 CE', 'Official letter', 'al-Ušmūnayn', 27.78144, 30.80358, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1006BF1C/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1006BF1C', 'canvas-1'),
    ('Frantz-Murphy_CPR_XXI_770', 'P.Vind.inv. A.P. 13995 recto', 'papyrus', '923 - 924 CE', 'Receipt for payment or delivery', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1006F4EE/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1006F4EE', 'canvas-1'),
    ('Diem_Vind_I_270', 'P.Vind.inv. A.Ch. 8310 verso', 'paper', '940 - 941 CE', 'Order for payment or delivery', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/10050785/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/10050785', 'canvas-1'),
    ('Khoury_Chrest_I_620', 'P.Vind.inv. A.Ch. 7507 verso', 'paper', '945 CE', 'Lease', 'al-Ušmūnayn', 27.78144, 30.80358, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1006BFF9/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1006BFF9', 'canvas-1'),
    ('Karabacek_Papier_1', 'P.Vind.inv. A.Ch. 12172 recto', 'paper', '950 CE', 'Order for payment or delivery', 'Egypt (exact findspot unrecorded)', 30.06263, 31.24967, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1007291C/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1007291C', 'canvas-1'),
    ('Thung_CPR_27', 'P.Vind.inv. A.Ch. 12189 recto', 'paper', '956 CE', 'Written obligation', 'al-Ušmūnayn', 27.78144, 30.80358, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1008E11E/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1008E11E', 'canvas-1'),
    ('Diem_Vind_III_760', 'P.Vind.inv. A.Ch. 12317 verso', 'paper', '999 - 1000 CE', 'Official letter', 'al-Ušmūnayn', 27.78144, 30.80358, 'onb', 'https://api.onb.ac.at/iiif/image/v3/1009C681/uk4nGb4kQHe3msbC/full/max/0/default.jpg', 'https://viewer.onb.ac.at/1009C681', 'canvas-1'),
)


def _ssl_ctx() -> ssl.SSLContext:
    ctx = ssl.create_default_context()
    ctx.options |= getattr(ssl, "OP_LEGACY_SERVER_CONNECT", 0x4)
    ctx.set_ciphers("DEFAULT:@SECLEVEL=1")
    return ctx


def _fetch_bytes(url: str, ctx: ssl.SSLContext, retries: int = 6) -> bytes:
    for attempt in range(retries):
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0 ArchiveSuiteBench/1.0", "Connection": "close"})
            with urlopen(req, timeout=30, context=ctx) as resp:
                return resp.read()
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"Unreachable: {url}")


def _extract_apd_lines(raw_html: bytes, papname: str) -> str:
    html = raw_html.decode("utf-8", "replace")
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    lines: list[str] = []
    for r in rows:
        if 'class="six"' in r or "Please quote" in r or "Further name" in r or "TM Geo=" in r:
            continue
        if "&#x202E;" in r or "&#x202e;" in r or re.search(r"[\u0600-\u06FF]", r):
            t = re.sub(r"<[^>]+>", " ", r)
            t = htmllib.unescape(t)
            t = BIDI_RE.sub("", t).replace("\xa0", " ")
            t = re.sub(r"\s+", " ", t).strip()
            t = re.sub(r"\s+\d+[a-z]?$", "", t).strip()
            if t and re.search(r"[\u0600-\u06FF]", t):
                lines.append(unicodedata.normalize("NFC", t))
    if len(lines) < 4:
        raise ValueError(f"{papname}: expected >=4 lines, got {len(lines)}")
    text = "\n".join(lines) + "\n"
    for ch in text:
        if ch in "\n ":
            continue
        if ch in FORBIDDEN_CHARS:
            raise ValueError(f"{papname}: forbidden char {ch!r}")
        if not ("\u0600" <= ch <= "\u06FF"):
            raise ValueError(f"{papname}: non-Arabic char {ch!r} (U+{ord(ch):04X})")
    nospace = len(re.sub(r"\s", "", text))
    if nospace < 100:
        raise ValueError(f"{papname}: expected >=100 non-space chars, got {nospace}")
    return text


def cmd_fetch(raw_dir: Path) -> None:
    ctx = _ssl_ctx()
    img_dir = raw_dir / "images"
    txt_dir = raw_dir / "apd_html"
    img_dir.mkdir(parents=True, exist_ok=True)
    txt_dir.mkdir(parents=True, exist_ok=True)
    for row in PAGES:
        papname, _inv, _mat, _dt, _kind, _city, _lat, _lon, _host, img_url, _item, _clabel = row
        html_p = txt_dir / f"{papname}.html"
        if not html_p.exists() or html_p.stat().st_size < 500:
            apd_url = f"{APD_BASE}/papyrustext.jsp?papname={papname}"
            html_p.write_bytes(_fetch_bytes(apd_url, ctx))
        img_p = img_dir / f"{papname}.jpg"
        if not img_p.exists() or img_p.stat().st_size < 5000:
            data = _fetch_bytes(img_url, ctx)
            img_p.write_bytes(data)
        print(f"OK {papname}: img={img_p.stat().st_size}B html={html_p.stat().st_size}B")


def cmd_stage(raw_dir: Path, stage_dir: Path) -> None:
    entries: list[dict] = []
    images_out = stage_dir / "images"
    truth_out = stage_dir / "truth"
    images_out.mkdir(parents=True, exist_ok=True)
    truth_out.mkdir(parents=True, exist_ok=True)
    seen_img: set[str] = set()
    seen_txt: set[str] = set()

    for row in PAGES:
        papname, inv, material, date_label, kind, city, lat, lon, host, img_url, item_url, clabel = row
        img_bytes = (raw_dir / "images" / f"{papname}.jpg").read_bytes()
        html_bytes = (raw_dir / "apd_html" / f"{papname}.html").read_bytes()
        truth_text = _extract_apd_lines(html_bytes, papname)
        truth_bytes = truth_text.encode("utf-8")

        im = Image.open(BytesIO(img_bytes))
        width, height = im.size
        img_sha = sha256(img_bytes).hexdigest()
        txt_sha = sha256(truth_bytes).hexdigest()
        if img_sha in seen_img:
            raise ValueError(f"Duplicate image SHA-256 on {papname}")
        if txt_sha in seen_txt:
            raise ValueError(f"Duplicate truth SHA-256 on {papname}")
        seen_img.add(img_sha)
        seen_txt.add(txt_sha)

        page_id = papname
        (images_out / f"{page_id}.jpg").write_bytes(img_bytes)
        (truth_out / f"{page_id}.txt").write_bytes(truth_bytes)

        entries.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "collection": COLLECTION,
            "language": "Arabic",
            "script": "Arab",
            "kind": f"Handwritten {material} ({kind.lower()})",
            "era": date_label,
            "era_bucket": "0_1000",
            "publication_city": "Egypt",
            "findspot": city,
            "publication_country": "Egypt",
            "lat": lat,
            "lon": lon,
            "shelfmark": inv,
            "material": material,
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
        })

    manifest_p = stage_dir / "manifest.jsonl"
    manifest_p.write_text("".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in entries), encoding="utf-8")
    digest = gt.draw_digest(entries)
    total_lines = sum(e["truth_lines"] for e in entries)
    total_chars = sum(e["truth_chars"] for e in entries)
    print(f"STAGED {STRATUM}: {len(entries)} pages, {total_lines} lines, {total_chars} chars, draw_digest={digest}")


def cmd_freeze(stage_dir: Path, manifest_ext: Path, kept_dir: Path) -> None:
    ext_rows = [json.loads(line) for line in manifest_ext.read_text(encoding="utf-8").splitlines() if line.strip()]
    new_rows = [json.loads(line) for line in (stage_dir / "manifest.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]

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

    ext.append_rows(manifest_ext, new_rows) if hasattr(ext, "append_rows") else manifest_ext.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in ext_rows + new_rows),
        encoding="utf-8",
    )
    print(f"FROZEN {STRATUM}: appended {len(new_rows)} rows (total={len(ext_rows) + len(new_rows)})")


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    pf = sub.add_parser("fetch")
    pf.add_argument("raw_dir", type=Path)
    ps = sub.add_parser("stage")
    ps.add_argument("raw_dir", type=Path)
    ps.add_argument("stage_dir", type=Path)
    pr = sub.add_parser("freeze")
    pr.add_argument("stage_dir", type=Path)
    pr.add_argument("manifest_ext", type=Path)
    pr.add_argument("kept_dir", type=Path)
    args = ap.parse_args()
    if args.cmd == "fetch":
        cmd_fetch(args.raw_dir)
    elif args.cmd == "stage":
        cmd_stage(args.raw_dir, args.stage_dir)
    elif args.cmd == "freeze":
        cmd_freeze(args.stage_dir, args.manifest_ext, args.kept_dir)


if __name__ == "__main__":
    main()
