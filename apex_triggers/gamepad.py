"""Virtual controller through the ViGEmBus driver (via the vgamepad package).
Prefers an Xbox 360 controller (XInput, works in nearly every PC game); falls back to a
DualShock 4 if the Xbox target cannot be created (seen right after a fresh driver install)."""
import os
import platform
import time


def driver_installer_path():
    """The ViGEmBus installer that ships inside the vgamepad package (bundled into the .exe)."""
    try:
        import vgamepad
    except ImportError:
        return None
    arch = 'x64' if platform.machine().endswith('64') else 'x86'
    p = os.path.join(os.path.dirname(vgamepad.__file__), 'win', 'vigem', 'install', arch,
                     f'ViGEmBusSetup_{arch}.msi')
    return p if os.path.exists(p) else None


class VirtualPad:
    def __init__(self):
        self.pad = None
        self.kind = None
        self.error = None
        self.connect()

    def connect(self):
        if self.pad is not None:
            return True
        try:
            import vgamepad as vg
        except ImportError:
            self.error = 'vgamepad not installed (pip install -r requirements.txt)'
            return False
        last = None
        for attempt in range(3):
            try:
                self.pad, self.kind = vg.VX360Gamepad(), 'Xbox 360'
                break
            except Exception as e:
                last = e
                time.sleep(0.3)
        if self.pad is None:
            try:
                self.pad, self.kind = vg.VDS4Gamepad(), 'DualShock 4 (Xbox target failed - try rebooting)'
            except Exception as e:
                last = e
        self.error = None if self.pad else f'ViGEmBus driver not available ({type(last).__name__}: {last})'
        return self.pad is not None

    def set(self, left_trigger, right_trigger, left_stick_x, left_stick_y):
        if self.pad is None:
            return
        self.pad.left_trigger_float(value_float=left_trigger)
        self.pad.right_trigger_float(value_float=right_trigger)
        self.pad.left_joystick_float(x_value_float=left_stick_x, y_value_float=left_stick_y)
        self.pad.update()
