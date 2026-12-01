"""Waits for a key press, then records which sensor indices moved during it. Read-only (0x5B)."""
import time, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from probe_keys import open_kb, scan

h = open_kb()
base = scan(h)
for _ in range(20):
    v = scan(h); base = {k: max(base[k], v[k]) for k in v}
result = {}
for key in ('W', 'S'):
    print(f'\n>>> Slowly press ONLY {key} all the way down, hold a moment, slowly release. (waiting for you...)')
    streak = {}
    while True:  # require 6 consecutive scans above baseline so single-scan sensor spikes are ignored
        v = scan(h)
        if not v: continue
        for k in v: streak[k] = streak.get(k, 0) + 1 if v[k] - base[k] > 60 else 0
        if any(n >= 6 for n in streak.values()): break
    series = []; t0 = time.time(); quiet = None
    while True:
        v = scan(h)
        if not v: continue
        series.append((round(time.time() - t0, 3), v))
        series_keys = [k for k in v if all(sv[k] - base[k] > 30 for _, sv in series[-4:])] if len(series) >= 4 else [1]
        moving = bool(series_keys)
        if moving: quiet = None
        elif quiet is None: quiet = time.time()
        elif time.time() - quiet > 0.6: break
    moved = sorted({k for i in range(len(series) - 5) for k in series[i][1]
                    if all(series[i + j][1][k] - base[k] > 30 for j in range(6))})
    peak = {k: max(v[k] for _, v in series) for k in moved}
    print(f'    captured {len(series)} scans over {series[-1][0]}s; indices moved: {peak}')
    result[key] = {'moved': moved, 'peak': peak, 'base': {k: base[k] for k in moved},
                   'series': [[t] + [v[k] for k in moved] for t, v in series]}
    time.sleep(0.5)
out = os.path.join(os.path.dirname(__file__), 'probe_wait.json')
json.dump(result, open(out, 'w'))
print('\nDone. Saved', out)
