"""Run the current prompt on exactly the posts that failed or crawled under p1."""
import sqlite3, sys, re
sys.path.insert(0, '/Users/Shared/Projects/spot')
from checker.config import ModelSettings
from checker.model import OllamaModel, ModelOutputError
from checker.prompt import load_language
from checker.verdict import ground_quote
model, de = OllamaModel(ModelSettings()), load_language('de')
cases = [('runs/checker/checker.sqlite3', [3, 10, 20, 21, 22, 27, 44]),
         ('runs/checker-validation/e2e/checker.sqlite3', [6, 58, 66, 96, 104, 186])]
print('prompt version', de.prompt_version, '| output cap', model.options()['num_predict'])
good = total = changed = 0
for db, numbers in cases:
    c = sqlite3.connect(f'file:{db}?immutable=1', uri=True)
    for n in numbers:
        text, old_cat, old_q, old_r, old_s = c.execute('select w.text, r.category, r.quote, r.reason, r.seconds from results r join rows w using(batch_id,row_no) where r.row_no=?', (n,)).fetchone()
        total += 1
        try:
            a, s = model.generate(de.build(text))
        except ModelOutputError as exc:
            print(f'row {n:3d}: FAILED {exc}'); continue
        found, shown, note = ground_quote(a['quote'], text)
        good += found; changed += a['category'] != old_cat
        print(f"row {n:3d}: quote {len(a['quote'].split()):2d} words {'FOUND' if found else 'NOT FOUND'}{' ('+note.split('_')[1].lower()+')' if note else ''} | reason {len(a['reason']):3d} chars (was {len(old_r):4d}) | {s:4.1f}s (was {old_s or 0:4.1f}s) | {old_cat}" + (f" -> {a['category']}" if a['category'] != old_cat else ' unchanged'))
        if not found:
            print('        quote:', a['quote'][:200].replace('\n', ' '))
print(f'\nquotes backed by the post: {good}/{total} (old prompt on these: failures by selection) | category changed on {changed}/{total}')
