"""Score the p4 check against the pass mark written before it ran."""
import json, sqlite3, csv, glob, re
from pathlib import Path
V = Path('/Users/Shared/Projects/spot/runs/checker-validation')
new = sqlite3.connect(f"file:{V/'e2e-p4/checker.sqlite3'}?immutable=1", uri=True)
old = sqlite3.connect(f"file:{V/'e2e/checker.sqlite3'}?immutable=1", uri=True)
ref = {r['item']: r['reference'] for r in map(json.loads, open(V.parent/'rebuild-bench-20261130/evalset.jsonl')) if r['split'] == 'held'}
q = 'select w.text, w.item_id, r.category, r.quote_found, r.reason, r.seconds, r.codes_json from results r join rows w using(batch_id,row_no)'
N = {r[0]: r for r in new.execute(q)}; O = {r[0]: r for r in old.execute(q)}
rows = new.execute('select count(*) from rows').fetchone()[0]
failed = new.execute("select count(*) from tasks where status='failed'").fetchone()[0]
status = new.execute('select status from rounds').fetchone()[0]
both = [t for t in N if t in O and N[t][2]]
same = sum(N[t][2] == O[t][2] for t in both) / len(both)
long = sum(len(r[4] or '') > 400 for r in N.values()); unbacked = sum(r[3] == 0 for r in N.values()) / len(N)
secs_all = sorted((N[t][5] if t in N and N[t][5] else O[t][5]) for t in O if O[t][5]); p90 = secs_all[int(len(secs_all) * .9)]
items = [('same category as the p1 run >= 90%', same >= .90, f'{same:.1%} of {len(both)}'),
         ('no delivered reason over 400 characters', long == 0, f'{long}; longest {max(len(r[4] or "") for r in N.values())}'),
         ('quotes not backed <= 5%', unbacked <= .05, f'{unbacked:.1%} of {len(N)}'),
         ('no failed rows', failed == 0 and len(N) == rows, f'{failed} failed, {len(N)} of {rows} answered'),
         ('estimated p90 over 197 posts <= 10 s', p90 <= 10, f'{p90:.1f}s (median {secs_all[len(secs_all)//2]:.1f}s, mean {sum(secs_all)/len(secs_all):.1f}s)'),
         ('no early stop', status == 'complete', status)]
for name, ok, detail in items: print(('PASS ' if ok else 'FAIL ') + f'{name:45s} {detail}')
print('OVERALL:', 'PASS' if all(i[1] for i in items) else 'FAIL')
CLEAN = 'Not Antisemitic'
def score(D):
    p = [(ref[D[t][1]], D[t][2]) for t in both]; pos = [x for x in p if x[0] != CLEAN]; neg = [x for x in p if x[0] == CLEAN]
    caught = sum(b != CLEAN for _, b in pos); alarm = sum(b != CLEAN for _, b in neg)
    return f'yes/no {100*(caught+len(neg)-alarm)/len(p):.1f}% | catches {100*caught/len(pos):.1f}% | false alarm {100*alarm/len(neg):.1f}% | exact {100*sum(a==b for a,b in p)/len(p):.1f}%'
print(f'\nsame {len(both)} posts against the AI reference:\n  p4: {score(N)}\n  p1: {score(O)}')
codes = [c for r in N.values() for c in json.loads(r[6])]
print('shortened explanations:', codes.count('EXPLANATION_SHORTENED_FROM_LONG_REASONING'), '| quotes joined:', codes.count('QUOTE_JOINS_SEPARATE_PASSAGES'), '| replaced by post text:', codes.count('QUOTE_REPLACED_BY_EXACT_TEXT_OF_POST'))
log = (V/'e2e-p4/logs/checker.log').read_text(); print('retries:', log.count('attempt 1 failed'), '| warnings:', [l.split(' WARNING ')[1][:150] for l in log.splitlines() if ' WARNING ' in l][:4])
rep = json.loads(Path(glob.glob(str(V/'box-p4/*/de/*.xlsx'))[0]).with_suffix('.checks.json').read_text())
print('automatic checks failing:', [c['name'] for c in rep['checks'] if c['status'] == 'fail'])
m = list(csv.DictReader(open(V/'e2e_p4_memory.csv')))
print('\nmemory by minute (swap in use GB, free %, model GB, written to swap MB, read back MB):')
for r in m: print(f"  {r['clock']} done {r['done']:>2} | {r['swap_gb']} | {r['free_pct']}% | {r['model_footprint_gb']} | {r['swap_written_mb']} | {r['swap_read_mb']}")
