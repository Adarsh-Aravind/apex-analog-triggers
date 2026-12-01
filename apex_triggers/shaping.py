"""Turns raw Hall ADC readings into 0..1 key travel, then into a shaped trigger value."""
import statistics

DEFAULT_DEPTH = 260      # raw ADC drop from rest to bottom-out (auto-learned / calibrated)
SPIKE_MARGIN = 40        # sensor occasionally jumps toward 1023 for one scan; presses go DOWN
WARMUP_SCANS = 15        # rest level = median of the first scans (keys assumed released)


class KeyTracker:
    def __init__(self, depth=DEFAULT_DEPTH):
        self.rest = None
        self.depth = float(depth)
        self._warm = []
        self._last = None
        self._deep = 0

    def set_rest(self, value):
        self.rest = float(value)
        self._warm = []

    def feed(self, raw):
        if self.rest is None:
            self._warm.append(raw)
            if len(self._warm) < WARMUP_SCANS:
                return 0.0
            self.set_rest(statistics.median(self._warm))
        if raw > self.rest + SPIKE_MARGIN:
            raw = self._last if self._last is not None else self.rest   # drop spike
        elif raw > self.rest:
            self.rest += (raw - self.rest) * 0.05                       # follow slow drift up
        self._last = raw
        drop = self.rest - raw
        if drop > self.depth:            # pressed deeper than known -> learn new bottom
            self._deep += 1
            if self._deep >= 3:
                self.depth = drop
        else:
            self._deep = 0
        return min(1.0, max(0.0, drop / self.depth))


def shape(travel, deadzone, full_at, curve):
    """deadzone: travel ignored at the top. full_at: travel that already counts as 100%.
    curve: 1 = linear, >1 = finer control near the top, <1 = more aggressive start."""
    if travel <= deadzone:
        return 0.0
    x = (travel - deadzone) / max(1e-6, full_at - deadzone)
    return min(1.0, x) ** curve
