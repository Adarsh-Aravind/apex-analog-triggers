"""Background loop: read W/S travel from the keyboard -> shape -> virtual controller."""
import statistics
import threading
import time

from .apex import KEY_INDEX, ApexKeyboard, KeyboardNotFound
from .gamepad import VirtualPad
from .shaping import KeyTracker, shape

TARGETS = ('Right trigger', 'Left trigger', 'Left stick left', 'Left stick right',
           'Left stick up', 'Left stick down', 'Off')
ZERO = (0.0, 0.0, 0.0, 0.0)


class Engine:
    def __init__(self, cfg):
        self.cfg = cfg
        self.kb = ApexKeyboard()
        self.pad = VirtualPad()
        self.trackers = {k: KeyTracker(**cfg['calibration'].get(k, {})) for k in KEY_INDEX}
        self.active = True
        self.connected = False
        self.status = 'Looking for keyboard...'
        self.rate = 0.0
        self.view = {}                     # key -> (raw, travel, output)
        self._capture = None
        self._last_out = None
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    # ---- lifecycle -------------------------------------------------------------
    def start(self):
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._thread.join(1.0)
        self.pad.set(*ZERO)
        self.kb.close()

    def retry_pad(self):
        ok = self.pad.connect()
        self._last_out = None
        return ok

    # ---- calibration -----------------------------------------------------------
    def begin_capture(self):
        self._capture = []

    def end_capture(self):
        c, self._capture = self._capture, None
        return c or []

    def apply_rest(self, samples):
        for k in self.cfg['keys']:
            self.trackers[k].set_rest(statistics.median(s[k] for s in samples))

    def apply_bottom(self, samples):
        """Returns {key: measured raw drop}; depth is only updated for keys that were pressed."""
        result = {}
        for k in self.cfg['keys']:
            t = self.trackers[k]
            vals = sorted(s[k] for s in samples)
            low = vals[min(2, len(vals) - 1)]          # skip the 2 lowest readings (glitch guard)
            drop = (t.rest if t.rest is not None else low) - low
            if drop >= 60:
                t.depth = drop
            result[k] = drop
        return result

    def calibration(self):
        return {k: {'depth': round(t.depth, 1)} for k, t in self.trackers.items()}

    # ---- main loop -------------------------------------------------------------
    def _send(self, vec):
        if vec != self._last_out:
            self.pad.set(*vec)
            self._last_out = vec

    def _run(self):
        n, t_rate, misses = 0, time.perf_counter(), 0
        while not self._stop.is_set():
            if not self.connected:
                try:
                    self.kb.open()
                    self.connected, self.status, misses = True, 'Connected (USB)', 0
                except (KeyboardNotFound, OSError) as e:
                    self.status, self.rate, self.view = str(e), 0.0, {}
                    self._send(ZERO)
                    self._stop.wait(1.0)
                    continue
            keys = dict(self.cfg['keys'])
            try:
                raw = self.kb.read_keys([KEY_INDEX[k] for k in keys])
            except OSError:
                raw, misses = None, 999
            if raw is None:
                misses += 1
                if misses > 30:
                    self.kb.close()
                    self.connected, self.status = False, 'Keyboard disconnected'
                continue
            misses = 0

            s = self.cfg['shape']
            out = dict.fromkeys(TARGETS, 0.0)
            view = {}
            for k, target in keys.items():
                r = raw[KEY_INDEX[k]]
                travel = self.trackers[k].feed(r)
                o = shape(travel, s['deadzone'], s['full_at'], s['curve'])
                if o > 0 and target.startswith('Left stick'):
                    # anti-deadzone: jump past the game's own stick deadzone on the first touch
                    o = s.get('stick_min', 0.0) + (1 - s.get('stick_min', 0.0)) * o
                view[k] = (r, travel, o)
                out[target] = max(out[target], o)
            self.view = view
            if self._capture is not None:
                self._capture.append({k: v[0] for k, v in view.items()})
            if not self.active:
                out = dict.fromkeys(TARGETS, 0.0)
            self._send((round(out['Left trigger'], 4), round(out['Right trigger'], 4),
                        round(out['Left stick right'] - out['Left stick left'], 4),   # A+D -> centre
                        round(out['Left stick up'] - out['Left stick down'], 4)))

            n += 1
            now = time.perf_counter()
            if now - t_rate >= 0.5:
                self.rate, n, t_rate = n / (now - t_rate), 0, now
