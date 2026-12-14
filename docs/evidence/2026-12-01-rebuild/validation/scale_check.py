"""Intake and hand-back of the real full sheet, no model: are all original cells and flags unchanged?"""
import sys, time, resource, collections, json
from dataclasses import replace
from pathlib import Path
sys.path.insert(0, '/Users/Shared/Projects/spot')
from checker.config import Settings
from checker.store import Store
from checker.intake import read_sheet
from checker.export import write_workbook, verify_original_columns
from checker import checks
src = Path('/Users/Shared/Projects/spot/runs/uploads/upload-1794916775-bf219500/sample_germany_full.xlsx')
base = Path('/Users/Shared/Projects/spot/runs/checker-validation/scale'); base.mkdir(exist_ok=True)
t = time.time(); sheet = read_sheet(src); t1 = time.time() - t
print(f'intake: {len(sheet.rows)} rows in {t1:.0f}s | header {sheet.header} | warnings {sheet.warnings}')
print('flag reading:', dict(collections.Counter(r.flag.status for r in sheet.rows)))
print('their categories:', dict(collections.Counter(r.flag.category for r in sheet.rows if r.flag.category).most_common()))
print('rows marked as old name:', sum(r.flag.note is not None for r in sheet.rows), '| empty text:', sum(not r.text.strip() for r in sheet.rows),
      '| over length limit:', sum(len(r.text) > 16000 for r in sheet.rows), '| longest', max(len(r.text) for r in sheet.rows))
store = Store(base / 'scale.sqlite3')
t = time.time(); batch, new = store.add_batch(sheet, src.name, 'de'); print(f'stored batch {batch} new={new} in {time.time()-t:.0f}s')
class R(dict): pass
report = {'source_name': src.name, 'round_no': 1, 'language': 'de', 'rows': len(sheet.rows), 'model': 'none', 'model_digest': 'none',
          'prompt_version': 'none', 'verdicts': {}, 'dispute_types': {}, 'category_shares': {}, 'checks': []}
out = base / 'scale_handback.xlsx'
t = time.time(); write_workbook(store, batch, 1, report, out); print(f'wrote hand-back file in {time.time()-t:.0f}s, {out.stat().st_size/1e6:.1f} MB')
t = time.time(); ok, detail = verify_original_columns(store, batch, out); print(f'original columns check: {ok} - {detail} ({time.time()-t:.0f}s)')
print(f'peak memory of this process: {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1e9:.2f} GB')
store.close()
