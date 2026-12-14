"""Is the Mac swapping now, who holds the swapped memory, and where does the RAM go?"""
import re, subprocess, sqlite3, time
def sh(*a, t=180): return subprocess.run(list(a), capture_output=True, text=True, timeout=t).stdout
def vm():
    out = sh('vm_stat'); page = int(re.search(r'page size of (\d+)', out).group(1))
    d = {k.strip().strip('"'): int(v) for k, v in re.findall(r'^([^:\n]+):\s+(\d+)\.', out, re.M)}
    return d, page
def done():
    try: return sqlite3.connect('file:runs/checker-validation/e2e-p2/checker.sqlite3?mode=ro', uri=True, timeout=10).execute("select count(*) from tasks where status='done'").fetchone()[0]
    except sqlite3.Error: return None
def running(): return subprocess.run(['pgrep', '-f', '--', '-m checker .*run$'], capture_output=True).returncode == 0
a, page = vm(); n0 = done(); r0 = running(); time.sleep(75); b, _ = vm(); n1 = done(); r1 = running()
GB = lambda pages: pages * page / 1e9
print(f'run active at start/end: {r0}/{r1} | rows processed during the 75 s window: {None if n0 is None else n1 - n0}')
print('disk swap traffic in that window:')
for k in ('Swapins', 'Swapouts', 'Compressions', 'Decompressions', 'Pageouts'):
    print(f'   {k:15s} {b[k]-a[k]:8d} pages = {(b[k]-a[k])*page/1e6:8.1f} MB')
print(sh('sysctl', '-n', 'vm.swapusage').strip(), '|', sh('memory_pressure', '-Q').strip().splitlines()[-1])
print('pressure level (1 normal, 2 warning, 4 critical):', sh('sysctl', '-n', 'kern.memorystatus_vm_pressure_level').strip())
print(f"RAM now (32 GB = 34.4 billion bytes): wired {GB(b['Pages wired down']):.1f} | active {GB(b['Pages active']):.1f} | inactive {GB(b['Pages inactive']):.1f} | compressed {GB(b['Pages occupied by compressor']):.1f} | free {GB(b['Pages free']+b['Pages speculative']):.1f} GB")
pids = [int(l.split()[0]) for l in sh('ps', '-axo', 'pid=,rss=', '-r').splitlines()]
found = []
for pid in pids:
    out = sh('footprint', '--swapped', '-p', str(pid), t=60)
    total = re.search(r'Footprint: ([0-9.]+) ([KMG])B', out)
    if not total: continue
    unit = {'K': 1/1024, 'M': 1, 'G': 1024}
    size = float(total.group(1)) * unit[total.group(2)]
    sw = re.search(r'^\s*(?:[0-9.]+ [KMG]?B\s+)?.*TOTAL.*$', out, re.M)
    found.append((size, pid, out))
    if len(found) >= 60: break
found.sort(reverse=True)
print('\nlargest processes (memory footprint):')
for size, pid, out in found[:9]:
    cmd = sh('ps', '-o', 'command=', '-p', str(pid)).strip()
    name = 'MODEL (ollama runner qwen3.8:27b)' if 'ollama runner' in cmd else cmd.split(' --')[0].split('/')[-1][:48]
    print(f'   {size/1024:6.2f} GB  {name}')
print('\nfootprint --swapped table for the model process:')
for size, pid, out in found:
    if 'ollama runner' in sh('ps', '-o', 'command=', '-p', str(pid)):
        print('\n'.join(out.splitlines()[:14])); break
