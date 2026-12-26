#!/usr/bin/env python3
"""Stage N421: Giacomo Leopardi, La virtù indiana (autograph MS, 1811).

Closes Tier 1.a Italian slot ``it-hw-19c-literary-drafts`` (19c–early 20c
Italian literary autograph drafts & scholarly notebooks) with 12 full-page,
high-resolution RGB autograph manuscript scans (~9,600 chars) from Giacomo
Leopardi's 1811 tragedy *La virtù indiana* (MS Ital 73, Houghton Library,
Harvard University), spanning the *Prefazione*, *Argomento*, and *Atti I–III*.

Sources:
- Images: Wikimedia Commons DjVu
  ``Leopardi - La virtù indiana, manoscritto, 1811.djvu``
  (103,307,340 bytes, SHA-1 ``ce7e18ee2eb6773174a679719e9e547f90af3bca``,
  SHA-256 ``cc6142c80983bfe140c0282586bb2c41f27d8e6c1dfa8e49c43f75bb07a31c61``,
  70 pages, 2405x3396 native scan, Public Domain; Houghton Library,
  Harvard University, MS Ital 73).
- Transcriptions: Italian Wikisource
  ``Indice:Leopardi - La virtù indiana, manoscritto, 1811.djvu``
  (all 12 selected pages double-proofread ``pagequality level="4"`` by human
  editors, CC BY-SA 4.0).

GT policy (Tier 2 reference, external-human-unreviewed):
- Normalized-diplomatic 19c Italian autograph transcription per
  ``it.wikisource`` ``level="4"`` conventions: ``{{Ec|diplomatic|modern}}``
  unwrapped to the manuscript spelling; ``<noinclude>`` headers/footers,
  editorial ``<ref>`` notes, ``{{R|...}}`` verse counters, and
  ``{{poem t}}`` alignment prefixes (``+``, ``+<N>``) stripped; wiki italic
  markup (``''``) and layout templates unwrapped; Unicode NFC normalized.
- Visual pixel inspection of every rendered PNG (contact sheet) confirmed all
  12 pages are upright, unclipped, high-contrast, and cleanly legible.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import unicodedata
from PIL import Image

STRATUM = "N421"
SOURCE = "it-leopardi-virtu-1811"
WORK_URL = "https://commons.wikimedia.org/wiki/File:Leopardi_-_La_virt%C3%B9_indiana,_manoscritto,_1811.djvu"
DJVU_URL = "https://upload.wikimedia.org/wikipedia/commons/b/b9/Leopardi_-_La_virt%C3%B9_indiana%2C_manoscritto%2C_1811.djvu"
WS_INDEX_URL = "https://it.wikisource.org/wiki/Indice:Leopardi_-_La_virt%C3%B9_indiana,_manoscritto,_1811.djvu"
DJVU_NAME = "Leopardi_La_virtu_indiana_1811.djvu"
COLLECTION = (
    "Giacomo Leopardi, La virtù indiana (Recanati, 1811), autograph manuscript "
    "MS Ital 73, Houghton Library, Harvard University, via Wikimedia Commons DjVu; "
    "transcribed and double-proofread (level=4) on Italian Wikisource (CC BY-SA 4.0)."
)
LICENCE = (
    "Images: Public domain 1811 autograph manuscript (Houghton Library, Harvard University, "
    "MS Ital 73, via Wikimedia Commons; publish_image=false conservatively); "
    "Transcription: Italian Wikisource pagequality level=4 (CC BY-SA 4.0)."
)

# (djvu_page, ms_label, section_desc)
PAGES = [
    (9,  "p001", "Prefazione (opening)"),
    (10, "p002", "Prefazione (Algarotti/Horace quotation on three acts)"),
    (11, "p003", "Prefazione (Racine, Voltaire, and Italian theater)"),
    (13, "p005", "Argomento (historical background, Koulikam and Muhamed)"),
    (17, "p009", "Atto Primo, Scena Prima (Muhamed e Nizam)"),
    (19, "p011", "Atto Primo, Scena Seconda (Nizam e Ibraimo)"),
    (25, "p017", "Atto Primo, Scena Quinta (Nizam e Osnam)"),
    (31, "p023", "Atto Secondo (battle & valor monologue)"),
    (38, "p030", "Atto Secondo, Scena Terza (Amet-Schah)"),
    (45, "p037", "Atto Terzo, Scena Ottava (death of father / Nizam)"),
    (51, "p043", "Atto Terzo (confrontation & accusation)"),
    (57, "p049", "Atto Terzo, Scena Quinta (Zarak solo)"),
]


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha1_file(path: pathlib.Path) -> str:
    h = hashlib.sha1()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _unwrap_simple_templates(text: str) -> str:
    # Remove line-number markers {{R|123}} and spacing templates {{spazi|60}}
    text = re.sub(r"\{\{R\|[^}]*\}\}", "", text)
    text = re.sub(r"\{\{spazi\|[^}]*\}\}", "", text)
    # Remove named layout params like |l=80% inside {{Blocco centrato|...|l=80%}}
    text = re.sub(r"\|l=\d+%", "", text)
    # Remove [[File:...]] / wikilinks keeping display text if any
    text = re.sub(r"\[\[[^|\]]*\|([^\]]*)\]\]?", r"\1", text)
    # Keep diplomatic manuscript reading in {{Ec|diplomatic|modern}}
    text = re.sub(r"\{\{Ec\|([^|}]*)\|[^}]*\}\}", r"\1", text)
    # Keep visible display text in {{AutoreCitato|target|display}} / {{TestoCitato|target|display}}
    text = re.sub(r"\{\{(?:AutoreCitato|TestoCitato)\|[^|}]*\|([^}]*)\}\}", r"\1", text)
    text = re.sub(r"\{\{(?:AutoreCitato|TestoCitato)\|([^}]*)\}\}", r"\1", text)

    # Iteratively unwrap nested layout templates
    layout_pat = re.compile(
        r"\{\{(?:Centrato|Blocco centrato|x-larger|larger|poem t|small|sc|SmallCaps)\|([^{}]*)\}\}"
    )
    for _ in range(8):
        new_text = layout_pat.sub(r"\1", text)
        if new_text == text:
            break
        text = new_text
    return text


def extract_ws_text(raw_wikitext: str, page_num: int) -> str:
    # Remove <noinclude>...</noinclude> header/footer blocks
    body = re.sub(r"<noinclude>.*?</noinclude>", "", raw_wikitext, flags=re.S)
    # Remove editorial <ref>...</ref> notes (not written in manuscript body)
    body = re.sub(r"<ref[^>]*>.*?</ref>", "", body, flags=re.S)
    # Remove <poem> tags before unwrapping templates (avoids nesting issues)
    body = re.sub(r"</?poem[^>]*>", "", body)
    # Unwrap templates (outermost after inner ones collapse)
    body = _unwrap_simple_templates(body)
    body = body.replace("''", "")
    # Remove {{poem t}} indentation prefixes like "+Or", "+13Omai", "\t+8"
    body = re.sub(
        r"(?:^|[\n\t ])\+\d*(?=[A-Za-zÀ-ÿ'‘“(\[])",
        lambda m: m.group(0)[0] if m.group(0)[0] in "\n\t " else "",
        body,
    )
    # Verify no stray wiki/template/HTML markup remains (stage directions use [...])
    if re.search(r"[{}<>|]", body):
        raise ValueError(f"Unexpected markup remaining on p{page_num:02d}: {body[:300]}")
    # Normalize whitespace while keeping verse/paragraph line breaks
    lines = []
    for raw_line in body.splitlines():
        ln = re.sub(r"[ \t]+", " ", raw_line).strip()
        if ln:
            lines.append(ln)
    text = "\n".join(lines) + "\n"
    return unicodedata.normalize("NFC", text)


def render_page(djvu_path: pathlib.Path, page_num: int, out_png: pathlib.Path) -> tuple[int, int]:
    tmp_ppm = out_png.with_suffix(".ppm")
    subprocess.run(["ddjvu", "-format=ppm", f"-page={page_num}", str(djvu_path), str(tmp_ppm)], check=True)
    with Image.open(tmp_ppm) as im:
        im.save(out_png, "PNG")
        size = im.size
    tmp_ppm.unlink()
    return size


def stage(raw_dir: pathlib.Path, out_dir: pathlib.Path) -> None:
    if out_dir.exists():
        raise FileExistsError(f"Refusing to overwrite existing out_dir: {out_dir}")
    pages_out = out_dir / "pages"
    pages_out.mkdir(parents=True, exist_ok=True)

    djvu_path = raw_dir / DJVU_NAME
    ws_dir = raw_dir / "ws"
    ws_meta_path = raw_dir / "ws_meta.json"
    if not djvu_path.exists():
        raise FileNotFoundError(f"Missing DjVu: {djvu_path}")
    ws_meta = json.loads(ws_meta_path.read_text(encoding="utf-8")) if ws_meta_path.exists() else {}

    raw_sha1 = sha1_file(djvu_path)
    raw_sha256 = sha256_file(djvu_path)

    manifest_rows = []
    total_chars = 0
    for page_num, ms_label, desc in PAGES:
        wiki_path = ws_dir / f"p{page_num:02d}.wiki"
        raw_wt = wiki_path.read_text(encoding="utf-8")
        if 'pagequality level="4"' not in raw_wt:
            raise ValueError(f"Page {page_num} is not double-proofread level=4!")

        text = extract_ws_text(raw_wt, page_num)
        total_chars += len(text.strip())

        page_id = f"virtu1811-p{page_num:02d}"
        img_rel = f"pages/{SOURCE}__{page_id}.png"
        txt_rel = f"pages/{SOURCE}__{page_id}.txt"
        dst_png = out_dir / img_rel
        dst_txt = out_dir / txt_rel

        width, height = render_page(djvu_path, page_num, dst_png)
        dst_txt.write_text(text, encoding="utf-8")

        meta_entry = ws_meta.get(str(page_num), {})
        revid = meta_entry.get("revid")
        ref_url = (
            f"https://it.wikisource.org/wiki/Special:PermanentLink/{revid}"
            if revid
            else f"https://it.wikisource.org/wiki/Pagina:Leopardi_-_La_virt%C3%B9_indiana,_manoscritto,_1811.djvu/{page_num}"
        )
        ref_sha256 = meta_entry.get("sha256") or hashlib.sha256(raw_wt.encode("utf-8")).hexdigest()

        manifest_rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "language": "Italian",
            "script": "Latn",
            "doc_type": "handwriting",
            "era": "1811",
            "kind": f"Early 19c Italian literary autograph manuscript ({desc})",
            "collection": COLLECTION,
            "work_url": WORK_URL,
            "image_url": DJVU_URL,
            "item_url": f"https://it.wikisource.org/wiki/Pagina:Leopardi_-_La_virt%C3%B9_indiana,_manoscritto,_1811.djvu/{page_num}",
            "reference_url": ref_url,
            "reference_sha256": ref_sha256,
            "source_page": f"djvu:{page_num} ({ms_label})",
            "source_raw_sha1": raw_sha1,
            "source_raw_sha256": raw_sha256,
            "image_file": img_rel,
            "image_sha256": sha256_file(dst_png),
            "truth_file": txt_rel,
            "truth_sha256": sha256_file(dst_txt),
            "truth_chars": len(text.strip()),
            "width": width,
            "height": height,
            "gt_origin": "external-human-unreviewed",
            "licence": LICENCE,
            "licence_permits_images": True,
            "publish_image": False,
            "convention": (
                "Normalized-diplomatic 19c Italian autograph transcription from Italian Wikisource "
                "double-proofread pagequality level=4: {{Ec|diplomatic|modern}} unwrapped to "
                "manuscript spelling; <noinclude>, editorial <ref>, {{R}} verse counters, and "
                "{{poem t}} '+' alignment markers stripped; wiki italics and layout templates "
                "unwrapped; Unicode NFC normalized."
            ),
            "contamination": (
                "Not a CHURRO-DS upstream corpus. Verified via pinned CHURRO-DS cbeaba69 audit "
                "(N421-churro-audit.json). Public-domain MS Ital 73 (Houghton Library, Harvard) "
                "with pinned Italian Wikisource revisions. Images kept outside git "
                "(publish_image=false conservatively)."
            ),
        })

    manifest_path = out_dir / "manifest.jsonl"
    with manifest_path.open("w", encoding="utf-8") as f:
        for row in manifest_rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    print(f"Staged {STRATUM} -> {out_dir}: {len(manifest_rows)} pages, {total_chars} chars")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=pathlib.Path, required=True)
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    stage(args.raw_dir, args.out_dir)


if __name__ == "__main__":
    main()
