"""Compare the new checker's output on the held-out posts with the AI reference and the earlier bench run."""
import json, sqlite3, sys, glob, collections
from pathlib import Path
from openpyxl import load_workbook
R = Path('/Users/Shared/Projects/spot/runs')
base = R / 'checker-validation'
db = sqlite3.connect(f"file:{base/'e2e/checker.sqlite3'}?immutable=1", uri=True)
print('integrity:', db.execute('pragma integrity_check').fetchone()[0],
      '| results', db.execute('select count(*) from results').fetchone()[0],
      '| distinct rows', db.execute('select count(distinct row_no) from results').fetchone()[0],
      '| tasks', dict(db.execute('select status,count(*) from tasks group by status')))
files = glob.glob(str(base / 'box/*/de/*.xlsx')); assert len(files) == 1, files
report = json.loads(Path(files[0]).with_suffix('.checks.json').read_text())
print('file went to:', Path(files[0]).parent.parent.name, '| passed:', report['passed'])
for c in report['checks']: print(f"   {c['status']:7s} {c['name']}: {c['detail']}")
ws = load_workbook(files[0], read_only=True)['Results']; ws.reset_dimensions(); it = ws.iter_rows(values_only=True); head = list(next(it))
ev = {r['item']: r for r in map(json.loads, open(R/'rebuild-bench-20261130/evalset.jsonl')) if r['split'] == 'held'}
bench = {r['id']: r['answer'] for r in map(json.loads, open(R/'rebuild-bench-20261130/results/qwen3.8-27b__P1.jsonl')) if r['split'] == 'held' and 'answer' in r}
stored = {}
sdb = sqlite3.connect(f"file:{R/'spot_ops.sqlite3'}?immutable=1", uri=True)
for item, trace in sdb.execute("select item_number, analysis_trace_json from run_rows where run_id='full-62024-tev-20261117'"):
    if len((json.loads(trace or '{}').get('trinity') or {}).get('initial_proposals') or []) == 3: stored[str(item)] = True
out = {}
for row in it:
    d = dict(zip(head, row)); out[str(d['Item number'])] = d
CLEAN = 'Not Antisemitic'
def score(label, items):
    p = [(ev[i]['reference'], out[i]['SPOT Category']) for i in items]
    pos = [x for x in p if x[0] != CLEAN]; neg = [x for x in p if x[0] == CLEAN]
    caught = sum(b != CLEAN for _, b in pos); alarm = sum(b != CLEAN for _, b in neg)
    print(f'{label:44s} n={len(p):3d} yes/no {100*(caught+len(neg)-alarm)/len(p):.1f}% | catches {100*caught/len(pos):.1f}% | false alarm {100*alarm/len(neg):.1f}% | exact {100*sum(a==b for a,b in p)/len(p):.1f}%')
answered = [i for i in ev if out.get(i, {}).get('SPOT Category')]
score('new checker, all answered held-out posts', answered)
score('new checker, posts with a stored SPOT answer', [i for i in answered if i in stored])
print('earlier bench on the same posts:                      yes/no 84.9% | catches 91.5% | false alarm 23.4% | exact 69.9%  (146); 83.6 / 91.1 / 24.5 / 70.3 (195)')
both = [i for i in answered if ev[i]['id'] in bench]
same = sum(out[i]['SPOT Category'] == bench[ev[i]['id']]['category'] for i in both)
print(f'same category as the earlier bench run: {same}/{len(both)} ({100*same/len(both):.1f}%)')
print('verdicts:', dict(collections.Counter(d['SPOT Verdict'] for d in out.values())))
print('not assessed notes:', [d['SPOT Notes'] for d in out.values() if d['SPOT Verdict'] == 'not_assessed'])
secs = sorted(x for (x,) in db.execute('select seconds from results where seconds is not null'))
print(f'seconds per row: mean {sum(secs)/len(secs):.1f} | median {secs[len(secs)//2]:.1f} | p90 {secs[int(len(secs)*.9)]:.1f} | max {secs[-1]:.1f}')
