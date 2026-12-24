"""Unit tests for `ext_colab_batch.py autoqueue` against a stand-in colab-job (no network, no live queue)."""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ext_colab_batch as ecb  # noqa: E402

FAKE_JOB = '''#!{python}
import json, sys
from pathlib import Path
here = Path(__file__).parent
if sys.argv[1] == 'status':
    print((here / 'status.json').read_text())
else:
    with (here / 'submits.jsonl').open('a') as fh:
        fh.write(json.dumps(sys.argv[1:]) + '\\n')
    print('job-%d' % len((here / 'submits.jsonl').read_text().splitlines()))
'''


class AutoqueueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.results = self.root / 'bench'
        self.staging = self.root / 'staging'
        self.state = self.root / 'state'
        self.pages = self.root / 'pages'
        for d in (self.results, self.staging / 'packs', self.pages):
            d.mkdir(parents=True)
        self.job = self.root / 'colab-job'
        self.job.write_text(FAKE_JOB.format(python=sys.executable))
        self.job.chmod(0o755)
        self.status()
        self.rows = []
        for target, value in (('MANIFEST', self.results / 'manifest-ext-v1.jsonl'), ('CACHE', self.root / 'cache'),
                              ('default_search', lambda: [self.pages])):
            p = patch.object(ecb, target, value)
            p.start()
            self.addCleanup(p.stop)
        env = patch.dict(os.environ, {'COLAB_JOB_BIN': str(self.job), 'ARCHIVE_COLAB_STAGING_ROOT': str(self.staging),
                                      'ARCHIVE_AUTOQUEUE_STATE': str(self.state)})
        env.start()
        self.addCleanup(env.stop)

    def status(self, *queued_packs):
        (self.root / 'status.json').write_text(json.dumps({'running': [], 'queued': [
            {'id': n, 'argv': ['python3', 'colab_cli_run.py', 'run', n]} for n in queued_packs]}))

    def stratum(self, name, pages=20, contamination='none found'):
        for i in range(pages):
            image, truth = f'{name} image {i}'.encode(), f'SECRET {name} reference {i}'.encode()
            (self.pages / f'src__{name}p{i:03d}.jpg').write_bytes(image)
            (self.pages / f'src__{name}p{i:03d}.txt').write_bytes(truth)
            self.rows.append({'stratum': name, 'source': 'src', 'page_id': f'{name}p{i:03d}', 'script': 'Latn',
                              'image_sha256': hashlib.sha256(image).hexdigest(),
                              'truth_sha256': hashlib.sha256(truth).hexdigest(), 'truth_chars': 30 + i,
                              'licence': 'x', 'convention': 'x', 'contamination': contamination,
                              'publish_image': False})
        ecb.MANIFEST.write_text(''.join(json.dumps(r) + '\n' for r in self.rows))

    def pack(self, name, stratum, reader, results=False, age_days=0.0):
        root = self.staging / 'packs' / name
        root.mkdir(parents=True)
        (root / 'candidates.json').write_text(json.dumps([{'key': reader}]))
        (root / 'ext_manifest.jsonl').write_text(json.dumps({'stratum': stratum, 'id': 'i'}) + '\n')
        if results:
            (self.staging / 'results' / name / 'ext' / reader).mkdir(parents=True)
        stamp = time.time() - age_days * 86400
        os.utime(root, (stamp, stamp))

    def run_cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ecb.main(['autoqueue', '--json', *argv]), 0)
        text = out.getvalue()
        return json.loads(text) if text.startswith('{') else text

    def submits(self):
        path = self.root / 'submits.jsonl'
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def queued_strata(self, result):
        return sorted(s for e in result['packs'] + result['waiting'] for s in e['strata'])

    def test_dry_run_writes_nothing(self):
        for i in range(24):
            self.stratum(f'N{i}')
        result = self.run_cli()
        self.assertEqual([e['rank'] for e in result['packs']], [100, 100])
        self.assertEqual(self.submits(), [])
        self.assertFalse(self.state.exists())
        self.assertEqual(list((self.staging / 'packs').iterdir()), [])

    def test_apply_submits_images_only_packs_once(self):
        for i in range(24):
            self.stratum(f'N{i}')
        first = self.run_cli('--apply', '--max-packs', '1')
        self.assertEqual(len(first['submitted']), 1)
        argv = self.submits()[0]
        record = json.loads((self.state / 'submitted.jsonl').read_text())
        self.assertEqual(argv[0], 'submit')
        self.assertEqual(argv[argv.index('--rank') + 1], '100')
        self.assertEqual(argv[argv.index('--priority') + 1], '3')
        self.assertIn(record['pack'], argv)
        self.assertEqual(record['job'], 'job-1')
        self.assertEqual('--fallback-gpu' in argv, record['gpu'] != 'L4')
        pack = self.staging / 'packs' / record['pack']
        self.assertEqual(len((pack / 'pilot3.jsonl').read_text().splitlines()), 3)
        files = [p for p in pack.rglob('*') if p.is_file()]
        self.assertEqual([p for p in files if p.suffix == '.txt' and 'support' not in p.parts], [])
        self.assertFalse(any(b'SECRET' in p.read_bytes() for p in files))
        # The stand-in queue stays empty, as after a pack left for Sherlock: the log alone must stop a repeat.
        os.utime(pack, (0, 0))
        second = self.run_cli('--apply')
        pairs = [(s, e['reader']) for e in [record] + second['submitted'] for s in e['strata']]
        self.assertEqual(len(pairs), len(set(pairs)))

    def test_queued_unscored_and_recently_staged_pairs_are_left_alone(self):
        for name, contamination in (('N1', 'x'), ('N2', 'x'), ('N3', 'x'), ('N4', 'x'), ('L124', 'x'),
                                    ('N5', 'Exclude PaddleOCR, Ovis and LightOn: trained on these records.')):
            self.stratum(name, contamination=contamination)
        readers = [key for key, _ in ecb.CORE_COLAB_READERS]
        for i, reader in enumerate(readers):
            self.pack(f'q{i}', 'N1', reader, age_days=30)
            self.pack(f'r{i}', 'N2', reader, results=True, age_days=30)
            self.pack(f's{i}', 'N3', reader, age_days=1)
            self.pack(f'old{i}', 'N4', reader, age_days=30)   # staged long ago, never ran: eligible again
        self.status('q0', 'q1', 'q2')
        result = self.run_cli('--max-age-h', '0')
        self.assertEqual(self.queued_strata(result), ['N4'])
        self.assertEqual(sorted({p.split(':')[0] for p in result['held']}), ['N5'])

    def test_sherlock_readers_stay_off_colab_and_every_stratum_still_gets_paddle(self):
        for i in range(3):
            self.stratum(f'N{i}')
        result = self.run_cli('--max-age-h', '0')
        self.assertEqual([(e['reader'], e['rank'], sorted(e['strata'])) for e in result['packs']],
                         [('paddle-vl16', 100, ['N0', 'N1', 'N2'])])

    def test_small_batch_waits_then_goes_by_age(self):
        self.stratum('N1')
        first = self.run_cli('--apply')
        self.assertEqual((first['submitted'], len(first['waiting'])), ([], 1))
        ages = json.loads((self.state / 'pending.json').read_text())
        (self.state / 'pending.json').write_text(json.dumps({k: v - 13 * 3600 for k, v in ages.items()}))
        self.assertEqual(len(self.run_cli('--apply')['submitted']), 1)

    def test_locked_or_unreadable_queue_submits_nothing(self):
        for i in range(24):
            self.stratum(f'N{i}')
        self.state.mkdir()
        with (self.state / 'lock').open('a+') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertIn('holds the lock', self.run_cli('--apply'))
        (self.root / 'status.json').write_text(json.dumps({'status': {'held': True}, 'queued': [], 'running': []}))
        self.assertIn('lane is held', self.run_cli('--apply'))
        (self.root / 'status.json').write_text('not json')
        with self.assertRaises(ValueError):
            ecb.main(['autoqueue', '--apply'])
        self.assertEqual(self.submits(), [])


if __name__ == '__main__':
    unittest.main()
