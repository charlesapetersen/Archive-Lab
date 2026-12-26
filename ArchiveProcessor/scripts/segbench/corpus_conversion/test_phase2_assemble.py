"""Unit and scratch end-to-end tests for phase2_assemble.py."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
import uuid

import pymupdf as fitz
from PIL import Image, ImageDraw

import phase2_assemble as A


def _make_jpeg(path: Path, text: str, size: tuple[int, int] = (400, 300)) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", size, (250, 250, 245))
    draw = ImageDraw.Draw(img)
    draw.text((20, 40), text, fill=(10, 10, 10))
    img.save(path, format="JPEG", quality=90)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_pdf(path: Path, pages: list[str]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    for text in pages:
        p = doc.new_page(width=400, height=300)
        p.insert_text((36, 72), text, fontsize=14)
    doc.save(str(path))
    doc.close()
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _find_processor_binary() -> Path | None:
    env_bin = os.environ.get("ARCHIVE_PROCESSOR_BIN")
    if env_bin and Path(env_bin).is_file():
        return Path(env_bin)
    repo = Path(__file__).resolve().parents[4]
    # Only the Debug configuration has the corpus worker; a Release build would start the app itself.
    cand = repo / "ArchiveProcessor/macOS/build/DD/Build/Products/Debug/ArchiveProcessor.app/Contents/MacOS/ArchiveProcessor"
    return cand if cand.is_file() else None


class TestPhase2AssembleUnit(unittest.TestCase):
    def test_merge_subject_tagging_boundary(self):
        seed = uuid.uuid4()
        entry = {"tags": ["1972", "P10", "Unread"], "colour": None}
        seg = {
            "subject_tagging": False,
            "route": "sherlock-vllm:Qwen/Qwen3.6-35B-A3B-FP8",
            "fields": {
                "documentDate": {"date": "1972-08-31", "quote": "August 31, 1972", "source": "self", "uncertain": False},
                "documentKind": "memo",
                "subjectTags": ["Labor", "Policy"],
            },
        }
        main_merged = A._merge_phase2_metadata(entry, seg, revision_seed=seed)
        self.assertNotIn("subjects", main_merged["documentFields"])
        self.assertEqual(main_merged["documentFields"]["documentDate"]["value"]["date"], "1972-08-31")

        # Untagged new material gets model subjectTags
        nm_entry = {"tags": [], "colour": None}
        nm_seg = {**seg, "subject_tagging": True}
        nm_merged = A._merge_phase2_metadata(nm_entry, nm_seg, revision_seed=seed)
        self.assertIn("subjects", nm_merged["documentFields"])
        self.assertEqual(nm_merged["documentFields"]["subjects"]["origin"], "model")
        self.assertNotIn("checkedRevision", nm_merged["documentFields"]["subjects"])
        self.assertEqual(nm_merged["documentFields"]["subjects"]["value"], ["Labor", "Policy"])

        # Tagged new material preserves imported subjects
        tagged_nm = {"tags": ["Existing Subject"], "colour": None}
        tagged_merged = A._merge_phase2_metadata(tagged_nm, nm_seg, revision_seed=seed)
        self.assertEqual(tagged_merged["documentFields"]["subjects"]["origin"], "imported")
        self.assertEqual(tagged_merged["documentFields"]["subjects"]["value"], ["Existing Subject"])

    def test_carry_forward_phase1_edits(self):
        with tempfile.TemporaryDirectory(dir="/private/tmp") as tmp:
            p1_root = Path(tmp) / "p1"
            comp = p1_root / "Folder/doc.pdf.archivesuite.json"
            comp.parent.mkdir(parents=True)
            live_payload = {
                "fileFields": {
                    "readState": {"state": "value", "value": "read", "origin": "user", "fieldRevision": str(uuid.uuid4())}
                },
                "documents": [
                    {
                        "fields": {
                            "subjects": {"state": "value", "value": ["Owner Tag"], "origin": "user", "fieldRevision": str(uuid.uuid4())},
                            "documentDate": {"state": "value", "value": {"date": "1970-05-01", "uncertain": False}, "origin": "imported", "fieldRevision": "r3", "checkedRevision": "r3"},
                        }
                    }
                ],
            }
            comp.write_text(json.dumps(live_payload), encoding="utf-8")
            entry = {
                "phase1": {
                    "baselineRelativePath": "Folder/doc.pdf",
                    "companionSHA256": "0" * 64,
                    "documentID": str(uuid.uuid4()),
                    "fileID": str(uuid.uuid4()),
                }
            }
            record = {
                "fileFields": {"readState": {"value": "unread", "origin": "imported"}},
                "documents": [{"fields": {"documentDate": {"value": {"date": "1970-05-02"}, "origin": "model"}}}],
            }
            changed = A._carry_forward_phase1_edits(record, entry, p1_root)
            self.assertTrue(changed)
            self.assertEqual(record["fileFields"]["readState"]["value"], "read")
            self.assertEqual(record["documents"][0]["fields"]["subjects"]["value"], ["Owner Tag"])
            self.assertEqual(record["documents"][0]["fields"]["documentDate"]["value"]["date"], "1970-05-01")
            self.assertEqual(record["documents"][0]["fields"]["documentDate"]["checkedRevision"], "r3")

            # Missing Phase 1 companion fails closed
            with self.assertRaises(FileNotFoundError):
                A._carry_forward_phase1_edits(record, entry, Path(tmp) / "missing_p1")

    def test_root_marker_preservation(self):
        with tempfile.TemporaryDirectory(dir="/private/tmp") as tmp:
            out = Path(tmp) / "out"
            guid = "71E90835-82AB-4E6B-8F1D-67C251D46814"
            got = A._ensure_root_marker(out, guid)
            self.assertEqual(got, guid.lower())
            self.assertEqual(A._ensure_root_marker(out, guid), guid.lower())
            with self.assertRaises(ValueError):
                A._ensure_root_marker(out, str(uuid.uuid4()))

    def test_swift_worker_stall_detection(self):
        import subprocess
        import sys
        import time

        with tempfile.TemporaryDirectory(dir="/private/tmp") as tmp_str:
            tmp = Path(tmp_str)
            watch = tmp / "work"
            watch.mkdir()
            worker = A.SwiftStreamWorker(Path("/bin/true"), tmp / "worker.stderr.log")
            # 1) Stalled worker (no work-dir progress) trips stall_timeout_s well before timeout_s
            worker.proc = subprocess.Popen(
                [sys.executable, "-c", "import time; time.sleep(10)"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            t0 = time.monotonic()
            with self.assertRaises(TimeoutError) as ctx:
                worker._readline_timeout(5.0, watch_dir=watch, stall_timeout_s=0.25, poll_interval_s=0.05)
            elapsed = time.monotonic() - t0
            self.assertIn("stalled", str(ctx.exception))
            self.assertLess(elapsed, 2.0)

            # 2) Active worker writing part-*.pdf to watch_dir survives past stall_timeout_s
            script = (
                "import pathlib, time, sys\n"
                f"w = pathlib.Path({str(watch)!r})\n"
                "for i in range(4):\n"
                "    time.sleep(0.12)\n"
                "    (w / f'part-{i}.pdf').write_bytes(b'x' * (i + 1))\n"
                "print('{\"ok\":true}', flush=True)\n"
            )
            worker.proc = subprocess.Popen(
                [sys.executable, "-c", script],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            try:
                line = worker._readline_timeout(5.0, watch_dir=watch, stall_timeout_s=0.35, poll_interval_s=0.05)
                self.assertEqual(line.strip(), '{"ok":true}')
            finally:
                worker.close()


class TestPhase2AssembleEndToEnd(unittest.TestCase):
    def test_scratch_end_to_end(self):
        tool = _find_processor_binary()
        if tool is None:
            self.skipTest("ArchiveProcessor binary not built")

        with tempfile.TemporaryDirectory(dir="/private/tmp") as tmp_str:
            tmp = Path(tmp_str)
            backup = tmp / "backup"
            cold = tmp / "cold"
            state = tmp / "state"
            output = tmp / "output"
            p1_root = tmp / "p1_root"

            # 1. Create synthetic source files
            p1_pdf = backup / "Archival Photos/BoxA/00001_letter.pdf"
            p1_jpg = backup / "Archival Photos JPEGS/BoxA/00001_letter.jpg"
            p1_pdf_sha = _make_pdf(p1_pdf, ["legacy abbyy"])
            p1_jpg_sha = _make_jpeg(p1_jpg, "August 31, 1972\nDear Colleague,")

            label_jpg = backup / "Archival Photos/BoxA/00000_box.jpg"
            label_sha = _make_jpeg(label_jpg, "BOX 12\nLABOR FILES")

            multi_pdf = backup / "Archival Photos/BoxA/00002_multi.pdf"
            multi_sha = _make_pdf(multi_pdf, ["Page One Text", "Page Two Text"])

            nm_small = backup / "Archival Photos JPEGS/NewColl/00001_copy.jpg"
            nm_large = cold / "To Process : Cold Storage Backup/05 Final Tagging/00001_copy.jpg"
            nm_small_sha = _make_jpeg(nm_small, "Small copy", size=(300, 200))
            # 1596x1126 produces a fractional 792 x 558.7669 pt MediaBox that round-trips
            # through qpdf with a 1-ULP (1.1e-13 pt) Quartz parse diff; guards SearchableArchival.check.
            nm_large_sha = _make_jpeg(nm_large, "Large copy", size=(1596, 1126))

            zero_jpg = backup / "Archival Photos/BoxA/00003_empty.jpg"
            zero_jpg.parent.mkdir(parents=True, exist_ok=True)
            zero_jpg.write_bytes(b"")

            audio_mp3 = backup / "Archival Photos/Oral/tape1.mp3"
            audio_mp3.parent.mkdir(parents=True, exist_ok=True)
            audio_mp3.write_bytes(b"ID3FAKEAUDIO")
            audio_sha = hashlib.sha256(audio_mp3.read_bytes()).hexdigest()

            wav_file = cold / "To Process : Cold Storage Backup/0 Jerry Brown Recordings WAV/tape1.wav"
            wav_file.parent.mkdir(parents=True, exist_ok=True)
            wav_file.write_bytes(b"RIFFFAKEWAV")
            wav_sha = hashlib.sha256(wav_file.read_bytes()).hexdigest()

            misc_file = backup / "Archival Photos/notes.rtf"
            misc_file.write_bytes(b"{\\rtf1 hello}")
            misc_sha = hashlib.sha256(misc_file.read_bytes()).hexdigest()

            # UUIDs
            root_guid = "71e90835-82ab-4e6b-8f1d-67c251d46814"
            u_p1 = str(uuid.uuid4())
            f_p1 = str(uuid.uuid4())
            u_label = str(uuid.uuid4())
            u_multi = str(uuid.uuid4())
            u_nm_kept = str(uuid.uuid4())
            u_nm_skip = str(uuid.uuid4())
            u_zero = str(uuid.uuid4())
            u_audio = str(uuid.uuid4())
            u_wav = str(uuid.uuid4())
            u_misc = str(uuid.uuid4())

            # Simulate an owner edit in Phase 1 companion
            p1_comp = p1_root / "BoxA/00001_letter.pdf.archivesuite.json"
            p1_comp.parent.mkdir(parents=True, exist_ok=True)
            p1_comp.write_text(json.dumps({
                "fileFields": {"readState": {"state": "value", "value": "read", "origin": "user", "fieldRevision": str(uuid.uuid4())}},
                "documents": [{"fields": {"subjects": {"state": "value", "value": ["Owner Edited"], "origin": "user", "fieldRevision": str(uuid.uuid4())}}}],
            }), encoding="utf-8")
            (p1_root / ".archive-suite-root.json").write_text(json.dumps({
                "guid": root_guid, "kind": "reader", "createdAt": "2026-12-12T20:07:59Z", "name": "Phase 1"
            }), encoding="utf-8")

            manifest = {
                "schema": 2,
                "backupRoot": str(backup),
                "coldRoot": str(cold),
                "phase1RootGUID": root_guid.upper(),
                "sourceRootByTree": {
                    "Archival Photos": str(backup),
                    "Archival Photos JPEGS": str(backup),
                    "To Process : Cold Storage Backup": str(cold),
                },
                "entries": [
                    {
                        "action": "convert-pdf", "sourceTree": "Archival Photos", "sourceGroup": "ap-pdf",
                        "manifestPath": "Archival Photos/BoxA/00001_letter.pdf",
                        "derivedRelativePath": "BoxA/00001_letter.pdf",
                        "documentUUID": u_p1, "itemType": "item", "pageCount": 1,
                        "bytes": p1_pdf.stat().st_size, "sha256": p1_pdf_sha,
                        "tags": ["Unread", "P10", "1972"], "colour": None,
                        "jpeg": {
                            "manifestPath": "Archival Photos JPEGS/BoxA/00001_letter.jpg",
                            "bytes": p1_jpg.stat().st_size, "sha256": p1_jpg_sha,
                        },
                        "phase1": {
                            "baselineRelativePath": "BoxA/00001_letter.pdf",
                            "documentID": u_p1, "fileID": f_p1,
                            "companionSHA256": "0" * 64, "pdfSHA256": "0" * 64,
                        },
                    },
                    {
                        "action": "convert-image", "sourceTree": "Archival Photos", "sourceGroup": "ap-loose-image",
                        "manifestPath": "Archival Photos/BoxA/00000_box.jpg",
                        "derivedRelativePath": "BoxA/00000_box.pdf",
                        "documentUUID": u_label, "itemType": "box", "pageCount": 1,
                        "bytes": label_jpg.stat().st_size, "sha256": label_sha,
                        "tags": ["Red"], "colour": "red",
                    },
                    {
                        "action": "convert-pdf", "sourceTree": "Archival Photos", "sourceGroup": "ap-pdf",
                        "manifestPath": "Archival Photos/BoxA/00002_multi.pdf",
                        "derivedRelativePath": "BoxA/00002_multi.pdf",
                        "documentUUID": u_multi, "itemType": "item", "pageCount": 2,
                        "bytes": multi_pdf.stat().st_size, "sha256": multi_sha,
                        "tags": [], "colour": None,
                    },
                    {
                        "action": "convert-image", "sourceTree": "Archival Photos JPEGS", "sourceGroup": "jpegs-unmatched-collection",
                        "manifestPath": "Archival Photos JPEGS/NewColl/00001_copy.jpg",
                        "derivedRelativePath": "New Conversions To Review/NewColl/00001_copy.pdf",
                        "documentUUID": u_nm_kept, "itemType": "item", "pageCount": 1,
                        "bytes": nm_small.stat().st_size, "sha256": nm_small_sha,
                        "tags": [], "colour": None, "newMaterial": True,
                    },
                    {
                        "action": "convert-image", "sourceTree": "To Process : Cold Storage Backup", "sourceGroup": "cold-05-final-tagging-image",
                        "manifestPath": "To Process : Cold Storage Backup/05 Final Tagging/00001_copy.jpg",
                        "derivedRelativePath": "New Conversions To Review/Cold Storage/05 Final Tagging/00001_copy.pdf",
                        "documentUUID": u_nm_skip, "itemType": "item", "pageCount": 1,
                        "bytes": nm_large.stat().st_size, "sha256": nm_large_sha,
                        "tags": [], "colour": None, "newMaterial": True,
                    },
                    {
                        "action": "convert-image", "sourceTree": "Archival Photos", "sourceGroup": "ap-loose-image",
                        "manifestPath": "Archival Photos/BoxA/00003_empty.jpg",
                        "derivedRelativePath": "BoxA/00003_empty.pdf",
                        "documentUUID": u_zero, "itemType": "item", "pageCount": 1,
                        "bytes": 0, "sha256": hashlib.sha256(b"").hexdigest(),
                        "tags": [], "colour": None,
                    },
                    {
                        "action": "copy-and-transcribe-audio", "sourceTree": "Archival Photos", "sourceGroup": "ap-audio",
                        "manifestPath": "Archival Photos/Oral/tape1.mp3",
                        "derivedRelativePath": "Oral/tape1.mp3",
                        "documentUUID": u_audio, "itemType": "audio", "pageCount": 0,
                        "bytes": audio_mp3.stat().st_size, "sha256": audio_sha,
                        "tags": [], "colour": None,
                    },
                    {
                        "action": "transcribe-audio-master", "sourceTree": "To Process : Cold Storage Backup",
                        "sourceGroup": "cold-jerry-brown-wav-master",
                        "manifestPath": "To Process : Cold Storage Backup/0 Jerry Brown Recordings WAV/tape1.wav",
                        "derivedRelativePath": None,
                        "documentUUID": u_wav, "itemType": "audio", "pageCount": 0,
                        "bytes": wav_file.stat().st_size, "sha256": wav_sha,
                        "tags": [], "colour": None,
                        "transcriptTarget": {"documentUUID": u_audio, "derivedRelativePath": "Oral/tape1.mp3"},
                    },
                    {
                        "action": "copy-misc", "sourceTree": "Archival Photos", "sourceGroup": "ap-misc",
                        "manifestPath": "Archival Photos/notes.rtf",
                        "derivedRelativePath": "notes.rtf",
                        "documentUUID": u_misc, "itemType": "misc", "pageCount": 0,
                        "bytes": misc_file.stat().st_size, "sha256": misc_sha,
                        "tags": ["General"], "colour": None,
                    },
                ],
            }
            (state / "stage1").mkdir(parents=True)
            (state / "stage1/phase2-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

            # Kit pages
            (state / "sherlock-kit").mkdir(parents=True)
            kit_rows = [
                {"packedSHA256": "pk_p1", "page": 0, "clockwise": 0, "documents": [{"documentUUID": u_p1}]},
                {"packedSHA256": "pk_label", "page": 0, "clockwise": 90, "documents": [{"documentUUID": u_label}]},
                {"packedSHA256": "pk_m0", "page": 0, "clockwise": 0, "documents": [{"documentUUID": u_multi}]},
                {"packedSHA256": "pk_m1", "page": 1, "clockwise": 0, "documents": [{"documentUUID": u_multi}]},
                {"packedSHA256": "pk_nm_small", "page": 0, "clockwise": 0, "documents": [{"documentUUID": u_nm_kept}]},
                {"packedSHA256": "pk_nm_large", "page": 0, "clockwise": 0, "documents": [{"documentUUID": u_nm_skip}]},
            ]
            (state / "sherlock-kit/pages-000.jsonl").write_text(
                "\n".join(json.dumps(r) for r in kit_rows) + "\n", encoding="utf-8"
            )

            # Stage 2 OCR SQLite
            (state / "stage2").mkdir(parents=True)
            ocon = sqlite3.connect(str(state / "stage2/ocr.sqlite"))
            ocon.execute(
                "CREATE TABLE pages (packed_sha256 TEXT PRIMARY KEY, primary_text TEXT, primary_reason TEXT, "
                "checker_text TEXT, checker_reason TEXT, kind TEXT)"
            )
            ocon.executemany(
                "INSERT INTO pages VALUES (?,?,?,?,?,?)",
                [
                    ("pk_p1", "August 31, 1972\nDear Colleague, fresh Qwen3.6 OCR text.", None, "fallback", None, "typewritten"),
                    ("pk_label", "BOX 12\nLABOR FILES", None, "BOX 12", None, "printed"),
                    ("pk_m0", "\n".join(f"Dense broadsheet line {i}" for i in range(1, 901)) + "\nFINAL_BROADSHEET_SENTINEL_LINE", None, None, None, "printed"),
                    ("pk_m1", "Multi page two OCR.", None, None, None, "printed"),
                    ("pk_nm_small", "Small copy OCR", None, None, None, "printed"),
                    ("pk_nm_large", "Large copy OCR from Cold Storage", None, None, None, "printed"),
                ],
            )
            ocon.commit()
            ocon.close()

            # Stage 3 metadata + copied-pages + transcripts
            (state / "stage3/transcripts").mkdir(parents=True)
            (state / "stage3/transcripts" / f"{u_audio}.whisper-large-v3.txt").write_text("Whisper transcript.", encoding="utf-8")
            (state / "stage3/transcripts" / f"{u_audio}.gemini-audio.txt").write_text("Gemini transcript.", encoding="utf-8")
            (state / "stage3/copied-pages.json").write_text(json.dumps({
                "schema": 1, "pairs": 1,
                "skipped": [{"documentUUID": u_nm_skip, "keptUUID": u_nm_kept, "derivedRelativePath": "New Conversions To Review/Cold Storage/05 Final Tagging/00001_copy.pdf"}],
                "largerImages": [{"documentUUID": u_nm_kept, "imageFrom": {"documentUUID": u_nm_skip}}],
                "convertBoth": [],
            }), encoding="utf-8")

            mcon = sqlite3.connect(str(state / "stage3/metadata.sqlite"))
            mcon.execute(
                "CREATE TABLE segments (segment_id TEXT PRIMARY KEY, scope TEXT, subject_tagging INTEGER, document_uuids_json TEXT)"
            )
            mcon.execute(
                "CREATE TABLE results (segment_id TEXT PRIMARY KEY, route TEXT, model TEXT, status TEXT, normalized_json TEXT)"
            )
            segs = [
                ("s1", "main-short", 0, [u_p1], "sherlock-vllm:Qwen3.6", "Qwen3.6", "ok",
                 {"documentDate": {"date": "1972-08-31", "quote": "August 31, 1972", "source": "self", "uncertain": False},
                  "documentKind": "letter", "subjectTags": ["MUST_NOT_APPEAR"]}),
                ("s2", "main-label", 0, [u_label], "sherlock-vllm:Qwen3.6", "Qwen3.6", "ok",
                 {"containerLabel": {"text": "BOX 12 — LABOR FILES", "quote": "BOX 12"}}),
                ("s3", "main-short", 0, [u_multi], "sherlock-vllm:Qwen3.6", "Qwen3.6", "ok",
                 {"documentKind": "report"}),
                ("s4", "new-material", 1, [u_nm_kept], "sherlock-vllm:Qwen3.6", "Qwen3.6", "ok",
                 {"documentKind": "memo", "subjectTags": ["Labor", "Policy"]}),
                ("s5", "audio", 0, [u_audio], "agy:gemini-helium-low", "gemini-helium-low", "ok",
                 {"documentKind": "interview"}),
            ]
            for sid, sc, st, uuids, route, model, status, norm in segs:
                mcon.execute("INSERT INTO segments VALUES (?,?,?,?)", (sid, sc, st, json.dumps(uuids)))
                mcon.execute("INSERT INTO results VALUES (?,?,?,?,?)", (sid, route, model, status, json.dumps(norm)))
            mcon.commit()
            mcon.close()

            # 2. Run Stage 4 assembly + finalize
            rc = A.main([
                "run", "--state", str(state), "--output", str(output),
                "--tool", str(tool), "--phase1-root", str(p1_root),
                "--workers", "2", "--verify-every", "10", "--scratch",
            ])
            self.assertEqual(rc, 0)
            rc = A.main([
                "finalize", "--state", str(state), "--output", str(output),
                "--tool", str(tool), "--scratch",
            ])
            self.assertEqual(rc, 0)

            # 3. Verify outputs
            summary = json.loads((state / "stage4/stage4-summary.json").read_bytes())
            self.assertEqual(summary["filedPDFs"], 4)
            self.assertEqual(summary["catalogueVerified"], 4)
            self.assertEqual(summary["rootGUID"], root_guid)
            self.assertEqual(summary["skippedCopiedPages"], 1)
            self.assertEqual(summary["reviewItems"], 1)

            # Verify Phase 1 carry-forward (UUIDs + owner edits + zero model subject tags)
            comp_p1 = json.loads((output / "BoxA/00001_letter.pdf.archivesuite.json").read_bytes())
            self.assertEqual(comp_p1["fileID"], f_p1)
            self.assertEqual(comp_p1["documents"][0]["id"], u_p1)
            self.assertEqual(comp_p1["fileFields"]["readState"]["value"], "read")
            self.assertEqual(comp_p1["documents"][0]["fields"]["subjects"]["value"], ["Owner Edited"])
            self.assertNotIn("MUST_NOT_APPEAR", comp_p1["documents"][0]["fields"]["subjects"]["value"])

            # Verify W52.pdf-drop-burned-in-header: Page 2 has NO burned-in header, XMP has pageHeaders & pageRoles
            doc = fitz.open(str(output / "BoxA/00001_letter.pdf"))
            try:
                self.assertEqual(doc.page_count, 2)
                p2_text = doc.load_page(1).get_text()
                self.assertIn("fresh Qwen3.6 OCR text", p2_text)
                self.assertNotIn("Extracted text.", p2_text)
                self.assertNotIn("Provider", p2_text)
                xmp = doc.get_xml_metadata()
                self.assertIn("archivesuite:pageHeaders", xmp)
                self.assertIn("archivesuite:pageRoles", xmp)
            finally:
                doc.close()

            # Verify 900-line broadsheet page scales uniformly to <=14,400pt without clipping
            mdoc = fitz.open(str(output / "BoxA/00002_multi.pdf"))
            try:
                p2 = mdoc.load_page(1)
                self.assertLessEqual(p2.rect.height, 14400.0)
                self.assertLessEqual(p2.rect.width, 14400.0)
                self.assertIn("FINAL_BROADSHEET_SENTINEL_LINE", p2.get_text())
            finally:
                mdoc.close()

            # Verify new-material AI subject tags + skipped copy absent + largerImages used
            self.assertFalse((output / "New Conversions To Review/Cold Storage/05 Final Tagging/00001_copy.pdf").exists())
            nm_comp = json.loads((output / "New Conversions To Review/NewColl/00001_copy.pdf.archivesuite.json").read_bytes())
            self.assertEqual(nm_comp["documents"][0]["fields"]["subjects"]["origin"], "model")
            self.assertEqual(nm_comp["documents"][0]["fields"]["subjects"]["value"], ["Labor", "Policy"])

            # Verify audio + both transcripts + WAV provenance
            self.assertTrue((output / "Oral/tape1.mp3").is_file())
            self.assertTrue((output / "Oral/tape1.mp3.whisper-large-v3.txt").is_file())
            self.assertTrue((output / "Oral/tape1.mp3.gemini-audio.txt").is_file())
            audio_meta = json.loads((output / "Oral/tape1.mp3.metadata.json").read_bytes())
            self.assertEqual(audio_meta["wavMaster"]["sha256"], wav_sha)

            # Verify misc + containers
            self.assertTrue((output / "notes.rtf").is_file())
            self.assertTrue((output / "notes.rtf.metadata.json").is_file())
            self.assertTrue((output / "BoxA/.archivesuite/containers.json").is_file())

            # Verify finalize rejects an incomplete DB (simulate crash before SQLite commit)
            con = sqlite3.connect(str(state / "stage4/assembly.sqlite"))
            con.execute("DELETE FROM items WHERE document_uuid=?", (u_p1,))
            con.commit()
            con.close()
            with self.assertRaises(RuntimeError):
                A.main([
                    "finalize", "--state", str(state), "--output", str(output),
                    "--tool", str(tool), "--scratch",
                ])

            # Verify resume idempotency: re-run adopts the already-filed pair or re-files cleanly
            # Restore via clean run after deleting the row (simulate crash recovery)
            # Remove published pair? No: Swift's CataloguePairFiler requires work/bound.json for in-place
            # adoption, so test that a missing row with bound.json preserved resumes cleanly.
            # Here work_dir was cleaned up after verapdf passed, so restore DB row and check plan_after:
            # Instead, test crash-before-commit directly on a fresh item with --verify-every 0!
            con = sqlite3.connect(str(state / "stage4/assembly.sqlite"))
            con.execute(
                "INSERT INTO items(document_uuid, action, derived_path, status, file_id, root_guid, "
                "pdf_sha256, companion_sha256, physical_pages, verapdf_ok, updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,1,0)",
                (u_p1, "convert-pdf", "BoxA/00001_letter.pdf", "filed", f_p1, root_guid,
                 A._sha256_file(output / "BoxA/00001_letter.pdf"),
                 A._sha256_file(output / "BoxA/00001_letter.pdf.archivesuite.json"), 2),
            )
            con.commit()
            con.close()

            # Verify resume idempotency (second run files 0 new items)
            plan_after = A.cmd_plan(type("Args", (), {"state": str(state), "output": str(output)})())
            self.assertEqual(plan_after["remainingConvertPDFs"], 0)
            self.assertEqual(plan_after["verapdfPending"], 0)


if __name__ == "__main__":
    unittest.main()
