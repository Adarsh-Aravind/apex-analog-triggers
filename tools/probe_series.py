"""Records W/S candidate sensor indices over time to check they move together. Read-only (0x5B)."""
import time, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from probe_keys import open_kb, scan  # noqa
IDX = [7, 9, 24, 42, 66]
h = open_kb()
rows = []
for label in ('Press ONLY W: slowly down, hold 1s, slowly up (do it 2x)', 'Press ONLY S: slowly down, hold 1s, slowly up (do it 2x)'):
    print('\n>>>', label)
    for c in (3, 2, 1): print(f'    starting in {c}...'); time.sleep(1)
    print('    GO! (6 s)')
    t = time.time()
    while time.time() - t < 6:
        v = scan(h)
        if v: rows.append([label[11], round(time.time() - t, 3)] + [v[i] for i in IDX])
out = os.path.join(os.path.dirname(__file__), 'probe_series.json')
json.dump({'idx': IDX, 'rows': rows}, open(out, 'w'))
print('\nDone. Saved', out)
