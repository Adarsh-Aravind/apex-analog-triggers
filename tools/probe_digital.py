"""Uses Windows' key state (GetAsyncKeyState) to know when W / S are held, and compares every
sensor value held-vs-released in both directions. Read-only (0x5B). Runs until both keys were
held for >=1.5 s total, or 90 s."""
import ctypes, time, json, os, sys, statistics as st
sys.path.insert(0, os.path.dirname(__file__))
from probe_keys import open_kb, scan
gaks = ctypes.windll.user32.GetAsyncKeyState
VK = {'W': 0x57, 'S': 0x53}
h = open_kb()
samples = []  # (wdown, sdown, values)
print('Press and HOLD W for ~1 second, release, a few times. Then do the same with S.')
held = {'W': 0.0, 'S': 0.0}; t0 = last = time.time()
while time.time() - t0 < 90 and not all(x >= 1.5 for x in held.values()):
    v = scan(h)
    if not v: continue
    now = time.time()
    st_ = {k: bool(gaks(c) & 0x8000) for k, c in VK.items()}
    for k in held:
        if st_[k]: held[k] += now - last
    last = now
    samples.append((st_['W'], st_['S'], v))
    if len(samples) % 50 == 0:
        print(f"   W held {held['W']:.1f}s   S held {held['S']:.1f}s", end='\r')
print()
res = {}
for key, pos in (('W', 0), ('S', 1)):
    down = [s[2] for s in samples if s[pos] and not s[1 - pos]]
    up = [s[2] for s in samples if not s[0] and not s[1]]
    if len(down) < 10 or len(up) < 10:
        print(key, ': not enough data', len(down), len(up)); continue
    diffs = {k: st.median([d[k] for d in down]) - st.median([u[k] for u in up]) for k in up[0]}
    top = sorted(diffs, key=lambda k: abs(diffs[k]), reverse=True)[:5]
    res[key] = {'top': [(k, diffs[k], min(d[k] for d in down), max(d[k] for d in down)) for k in top]}
    print(key, 'held-vs-released median change, top indices (idx, change, min, max while held):', res[key]['top'])
out = os.path.join(os.path.dirname(__file__), 'probe_digital.json')
json.dump(res, open(out, 'w'))
print('Done. Saved', out, '- tell Claude it finished.')
