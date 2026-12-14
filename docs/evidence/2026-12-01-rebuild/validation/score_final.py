"""Score the final version against PASS_MARK_final.md."""
import json, sqlite3, csv, glob
from pathlib import Path
V = Path('/Users/Shared/Projects/spot/runs/checker-validation')
new = sqlite3.connect(f"file:{V/'e2e-final/checker.sqlite3'}?immutable=1", uri=True)
old = sqlite3.connect(f"file:{V/'e2e/checker.sqlite3'}?immutable=1", uri=True)
ref = {r['item']: r['reference'] for r in map(json.loads, open(V.parent/'rebuild-bench-20261130/evalset.jsonl')) if r['split'] == 'held'}
q = 'select r.row_no, w.item_id, r.category, r.quote_found, r.reason, r.seconds, r.codes_json, r.verdict from results r join rows w using(batch_id,row_no)'
N = {r[0]: r for r in new.execute(q)}; O = {r[0]: r for r in old.execute(q)}
rows = new.execute('select count(*) from rows').fetchone()[0]; failed = new.execute("select count(*) from tasks where status='failed'").fetchone()[0]
status = new.execute('select status from rounds').fetchone()[0]
both = [n for n in N if n in O and N[n][2]]
CLEAN = 'Not Antisemitic'
def numbers(D):
    p = [(ref[D[n][1]], D[n][2]) for n in both]; pos = [x for x in p if x[0] != CLEAN]; neg = [x for x in p if x[0] == CLEAN]
    caught = sum(b != CLEAN for _, b in pos); alarm = sum(b != CLEAN for _, b in neg)
    return 100*(caught+len(neg)-alarm)/len(p), 100*caught/len(pos), 100*alarm/len(neg), 100*sum(a == b for a, b in p)/len(p)
yn, catch, fa, ex = numbers(N); oyn, ocatch, ofa, oex = numbers(O)
s = sorted(r[5] for r in N.values() if r[5] is not None); p90 = s[int(len(s)*.9)]
long = sum(len(r[4] or '') > 600 for r in N.values()); unbacked = 100*sum(r[3] == 0 for r in N.values())/len(N)
items = [('yes/no right >= 84.0', yn >= 84.0, f'{yn:.1f}%'), ('catches antisemitic >= 88.0', catch >= 88.0, f'{catch:.1f}%'),
         ('exact category >= 71.0', ex >= 71.0, f'{ex:.1f}%'), ('quotes not backed <= 3%', unbacked <= 3, f'{unbacked:.1f}%'),
         ('reasons over 600 = 0', long == 0, f'{long}; longest {max(len(r[4] or "") for r in N.values())}'),
         ('p90 <= 10 s per row', p90 <= 10, f'{p90:.1f}s'), ('no early stop', status == 'complete', status),
         ('no failed rows', failed == 0 and len(N) == rows, f'{failed} failed, {len(N)}/{rows}')]
for name, ok, detail in items: print(('PASS ' if ok else 'FAIL ') + f'{name:32s} {detail}')
print('OVERALL:', 'PASS' if all(i[1] for i in items) else 'FAIL')
print(f'\nfinal : yes/no {yn:.1f} | catches {catch:.1f} | false alarm {fa:.1f} | exact {ex:.1f}   ({len(both)} posts)\nfirst : yes/no {oyn:.1f} | catches {ocatch:.1f} | false alarm {ofa:.1f} | exact {oex:.1f}   (original prompt run, same posts)')
print('same category as the first run:', f'{100*sum(N[n][2]==O[n][2] for n in both)/len(both):.1f}%')
codes = [c for r in N.values() for c in json.loads(r[6])]
two = sorted(r[5] for r in N.values() if 'EXPLANATION_SHORTENED_FROM_LONG_REASONING' in r[6])
print(f'seconds: mean {sum(s)/len(s):.1f} | median {s[len(s)//2]:.1f} | p90 {p90:.1f} | max {s[-1]:.1f} | over 10s {sum(x>10 for x in s)} of {len(s)}')
print(f'second call used on {len(two)} rows' + (f' (median {two[len(two)//2]:.1f}s)' if two else '') + f' | quotes joined {codes.count("QUOTE_JOINS_SEPARATE_PASSAGES")} | replaced {codes.count("QUOTE_REPLACED_BY_EXACT_TEXT_OF_POST")} | unsure {sum(r[7]=="unsure" for r in N.values())}')
log = (V/'e2e-final/logs/checker.log').read_text(); print('retries/warnings:', [l.split(' WARNING ')[1][:140] for l in log.splitlines() if ' WARNING ' in l][:4])
rep = json.loads(Path(glob.glob(str(V/'box-final/*/de/*.xlsx'))[0]).with_suffix('.checks.json').read_text()); print('automatic checks failing:', [c['name'] for c in rep['checks'] if c['status'] == 'fail'])
m = list(csv.DictReader(open(V/'e2e_final_memory.csv'))); f, l = m[0], m[-1]
w = [float(r['swap_written_mb']) for r in m]; bursts = sum(1 for a, b in zip(w, w[1:]) if b > a)
print(f"memory over {int(l['seconds'])/60:.0f} min: swap in use {f['swap_gb']} -> {l['swap_gb']} GB | written to swap {l['swap_written_mb']} MB in {bursts} of {len(w)-1} minutes | read back {l['swap_read_mb']} MB | model {min(float(r['model_footprint_gb']) for r in m[1:])}-{max(float(r['model_footprint_gb']) for r in m)} GB | free {min(int(r['free_pct']) for r in m[1:])}-{max(int(r['free_pct']) for r in m[1:])}%")
