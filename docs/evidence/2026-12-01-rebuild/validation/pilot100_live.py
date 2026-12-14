import sqlite3, csv, re, time, json
from pathlib import Path
db = sqlite3.connect('file:runs/checker/checker.sqlite3?mode=ro', uri=True, timeout=15)
rid, status = db.execute("select round_id, status from rounds order by created_at desc, rowid desc limit 1").fetchone()
t = dict(db.execute('select status,count(*) from tasks where round_id=? group by status', (rid,)))
n, q = db.execute('select count(*), coalesce(sum(quote_found=0),0) from results where round_id=? and category is not null', (rid,)).fetchone()
s = sorted(x for (x,) in db.execute('select seconds from results where round_id=? and seconds is not null', (rid,)))
log = Path('runs/checker/logs/checker.log').read_text(); mine = [l for l in log.splitlines() if rid in l]
print(f'round {status} | tasks {t} | quotes not backed {q}/{n} | unsure {db.execute("select count(*) from results where round_id=? and verdict=?",(rid,"unsure")).fetchone()[0]} | longest reason {db.execute("select max(length(reason)) from results where round_id=?",(rid,)).fetchone()[0]} | shortened {db.execute("select count(*) from results where round_id=? and codes_json like ?",(rid,"%SHORTENED%")).fetchone()[0]}')
if s: print(f'seconds per row: mean {sum(s)/len(s):.1f} | median {s[len(s)//2]:.1f} | p90 {s[int(len(s)*.9)]:.1f} | max {s[-1]:.1f} | over 10s {sum(x>10 for x in s)}')
print('warnings:', [l.split(' WARNING ')[1][:160] for l in mine if ' WARNING ' in l][:5])
print(Path('runs/checker-validation/pilot100_memory.csv').read_text())
