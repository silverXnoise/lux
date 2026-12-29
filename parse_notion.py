import json
import os

fpath = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'hermes', 'cache', 'spillover', 'call_d52f898ca2cb453eb33a68753aa84b8d.txt')
with open(fpath, 'r') as f:
    data = json.loads(f.read())

results = data.get('results', [])
print(f'Total rows: {len(results)}')
for r in results:
    name = r.get('Name', '')
    status = r.get('Status', '')
    branch = r.get('Branch', '')
    assigned = r.get('Assigned Agent', '')
    lux_id = r.get('userDefined:ID', '')
    phase = r.get('Phase', '')
    gh_pr = r.get('GitHub PR', '')
    blocked = r.get('Blocked by', '')
    url = r.get('url', '')
    print(f'LUX-{lux_id} | {name} | Status={status} | Assigned={assigned} | Branch={branch} | Phase={phase} | PR={gh_pr} | Blocked={blocked}')
    print(f'  URL: {url}')