"""Unit tests for coverage-aware Colab batch planning in ext_colab_batch.py."""
from __future__ import annotations

import argparse
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ext_colab_batch as ecb  # noqa: E402


class ExtColabBatchPlanTests(unittest.TestCase):
    def test_plan_reads_score_sources_before_site_regeneration(self):
        with tempfile.TemporaryDirectory() as tmp:
            results = Path(tmp)
            manifest = results / 'manifest-ext-v1.jsonl'
            manifest.write_text('{"stratum": "N75", "script": "Newa"}\n')
            (results / 'ext-recent.json').write_text(json.dumps({'rows': [
                {'stratum': 'N75', 'reader': 'LightOnOCR-3-4B (Colab L4)', 'pages': 1, 'nes': 0.1},
                {'stratum': 'N75', 'reader': 'PaddleOCR-VL-1.6 (Colab T4)', 'pages': 1, 'nes': 0.2},
                {'stratum': 'N75', 'reader': 'OvisOCR3 (Colab T4)', 'pages': 1, 'nes': 0.3,
                 'eligibility': 'recall-diagnostic'},
            ]}))
            args = argparse.Namespace(no_queue=True, gpu=None, limit=0, json=True)
            output = io.StringIO()
            with patch.object(ecb, 'MANIFEST', manifest), redirect_stdout(output):
                self.assertEqual(ecb.plan(args), 0)

        planned = json.loads(output.getvalue())
        self.assertEqual(planned['summary']['two_local'], 1)
        self.assertEqual(
            [(job['stratum'], job['reader'], job['rank']) for job in planned['items']],
            [('N75', 'ovisocr3', ecb.RANK_TWO_LOCAL)],
        )

    def test_queued_specialists_use_candidate_keys(self):
        manifest = [{'stratum': 'N8', 'script': 'Arab'}, {'stratum': 'N11', 'script': 'Beng'}]
        batch_dir = Path(ecb.__file__).parent / 'ext-batches'
        qari, = json.loads((batch_dir / 'b6-spec-qari.candidates.json').read_text())
        indic, = json.loads((batch_dir / 'b6-spec-indic.candidates.json').read_text())
        inflight = {('N8', qari['key']), ('N11', indic['key'])}

        _, proposed = ecb.compute_plan(manifest, [], inflight)
        self.assertEqual([job for job in proposed if job['rank'] == ecb.RANK_SPECIALIST], [])

    def test_staged_single_stratum_packs_are_not_offered_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            colab_bin = cache / 'colab-job'
            colab_bin.touch()
            packs = {
                'first-reader': {'stratum': 'N79', 'candidate': 'ovisocr3'},
                'second-reader': {'stratum': 'N79', 'candidate': 'lightonocr3-4b'},
                'third-reader': {'strata': {'N79': 40}, 'candidates': ['paddle-vl16']},
                'fallback-ov-l46': {'pages': 40},
            }
            for name, metadata in packs.items():
                batch = cache / f'W52.bench-lang-script-expand-{name}'
                batch.mkdir()
                (batch / 'batch.json').write_text(json.dumps(metadata))
            lane = {
                'running': [{'argv': ['colab_cli_run.py', 'run', 'first-reader']}],
                'queued': [{'argv': ['colab_cli_run.py', 'run', name]} for name in list(packs)[1:]],
            }
            with patch.object(ecb.subprocess, 'check_output', return_value=json.dumps(lane)):
                inflight = ecb._load_inflight_pairs(cache, colab_bin)

        self.assertEqual(inflight, {
            ('N79', 'ovisocr3'), ('N79', 'lightonocr3-4b'), ('N79', 'paddle-vl16'), ('L46', 'ovisocr3'),
        })
        _, proposed = ecb.compute_plan([{'stratum': 'N79', 'script': 'Cyrl'}], [], inflight)
        self.assertFalse(any(job['reader'] in dict(ecb.CORE_COLAB_READERS) for job in proposed))

    def test_rank_ordering_zero_specialist_one_two_and_inflight_dedup(self):
        manifest = [
            {'stratum': 'N41', 'language': 'Amharic', 'script': 'Ethi', 'kind': 'print'},
            {'stratum': 'L20', 'language': 'Mauritian Creole', 'script': 'Latn', 'kind': 'print'},
            {'stratum': 'N11', 'language': 'Bengali', 'script': 'Beng', 'kind': 'print'},
            {'stratum': 'L16', 'language': 'Nahuatl', 'script': 'Latn', 'kind': 'manuscript'},
            {'stratum': 'N10', 'language': 'Urdu', 'script': 'Aran', 'kind': 'print'},
            {'stratum': 'E1', 'language': 'English', 'script': 'Latn', 'kind': 'print'},
        ]
        scores = [
            # N11 already has 1 core local read and 1 specialist
            {'stratum': 'N11', 'reader': 'PaddleOCR-VL-1.6 (Cloud GPU T4)', 'nes': 0.85},
            {'stratum': 'N11', 'reader': 'Indic-OCR-0.9B (Cloud GPU T4)', 'nes': 0.90},
            # L16 has 1 core local read
            {'stratum': 'L16', 'reader': 'PaddleOCR-VL-1.6 (Cloud GPU T4)', 'nes': 0.60},
            # N10 has 2 core local reads, no specialist
            {'stratum': 'N10', 'reader': 'PaddleOCR-VL-1.6 (Cloud GPU T4)', 'nes': 0.28},
            {'stratum': 'N10', 'reader': 'OvisOCR3 (Cloud GPU T4)', 'nes': 0.35},
            # Cloud reads do not count as local reads
            {'stratum': 'L20', 'reader': 'Gemini 4 Hydrogen (Cloud)', 'nes': 0.95},
        ]
        # E1 already has 1 core job in flight -> should not get a 0-local rank-100 slot
        inflight = {('E1', 'lightonocr3-4b')}

        summary, items = ecb.compute_plan(manifest, scores, inflight)
        self.assertEqual(summary['active_strata'], 6)
        self.assertEqual(summary['zero_local'], 3)  # E1, L20, N41 (scored only)
        self.assertEqual(summary['one_local'], 1)   # L16
        self.assertEqual(summary['two_local'], 2)   # N10, N11

        by_key = {(it['stratum'], it['rank']): it for it in items}
        # L20 and N41 get rank 100 (0 local, none inflight); E1 gets rank 300 (1 inflight)
        self.assertIn(('L20', ecb.RANK_ZERO_LOCAL), by_key)
        self.assertIn(('N41', ecb.RANK_ZERO_LOCAL), by_key)
        self.assertNotIn(('E1', ecb.RANK_ZERO_LOCAL), by_key)
        self.assertIn(('E1', ecb.RANK_ONE_LOCAL), by_key)
        # N41 (Ethi) and N10 (Aran) get rank 200 specialist; N11 already has one
        self.assertIn(('N41', ecb.RANK_SPECIALIST), by_key)
        self.assertIn(('N10', ecb.RANK_SPECIALIST), by_key)
        self.assertNotIn(('N11', ecb.RANK_SPECIALIST), by_key)
        # L16 gets rank 300 (2nd read, different from paddle-vl16)
        self.assertIn(('L16', ecb.RANK_ONE_LOCAL), by_key)
        self.assertNotEqual(by_key[('L16', ecb.RANK_ONE_LOCAL)]['reader'], 'paddle-vl16')
        # N10 gets rank 400 (3rd read -> lightonocr3-4b)
        self.assertIn(('N10', ecb.RANK_TWO_LOCAL), by_key)
        self.assertEqual(by_key[('N10', ecb.RANK_TWO_LOCAL)]['reader'], 'lightonocr3-4b')
        # Items are strictly ordered by rank
        ranks = [it['rank'] for it in items]
        self.assertEqual(ranks, sorted(ranks))

    def test_contamination_excludes_specialist_and_core_counted_separately(self):
        manifest = [
            {
                'stratum': 'N85',
                'language': 'Tibetan',
                'script': 'Tibt',
                'kind': 'manuscript',
                'contamination': 'Exclude BDRC/tibetan-ocr checkpoints or any model trained on BDRC/tibetan-ocr-benchmark.',
            },
            {'stratum': 'L20', 'language': 'Mauritian Creole', 'script': 'Latn', 'kind': 'print'},
        ]
        scores = [
            # Non-Core-3 local reads must NOT suppress scheduling Colab Core-3 reads.
            {'stratum': 'L20', 'reader': 'Apple Vision (Mac)', 'nes': 0.8},
            {'stratum': 'L20', 'reader': 'CHURRO-3B (Cloud GPU)', 'nes': 0.7},
        ]
        summary, items = ecb.compute_plan(manifest, scores, set(), ready_strata={'L20'})
        self.assertEqual(summary['core_zero'], 2)
        self.assertFalse(any(it['stratum'] == 'N85' and it['reader'] == 'bdrc-tibetan-ocr' for it in items))
        # L20 still receives a rank-100 Core-3 job and sorts ahead of uncached N85
        l20_jobs = [it for it in items if it['stratum'] == 'L20' and it['rank'] == ecb.RANK_ZERO_LOCAL]
        self.assertEqual(len(l20_jobs), 1)
        self.assertEqual(items[0]['stratum'], 'L20')

    def test_invalid_specialist_keys_removed(self):
        for bad in ('Hebr', 'Armn', 'Cyrl'):
            self.assertNotIn(bad, ecb.SCRIPT_SPECIALISTS)
        for key, (reader, _) in ecb.SCRIPT_SPECIALISTS.items():
            self.assertNotIn('/', reader, key)
            self.assertNotIn('tesseract', reader.lower(), key)

    def test_tier_one_prioritized_within_rank_tier(self):
        manifest = [
            {'stratum': 'T3X', 'language': 'SmallLang', 'script': 'Latn', 'kind': 'print'},
            {'stratum': 'T2X', 'language': 'Top40Lang', 'script': 'Latn', 'kind': 'print'},
            {'stratum': 'T1B', 'language': 'Armenian', 'script': 'Latn', 'kind': 'print'},
            {'stratum': 'T1A', 'language': 'Arabic', 'script': 'Latn', 'kind': 'print'},
        ]
        tiers = {'T3X': '3', 'T2X': '2', 'T1B': '1.b', 'T1A': '1.a'}
        _, items = ecb.compute_plan(manifest, [], set(), ready_strata=set(tiers), tier_map=tiers)
        rank100 = [it['stratum'] for it in items if it['rank'] == ecb.RANK_ZERO_LOCAL]
        self.assertEqual(rank100, ['T1A', 'T1B', 'T2X', 'T3X'])


if __name__ == '__main__':
    unittest.main()
