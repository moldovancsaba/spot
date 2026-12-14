"""Drive the unattended service with the real model: one good sheet, one to be held, one to be refused."""
import json, random, shutil, signal, subprocess, sys, time
from pathlib import Path
from openpyxl import Workbook, load_workbook
sys.path.insert(0, '/Users/Shared/Projects/spot')
from checker.intake import read_sheet
base = Path('/Users/Shared/Projects/spot/runs/checker-validation/watch'); shutil.rmtree(base, ignore_errors=True)
data, box = base / 'data', base / 'box'; inbox = box / 'in' / 'de'; inbox.mkdir(parents=True)
pilot = {r.item_id for r in read_sheet(Path(base.parent / 'pilot_1000_flagged_seed20261130.xlsx')).rows}
full = read_sheet(Path('/Users/Shared/Projects/spot/runs/uploads/upload-1794916775-bf219500/sample_germany_full.xlsx'))
rng = random.Random(7)
pool = [r for r in full.rows if r.item_id not in pilot and 40 < len(r.text) < 900]
flagged = rng.sample([r for r in pool if r.flag.status == 'ok'], 11)
blank = rng.choice([r for r in pool if r.flag.status == 'blank'])
def sheet(name, header, rows):
    wb = Workbook(); ws = wb.active; ws.append(header)
    for cells in rows:
        ws.append(cells)
        for c in ws[ws.max_row]:
            if isinstance(c.value, str): c.data_type = 's'
    wb.save(base / name); return base / name
good = sheet('good.xlsx', full.header, [r.cells for r in flagged[:8]] + [blank.cells])
bad_content = sheet('with_empty_row.xlsx', full.header, [r.cells for r in flagged[8:]] + [['x1', '   ', 'Anti-Israel']])
unreadable = sheet('no_text_column.xlsx', ['Item number', 'Category'], [[1, 'Anti-Israel']])
cmd = [sys.executable, '-B', '-m', 'checker', '--data-dir', str(data), '--box-dir', str(box), 'watch', '--poll', '4']
service = subprocess.Popen(cmd, cwd='/Users/Shared/Projects/spot', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    time.sleep(3)
    for f in (good, bad_content, unreadable): shutil.copy(f, inbox / f.name)
    start = time.time()
    while time.time() - start < 420:
        done = (len(list((box / 'out').rglob('*.xlsx'))), len(list((box / 'held').rglob('*.xlsx'))), len(list((box / 'failed').rglob('*.xlsx'))))
        if done == (1, 1, 1): break
        time.sleep(3)
    print(f'out/held/failed files = {done} after {time.time()-start:.0f}s | still in inbox: {len(list(inbox.glob("*.xlsx")))}')
    # a second, identical copy must not be processed again
    shutil.copy(good, inbox / 'good_again.xlsx'); time.sleep(25)
    print('identical file sent again -> outputs still', len(list((box / 'out').rglob('*.xlsx'))), '| moved to done:', (box / 'done' / 'de' / 'good_again.xlsx').exists())
    print('heartbeat while running:', json.loads((data / 'heartbeat.json').read_text())['state'])
finally:
    service.send_signal(signal.SIGTERM)
    print('service exit code after stop request:', service.wait(timeout=180), '| heartbeat:', json.loads((data / 'heartbeat.json').read_text())['state'])
for kind in ('out', 'held'):
    for f in (box / kind).rglob('*.xlsx'):
        rep = json.loads(f.with_suffix('.checks.json').read_text())
        print(f'{kind}: {rep["source_name"]} rows {rep["rows"]} verdicts {rep["verdicts"]} failed checks {[c["name"] for c in rep["checks"] if c["status"]=="fail"]}')
        ws = load_workbook(f, read_only=True)['Results']; ws.reset_dimensions(); it = ws.iter_rows(values_only=True); head = list(next(it))
        for row in list(it):
            d = dict(zip(head, row))
            if d['SPOT Verdict'] in ('no_flag', 'not_assessed'): print(f'    {d["SPOT Verdict"]}: their flag {d["Category"]!r} | our category {d["SPOT Category"]!r} | notes {d["SPOT Notes"]!r}')
for f in (box / 'failed').rglob('*.error.txt'): print('refused:', f.name.replace('.error.txt', ''), '->', f.read_text().strip()[:150])
log = (data / 'logs' / 'checker.log').read_text()
print('log contains any post text:', any(r.text[:60] in log for r in flagged), '| log lines:', len(log.splitlines()))
