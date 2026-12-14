"""Live view of the reference run with the new prompt, compared with the old prompt on the same posts."""
import json, sqlite3, csv, time, re
from pathlib import Path
V = Path('/Users/Shared/Projects/spot/runs/checker-validation')
def open_db(p):
    try: c = sqlite3.connect(f'file:{p}?mode=ro', uri=True, timeout=15); c.execute('select 1 from results limit 1'); return c
    except sqlite3.Error: return sqlite3.connect(f'file:{p}?immutable=1', uri=True)
new, old = open_db(V/'e2e-p2/checker.sqlite3'), open_db(V/'e2e/checker.sqlite3')
ref = {r['item']: r['reference'] for r in map(json.loads, open(V.parent/'rebuild-bench-20261130/evalset.jsonl')) if r['split'] == 'held'}
q = 'select r.row_no, w.item_id, r.category, r.quote_found, length(r.reason), r.verdict, r.seconds, r.codes_json from results r join rows w using(batch_id,row_no)'
N = {r[0]: r for r in new.execute(q)}; O = {r[0]: r for r in old.execute(q)}
print('round:', new.execute('select status from rounds').fetchone()[0], '| tasks:', dict(new.execute('select status,count(*) from tasks group by status')))
both = [n for n in N if n in O and N[n][2] and O[n][2]]
CLEAN = 'Not Antisemitic'
def score(D):
    p = [(ref[D[n][1]], D[n][2]) for n in both]; pos = [x for x in p if x[0] != CLEAN]; neg = [x for x in p if x[0] == CLEAN]
    caught = sum(b != CLEAN for _, b in pos); alarm = sum(b != CLEAN for _, b in neg)
    return f'yes/no {100*(caught+len(neg)-alarm)/len(p):.1f}% | catches {100*caught/max(len(pos),1):.1f}% | false alarm {100*alarm/max(len(neg),1):.1f}% | exact {100*sum(a==b for a,b in p)/len(p):.1f}%'
print(f'same {len(both)} posts, against the AI reference:\n  new prompt: {score(N)}\n  old prompt: {score(O)}')
def right(D, n): return (D[n][2] != CLEAN) == (ref[D[n][1]] != CLEAN)
print('  yes/no: new right where old wrong:', sum(right(N,n) and not right(O,n) for n in both), '| old right where new wrong:', sum(right(O,n) and not right(N,n) for n in both), '| same category on', sum(N[n][2]==O[n][2] for n in both))
for label, D in (('new', N), ('old', O)):
    ids = both; secs = sorted(D[n][6] for n in ids if D[n][6])
    print(f"  {label}: quotes not backed {sum(not D[n][3] for n in ids)} | reasons over 400 chars {sum(D[n][4]>400 for n in ids)} | unsure {sum(D[n][5]=='unsure' for n in ids)} | median {secs[len(secs)//2]:.1f}s | p90 {secs[int(len(secs)*.9)]:.1f}s | max {secs[-1]:.1f}s | over 10s {sum(s>10 for s in secs)}")
codes = [c for r in N.values() for c in json.loads(r[7])]
print('new: quotes joined', codes.count('QUOTE_JOINS_SEPARATE_PASSAGES'), '| replaced by post text', codes.count('QUOTE_REPLACED_BY_EXACT_TEXT_OF_POST'), '| reason hit cap', codes.count('REASON_CUT_AT_LENGTH_LIMIT'))
log = (V/'e2e-p2/logs/checker.log').read_text()
print('retries', log.count('attempt 1 failed'), '| gave up', log.count('attempt 3 failed'), '| early stop/pauses', len(re.findall('stopped_early|memory_pause|breaker', log)))
m = list(csv.DictReader(open(V/'e2e_p2_memory.csv')))
print('memory: swap start %s, now %s GB (range %s-%s) | free %s%% | model %s GB' % (m[0]['swap_gb'], m[-1]['swap_gb'], min(r['swap_gb'] for r in m), max(r['swap_gb'] for r in m), m[-1]['free_pct'], m[-1]['model_footprint_gb']))
left = dict(new.execute('select status,count(*) from tasks group by status')).get('pending', 0)
if left and len(m) > 2:
    a, b = m[1], m[-1]; rate = (int(b['done'])-int(a['done']))/max(int(b['seconds'])-int(a['seconds']), 1)
    if rate: print(f'pace {1/rate:.1f}s/row, finish about {time.strftime("%H:%M", time.localtime(time.time()+left/rate))}')
