"""Guided probe: finds which sensor index belongs to W and S and whether values move live.
Read-only: only sends the 0x5B (get_calibration_adc) query."""
import hid, time, json, sys, os

def open_kb():
    for d in hid.enumerate(0x314B, 0x1026):
        if d['usage_page'] == 0xFF02:
            h = hid.device(); h.open_path(d['path'])
            if scan(h): return h
            h.close()
    sys.exit('APEX200 not found on USB cable')

def scan(h):
    vals = {}; page, total = 1, 1
    while True:
        h.write([0, 0xFA, 0x5B, page, total, 0, 0] + [0]*58)
        while True:
            r = h.read(64, 300)
            if not r: return None
            if r[0] == 0xFA and r[1] == 0xDB: break
        frame, total, ln = r[2], r[3], r[5]
        p = bytes(r[6:6+ln])
        start = int.from_bytes(p[0:2], 'little')
        for i in range(2, len(p) - 1, 2):
            vals[start + (i-2)//2] = int.from_bytes(p[i:i+2], 'little')
        if frame >= total: return vals
        page = frame + 1

def phase(h, label, secs):
    print(f'\n>>> {label}')
    for c in (3, 2, 1): print(f'    starting in {c}...'); time.sleep(1)
    print('    GO! (recording', secs, 's)')
    lo, hi = {}, {}; t = time.time(); n = 0
    while time.time() - t < secs:
        v = scan(h)
        if not v: continue
        n += 1
        for k, x in v.items():
            lo[k] = min(lo.get(k, x), x); hi[k] = max(hi.get(k, x), x)
    span = {k: hi[k] - lo[k] for k in lo}
    top = sorted(span, key=span.get, reverse=True)[:5]
    print('    scans:', n, ' biggest movers:', [(k, lo[k], hi[k]) for k in top])
    return {'lo': lo, 'hi': hi, 'top': top}

if __name__ == '__main__':
  h = open_kb()
  print('APEX200 analog probe. Click this terminal so key presses land here (they are harmless).')
  res = {
      'idle': phase(h, 'Hands OFF the keyboard', 3),
      'W': phase(h, 'Press W slowly all the way down and release, repeatedly', 5),
      'S': phase(h, 'Press S slowly all the way down and release, repeatedly', 5),
  }
  out = os.path.join(os.path.dirname(__file__), 'probe_result.json')
  json.dump(res, open(out, 'w'), indent=1)
  print('\nDone. Saved', out, '- you can tell Claude it finished.')
