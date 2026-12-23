#!/usr/bin/env python3
"""Downloads every rater's answers. The link comes from $DEGRADATION_PULL_URL or the Keychain (README)."""
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

url = os.environ.get('DEGRADATION_PULL_URL') or subprocess.run(
    ['security', 'find-generic-password', '-s', 'ArchiveSuite.DegradationSheet', '-a', 'pull', '-w'],
    capture_output=True, text=True).stdout.strip()
if not url:
    sys.exit('no pull link: see ops/degradation-sheet/README.md')
with urllib.request.urlopen(url, timeout=60) as response:
    data = json.load(response)
if not data.get('ok'):
    sys.exit('the pull link was refused')
out = Path(sys.argv[1] if len(sys.argv) > 1 else
           Path.home() / 'Models/archive-suite/bench-corpus/degradation-sheet/ratings.json')
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(data, indent=1) + '\n')
for doc in data['raters']:
    print(f"{doc['rater']}: {sum(1 for r in doc['ratings'].values() if r['value'])} pages rated")
print(out)
