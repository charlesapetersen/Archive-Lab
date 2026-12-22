import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from nepalica_pairs import catalogue_metadata, extract_reference


def edition(lines, folio="1r", zone="main_text"):
    rows = "".join(f'<div class="tei-line">{line}</div>' for line in lines)
    return (f'<div class="textpart"><div class="t-surface" data-n="{folio}">'
            f'<div class="t-zone-hc_TextZone" id="{zone}">{rows}</div></div></div>').encode()


class NepalicaTests(unittest.TestCase):
    def test_selects_original_branches_and_physical_line_boundaries(self):
        upstream = edition([
            '<span>\n क\n</span>\n<span class="t-orig-token"></span>'
            '<span class="t-reg-token"> </span><span>ख</span>',
            '<span class="t-orig">ग</span><span class="t-reg">घ</span>',
            '<span class="t-sic">ङ</span><span class="t-corr">च</span>',
            'छ<span class="t-note-edt">footnote</span><span class="t-space"></span>ज',
            'झ<span class="t-orig-punc">।</span><span class="t-reg-punc">॥</span>',
        ])
        self.assertEqual(extract_reference(upstream, "1r"), "कख\nग\nङ\nछ ज\nझ।\n")

    def test_catalogue_rejects_hindi_despite_shared_script(self):
        data = """<OAI-PMH><record><metadata><dc>
          <identifier>https://digi.hadw-bw.de/view/dna_example</identifier>
          <language>{}</language><type>Manuscript</type><issued>1840</issued>
        </dc></metadata></record></OAI-PMH>"""
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "catalogue.xml"
            good_url = ("https://digi.ub.uni-heidelberg.de/cgi-bin/digioai.cgi?"
                        "verb=ListRecords&metadataPrefix=oai_dc&set=sammlung66")

            def write_fixture(language, url=good_url):
                raw = data.format(language).encode()
                path.write_bytes(raw)
                receipt = {"files": [{
                    "filename": path.name, "status": "ok", "url": url,
                    "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                }]}
                (path.parent / "fetch-result.json").write_text(json.dumps(receipt), encoding="utf-8")

            write_fixture("ne")
            self.assertEqual(catalogue_metadata(path, "dna_example")["document_date"], "1840")
            write_fixture("hi")
            with self.assertRaisesRegex(ValueError, "catalogue language"):
                catalogue_metadata(path, "dna_example")
            write_fixture("ne", good_url.replace("sammlung66", "sammlung65"))
            with self.assertRaisesRegex(ValueError, "OAI endpoint"):
                catalogue_metadata(path, "dna_example")

    def test_rejects_unknown_markup_and_unzoned_text(self):
        with self.assertRaisesRegex(ValueError, "unrecognized publisher"):
            extract_reference(edition(["क"] * 4 + ['क<span class="t-rdg">ख</span>']), "1r")
        upstream = edition(["क"] * 5).replace(b'data-n="1r">', 'data-n="1r">क'.encode())
        with self.assertRaisesRegex(ValueError, "outside a publisher line"):
            extract_reference(upstream, "1r")

    def test_omits_only_the_named_royal_seal_placeholder(self):
        upstream = edition(["क"] * 5)
        seal = b'<div class="t-zone-hc_TextZone" id="seal"><div class="tei-line">[royal seal]</div></div>'
        with_seal = upstream.replace(b'data-n="1r">', b'data-n="1r">' + seal)
        self.assertEqual(extract_reference(with_seal, "1r"), "क\n" * 5)
        with self.assertRaisesRegex(ValueError, "seal has no recognized"):
            extract_reference(with_seal.replace(b"[royal seal]", b"[unknown seal]"), "1r")
        stray = with_seal.replace(b"[royal seal]</div>", "[royal seal]</div>क".encode())
        with self.assertRaisesRegex(ValueError, "outside a publisher line"):
            extract_reference(stray, "1r")

    def test_requires_matching_complete_non_tabular_side(self):
        for upstream, folio, message in (
            (edition(["क"] * 5), "1v", "canvas folio"),
            (edition(["क"] * 4 + ['क<span class="tei-unclear">ख</span>']),
             "1r", "incomplete"),
            (edition(["क"] * 5, zone="seal"), "1r", "ambiguous zones"),
        ):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                extract_reference(upstream, folio)


if __name__ == "__main__":
    unittest.main()
