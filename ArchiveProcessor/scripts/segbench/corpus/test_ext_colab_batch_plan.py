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

    def test_existing_colab_holds_preserve_coverage_and_other_readers(self):
        rows = [
            {'stratum': 'L124', 'script': 'Latn'},
            {'stratum': 'N162', 'script': 'Arab'},
            {'stratum': 'N161', 'script': 'Arab'},
        ]
        summary, jobs = ecb.compute_plan(rows, [], set())

        self.assertEqual(summary['active_strata'], 3)
        self.assertEqual(summary['source_hold_strata'], ['L124'])
        self.assertEqual(summary['exposure_hold_pairs'], ['N162:qari-ocr-v03-2b'])
        self.assertFalse(any(job['stratum'] == 'L124' for job in jobs))
        self.assertTrue(any(job['stratum'] == 'N162' and job['rank'] == ecb.RANK_ZERO_LOCAL for job in jobs))
        self.assertEqual(
            [job['stratum'] for job in jobs if job['reader'] == 'qari-ocr-v03-2b'],
            ['N161'],
        )

    def test_build_rejects_held_selections_before_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root / 'manifest-ext-v1.jsonl'
            manifest.write_text(json.dumps({
                'stratum': 'N162', 'source': 'fixture', 'page_id': '1',
                'publish_image': False, 'licence': 'fixture', 'contamination': 'fixture',
                'convention': 'fixture',
            }) + '\n')
            candidates = root / 'candidates.json'
            candidates.write_text(json.dumps([{'key': 'qari-ocr-v03-2b'}]))
            work = root / 'work'
            args = argparse.Namespace(strata='N162', work=str(work), candidates=str(candidates))
            with patch.object(ecb, 'MANIFEST', manifest):
                with self.assertRaisesRegex(SystemExit, 'N162 / qari-ocr-v03-2b'):
                    ecb.build(args)
                args.strata = 'N162,L124'
                with self.assertRaisesRegex(SystemExit, 'L124: Nyingarn'):
                    ecb.build(args)
                candidates.write_text(json.dumps([{'key': 'coptic-all-calamari', 'adapter': 'calamari'}]))
                args.strata = 'N162'
                with self.assertRaisesRegex(SystemExit, '--pack-type calamari-ocr-ext'):
                    ecb.build(args)
                candidates.write_text(json.dumps([{'key': 'bdrc-tibetan-ocr', 'adapter': 'transformers'}]))
                with self.assertRaisesRegex(SystemExit, '--pack-type peft-vlm-ocr-ext'):
                    ecb.build(args)
                candidates.write_text(json.dumps([{'key': 'honkoku-ocr', 'adapter': 'honkoku'}]))
                with self.assertRaisesRegex(SystemExit, '--pack-type honkoku-ocr-ext'):
                    ecb.build(args)
            self.assertFalse(work.exists())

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

    def test_specialist_fallback_gpu_and_group_planned_batches(self):
        manifest = [
            {'stratum': 'N10', 'language': 'Urdu', 'script': 'Aran', 'kind': 'print'},
            {'stratum': 'N9', 'language': 'Korean', 'script': 'Hang', 'kind': 'print'},
            {'stratum': 'N38', 'language': 'Sinhala', 'script': 'Sinh', 'kind': 'print'},
            {'stratum': 'N45', 'language': 'Arabic', 'script': 'Arab', 'kind': 'print'},
        ]
        with patch.object(ecb, 'SPECIALIST_PILOT_HOLDS', {}):
            _, items = ecb.compute_plan(manifest, [], set())
        specs = {it['stratum']: it for it in items if it['rank'] == ecb.RANK_SPECIALIST}
        self.assertIsNone(specs['N10']['fallback_gpu'])
        self.assertEqual(specs['N38']['fallback_gpu'], 'T4:high-mem')
        self.assertIsNone(specs['N9']['fallback_gpu'])
        self.assertEqual(specs['N45']['fallback_gpu'], 'L4')
        core = {it['reader']: it for it in items if it['rank'] == ecb.RANK_ZERO_LOCAL}
        for reader, it in core.items():
            if it['gpu'] in ('T4-std', 'T4-hm'):
                self.assertEqual(it['fallback_gpu'], 'L4', reader)
            else:
                self.assertIsNone(it['fallback_gpu'], reader)

        planned_items = [
            {'rank': 100, 'tier': '0-local', 'gpu': 'L4', 'fallback_gpu': None, 'reader': 'lightonocr3-4b', 'stratum': 'S1', 'pages': 40, 'ready': True},
            {'rank': 100, 'tier': '0-local', 'gpu': 'L4', 'fallback_gpu': None, 'reader': 'lightonocr3-4b', 'stratum': 'S2', 'pages': 40, 'ready': True},
            {'rank': 100, 'tier': '0-local', 'gpu': 'L4', 'fallback_gpu': None, 'reader': 'lightonocr3-4b', 'stratum': 'S3', 'pages': 150, 'ready': True},
            {'rank': 100, 'tier': '0-local', 'gpu': 'L4', 'fallback_gpu': None, 'reader': 'lightonocr3-4b', 'stratum': 'S4', 'pages': 40, 'ready': False},
        ]
        batches = ecb.group_planned_batches(planned_items, max_pages=220)
        self.assertEqual(len(batches), 2)
        self.assertEqual((batches[0]['strata'], batches[0]['pages']), (['S1', 'S2'], 80))
        self.assertEqual((batches[1]['strata'], batches[1]['pages']), (['S3'], 150))

    def _make_staged_pack(self, packs_root: Path, pack_name: str, strata_pages: dict[str, int],
                          cands: list[dict], pack_type: str = 'vllm-ocr-ext', img_bytes: int = 1000,
                          sha_override: str | None = None, extra_pack_type: dict | None = None) -> None:
        pdir = packs_root / pack_name
        (pdir / 'images').mkdir(parents=True)
        (pdir / 'candidates.json').write_text(json.dumps(cands), encoding='utf-8')
        pt = {'pack_type': pack_type}
        if extra_pack_type:
            pt.update(extra_pack_type)
        (pdir / 'pack-type.json').write_text(json.dumps(pt), encoding='utf-8')
        rows = []
        for s, n in strata_pages.items():
            for idx in range(n):
                img = f'images/src__{s}_p{idx}.jpg'
                (pdir / img).write_bytes(b'x' * img_bytes)
                rows.append({
                    'id': f'src__{s}_p{idx}',
                    'image': img,
                    'sha256': sha_override or ('0' * 64),
                    'stratum': s,
                })
        (pdir / 'ext_manifest.jsonl').write_text(
            ''.join(json.dumps(r) + '\n' for r in rows), encoding='utf-8',
        )

    def test_argv_parser_last_flag_wins_and_default_gpu(self):
        parsed = ecb._parse_colab_run_argv([
            'python3', 'colab_cli_run.py', 'run', 'p1',
            '--gpu', 'T4', '--no-high-mem', '--high-mem', '--tag', 'OLD', '--tag', 'NEW',
        ])
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed['slot'], 'T4:high-mem')
        self.assertEqual(parsed['gpu_flags'], ['--gpu', 'T4', '--high-mem'])
        self.assertEqual(parsed['extra_flags'], (('--tag', 'NEW'),))

        default_l4 = ecb._parse_colab_run_argv(['python3', 'colab_cli_run.py', 'run', 'p2'])
        self.assertIsNotNone(default_l4)
        self.assertEqual(default_l4['slot'], 'L4')

        a100_std = ecb._parse_colab_run_argv(['python3', 'colab_cli_run.py', 'run', 'p3', '--gpu', 'A100', '--no-high-mem'])
        a100_hm = ecb._parse_colab_run_argv(['python3', 'colab_cli_run.py', 'run', 'p4', '--gpu', 'A100'])
        self.assertEqual(a100_std['slot'], 'A100:standard')
        self.assertEqual(a100_hm['slot'], 'A100:high-mem')

    def test_plan_consolidations_groups_compatible_small_packs_and_skips_ineligible(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packs_root = root / 'packs'
            results_root = root / 'results'
            cands_lo = [{'key': 'lightonocr3-4b', 'model': 'lightonai/LightOnOCR-3-4B'}]
            cands_other = [{'key': 'ovisocr3', 'model': 'AIDC-AI/OvisOCR3'}]

            # Build manifest rows for S1..S8 (40p each)
            manifest_rows = [
                {'stratum': s, 'page_id': f'{s}_p{i}', 'source': 'src', 'image_sha256': '0' * 64, 'truth_chars': 100 + i}
                for s in ('S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7', 'S8')
                for i in range(40)
            ]
            self._make_staged_pack(packs_root, 'p1-s1', {'S1': 40}, cands_lo)
            self._make_staged_pack(packs_root, 'p2-s2', {'S2': 40}, cands_lo)
            # S3 has partial local results -> must NOT be consolidated
            self._make_staged_pack(packs_root, 'p3-s3', {'S3': 40}, cands_lo)
            (results_root / 'p3-s3').mkdir(parents=True)
            (results_root / 'p3-s3' / 'partial.json').write_text('{}')
            # S4 uses a different model -> different group (singleton -> not consolidated)
            self._make_staged_pack(packs_root, 'p4-s4', {'S4': 40}, cands_other)
            # S5 has duplicate stratum S1 -> must not merge into the same bin as p1-s1
            self._make_staged_pack(packs_root, 'p5-dup', {'S1': 40}, cands_lo)
            # S6 is different rank -> different group (singleton)
            self._make_staged_pack(packs_root, 'p6-r300', {'S6': 40}, cands_lo)
            # S7 has drifted page SHA-256 -> must NOT be consolidated
            self._make_staged_pack(packs_root, 'p7-drift', {'S7': 40}, cands_lo, sha_override='f' * 64)
            # S8 has extra_pip in pack-type.json -> must NOT be consolidated
            self._make_staged_pack(packs_root, 'p8-extra', {'S8': 40}, cands_lo, extra_pack_type={'extra_pip': ['foo']})

            def mk_job(
                jid: str,
                pack: str,
                rank: int = 100,
                sub: float = 1.0,
                fb: str | None = None,
                upload_results: bool = True,
            ) -> dict:
                argv = ['python3', 'ArchiveProcessor/scripts/segbench/colab/colab_cli_run.py',
                        'run', pack, '--gpu', 'L4']
                if upload_results:
                    argv.append('--upload-results')
                argv.extend(['--snapshot-interval-s', '600',
                             '--max-wall-s', '5400', '--no-release', '--tag', ecb.CONSOLIDATE_ITEM])
                j = {
                    'id': jid, 'project': 'Archive Suite', 'item': ecb.CONSOLIDATE_ITEM,
                    'cwd': '/tmp', 'priority': 3, 'rank': rank, 'submitted': sub, 'max_wall_s': 21600,
                    'argv': argv,
                }
                if fb:
                    j['fallback_gpu'] = fb
                return j

            queued = [
                mk_job('j1', 'p1-s1', 100, 1.0, upload_results=True),
                mk_job('j2', 'p2-s2', 100, 2.0, upload_results=False),
                mk_job('j3', 'p3-s3', 100, 3.0),
                mk_job('j4', 'p4-s4', 100, 4.0),
                mk_job('j5', 'p5-dup', 100, 5.0),
                mk_job('j6', 'p6-r300', 300, 6.0),
                mk_job('j7', 'p7-drift', 100, 7.0),
                mk_job('j8', 'p8-extra', 100, 8.0),
            ]
            plans = ecb.plan_consolidations(queued, manifest_rows, packs_root=packs_root, results_root=results_root)
            self.assertEqual(len(plans), 1)
            self.assertEqual(plans[0]['source_ids'], ['j1', 'j2'])
            self.assertEqual(plans[0]['strata'], ['S1', 'S2'])
            self.assertEqual(plans[0]['pages'], 80)
            self.assertEqual(plans[0]['runner_max_wall_s'], 7200)
            self.assertNotIn(('--upload-results', None), plans[0]['extra_flags'])

    def test_consolidate_apply_race_safety_and_fallback_forwarding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packs_root = root / 'packs'
            cands = [{'key': 'sinhala-pali-lightonocr-1b', 'model': 'pathnirvana/sinhala-pali-ocr-lightonocr-1b'}]
            manifest_rows = [
                {'stratum': s, 'page_id': f'{s}_p{i}', 'source': 'src', 'image_sha256': '0' * 64, 'truth_chars': 100 + i}
                for s in ('S1', 'S2') for i in range(20)
            ]
            manifest = root / 'manifest-ext-v1.jsonl'
            manifest.write_text(''.join(json.dumps(r) + '\n' for r in manifest_rows), encoding='utf-8')
            self._make_staged_pack(packs_root, 'p1', {'S1': 20}, cands)
            self._make_staged_pack(packs_root, 'p2', {'S2': 20}, cands)
            colab_bin = root / 'colab-job'
            colab_bin.touch()

            queued = [
                {
                    'id': f'j{i}', 'project': 'Archive Suite', 'item': ecb.CONSOLIDATE_ITEM,
                    'cwd': '/tmp', 'priority': 3, 'rank': 200, 'submitted': float(i), 'max_wall_s': 21600,
                    'fallback_gpu': 'T4:high-mem',
                    'argv': ['python3', 'ArchiveProcessor/scripts/segbench/colab/colab_cli_run.py',
                             'run', f'p{i}', '--gpu', 'L4'] + (['--no-release'] if i == 2 else []) + ['--tag', ecb.CONSOLIDATE_ITEM],
                }
                for i in (1, 2)
            ]

            # Case 1a: atomic `colab-job replace` supported -> single atomic call with --fallback-gpu & --dest
            # Also verify stdout stays valid JSON even when build() prints progress to stdout!
            replace_cmds: list[list[str]] = []

            def fake_build_noisy(b_args):
                print('OK staged pack (should go to stderr when --json)')
                return 0

            def fake_run_replace(cmd, *a, **kw):
                replace_cmds.append(list(cmd))
                return ecb.subprocess.CompletedProcess(cmd, 0, stdout='new-atomic-id\n', stderr='')

            args = argparse.Namespace(
                apply=True, min_packs=2, small_below_pages=160, max_pages=220, max_mb=450.0,
                max_batches=1, item=ecb.CONSOLIDATE_ITEM, json=True,
            )
            out_a = io.StringIO()
            err_a = io.StringIO()
            with (
                patch.dict('os.environ', {'COLAB_JOB_BIN': str(colab_bin), 'ARCHIVE_COLAB_STAGING_ROOT': str(root)}),
                patch.object(ecb, 'MANIFEST', manifest),
                patch.object(ecb, 'CACHE', root / 'cache'),
                patch.object(ecb, 'build', side_effect=fake_build_noisy) as mock_build_a,
                patch.object(ecb.subprocess, 'check_output', return_value=json.dumps({'queued': queued})),
                patch.object(ecb.subprocess, 'run', side_effect=fake_run_replace),
                redirect_stdout(out_a),
                ecb.contextlib.redirect_stderr(err_a),
            ):
                rc_a = ecb.consolidate(args)
            self.assertEqual(rc_a, 0)
            mock_build_a.assert_called_once()
            self.assertEqual(mock_build_a.call_args[0][0].dest, str(root))
            self.assertIn('OK staged pack', err_a.getvalue())
            parsed_a = json.loads(out_a.getvalue())
            self.assertEqual(len(replace_cmds), 1)
            self.assertEqual(replace_cmds[0][1:4], ['replace', '--replaces', 'j1,j2'])
            self.assertIn('--fallback-gpu', replace_cmds[0])
            self.assertIn('--dest', replace_cmds[0])
            self.assertEqual(replace_cmds[0].count('--no-release'), 1)
            self.assertEqual(parsed_a['applied'][0]['cancelled_ids'], ['j1', 'j2'])

            # Case 1b: if atomic `replace` fails/is refused, consolidation skips cleanly without racy submit+cancel
            def fake_run_refused(cmd, *a, **kw):
                return ecb.subprocess.CompletedProcess(cmd, 1, stdout='', stderr='source job not queued\n')

            out_b = io.StringIO()
            with (
                patch.dict('os.environ', {'COLAB_JOB_BIN': str(colab_bin), 'ARCHIVE_COLAB_STAGING_ROOT': str(root)}),
                patch.object(ecb, 'MANIFEST', manifest),
                patch.object(ecb, 'CACHE', root / 'cache'),
                patch.object(ecb, 'build', return_value=0),
                patch.object(ecb.subprocess, 'check_output', return_value=json.dumps({'queued': queued})),
                patch.object(ecb.subprocess, 'run', side_effect=fake_run_refused),
                redirect_stdout(out_b),
            ):
                rc_b = ecb.consolidate(args)
            self.assertEqual(rc_b, 0)
            self.assertEqual(json.loads(out_b.getvalue())['applied'], [])

            # Case 2: j1 leaves queue mid-build -> submit/replace must be skipped cleanly
            status_calls = [0]

            def fake_check_output_race(cmd, *a, **kw):
                if cmd[1] == 'status':
                    status_calls[0] += 1
                    return json.dumps({'queued': queued if status_calls[0] == 1 else [queued[1]]})
                raise AssertionError(f'submit/show must not be called when source left queue: {cmd}')

            out2 = io.StringIO()
            with (
                patch.dict('os.environ', {'COLAB_JOB_BIN': str(colab_bin), 'ARCHIVE_COLAB_STAGING_ROOT': str(root)}),
                patch.object(ecb, 'MANIFEST', manifest),
                patch.object(ecb, 'CACHE', root / 'cache'),
                patch.object(ecb, 'build', return_value=0),
                patch.object(ecb.subprocess, 'check_output', side_effect=fake_check_output_race),
                redirect_stdout(out2),
            ):
                rc2 = ecb.consolidate(args)
            self.assertEqual(rc2, 0)
            self.assertEqual(json.loads(out2.getvalue())['applied'], [])

    def test_load_inflight_pairs_canonicalizes_urdu_nastaliq_alias(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cache = root / 'cache'
            bdir = cache / 'W52.bench-lang-script-expand-b205-spec-urdu-n10-20261220'
            bdir.mkdir(parents=True)
            (bdir / 'batch.json').write_text(json.dumps({
                'strata': {'N10': 40},
                'candidates': ['urdu-nastaliq'],
            }), encoding='utf-8')
            colab_bin = root / 'colab-job'
            colab_bin.write_text('#!/bin/sh\n', encoding='utf-8')
            status = {
                'running': [],
                'queued': [{
                    'argv': ['python3', 'colab_cli_run.py', 'run', 'b205-spec-urdu-n10-20261220'],
                    'note': 'specialist r200 Urdu Nastaliq',
                }],
            }
            with patch.object(ecb.subprocess, 'check_output', return_value=json.dumps(status)):
                pairs = ecb._load_inflight_pairs(cache_dir=cache, colab_bin=colab_bin)
            self.assertIn(('N10', 'urdu-nastaliq-qwen3vl-2b'), pairs)

    def test_compute_plan_skips_specialist_pilot_holds(self):
        manifest = [
            {'stratum': 'N38', 'language': 'Sinhala', 'script': 'Sinh', 'contamination': ''},
            {'stratum': 'N40', 'language': 'Arabic', 'script': 'Arab', 'contamination': ''},
            {'stratum': 'N45', 'language': 'Wolof', 'script': 'Arab', 'contamination': ''},
            {'stratum': 'N153', 'language': 'Arabic', 'script': 'Arab', 'contamination': ''},
            {'stratum': 'N176', 'language': 'Eastern Turki (Chagatai)', 'script': 'Arab', 'contamination': ''},
            {'stratum': 'N229', 'language': 'Korean', 'script': 'Hang', 'contamination': ''},
        ]
        summary, items = ecb.compute_plan(manifest, [], set())
        spec_pairs = {(it['stratum'], it['reader']) for it in items if it['rank'] == ecb.RANK_SPECIALIST}
        self.assertNotIn(('N38', 'sinhala-pali-lightonocr-1b'), spec_pairs)
        self.assertNotIn(('N40', 'qari-ocr-v03-2b'), spec_pairs)
        self.assertNotIn(('N45', 'qari-ocr-v03-2b'), spec_pairs)
        self.assertNotIn(('N153', 'qari-ocr-v03-2b'), spec_pairs)
        self.assertNotIn(('N229', 'bandit-ocr'), spec_pairs)
        self.assertIn(('N176', 'qari-ocr-v03-2b'), spec_pairs)
        self.assertEqual(summary['pilot_holds'], 5)
        self.assertEqual(
            summary['pilot_hold_pairs'],
            ['N153:qari-ocr-v03-2b', 'N229:bandit-ocr', 'N38:sinhala-pali-lightonocr-1b', 'N40:qari-ocr-v03-2b', 'N45:qari-ocr-v03-2b'],
        )

    def test_surya_ethiopic_specialist_classified_as_specialist(self):
        self.assertEqual(
            ecb._classify_reader('Surya Fidel/HHD Ethiopic (Colab T4)'),
            ('specialist', 'surya-fidel-hhd-ethiopic'),
        )
        self.assertEqual(ecb._classify_reader('Surya 0.5 (Colab T4)')[0], 'challenger')

    def test_compute_plan_scopes_urdu_nastaliq_to_urdu(self):
        manifest = [
            {'stratum': 'N10', 'language': 'Urdu', 'script': 'Aran', 'contamination': ''},
            {'stratum': 'N246', 'language': 'Persian', 'script': 'Aran', 'contamination': ''},
        ]
        _, items = ecb.compute_plan(manifest, [], set())
        spec_pairs = {(it['stratum'], it['reader']) for it in items if it['rank'] == ecb.RANK_SPECIALIST}
        self.assertIn(('N10', 'urdu-nastaliq-qwen3vl-2b'), spec_pairs)
        self.assertNotIn(('N246', 'urdu-nastaliq-qwen3vl-2b'), spec_pairs)


if __name__ == '__main__':
    unittest.main()
