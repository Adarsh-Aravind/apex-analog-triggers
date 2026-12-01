"""Headless end-to-end check: real keyboard -> engine -> virtual pad -> read back via XInput."""
import ctypes
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apex_triggers.engine import Engine  # noqa: E402
from apex_triggers.gui import DEFAULT_CONFIG  # noqa: E402
from apex_triggers.shaping import shape  # noqa: E402


class XINPUT_GAMEPAD(ctypes.Structure):
    _fields_ = [('wButtons', ctypes.c_ushort), ('bLeftTrigger', ctypes.c_ubyte), ('bRightTrigger', ctypes.c_ubyte),
                ('sThumbLX', ctypes.c_short), ('sThumbLY', ctypes.c_short),
                ('sThumbRX', ctypes.c_short), ('sThumbRY', ctypes.c_short)]


class XINPUT_STATE(ctypes.Structure):
    _fields_ = [('dwPacketNumber', ctypes.c_uint), ('Gamepad', XINPUT_GAMEPAD)]


xinput = ctypes.WinDLL('xinput1_4')


def xinput_triggers():
    """Returns {slot: (LT, RT)} for every connected XInput controller."""
    out = {}
    for i in range(4):
        st = XINPUT_STATE()
        if xinput.XInputGetState(i, ctypes.byref(st)) == 0:
            out[i] = (st.Gamepad.bLeftTrigger, st.Gamepad.bRightTrigger)
    return out


before = xinput_triggers()
cfg = {k: (v.copy() if isinstance(v, dict) else v) for k, v in DEFAULT_CONFIG.items()}
cfg['keys'] = dict(DEFAULT_CONFIG['keys'])
e = Engine(cfg)
print('controller:', e.pad.kind or e.pad.error)
e.start()
time.sleep(2.0)
print('keyboard  :', e.status, f'| {e.rate:.0f} updates/s')
print('live view :', {k: (raw, round(t, 3), round(o, 3)) for k, (raw, t, o) in e.view.items()})
after = xinput_triggers()
new = [s for s in after if s not in before] or list(after)
slot = new[-1] if new else None
print('XInput at rest (LT, RT):', after.get(slot), 'slot', slot)

# Simulate W held to ~60% travel and S released by faking the raw sensor readings.
tw, ts = e.trackers['W'], e.trackers['S']
fake_w = round(tw.rest - 0.6 * tw.depth)
real_read = e.kb.read_keys
ta, td = e.trackers['A'], e.trackers['D']
fake_a = round(ta.rest - 0.5 * ta.depth)
e.kb.read_keys = lambda idx: (time.sleep(0.003), {34: fake_w, 50: round(ts.rest), 49: fake_a, 51: round(td.rest)})[1]
time.sleep(0.3)
expect = shape(0.6, cfg['shape']['deadzone'], cfg['shape']['full_at'], cfg['shape']['curve'])
lt, rt = xinput_triggers().get(slot, (None, None))
st = XINPUT_STATE(); xinput.XInputGetState(slot, ctypes.byref(st)); lx = st.Gamepad.sThumbLX
expect_x = -shape(0.5, cfg['shape']['deadzone'], cfg['shape']['full_at'], cfg['shape']['curve']) * 32767
print(f'simulated A 50% travel -> XInput LX={lx} (expected ~{expect_x:.0f})')
print(f'simulated W 60% travel -> XInput RT={rt} (expected ~{expect * 255:.0f}), LT={lt} (expected 0)')
e.kb.read_keys = real_read
time.sleep(0.3)
print('after release (LT, RT):', xinput_triggers().get(slot))
e.stop()
ok = after.get(slot) == (0, 0) and rt is not None and abs(rt - expect * 255) <= 2 and lt == 0 and abs(lx - expect_x) <= 200
print('RESULT:', 'PASS' if ok else 'FAIL')
