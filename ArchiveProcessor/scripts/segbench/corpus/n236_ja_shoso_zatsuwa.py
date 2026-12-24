#!/usr/bin/env python3
"""Stage N236: Edo woodblock print (Shoso Zatsuwa vol. 1, 1821, NAJDA-195-0324).

Reads cached Wikimedia Commons PDF and ja.wikisource ProofreadPage JSON from
  ~/Library/Caches/ArchiveSuiteRehearsal/fetched/_NoBackup-w52-ja-shoso-zatsuwa-20261224/
Renders 40 validated level="4" two-page spreads (PDF pages 9-48) at 150 DPI
(~2418x1668 px) and deterministically strips ProofreadPage templates to
diplomatic original-script Unicode (NFC).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import unicodedata
from pathlib import Path

from PIL import Image

STRATUM = "N236"
SOURCE = "ja-shoso-zatsuwa-najda"
DEFAULT_FETCH_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/fetched/_NoBackup-w52-ja-shoso-zatsuwa-20261224"
DEFAULT_STAGE_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staged/N236-ja-shoso-zatsuwa"

PDF_URL = "https://upload.wikimedia.org/wikipedia/commons/2/25/NAJDA-195-0324_%E8%95%89%E7%AA%93%E9%9B%91%E8%A9%B11.pdf"
ITEM_URL = "https://ja.wikisource.org/wiki/Index:NAJDA-195-0324_%E8%95%89%E7%AA%93%E9%9B%91%E8%A9%B11.pdf"
REF_URL = "https://www.digital.archives.go.jp/das/meta/F1000000000000030761"
EXPECTED_PDF_SHA256 = None  # recorded dynamically in source-pairs.jsonl

PAGE_RANGE = range(9, 49)  # 40 validated level="4" body spreads (p09..p48)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _split_top_level_pipes(inner: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    i = 0
    n = len(inner)
    while i < n:
        if inner[i : i + 2] == "{{":
            depth += 1
            buf.append("{{")
            i += 2
        elif inner[i : i + 2] == "}}":
            depth = max(0, depth - 1)
            buf.append("}}")
            i += 2
        elif inner[i] == "|" and depth == 0:
            parts.append("".join(buf))
            buf = []
            i += 1
        else:
            buf.append(inner[i])
            i += 1
    parts.append("".join(buf))
    return parts


def _expand_templates(text: str) -> str:
    """Iteratively expand balanced {{...}} templates from innermost outward."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i : i + 2] == "{{":
            depth = 1
            j = i + 2
            while j < n and depth > 0:
                if text[j : j + 2] == "{{":
                    depth += 1
                    j += 2
                elif text[j : j + 2] == "}}":
                    depth -= 1
                    j += 2
                else:
                    j += 1
            if depth != 0:
                out.append(text[i:])
                break
            inner = text[i + 2 : j - 2]
            parts = _split_top_level_pipes(inner)
            name = parts[0].strip()
            args = parts[1:]
            if name in ("nop", "reflist"):
                repl = ""
            elif name == "r":
                # {{r|base|ruby}} -> base (keep main printed line text)
                repl = _expand_templates(args[0]) if args else ""
            elif name == "分註":
                # {{分註|col1|col2}} -> col1 + col2 inline split-line note
                repl = "".join(_expand_templates(a) for a in args)
            elif name == "sic":
                # {{sic|printed|note_or_corr}} -> printed form on the woodblock page
                repl = _expand_templates(args[0]) if args else ""
            elif name == "異体字シーケンス":
                repl = _expand_templates(args[0]) if args else ""
            elif name == "〱":
                repl = "〱"
            elif name == "tate":
                repl = "".join(_expand_templates(a) for a in args)
            else:
                raise ValueError(f"Unhandled wikitext template: {{{{{name}}}}}")
            out.append(repl)
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def clean_wikitext(raw: str) -> tuple[str, dict[str, int]]:
    # Confirm ProofreadPage level="4"
    m = re.search(r'<pagequality\s+level="(\d+)"', raw)
    if not m or int(m.group(1)) != 4:
        raise ValueError(f"Expected level=4 proofread page, got: {m.group(0) if m else None}")
    body = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S)
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r"<ref[^>]*>.*?</ref>", "", body, flags=re.S)

    stats = {
        "ruby_count": len(re.findall(r"\{\{r\|", body)),
        "bunjyu_count": len(re.findall(r"\{\{分註\|", body)),
        "sic_count": len(re.findall(r"\{\{sic\|", body)),
    }

    body = _expand_templates(body)
    body = re.sub(r"</?h[1-6][^>]*>", "", body)
    body = re.sub(r"</?u>", "", body)

    lines: list[str] = []
    for line in body.splitlines():
        line = re.sub(r"^:+", "", line).strip()
        if line:
            lines.append(line)

    text = "\n".join(lines)
    text = unicodedata.normalize("NFC", text)
    if "{{" in text or "}}" in text or "<" in text or ">" in text:
        raise ValueError(f"Leftover markup after cleaning: {text[:300]}")
    return text, stats


def build_stage(fetch_dir: Path, stage_dir: Path) -> None:
    pdf_path = fetch_dir / "shoso_zatsuwa_1.pdf"
    json_path = fetch_dir / "ja_wikisource_pages.json"
    if not pdf_path.exists() or not json_path.exists():
        raise FileNotFoundError(f"Missing cached inputs in {fetch_dir}")

    pdf_sha = sha256_file(pdf_path)
    data = json.loads(json_path.read_text(encoding="utf-8"))
    by_num: dict[int, tuple[str, str]] = {}
    for p in data["query"]["pages"].values():
        num = int(p["title"].rsplit("/", 1)[1])
        rev = p["revisions"][0]
        by_num[num] = (rev["slots"]["main"]["*"], rev.get("user", ""))

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    pairs: list[dict] = []
    total_ruby = 0
    ruby_pages = 0
    total_bunjyu = 0
    total_chars = 0

    for pnum in PAGE_RANGE:
        raw, user = by_num[pnum]
        text, stats = clean_wikitext(raw)
        if stats["ruby_count"] > 0:
            ruby_pages += 1
        total_ruby += stats["ruby_count"]
        total_bunjyu += stats["bunjyu_count"]
        total_chars += len(text)

        page_id = f"p{pnum:02d}"
        stem = f"{SOURCE}__{page_id}"
        png_path = pages_dir / f"{stem}.png"
        txt_path = pages_dir / f"{stem}.txt"

        if not png_path.exists():
            prefix = pages_dir / f"_tmp_{page_id}"
            cmd = [
                "pdftoppm", "-png", "-r", "150",
                "-f", str(pnum), "-l", str(pnum),
                "-singlefile",
                str(pdf_path), str(prefix),
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            Path(f"{prefix}.png").rename(png_path)

        txt_path.write_text(text + "\n", encoding="utf-8")
        with Image.open(png_path) as im:
            width, height = im.size

        img_sha = sha256_file(png_path)
        truth_sha = sha256_text(text + "\n")
        row = {
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "image": f"pages/{stem}.png",
            "truth": f"pages/{stem}.txt",
            "image_sha256": img_sha,
            "truth_sha256": truth_sha,
            "truth_chars": len(text),
            "truth_lines": len(text.splitlines()),
            "width": width,
            "height": height,
            "source_page": pnum,
            "source_pdf_sha256": pdf_sha,
            "source_reference": f"National Archives of Japan Digital Archive 195-0324 (F1000000000000030761), vol. 1, PDF p. {pnum} (2-page spread)",
            "image_url": PDF_URL,
            "item_url": ITEM_URL,
            "reference_url": REF_URL,
            "collection": "Shōsō Zatsuwa (蕉窓雑話) vol. 1, Wada Tōkaku (和田東郭), National Archives of Japan Digital Archive 195-0324",
            "language": "Japanese",
            "script": "Jpan",
            "document_type": "print",
            "document_date": "1821 (Bunsei 4)",
            "era": "Edo-period woodblock print (1821)",
            "kind": "Edo woodblock-printed medical essay collection (kanpon) with furigana and split-line notes (bunjyū)",
            "publication_city": "Kyoto/Osaka",
            "publication_country": "Japan",
            "licence": "Public domain (PD-old; National Archives of Japan Digital Archive)",
            "licence_permits_images": True,
            "publish_image": False,
            "track": "breadth",
            "convention": (
                "ja.wikisource ProofreadPage level=4 validated human transcription of the 1821 woodblock edition. "
                "Preserves kyūjitai kanji and historical kana orthography; normalizes 3 gōryakugana (𪜈→トモ, ヿ→コト, メ→シテ) "
                "and 7 scribal quirks per Index note (伹→但, 叚→段, 且→旦, 䏣→胆, 隋→随, 煆→煅, 弟→第). "
                "ProofreadPage templates stripped deterministically: {{r|base|ruby}} keeps base kanji line text; "
                "{{分註|a|b}} inlined; {{sic|printed|corr}} keeps printed glyph; {{〱}} kept as U+3031; NFC normalized."
            ),
            "contamination": (
                "Publicly hosted PDF on Wikimedia Commons and proofread text on ja.wikisource.org. "
                "Pinned CHURRO-DS overlap audit required before freeze."
            ),
        }
        pairs.append(row)

    out_jsonl = stage_dir / "source-pairs.jsonl"
    out_jsonl.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in pairs) + "\n",
        encoding="utf-8",
    )

    meta = {
        "stratum": STRATUM,
        "region": "east_asia",
        "era": "1750_1900",
        "medium": "print",
        "period_detail": "1821 (Bunsei 4)",
        "script": "Jpan",
        "languages": "Japanese",
        "kind": "Edo woodblock-printed medical essays (kanpon) with furigana/bunjyū",
        "corpus": "extension",
        "countries": "JP",
        "lat": 35.0116,
        "lon": 135.7681,
        "place": "Kyoto, Japan",
        "precision": "regional_anchor",
        "basis": "Wada Tōkaku (1744-1803) practiced and lectured in Kyoto; posthumously edited and printed 1821",
        "coverage_assignment": "tier1:ja:ja-type-woodblock-kana",
        "note": (
            "40 validated level-4 two-page woodblock spreads (PDF pp. 9-48) of Shōsō Zatsuwa vol. 1 (1821), "
            "National Archives of Japan Digital Archive 195-0324 / Commons PD-old."
        ),
        "identifiers": r"NAJDA-195-0324|F1000000000000030761|4270069|蕉窓雑話|蕉窓雜話|和田東郭|shoso.?zatsuwa",
        "gt_review": {
            "script": "n236_ja_shoso_zatsuwa.py",
            "gt_origin": "external-human-verified",
            "host": "ja.wikisource.org",
            "publisher": (
                "Japanese Wikisource (ja.wikisource.org ProofreadPage level=4, validated by 2 independent editors: "
                "CES1596, Kannondo) + Wikimedia Commons / National Archives of Japan Digital Archive (PD-old)"
            ),
            "url_field": "item_url",
            "review_evidence": (
                f"40/40 pages validated level=4 (two-editor ProofreadPage); {ruby_pages}/40 pages contain woodblock furigana "
                f"({total_ruby} {{{{r|...}}}} annotations, base line kept in GT) and {total_bunjyu} {{{{分註}}}} split-line notes. "
                "Spot-checked against rendered 150 DPI spreads (p02, p10, p13, p25). "
                "Standard honkoku normalization documented on Index page (3 gōryakugana: 𪜈→トモ, ヿ→コト, メ→シテ; "
                "7 scribal quirks: 伹→但, 叚→段, 且→旦, 䏣→胆, 隋→随, 煆→煅, 弟→第)."
            ),
        },
        "summary": {
            "pages": len(pairs),
            "total_chars": total_chars,
            "ruby_pages": ruby_pages,
            "total_ruby": total_ruby,
            "total_bunjyu": total_bunjyu,
            "pdf_sha256": pdf_sha,
        },
    }
    meta_path = stage_dir / "freeze-meta.json"
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Staged {len(pairs)} pages, {total_chars} chars, {ruby_pages} ruby pages ({total_ruby} rubies), {total_bunjyu} bunjyū -> {stage_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch-dir", type=Path, default=DEFAULT_FETCH_DIR)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    build_stage(args.fetch_dir, args.stage_dir)


if __name__ == "__main__":
    main()
