"""Full audit of the 100-row pilot."""
import sqlite3, csv, json, re, collections
from pathlib import Path
db = sqlite3.connect('file:runs/checker/checker.sqlite3?immutable=1', uri=True)
rid, status = db.execute("select round_id, status from rounds order by created_at desc, rowid desc limit 1").fetchone()
print('integrity', db.execute('pragma integrity_check').fetchone()[0], '|', rid, status, '| tasks', dict(db.execute('select status,count(*) from tasks where round_id=? group by status', (rid,))))
R = db.execute('select r.row_no, r.category, r.verdict, r.dispute_type, r.quote_found, r.quote, r.reason, r.seconds, r.codes_json, r.reused, w.flag_category, w.text from results r join rows w using(batch_id,row_no) where r.round_id=? order by r.row_no', (rid,)).fetchall()
rep_path = db.execute('select output_path, passed, report_json from reports where round_id=?', (rid,)).fetchone()
rep = json.loads(rep_path[2]); print('written to:', '/'.join(Path(rep_path[0]).parts[-4:-1]), '| failing checks:', [c['name'] for c in rep['checks'] if c['status'] == 'fail'])
print('their columns:', next(c['detail'] for c in rep['checks'] if c['name'] == 'original_columns_unchanged'))
print('\nverdicts:', dict(collections.Counter(r[2] for r in R)))
print('disputes:', dict(collections.Counter(r[3] for r in R if r[3])))
for label, sel in (('their flag antisemitic', [r for r in R if r[10] and r[10] != 'Not Antisemitic']), ('their flag clean', [r for r in R if r[10] == 'Not Antisemitic'])):
    c = collections.Counter(r[2] for r in sel); print(f'  {label:24s} {len(sel):3d} rows:', dict(c), '| we say Not Antisemitic:', sum(r[1] == 'Not Antisemitic' for r in sel))
codes = collections.Counter(c for r in R for c in json.loads(r[8])); print('notes:', dict(codes))
s = sorted(r[7] for r in R if r[7] is not None)
print(f'\nseconds per row (n={len(s)}): mean {sum(s)/len(s):.1f} | median {s[len(s)//2]:.1f} | p90 {s[int(len(s)*.9)]:.1f} | max {s[-1]:.1f} | over 10s {sum(x > 10 for x in s)} | reused {sum(r[9] for r in R)}')
print(f'quotes not backed {sum(r[4] == 0 for r in R)}/{len(R)} | reasons over 600 {sum(len(r[6] or "") > 600 for r in R)} | longest {max(len(r[6]) for r in R)} | distinct reasons {len({r[6] for r in R})}/{len(R)}')
log = Path('runs/checker/logs/checker.log').read_text(); mine = [l for l in log.splitlines() if rid in l and ' WARNING ' in l]
print('retries/warnings:', len(mine), [l.split(' WARNING ')[1][:140] for l in mine][:5])
m = [r for r in csv.DictReader(open('runs/checker-validation/pilot100_memory.csv'))]
t0 = int(m[0]['seconds']); f, l = m[0], m[-1]
print(f"\nrun time {int(l['seconds'])/60:.1f} min | swap in use {f['swap_gb']} -> {l['swap_gb']} GB (max {max(float(r['swap_gb']) for r in m)}) | WRITTEN to swap {l['swap_written_mb']} MB | read back {l['swap_read_mb']} MB")
print('per minute (done in this run, free %, model GB, written MB):', [(int(r['done']) - int(f['done']), int(r['free_pct']), float(r['model_footprint_gb']), float(r['swap_written_mb'])) for r in m])
# explanations that argue against their own category
anti = re.compile(r"\b(is|are) not (considered )?antisemit|does not (constitute|express|contain|qualify as)\b.{0,40}antisemit|no antisemitic|not an antisemitic|therefore not antisemit", re.I)
pro = re.compile(r"\b(is|constitutes|expresses|amounts to) (a form of )?(classic(al)? |latent |structural )?antisemit", re.I)
bad = [r for r in R if (r[1] != 'Not Antisemitic' and anti.search(r[6])) or (r[1] == 'Not Antisemitic' and pro.search(r[6]) and not anti.search(r[6]))]
print(f'\nexplanations that seem to contradict their own category: {len(bad)}')
for r in bad[:5]: print(f'  row {r[0]} [{r[1]}]: {r[6][:330]}')
