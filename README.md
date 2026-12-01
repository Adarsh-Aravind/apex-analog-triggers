# APEX Analog Triggers

Turns the magnetic (Hall-effect) **W A S D** keys of an **Ant Esports APEX200** keyboard into
analog controller input, like a racing pad:

| Key | Default output |
|-----|----------------|
| W   | Right trigger (throttle) |
| S   | Left trigger (brake) |
| A   | Left stick left (steer) |
| D   | Left stick right (steer) |

It reads each key's live travel from the keyboard (~330 times per second, about 3 ms) and
drives a virtual Xbox 360 controller, so any game with controller support sees partial
presses. A and D share the stick's X axis, so pressing both at once centres it.

## Use the app

Run **`dist/APEX Analog Triggers.exe`**. It's a single file and needs no Python, so you
can copy it anywhere. Settings (`config.json`) are saved next to the exe.

- Connect the keyboard **with the USB cable**. The 2.4 GHz dongle and Bluetooth do not report key travel.
- The **ViGEmBus** driver is required for the virtual controller. It is already installed
  on this PC. On another PC, the app offers to install it (the installer is bundled).
- **Analog mode ON/OFF**: click the big button or press **F8** anywhere (changeable).
  When OFF, the controller sends nothing and the keys type normally.
- **Stop these keys from typing letters**: while analog mode is ON, the game sees only the
  controller, not a full-speed W/A/S/D key. Turn analog mode OFF to type in chat.
- **Target** per key: Right/Left trigger, Left stick left/right/up/down, or Off.
- **Response**:
  - *Ignore first*: deadzone at the top of the key travel.
  - *100% output at*: how deep the key must go for full output.
  - *Curve*: above 1 gives finer control on light presses.
  - *Stick starts at*: games ignore roughly the first 20–25% of stick movement. If light
    A/D presses don't steer, raise this until they do.
- **Calibrate...**: two quick steps (hands off, then press each key fully). The bottom-out
  point is also learned automatically whenever a key is pressed deeper than before.

## Run from source / rebuild the exe

```powershell
pip install -r requirements.txt
```

```powershell
pythonw run.pyw
```

```powershell
.\build.ps1
```

`pip install vgamepad` launches the ViGEmBus installer if the driver is missing. Set
`VGAMEPAD_SKIP_VIGEMBUS_INSTALL=true` to skip it.

## How it works

The keyboard's vendor HID interface (usage page `0xFF02`, 64-byte reports) answers opcode
`0x5B`, a **read-only** query that returns the raw Hall-sensor ADC value of every key.
The value is about 420–510 at rest and drops by about 260 at full travel. W, A, S and D all
sit on the same 28-key page (sensor indices 34, 49, 50, 51), so one request per update is
enough. Protocol notes are from
[Geckbags/apex-webhid](https://github.com/Geckbags/apex-webhid). The app never sends write
commands to the keyboard.

The sensor sometimes reports a one-sample spike toward 1023. Presses only push the value
down, so upward spikes are ignored.

## Files

- `apex_triggers/apex.py`: keyboard protocol (read-only)
- `apex_triggers/shaping.py`: raw value to travel, plus deadzone/curve
- `apex_triggers/gamepad.py`: virtual controller (Xbox 360, DualShock 4 fallback)
- `apex_triggers/keyhook.py`: F8 toggle and key blocking
- `apex_triggers/engine.py`: polling loop
- `apex_triggers/gui.py`: window
- `run.pyw`: entry point
- `build.ps1`: builds the single exe
- `tools/selftest.py`: headless end-to-end test (keyboard to virtual pad, read back via XInput)
- `tools/probe_*.py`: the probes used to find the key sensors

## Troubleshooting

- **"Keyboard not found"**: use the USB cable, and close the vendor driver/web configurator.
- **A bar moves for the wrong key**: change that row's target, or report the key so its
  sensor index in `apex.py` can be fixed (A/D/S indices come from the keymap order; W was
  checked on the hardware).
- **Controller shows DualShock 4**: the Xbox target failed, which can happen right after the
  driver install. Reboot, then click *Retry controller* or restart the app.
- **Windows SmartScreen warns about the exe**: it's unsigned. Choose *More info → Run anyway*.
