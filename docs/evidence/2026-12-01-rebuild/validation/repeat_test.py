"""Does resetting the model's cached prompt before each post make answers repeatable?

Each post is judged twice, in two different orders. "primer" sends the fixed instructions alone first,
so every post starts from the same cached state. Posts: ones whose category changed between runs.
"""
import json, random, sqlite3, sys, time, urllib.request
sys.path.insert(0, '/Users/Shared/Projects/spot')
from checker.config import ModelSettings
from checker.prompt import BASE, TAIL, SCHEMA, load_language
s, de = ModelSettings(), load_language('de')
V = '/Users/Shared/Projects/spot/runs/checker-validation/'
q = 'select w.text, r.category from results r join rows w using(batch_id,row_no) where r.category is not null'
N = dict(sqlite3.connect(f'file:{V}e2e-p4/checker.sqlite3?immutable=1', uri=True).execute(q))
O = dict(sqlite3.connect(f'file:{V}e2e/checker.sqlite3?immutable=1', uri=True).execute(q))
changed = sorted(t for t in N if N[t] != O[t]); posts = random.Random(5).sample(changed, min(10, len(changed)))
def call(body):
    r = urllib.request.urlopen(urllib.request.Request(s.url + '/api/generate', data=json.dumps(body).encode(), headers={'Content-Type': 'application/json'}), timeout=300)
    return json.loads(r.read())
base = {'model': s.name, 'stream': False, 'think': False, 'keep_alive': '30m'}
def judge(text, primer, schema):
    if primer:
        call({**base, 'prompt': BASE + TAIL, 'options': {**s.options(), 'num_predict': 1}})
    a = json.loads(call({**base, 'prompt': de.build(text), 'format': schema, 'options': s.options()})['response'])
    return (a['category'], a['quote'], a['reason'])
def two_passes(primer):
    out = []
    for seed in (1, 2):
        order = posts[:]; random.Random(seed).shuffle(order)
        out.append({t: judge(t, primer, SCHEMA) for t in order})
    return out
t0 = time.time()
for primer in (False, True):
    a, b = two_passes(primer)
    label = 'with cache reset (primer)' if primer else 'as now, no reset'
    print(f"{label:28s}: same category in both orders {sum(a[t][0]==b[t][0] for t in posts)}/{len(posts)} | word-for-word identical {sum(a[t]==b[t] for t in posts)}/{len(posts)}", flush=True)
    if primer: json.dump({t: list(a[t]) for t in posts}, open(V + 'repeat_primer.json', 'w'), ensure_ascii=False)
print(f'{time.time()-t0:.0f}s')
