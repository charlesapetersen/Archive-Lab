"""Restore 24 clean q3-proofread South Australian Aboriginal / English pages (1879) from Woods' The Native Tribes of South Australia."""
import argparse
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import unicodedata
import urllib.parse

STRATUM = "L70"
SOURCE = "en-wikisource-south-australia-1879"
DJVU_FILENAME = "The Native Tribes of South Australia (1879).djvu"
DJVU_URL = "https://upload.wikimedia.org/wikipedia/commons/5/54/The_Native_Tribes_of_South_Australia_%281879%29.djvu"
DJVU_SHA1 = "a546a6754af5763f152a5266a093835c55a4b3cc"
DJVU_SHA256 = "33a4463624f20c0b227e4841401f2d5ef7e09a099344c2455530e356ec6c777a"

# 24 clean q3 (Proofread) ProofreadPage leaves spanning five South Australian
# Aboriginal sections (human-proofread by Misarxist / Hilohello / Mudbringer;
# zero <ref>, zero {{SIC}}, zero tables, zero embedded images):
# - Narrinyeri (Rev. George Taplin, 3 pp.): 117, 119, 209
# - Adelaide / Kaurna (William Wyatt, 10 pp.): 233–242
# - Encounter Bay / Ramindjeri (Rev. A. Meyer, 4 pp.): 259–262
# - Port Lincoln / Barngarla (Rev. C. W. Schürmann, 2 pp.): 287, 300
# - Dieyerie / Diyari (Samuel Gason, 5 pp.): 339, 342, 345, 347, 357
SELECTED_PAGES = (
    117, 119, 209,
    233, 234, 235, 236, 237, 238, 239, 240, 241, 242,
    259, 260, 261, 262,
    287, 300,
    339, 342, 345, 347, 357,
)

PINNED_REVIDS = {
    117: 8381624,
    119: 8381626,
    209: 10825988,
    233: 8381741,
    234: 8381742,
    235: 8381743,
    236: 8381744,
    237: 8381745,
    238: 8381746,
    239: 8381747,
    240: 8381749,
    241: 6845377,
    242: 8381750,
    259: 8381753,
    260: 8381755,
    261: 8381756,
    262: 8381757,
    287: 8381780,
    300: 8381795,
    339: 8381831,
    342: 8381835,
    345: 8381838,
    347: 8381840,
    357: 8381843,
}


def _norm(s: str) -> str:
    s = s.replace("\xa0", " ")
    s = re.sub(r"[ \t\r\n]+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


class _PageExtractor(HTMLParser):
    """Extract clean reading-order body text from en.wikisource action=parse HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.in_pagetext = False
        self.pagetext_depth = 0
        self.skip_depth = 0
        self.in_table = 0
        self.in_tr = False
        self.in_cell = False
        self.cell_lines: list[str] = []
        self.para_buf: list[str] = []
        self.lines: list[str] = []
        self.table_rows: list[list[list[str]]] = []
        self.row_cells: list[list[str]] = []

    def _emit_line(self, txt: str) -> None:
        txt = _norm(txt)
        if not txt:
            return
        if self.in_cell:
            self.cell_lines.append(txt)
        else:
            self.lines.append(txt)

    def _flush_para(self) -> None:
        if self.para_buf:
            self._emit_line("".join(self.para_buf))
            self.para_buf.clear()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        amap = dict(attrs)
        cls = (amap.get("class") or "").split()

        if not self.in_pagetext:
            if tag == "div" and "pagetext" in cls:
                self.in_pagetext = True
                self.pagetext_depth = 1
            return

        if tag == "div":
            self.pagetext_depth += 1

        if self.skip_depth > 0:
            self.skip_depth += 1
            return

        if tag in ("style", "script") or "prp-page-qualityheader" in cls or "wst-nop" in cls or "mw-editsection" in cls:
            self.skip_depth = 1
            return

        if "wst-gap" in cls or "__gap" in cls:
            self.para_buf.append(" ")
            return

        if tag == "table":
            self._flush_para()
            self.in_table += 1
            if self.in_table == 1:
                self.table_rows = []
            return

        if self.in_table == 1 and tag == "tr":
            self.in_tr = True
            self.row_cells = []
            return

        if self.in_table == 1 and tag in ("td", "th"):
            self._flush_para()
            self.in_cell = True
            self.cell_lines = []
            return

        if tag in ("p", "div", "li", "dl", "dt", "dd", "h1", "h2", "h3", "h4", "hr", "br"):
            self._flush_para()

    def handle_endtag(self, tag: str) -> None:
        if not self.in_pagetext:
            return

        if self.skip_depth > 0:
            self.skip_depth -= 1
            if tag == "div":
                self.pagetext_depth -= 1
                if self.pagetext_depth == 0:
                    self.in_pagetext = False
            return

        if self.in_table == 1 and tag in ("td", "th") and self.in_cell:
            self._flush_para()
            self.in_cell = False
            self.row_cells.append(self.cell_lines)
            self.cell_lines = []
            return

        if self.in_table == 1 and tag == "tr" and self.in_tr:
            self.in_tr = False
            if self.row_cells:
                self.table_rows.append(self.row_cells)
                self.row_cells = []
            return

        if tag == "table" and self.in_table > 0:
            if self.in_table == 1:
                for row in self.table_rows:
                    joined = " ".join(" ".join(cell) for cell in row if cell)
                    if joined:
                        self.lines.append(_norm(joined))
                self.table_rows = []
            self.in_table -= 1
            return

        if tag in ("p", "div", "li", "dl", "dt", "dd", "h1", "h2", "h3", "h4"):
            self._flush_para()

        if tag == "div":
            self.pagetext_depth -= 1
            if self.pagetext_depth == 0:
                self._flush_para()
                self.in_pagetext = False

    def handle_data(self, data: str) -> None:
        if self.in_pagetext and self.skip_depth == 0:
            self.para_buf.append(data)

    def extract(self, html: str) -> str:
        self.feed(html)
        self._flush_para()
        return "\n".join(self.lines)


def sha256_file(path: Path) -> str:
    h = sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def png_dimensions(path: Path) -> tuple[int, int]:
    out = subprocess.check_output(["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)], text=True)
    w = int(re.search(r"pixelWidth:\s+(\d+)", out).group(1))
    h = int(re.search(r"pixelHeight:\s+(\d+)", out).group(1))
    return w, h


def build_stage(djvu_path: Path, html_dir: Path, out_dir: Path) -> list[dict]:
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    slug = urllib.parse.quote(DJVU_FILENAME.replace(" ", "_"), safe="',;()")
    for page in SELECTED_PAGES:
        revid = PINNED_REVIDS[page]
        html_path = html_dir / f"{page:03d}.html"
        if not html_path.exists():
            raise FileNotFoundError(f"Missing cached HTML: {html_path}")
        html = html_path.read_text(encoding="utf-8")
        text = _PageExtractor().extract(html)
        assert len(text) >= 200, f"p.{page} unexpectedly short: {len(text)} chars"

        png_path = out_dir / f"{page:03d}.png"
        if not png_path.exists():
            tiff_path = out_dir / f"{page:03d}.tiff"
            subprocess.run(
                ["ddjvu", "-format=tiff", f"-page={page}", "-mode=color", str(djvu_path), str(tiff_path)],
                check=True,
            )
            subprocess.run(
                ["sips", "-s", "format", "png", str(tiff_path), "--out", str(png_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            tiff_path.unlink()

        width, height = png_dimensions(png_path)
        txt_path = out_dir / f"{page:03d}.txt"
        txt_path.write_text(text + "\n", encoding="utf-8")

        rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": f"{page:03d}",
            "djvu_page": page,
            "kind": "print",
            "language": "Narrinyeri / Kaurna / Ramindjeri / Barngarla / Diyari / English",
            "script": "Latn",
            "era": "19th century (1879)",
            "tier": 2,
            "wikisource_quality": "q3",
            "wikisource_revid": revid,
            "item_url": f"https://en.wikisource.org/wiki/Page:{slug}/{page}?oldid={revid}",
            "work_url": f"https://en.wikisource.org/wiki/Index:{slug}",
            "edition_url": f"https://commons.wikimedia.org/wiki/File:{slug}",
            "collection": (
                "J. D. Woods (ed.) — The Native Tribes of South Australia "
                "(Adelaide: E. S. Wigg & Son, 1879; Wikimedia Commons DjVu / English Wikisource)"
            ),
            "width": width,
            "height": height,
            "image_path": str(png_path),
            "truth_path": str(txt_path),
            "image_sha256": sha256_file(png_path),
            "truth_sha256": sha256_text(text + "\n"),
            "truth_chars": len(text),
            "licence": (
                "Public domain book (Adelaide: E. S. Wigg & Son, 1879; Wikimedia Commons DjVu); "
                "English Wikisource ProofreadPage q3-proofread transcriptions "
                "(CC BY-SA 4.0). publish_image: false."
            ),
            "licence_permits_images": True,
            "publish_image": False,
        })

    pairs_path = out_dir / "source-pairs.jsonl"
    pairs_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("djvu", type=Path)
    ap.add_argument("html_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--verify-manifest", type=Path, default=None)
    args = ap.parse_args()

    rows = build_stage(args.djvu, args.html_dir, args.out_dir)
    print(f"Wrote {len(rows)} rows to {args.out_dir / 'source-pairs.jsonl'} ({sum(r['truth_chars'] for r in rows)} chars)")
    if args.verify_manifest:
        expected = {}
        for line in args.verify_manifest.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("stratum") == STRATUM:
                expected[r["page_id"]] = r
        assert len(expected) == len(rows), f"count mismatch: {len(expected)} vs {len(rows)}"
        for r in rows:
            exp = expected[r["page_id"]]
            assert r["image_sha256"] == exp["image_sha256"], f"img mismatch {r['page_id']}"
            assert r["truth_sha256"] == exp["truth_sha256"], f"txt mismatch {r['page_id']}"
        print("Verified 100% SHA-256 match against manifest.")


if __name__ == "__main__":
    main()
