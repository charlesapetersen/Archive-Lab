"""Unit tests for Stage 3 resumable frontier metadata (phase2_metadata.py)."""

import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phase2_metadata as PM


def _make_ocr_db(path: Path, rows: dict[str, tuple[str | None, str | None]]) -> None:
    conn = sqlite3.connect(path)
    conn.execute(
        "CREATE TABLE pages (packed_sha256 TEXT PRIMARY KEY, primary_text TEXT, checker_text TEXT)"
    )
    for sha, (p, c) in rows.items():
        conn.execute("INSERT INTO pages VALUES (?, ?, ?)", (sha, p, c))
    conn.commit()
    conn.close()


class Phase2MetadataTest(unittest.TestCase):
    def test_build_and_run_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            stage1, stage2, stage3, kit = tmp / "stage1", tmp / "stage2", tmp / "stage3", tmp / "kit"
            for d in (stage1, stage2, stage3 / "transcripts", kit):
                d.mkdir(parents=True)

            manifest = {
                "sourceRootByTree": {"Archival Photos": str(tmp / "src")},
                "entries": [
                    {
                        "action": "convert-pdf",
                        "documentUUID": "u-box",
                        "derivedRelativePath": "FolderA/0001.pdf",
                        "itemType": "box",
                        "tags": ["Box"],
                        "colour": "red",
                    },
                    {
                        "action": "convert-pdf",
                        "documentUUID": "u-p1",
                        "derivedRelativePath": "FolderA/0002.pdf",
                        "itemType": "item",
                        "tags": ["Silicon Valley chapters"],
                        "colour": None,
                    },
                    {
                        "action": "convert-pdf",
                        "documentUUID": "u-p2",
                        "derivedRelativePath": "FolderA/0003.pdf",
                        "itemType": "item",
                        "tags": ["Silicon Valley chapters"],
                        "colour": None,
                    },
                    {
                        "action": "convert-pdf",
                        "documentUUID": "u-dated",
                        "derivedRelativePath": "FolderA/0004.pdf",
                        "itemType": "item",
                        "tags": ["1974", "05 May", "Day 12", "Stanford"],
                        "colour": None,
                    },
                    {
                        "action": "copy-and-transcribe-audio",
                        "documentUUID": "u-audio",
                        "derivedRelativePath": "Oral Histories/Interview.mp3",
                        "itemType": "audio",
                        "tags": [],
                        "colour": None,
                    },
                ],
            }
            (stage1 / "phase2-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            (stage3 / "transcripts" / "u-audio.whisper-large-v3.txt").write_text(
                "Recorded April 20, 2017. Interview with Alexander Astin about higher education.",
                encoding="utf-8",
            )
            kit_rows = [
                {"packedSHA256": "sha-box", "page": 0, "documents": [{"documentUUID": "u-box"}]},
                {"packedSHA256": "sha-p1", "page": 0, "documents": [{"documentUUID": "u-p1"}]},
                {"packedSHA256": "sha-p2", "page": 0, "documents": [{"documentUUID": "u-p2"}]},
                {"packedSHA256": "sha-dated", "page": 0, "documents": [{"documentUUID": "u-dated"}]},
            ]
            (kit / "pages-000.jsonl").write_text("".join(json.dumps(r) + "\n" for r in kit_rows), encoding="utf-8")
            _make_ocr_db(stage2 / "ocr.sqlite", {
                "sha-box": ("Box 14, Bertram Gold Papers", None),
                "sha-p1": ("May 10, 1974\nDear Bertram, Thank you for your note.", None),
                "sha-p2": ("Sincerely, John Doe, New York, NY", None),
                "sha-dated": (None, "May 12, 1974\nShort memo on Stanford admissions."),
            })

            info = PM.build_segments(stage1 / "phase2-manifest.json", kit, stage3)
            # 1 audio + 1 box label + 1 short run (u-p1+u-p2) + 1 short run (u-dated) = 4 segments
            self.assertEqual(info["segments"], 4)
            self.assertEqual(info["byScope"]["audio"], 1)
            self.assertEqual(info["byScope"]["main-label"], 1)
            self.assertEqual(info["byScope"]["main-short"], 2)
            self.assertEqual(info["vocabularySize"], 2)

            calls = []

            def fake_runner(prompt: str, model: str, _dir: Path):
                calls.append((model, prompt))
                if "Box 14, Bertram Gold Papers" in prompt:
                    return json.dumps({
                        "kind": "other",
                        "container_label": {"value": "Box 14, Bertram Gold Papers", "quote": "Box 14, Bertram Gold Papers"},
                        "date": {"year": None, "month": None, "day": None, "lo": None, "hi": None,
                                 "date_uncertain": True, "source": "self", "quote": ""},
                        "enclosure": {"announces": False, "sent_with_previous": False, "confidence": 0.0},
                    }), None
                if "May 10, 1974" in prompt:
                    return json.dumps({
                        "kind": "letter",
                        "sender": [{"name": "John Doe", "quote": "John Doe"}],
                        "recipient": [{"name": "Bertram", "quote": "Dear Bertram"}],
                        "date": {"year": 1974, "month": 5, "day": 10, "lo": 1974, "hi": 1974,
                                 "date_uncertain": False, "source": "self", "quote": "May 10, 1974"},
                        "enclosure": {"announces": False, "sent_with_previous": False, "confidence": 0.0},
                    }), None
                if "Alexander Astin" in prompt:
                    return json.dumps({
                        "kind": "other",
                        "title": {"value": "Interview with Alexander Astin", "quote": "Interview with Alexander Astin"},
                        "date": {"year": 2017, "month": 4, "day": 20, "lo": 2017, "hi": 2017,
                                 "date_uncertain": False, "source": "self", "quote": "April 20, 2017"},
                        "enclosure": {"announces": False, "sent_with_previous": False, "confidence": 0.0},
                    }), None
                return json.dumps({
                    "kind": "memo",
                    "date": {"year": 1974, "month": 5, "day": 12, "lo": 1974, "hi": 1974,
                             "date_uncertain": False, "source": "self", "quote": "May 12, 1974"},
                    "enclosure": {"announces": False, "sent_with_previous": False, "confidence": 0.0},
                }), None

            res1 = PM.run_metadata(stage3, stage2, concurrency=2, runner=fake_runner)
            self.assertEqual(res1["processed"], 4)
            self.assertEqual(res1["counts"]["ok"], 4)

            # Second run is a no-op (resumable)
            res2 = PM.run_metadata(stage3, stage2, concurrency=2, runner=fake_runner)
            self.assertEqual(res2["processed"], 0)
            self.assertEqual(len(calls), 4)

            summary = PM.summarize(stage3)
            self.assertEqual(summary["byStatus"]["ok"], 4)

    def test_quota_fast_stop_and_colab_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            stage1, stage2, stage3, kit = tmp / "stage1", tmp / "stage2", tmp / "stage3", tmp / "kit"
            for d in (stage1, stage2, stage3 / "transcripts", kit):
                d.mkdir(parents=True)

            manifest = {
                "sourceRootByTree": {"Archival Photos": str(tmp / "src")},
                "entries": [
                    {
                        "action": "convert-pdf",
                        "documentUUID": "u-1",
                        "derivedRelativePath": "FolderA/0001.pdf",
                        "itemType": "box",
                        "tags": ["Box"],
                        "colour": "red",
                    },
                    {
                        "action": "convert-pdf",
                        "documentUUID": "u-2",
                        "derivedRelativePath": "FolderA/0002.pdf",
                        "itemType": "item",
                        "tags": ["Stanford"],
                        "colour": None,
                    },
                ],
            }
            (stage1 / "phase2-manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            kit_rows = [
                {"packedSHA256": "sha-1", "page": 0, "documents": [{"documentUUID": "u-1"}]},
                {"packedSHA256": "sha-2", "page": 0, "documents": [{"documentUUID": "u-2"}]},
            ]
            (kit / "pages-000.jsonl").write_text("".join(json.dumps(r) + "\n" for r in kit_rows), encoding="utf-8")
            _make_ocr_db(stage2 / "ocr.sqlite", {
                "sha-1": ("Box 7, Stanford Papers", None),
                "sha-2": ("June 3, 1981\nDear Alice, Hello.", None),
            })

            PM.build_segments(stage1 / "phase2-manifest.json", kit, stage3)

            def quota_runner(_prompt: str, _model: str, _dir: Path):
                return None, "RESOURCE_EXHAUSTED (code 429): Individual quota reached. Resets in 2h15m10s."

            res = PM.run_metadata(stage3, stage2, concurrency=1, runner=quota_runner)
            self.assertTrue(res.get("quotaExhausted"))
            self.assertEqual(res.get("quotaResetSeconds"), 2 * 3600 + 15 * 60 + 10)

            pack_dir = tmp / "colab-pack"
            exp = PM.export_colab_pack(stage3, stage2, pack_dir, shard_size=1)
            self.assertEqual(exp["exported"], 2)
            self.assertEqual(len(exp["shards"]), 2)

            results_dir = tmp / "colab-results"
            results_dir.mkdir()
            replies = []
            for shard in exp["shards"]:
                for line in (pack_dir / shard["file"]).read_text(encoding="utf-8").splitlines():
                    req = json.loads(line)
                    if "Box 7" in req["prompt"]:
                        reply = json.dumps({
                            "kind": "other",
                            "container_label": {"value": "Box 7, Stanford Papers", "quote": "Box 7, Stanford Papers"},
                            "date": {"year": None, "month": None, "day": None, "lo": None, "hi": None,
                                     "date_uncertain": True, "source": "self", "quote": ""},
                            "enclosure": {"announces": False, "sent_with_previous": False, "confidence": 0.0},
                        })
                    else:
                        reply = json.dumps({
                            "kind": "letter",
                            "recipient": [{"name": "Alice", "quote": "Dear Alice"}],
                            "date": {"year": 1981, "month": 6, "day": 3, "lo": 1981, "hi": 1981,
                                     "date_uncertain": False, "source": "self", "quote": "June 3, 1981"},
                            "enclosure": {"announces": False, "sent_with_previous": False, "confidence": 0.0},
                        })
                    replies.append(json.dumps({
                        "segment_id": req["segment_id"],
                        "request_sha256": req["request_sha256"],
                        "model": "google/gemini-3.8-flash",
                        "route": "google.colab.ai:google/gemini-3.8-flash",
                        "text": reply,
                    }))
            (results_dir / "replies-000.jsonl").write_text("\n".join(replies) + "\n", encoding="utf-8")
            imp = PM.import_colab_pack(stage3, stage2, results_dir)
            self.assertEqual(imp["imported"], 2)
            self.assertEqual(imp["parse-error"], 0)
            self.assertEqual(PM.summarize(stage3)["byStatus"]["ok"], 2)


if __name__ == "__main__":
    unittest.main()
