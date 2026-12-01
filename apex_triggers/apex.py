"""Read-only access to live Hall-sensor values of the Ant Esports APEX200 (USB 314B:1026).

Protocol (from the community notes at github.com/Geckbags/apex-webhid, verified on this board):
64-byte reports on the vendor interface (usage page 0xFF02), no report ID.
Request  : FA 5B <page> <total=3> 00 00 ... (opcode 0x5B = get per-key Hall ADC, read-only)
Response : FA DB <page> <total> 00 <len> | u16le start_index | 28 x u16le raw ADC
Raw value is ~450-510 at rest and DROPS as the key is pressed (~230 at full travel).
Only works over the USB cable; the 2.4 GHz dongle does not answer this command.
This module never sends write opcodes.
"""
import hid

VID, PID = 0x314B, 0x1026
VENDOR_USAGE_PAGE = 0xFF02
CMD_GET_ADC = 0x5B
TOTAL_PAGES = 3
KEYS_PER_PAGE = 28

# Sensor index = keymap position. W verified on hardware; S/A/D taken from the keymap order.
KEY_INDEX = {'W': 34, 'A': 49, 'S': 50, 'D': 51}


class KeyboardNotFound(Exception):
    pass


class ApexKeyboard:
    def __init__(self):
        self.h = None

    def open(self):
        self.close()
        for d in hid.enumerate(VID, PID):
            if d['usage_page'] != VENDOR_USAGE_PAGE:
                continue
            h = hid.device()
            try:
                h.open_path(d['path'])
            except OSError:
                continue
            self.h = h
            try:
                if self.read_page(1) is not None:
                    return
            except OSError:
                pass
            self.close()
        raise KeyboardNotFound('APEX200 not found - connect it with the USB cable '
                               '(wireless mode cannot report key travel)')

    def close(self):
        if self.h is not None:
            try:
                self.h.close()
            except Exception:
                pass
            self.h = None

    def read_page(self, page):
        """Returns {sensor_index: raw_value} for one page, or None on timeout."""
        if self.h.write(bytes([0, 0xFA, CMD_GET_ADC, page, TOTAL_PAGES, 0, 0]) + bytes(58)) < 0:
            raise OSError('HID write failed')
        for _ in range(8):  # skip stale replies to other pages
            r = self.h.read(64, 100)
            if not r:
                return None
            if r[0] == 0xFA and r[1] == (CMD_GET_ADC | 0x80) and r[2] == page:
                p = bytes(r[6:6 + r[5]])
                start = int.from_bytes(p[:2], 'little')
                return {start + i // 2 - 1: int.from_bytes(p[i:i + 2], 'little')
                        for i in range(2, len(p) - 1, 2)}
        return None

    def read_keys(self, indices):
        """Reads only the pages holding `indices` (W and S share page 2 -> ~330 reads/s)."""
        out = {}
        for page in sorted({i // KEYS_PER_PAGE + 1 for i in indices}):
            vals = self.read_page(page)
            if vals is None:
                return None
            out.update(vals)
        return {i: out[i] for i in indices}
