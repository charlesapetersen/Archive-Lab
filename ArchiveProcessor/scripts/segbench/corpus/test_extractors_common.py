"""Offline unit tests for reusable parameterized archival extractors:
  - extract_pagexml.py (PageXML + ALTO, reading order, region filtering)
  - extract_tei.py (TEI P5 / EpiDoc, <lb/>, <pb/>, skip/keep, diplomatic vs normalized)
  - extract_wikisource.py (ProofreadPage level-4 Tier 1 vs level-3 Tier 2 vs rejected level-1)
  - extract_htr_united.py (directory + zip archive, one-per-group, deterministic sampling)
"""
from __future__ import annotations

import io
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from PIL import Image

import extract_htr_united as e_htr
import extract_pagexml as e_px
import extract_tei as e_tei
import extract_wikisource as e_ws


def _tiny_jpeg(color: tuple[int, int, int] = (240, 235, 220)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 80), color).save(buf, format="JPEG", quality=90)
    return buf.getvalue()


def _base_fields(stratum: str = "N195") -> dict:
    return {
        "stratum": stratum,
        "source": "test-src",
        "language": "French",
        "script": "Latn",
        "era": "1850s",
        "kind": "Handwritten register",
        "collection": "Test Archival Collection",
        "item_url": "https://example.org/item",
        "licence": "CC BY 4.0",
        "convention": "Read top to bottom.",
        "contamination": "None",
    }


class PageXmlAndAltoExtractorTests(unittest.TestCase):
    def test_pagexml_reading_order_and_region_filter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            xml_dir = root / "xml"
            xml_dir.mkdir()
            page_xml = """<?xml version="1.0" encoding="UTF-8"?>
<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15">
  <Page imageFilename="p01.jpg" imageWidth="64" imageHeight="80">
    <ReadingOrder>
      <OrderedGroup id="ro">
        <RegionRefIndexed index="0" regionRef="r2"/>
        <RegionRefIndexed index="1" regionRef="r1"/>
      </OrderedGroup>
    </ReadingOrder>
    <TextRegion id="r_hdr" type="header">
      <Coords points="0,0 60,0 60,10 0,10"/>
      <TextLine id="l0"><Coords points="0,0 60,10"/><TextEquiv><Unicode>RUNNING HEADER</Unicode></TextEquiv></TextLine>
    </TextRegion>
    <TextRegion id="r1" type="paragraph">
      <Coords points="0,20 60,20 60,40 0,40"/>
      <TextLine id="l1"><Coords points="0,20 60,30"/><TextEquiv><Unicode>Second region line</Unicode></TextEquiv></TextLine>
    </TextRegion>
    <TextRegion id="r2" type="paragraph">
      <Coords points="0,50 60,50 60,70 0,70"/>
      <TextLine id="l2"><Coords points="0,50 60,60"/><TextEquiv><Unicode>First by reading order</Unicode></TextEquiv></TextLine>
    </TextRegion>
  </Page>
</PcGts>
"""
            (xml_dir / "p01.xml").write_text(page_xml, encoding="utf-8")
            (xml_dir / "p01.jpg").write_bytes(_tiny_jpeg())

            parsed = e_px.parse_xml_file(xml_dir / "p01.xml", exclude_region_types={"header"})
            self.assertEqual(parsed["format"], "pagexml")
            self.assertEqual(parsed["lines"], ["First by reading order", "Second region line"])

            out = root / "stage"
            rows = e_px.extract_pagexml_corpus(
                xml_dir,
                out,
                fields=_base_fields(),
                exclude_region_types={"header"},
                min_pages=1,
            )
            self.assertEqual(len(rows), 1)
            self.assertTrue((out / "pages" / "test-src__p01.jpg").is_file())
            self.assertEqual(
                (out / "pages" / "test-src__p01.txt").read_text(encoding="utf-8"),
                "First by reading order\nSecond region line\n",
            )

    def test_alto_v4_extraction_and_tag_filtering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            xml_dir = root / "alto"
            xml_dir.mkdir()
            alto_xml = """<?xml version="1.0" encoding="UTF-8"?>
<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">
  <Description><sourceImageInformation><fileName>folio1.jpg</fileName></sourceImageInformation></Description>
  <Tags><OtherTag ID="BT1" LABEL="MainZone"/><OtherTag ID="BT2" LABEL="MarginTextZone"/></Tags>
  <Layout>
    <Page WIDTH="64" HEIGHT="80">
      <PrintSpace>
        <TextBlock ID="tb1" HPOS="10" VPOS="20" TAGREFS="BT1">
          <TextLine ID="tl1" HPOS="10" VPOS="20"><String CONTENT="Ligne"/><String CONTENT="un"/></TextLine>
          <TextLine ID="tl2" HPOS="10" VPOS="35"><String CONTENT="Ligne"/><String CONTENT="deux"/></TextLine>
        </TextBlock>
        <TextBlock ID="tb2" HPOS="50" VPOS="20" TAGREFS="BT2">
          <TextLine ID="tl3" HPOS="50" VPOS="20"><String CONTENT="Marginalia"/></TextLine>
        </TextBlock>
      </PrintSpace>
    </Page>
  </Layout>
</alto>
"""
            (xml_dir / "folio1.xml").write_text(alto_xml, encoding="utf-8")
            (xml_dir / "folio1.jpg").write_bytes(_tiny_jpeg())

            parsed = e_px.parse_xml_file(xml_dir / "folio1.xml", exclude_region_types={"margintextzone"})
            self.assertEqual(parsed["format"], "alto")
            self.assertEqual(parsed["lines"], ["Ligne un", "Ligne deux"])


class TeiExtractorTests(unittest.TestCase):
    def test_tei_pb_lb_diplomatic_vs_normalized_and_facsimile_pairing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tei_xml = """<?xml version="1.0" encoding="UTF-8"?>
<TEI xmlns="http://www.tei-c.org/ns/1.0">
  <teiHeader><fileDesc><titleStmt><title>Ignored Header</title></titleStmt></fileDesc></teiHeader>
  <facsimile>
    <surface xml:id="f1"><graphic url="img_001.jpg"/></surface>
    <surface xml:id="f2"><graphic url="img_002.jpg"/></surface>
  </facsimile>
  <text>
    <body>
      <pb facs="#f1" n="1"/>
      <ab>
        <lb n="1"/>First <choice><orig>lyne</orig><reg>line</reg></choice> <note>editorial footnote</note>
        <lb n="2"/>Sec<lb break="no" n="3"/>ond <supplied>word</supplied>
      </ab>
      <pb facs="#f2" n="2"/>
      <ab><lb n="1"/>Page two text</ab>
    </body>
  </text>
</TEI>
"""
            xml_path = root / "doc.xml"
            xml_path.write_text(tei_xml, encoding="utf-8")
            imgs = root / "imgs"
            imgs.mkdir()
            (imgs / "img_001.jpg").write_bytes(_tiny_jpeg((240, 230, 220)))
            (imgs / "img_002.jpg").write_bytes(_tiny_jpeg((230, 235, 220)))

            pages_dip = e_tei.parse_tei_pages(xml_path, diplomatic=True, strip_supplied=True)
            self.assertEqual(len(pages_dip), 2)
            self.assertEqual(pages_dip[0]["lines"], ["First lyne", "Sec", "ond"])
            self.assertEqual(pages_dip[1]["lines"], ["Page two text"])

            pages_norm = e_tei.parse_tei_pages(xml_path, diplomatic=False, strip_supplied=False)
            self.assertEqual(pages_norm[0]["lines"], ["First line", "Sec", "ond word"])

            out = root / "stage"
            rows = e_tei.extract_tei_corpus(
                [xml_path],
                out,
                fields=_base_fields(),
                images_dir=imgs,
                diplomatic=True,
                min_pages=1,
            )
            self.assertEqual(len(rows), 2)
            self.assertTrue((out / "pages" / "test-src__doc__1.jpg").is_file())
            self.assertTrue((out / "pages" / "test-src__doc__2.txt").is_file())


class WikisourceExtractorTests(unittest.TestCase):
    def test_wikisource_enforces_tier1_vs_tier2_and_rejects_low_quality(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            imgs = root / "imgs"
            imgs.mkdir()
            for i in range(1, 4):
                (imgs / f"p{i:03d}.jpg").write_bytes(_tiny_jpeg((230 + i, 230, 220)))

            records = [
                {
                    "title": "Page:Book.djvu/1",
                    "revid": 1001,
                    "wikitext": '<noinclude><pagequality level="4" user="Alice"/>Header</noinclude>Validated line one.<noinclude>Footer</noinclude>',
                },
                {
                    "title": "Page:Book.djvu/2",
                    "revid": 1002,
                    "wikitext": '<noinclude><pagequality level="3" user="Bob"/></noinclude>Proofread line two.',
                },
                {
                    "title": "Page:Book.djvu/3",
                    "revid": 1003,
                    "wikitext": '<noinclude><pagequality level="1" user="OCR"/></noinclude>Raw OCR rejected.',
                },
            ]

            # min_level=4 -> only page 1 -> Tier 1 (external-human-verified)
            out_t1 = root / "stage-t1"
            rows_t1, tier1 = e_ws.extract_wikisource_corpus(
                records, imgs, out_t1, lang="fr", fields=_base_fields(), min_level=4, min_pages=1
            )
            self.assertEqual(len(rows_t1), 1)
            self.assertEqual(tier1["gt_origin"], "external-human-verified")
            self.assertEqual(tier1["tier"], "Tier 1")
            self.assertEqual(rows_t1[0]["reference_url"], "https://fr.wikisource.org/wiki/Special:PermanentLink/1001")
            self.assertEqual(
                (out_t1 / "pages" / "test-src__p001.txt").read_text(encoding="utf-8"),
                "Validated line one.\n",
            )

            # min_level=3 -> pages 1 + 2 (still rejects level 1) -> Tier 2 (external-human-unreviewed)
            out_t2 = root / "stage-t2"
            rows_t2, tier2 = e_ws.extract_wikisource_corpus(
                records, imgs, out_t2, lang="fr", fields=_base_fields(), min_level=3, min_pages=1
            )
            self.assertEqual(len(rows_t2), 2)
            self.assertEqual(tier2["gt_origin"], "external-human-unreviewed")
            self.assertEqual(tier2["tier"], "Tier 2")
            self.assertEqual(tier2["validated_level4_pages"], 1)
            self.assertEqual(tier2["proofread_level3_pages"], 1)

            # classify_wikisource_tier directly rejects level 1
            with self.assertRaisesRegex(ValueError, "ineligible"):
                e_ws.classify_wikisource_tier([4, 1])


class HtrUnitedExtractorTests(unittest.TestCase):
    def test_zip_archive_with_one_per_group_and_even_sample(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            zip_path = root / "cremma-sample.zip"
            alto_tpl = """<?xml version="1.0" encoding="UTF-8"?>
<alto xmlns="http://www.loc.gov/standards/alto/ns-v4#">
  <Description><sourceImageInformation><fileName>{img}</fileName></sourceImageInformation></Description>
  <Layout><Page WIDTH="64" HEIGHT="80"><PrintSpace>
    <TextBlock ID="b1" HPOS="0" VPOS="0"><TextLine ID="l1" HPOS="0" VPOS="0"><String CONTENT="{txt}"/></TextLine></TextBlock>
  </PrintSpace></Page></Layout>
</alto>
"""
            with zipfile.ZipFile(zip_path, "w") as zf:
                # 4 documents, 2 pages each -> one_per_group="parent" should yield 4 unique docs, count=2 samples 2
                for doc_i in range(1, 5):
                    for page_j in range(1, 3):
                        stem = f"doc{doc_i}_p{page_j}"
                        zf.writestr(f"data/doc{doc_i}/{stem}.xml", alto_tpl.format(img=f"{stem}.jpg", txt=f"Doc {doc_i} page {page_j}"))
                        zf.writestr(f"data/doc{doc_i}/{stem}.jpg", _tiny_jpeg((220 + doc_i, 220 + page_j, 210)))

            out = root / "stage"
            rows = e_htr.extract_htr_united_corpus(
                zip_path,
                out,
                fields=_base_fields(),
                count=2,
                one_per_group="parent",
                min_pages=1,
            )
            self.assertEqual(len(rows), 2)
            # Deterministic even_sample of 4 items (doc1..doc4) choosing 2 -> indices 1 and 3 (doc2_p1, doc4_p1)
            self.assertEqual([r["page_id"] for r in rows], ["doc2_p1", "doc4_p1"])


if __name__ == "__main__":
    unittest.main()
