#!/usr/bin/env python3
"""Stage Danish handwritten council minutes: N202 (1820-1905) and N203 (1915-1975), from Aarhus City Archives.

Source: Hugging Face aarhus-city-archives/historical-danish-handwriting (revision 17b6da8), PAGE XML plus JPEG
in parquet shards, CC BY 4.0. Volunteers and archive staff transcribed in Transkribus. Many pages were drafted by
a handwriting model, so every page whose metadata names one is left out. Fixed selection over the 13 pinned
shards: at least 10 lines and 300 characters, every line transcribed, no uncertainty markers, and the latest
four-digit year written on the page falls inside the stratum's period. Volumes with at least three such pages
give evenly spaced pages by sequence number: up to 9 per volume for N202 and 3 per volume for N203.
"""
import argparse
import collections
import hashlib
import io
from pathlib import Path
import re
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image
import pyarrow.parquet as pq

import common as corpus

BASE = "https://huggingface.co/datasets/aarhus-city-archives/historical-danish-handwriting"
REVISION = "17b6da815b91a34dbe2f7c20220c664ab601c341"
SOURCE = "da-aarhus-minutes"
SHARDS = {
    "00": "de63c6909c35154bb302ab8e2265257713778af71660fae4dd1ef5f6e4ba7893",
    "03": "3a5f1e36167fc63a3f8646d070a2d5390b685fdfa7075f2552c59cb7f4a15a5d",
    "08": "b61f04e77fcaaf7b4beaa465e309fcfcb204ade8ab63205d9bb15b730cd7581b",
    "12": "7be3dcec0b46c91e5eea9535dabfe04833e9863eda4f714270aaa886a25b8d6f",
    "17": "6e777dc31a5be7378f736382990d77c1ba3a98b96bb030db2b61fd91917760e3",
    "22": "44019ad02683045bf1cf2535b894ef669d62691bdb6a4e956f000ca45d5b0692",
    "27": "65421abd14630e901bc9f0912e2794c30639dd64949d744da553a1dadbab9215",
    "32": "55cf74a25fd5bc20baa17d0b409560276dc6e6520d54ba8550f2a93924ce16d1",
    "37": "8d44d8f7980cb5201151b1d2df689da3b60fe2b344fa781ee9fb862314050a28",
    "42": "1204ecea0ac1eda64b2393ddd26dd6d60bc214c379696da475077a12fb24970b",
    "47": "7faf28c1bf7da3c61b24847e4efcd69b4d31159a5d63a41f9d8372b0fb1a70ad",
    "51": "2050367a3b1f15c9af44273f39a700869ead75e6f58ab20a2a9e75a68c04479d",
    "54": "bb3c033aa392335f4042475715b619b87718a6088d229ccd2611dd49a56b6986",
}
STRATA = {
    "N202": {"years": (1820, 1905), "per_volume": 9, "era": "19c Danish cursive (to 1905)"},
    "N203": {"years": (1915, 1975), "per_volume": 3, "era": "20c Danish cursive (1915-1938)"},
}
CONTAMINATION = ("Transkribus models were trained with Aarhus City Archives material: exclude the Transkribus "
                 "'Danish 1870-1950' and '19th century Danish gothic handwriting' models, and any model that "
                 "names this dataset in its training data.")


def shard_name(number: str) -> str:
    return f"train-000{number}-of-00055.parquet"


def read_page(xml: str) -> tuple[str, str, tuple[int, int], list[str]]:
    root = ET.fromstring(xml.encode("utf-8"))

    def order(element: ET.Element) -> int:
        match = re.search(r"readingOrder \{index:(\d+);", element.get("custom", ""))
        if not match:
            raise ValueError(f"No reading order on {element.get('id')}")
        return int(match.group(1))

    page = root.find("{*}Page")
    lines = []
    for region in sorted(page.findall("{*}TextRegion") + page.findall("{*}TableRegion/{*}TableCell"),
                         key=lambda r: order(r) if r.get("custom") else 0):
        lines.extend((line.findtext("{*}TextEquiv/{*}Unicode") or "").strip()
                     for line in sorted(region.findall("{*}TextLine"), key=order))
    if len(lines) != sum(1 for e in root.iter() if e.tag.endswith("}TextLine")):
        raise ValueError("lines outside the walked regions")
    size = (int(page.get("imageWidth")), int(page.get("imageHeight")))
    return (root.findtext("{*}Metadata/{*}Creator") or "", page.get("imageFilename"), size, lines)


def eligible_pages(download_dir: Path):
    for number, expected in SHARDS.items():
        path = download_dir / shard_name(number)
        with path.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != expected:
                raise ValueError(f"{path.name} does not match the pinned checksum")
        for batch in pq.ParquetFile(path).iter_batches(batch_size=32, columns=["doc_id", "sequence", "page"]):
            for row in batch.to_pylist():
                xml = row["page"] if isinstance(row["page"], str) else row["page"].decode("utf-8")
                creator = re.search(r"<Creator>(.*?)</Creator>", xml, re.S)
                if creator and re.search(r"htr_?id|model_id|PyLaia|HTR", creator.group(1), re.I):
                    continue
                _, name, size, lines = read_page(xml)
                text = "\n".join(lines)
                years = re.findall(r"(?<!\d)1[89]\d\d(?!\d)", text)
                if (len(lines) < 10 or not all(lines) or len(text) < 300 or not years
                        or re.search(r"\?\?|\[|\]|\.\.\.|…|unclear|¿", text)
                        or re.search(r"(unclear|gap) \{", xml)):
                    continue
                volume = re.sub(r"^\d+_|_\d+\w?(\.jp2)?\.\w+$", "", name)
                yield {"volume": volume, "doc_id": str(row["doc_id"]), "sequence": row["sequence"],
                       "year": int(max(years)), "xml": xml, "name": name, "size": size, "text": text,
                       "shard": number}


def select(pages: list[dict], years: tuple[int, int], per_volume: int) -> list[dict]:
    volumes = collections.defaultdict(list)
    for page in pages:
        if years[0] <= page["year"] <= years[1]:
            volumes[page["volume"]].append(page)
    picks = []
    for volume in sorted(volumes):
        found = sorted(volumes[volume], key=lambda p: (p["sequence"], p["name"]))
        if len(found) >= 3:
            count = min(per_volume, len(found))
            picks.extend(found[len(found) * k // (count + 1)] for k in range(1, count + 1))
    return picks


def stage(download_dir: Path, out_dir: Path) -> None:
    pages = list(eligible_pages(download_dir))
    for stratum, spec in STRATA.items():
        picks = select(pages, spec["years"], spec["per_volume"])
        wanted = {(p["shard"], p["doc_id"], p["sequence"]) for p in picks}
        images = {}
        for number in sorted({p["shard"] for p in picks}):
            for batch in pq.ParquetFile(download_dir / shard_name(number)).iter_batches(
                    batch_size=32, columns=["doc_id", "sequence", "image"]):
                for row in batch.to_pylist():
                    key = (number, str(row["doc_id"]), row["sequence"])
                    if key in wanted:
                        images[key] = row["image"]["bytes"]
        pages_dir = out_dir / stratum / "pages"
        pages_dir.mkdir(parents=True, exist_ok=True)
        rows = []
        for idx, pick in enumerate(picks, 1):
            pid = f"{pick['doc_id']}-{pick['sequence']:04d}"
            image = pages_dir / f"{SOURCE}__{pid}.jpg"
            image.write_bytes(images[(pick["shard"], pick["doc_id"], pick["sequence"])])
            truth = unicodedata.normalize("NFC", pick["text"])
            text = pages_dir / f"{SOURCE}__{pid}.txt"
            text.write_bytes((truth + "\n").encode("utf-8"))
            with Image.open(io.BytesIO(image.read_bytes())) as im:
                if im.format != "JPEG" or im.size != pick["size"]:
                    raise ValueError(f"{pid}: not a JPEG matching its PAGE XML size")
            # The query names the volume: the manifest rejects one edition URL in two strata.
            shard_url = f"{BASE}/resolve/{REVISION}/data/{shard_name(pick['shard'])}?doc_id={pick['doc_id']}"
            rows.append({
                "stratum": stratum,
                "track": "depth",
                "source": SOURCE,
                "page_id": pid,
                "source_page": idx,
                "source_reference": f"{shard_name(pick['shard'])}:{pick['name']}",
                "source_metadata_sha256": hashlib.sha256(pick["xml"].encode("utf-8")).hexdigest(),
                "collection": pick["volume"],
                "language": "Danish",
                "script": "Latn",
                "era": spec["era"],
                "document_date": str(pick["year"]),
                "document_type": "manuscript parish council minute book",
                "publication_city": "",
                "publication_country": "Denmark",
                "kind": "Aarhus-area council minute books (forhandlingsprotokoller)",
                "item_url": f"{BASE}/tree/{REVISION}?doc_id={pick['doc_id']}",
                "image_url": shard_url,
                "reference_url": shard_url,
                "licence": "CC BY 4.0 (Aarhus City Archives dataset card); scans are not republished by this "
                           "benchmark.",
                "licence_permits_images": True,
                "publish_image": False,
                "convention": "Line-level transcription in Transkribus region and line reading order; the "
                              "dataset states no formal transcription conventions. NFC.",
                "contamination": CONTAMINATION,
                "width": pick["size"][0],
                "height": pick["size"][1],
                "truth_lines": len(truth.splitlines()),
                "truth_chars": len(truth),
                "image_sha256": corpus.sha256(image),
                "truth_sha256": corpus.sha256(text),
            })
        corpus.write_jsonl(out_dir / stratum / "source-pairs.jsonl", rows)
        print(f"{stratum}: {len(rows)} pages, {sum(r['truth_chars'] for r in rows)} chars, "
              f"{len({r['collection'] for r in rows})} volumes, years "
              f"{min(r['document_date'] for r in rows)}-{max(r['document_date'] for r in rows)}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("download_dir", type=Path, help="the 13 pinned parquet shards")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.download_dir, args.out_dir)


if __name__ == "__main__":
    main()
