"""Independent comparison of the rewritten live reports with the original sheet and real old reports.
It does not use the checker's own verification. It prints counts only, no post text.
Run from the repository root: .venv/bin/python -B docs/evidence/2026-12-01-report-layout/compare_layout.py"""
import glob, os
from collections import Counter
from openpyxl import load_workbook

NEW = '/Users/Shared/Projects/spot_box/check'
OLD_SINGLE = 'runs/acceptance-gemma-30-20261111/output.xlsx'
ORIGINAL = 'runs/uploads/upload-1794642949-242370cd/sample_germany_full.xlsx'
SEG = 'runs/full-62024-tev-20261117/_segments/upload-*-seg-%05d/output.xlsx'

s = lambda v: '' if v is None else str(v)
def table(path, sheet=0):
    ws = load_workbook(path, read_only=True).worksheets[sheet]
    it = ws.iter_rows(values_only=True)
    head = list(next(it))
    return head, it

old_head, _ = table(OLD_SINGLE)
orig_book = load_workbook(ORIGINAL, read_only=True)
orig_tab = orig_book.sheetnames[0]
orig_head, it = table(ORIGINAL)
original = {(s(r[0]), s(r[1]), s(r[2])) for r in it}

old_hash = {}
for seg in range(1, 7):
    for path in glob.glob(SEG % seg):
        head, it = table(path)
        i_item, i_text, i_hash = head.index('Item number'), head.index('Post text'), head.index('Row Hash')
        for r in it:
            if r[i_hash]:
                old_hash[(s(r[i_item]).strip(), s(r[i_text]).strip())] = r[i_hash]
print(f'real old report columns: {len(old_head)} | old German rows with a fingerprint to compare: {len(old_hash)}')

totals = Counter(); filled = Counter()
for path in sorted(glob.glob(NEW + '/out/de/*.xlsx')):
    book = load_workbook(path, read_only=True)
    head, it = table(path)
    rows = [r for r in it if any(v is not None for v in r)]
    details = path.replace('/out/', '/details/').replace('.xlsx', '.spot-details.xlsx')
    dhead, dit = table(details)
    dmap = Counter((s(r[dhead.index('Item number')]), r[dhead.index('Row Hash')]) for r in dit)
    h = {name: i for i, name in enumerate(head)}
    totals['files'] += 1; totals['rows'] += len(rows)
    totals['same_columns_as_old'] += head == old_head
    totals['their_tab_name'] += book.sheetnames == [orig_tab]
    for r in rows:
        r = list(r) + [None] * (len(head) - len(r))
        totals['sender_cells_identical'] += (s(r[0]), s(r[1]), s(r[2])) in original
        key = (s(r[0]).strip(), s(r[1]).strip())
        if key in old_hash:
            totals['also_in_old_run'] += 1
            totals['fingerprint_equal_to_old'] += old_hash[key] == r[h['Row Hash']]
        totals['details_row_found'] += dmap[(key[0] or '', r[h['Row Hash']])] > 0
        for name in head[3:]:
            filled[name] += r[h[name]] not in (None, '')
    print(f"  {os.path.basename(path)[:44]:44s} tab {book.sheetnames} columns {len(head)} rows {len(rows)}")
print(dict(totals))
print('filled on every row:', [n for n in old_head[3:] if filled[n] == totals['rows']])
print('filled on some rows:', {n: filled[n] for n in old_head[3:] if 0 < filled[n] < totals['rows']})
print('always empty:', [n for n in old_head[3:] if filled[n] == 0])
