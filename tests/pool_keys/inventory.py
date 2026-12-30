"""Enumerate (driver group, pool configuration), including non-matrix evidence."""

from run import build

build(
    "site-tests",
    "inventory",
    r"""
RUN --network=none <<'SH'
set -eu
python tests/build.py --selection >/tmp/selected.json
python tests/build.py --matrix >/tmp/groups.json
python - <<'PY'
import json
groups=json.load(open('/tmp/groups.json'))['groups']
configs={}
for row in json.load(open('/tmp/selected.json')):
    if row['connection']!='pooled':
        continue
    key=row['group']
    language,pool,version=groups[key][:3]
    if 'poolConfig' in row:
        pool=row['poolConfig']
        version=row['version']
    configs[key,pool]=dict(group=key,language=language,pool=pool,catalogVersion=version)
with open('/tmp/results/catalog.jsonl','w') as f:
    for key in sorted(configs):
        print(json.dumps(configs[key],ensure_ascii=False),file=f)
PY
SH""",
)
