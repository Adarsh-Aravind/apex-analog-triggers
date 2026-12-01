"""Small control window: live meters, mapping, response curve, calibration."""
import copy
import json
import os
import tkinter as tk
from tkinter import messagebox, ttk

import subprocess

from .engine import TARGETS, Engine
from .gamepad import driver_installer_path
from .keyhook import VK, KeyHook

import sys

# Next to the .exe when packaged (PyInstaller unpacks code to a temp dir), else the project folder.
ROOT_DIR = (os.path.dirname(sys.executable) if getattr(sys, 'frozen', False)
            else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CONFIG_PATH = os.path.join(ROOT_DIR, 'config.json')
DEFAULT_CONFIG = {
    'keys': {'W': 'Right trigger', 'S': 'Left trigger', 'A': 'Left stick left', 'D': 'Left stick right'},
    'shape': {'deadzone': 0.05, 'full_at': 0.90, 'curve': 1.0, 'stick_min': 0.0},
    'block_keys': True,
    'hotkey': 'F8',
    'calibration': {},
}

BAR_W, BAR_H = 280, 22
COL_OUT, COL_TRAVEL, COL_BG, COL_OFF = '#2f9e44', '#1c7ed6', '#e9ecef', '#adb5bd'


def load_config():
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH, encoding='utf-8') as f:
            saved = json.load(f)
        for k, v in saved.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    except (OSError, ValueError):
        pass
    return cfg


class App:
    def __init__(self, root):
        self.root = root
        self.cfg = load_config()
        self.engine = Engine(self.cfg)
        self.hook = KeyHook(on_hotkey=self._hotkey_pressed, should_block_vk=self._should_block)
        self.hook.hotkey_vk = VK.get(self.cfg['hotkey'], VK['F8'])
        self._toggle_request = False
        self._build()
        self.engine.start()
        self.hook.start()
        root.protocol('WM_DELETE_WINDOW', self.close)
        self._tick()

    # ---- hook callbacks (run on the hook thread: keep them tiny) ----------------
    def _hotkey_pressed(self):
        self.engine.active = not self.engine.active
        self._toggle_request = True

    def _should_block(self, vk):
        if not (self.engine.active and self.engine.connected and self.cfg['block_keys']):
            return False
        return any(VK[k] == vk for k, t in self.cfg['keys'].items() if t != 'Off')

    # ---- UI --------------------------------------------------------------------
    def _build(self):
        r = self.root
        r.title('APEX Analog Triggers')
        r.resizable(False, False)
        pad = {'padx': 10, 'pady': 4}
        main = ttk.Frame(r, padding=12)
        main.grid(sticky='nsew')

        self.lbl_kb = ttk.Label(main, text='Keyboard: ...')
        self.lbl_kb.grid(row=0, column=0, columnspan=4, sticky='w')
        self.lbl_pad = ttk.Label(main, text='Controller: ...')
        self.lbl_pad.grid(row=1, column=0, columnspan=3, sticky='w')
        self.btn_retry = ttk.Button(main, text='Retry controller', command=self._retry_pad)
        self.btn_retry.grid(row=1, column=3, sticky='e')

        self.btn_toggle = tk.Button(main, font=('Segoe UI', 11, 'bold'), relief='flat',
                                    fg='white', command=self._toggle_clicked, height=2)
        self.btn_toggle.grid(row=2, column=0, columnspan=4, sticky='ew', pady=(10, 8))

        self.rows = {}
        for i, key in enumerate(self.cfg['keys']):
            row = 3 + i
            ttk.Label(main, text=key, font=('Segoe UI', 16, 'bold'), width=2).grid(row=row, column=0, **pad)
            var = tk.StringVar(value=self.cfg['keys'][key])
            cb = ttk.Combobox(main, textvariable=var, values=TARGETS, state='readonly', width=15)
            cb.grid(row=row, column=1, **pad)
            cb.bind('<<ComboboxSelected>>', lambda e, k=key, v=var: self._set_target(k, v.get()))
            canvas = tk.Canvas(main, width=BAR_W, height=BAR_H, highlightthickness=0, bg=COL_BG)
            canvas.grid(row=row, column=2, **pad)
            out_rect = canvas.create_rectangle(0, 0, 0, BAR_H, fill=COL_OUT, width=0)
            travel_line = canvas.create_rectangle(0, BAR_H - 4, 0, BAR_H, fill=COL_TRAVEL, width=0)
            lbl = ttk.Label(main, text='', width=22, font=('Consolas', 9))
            lbl.grid(row=row, column=3, sticky='w')
            self.rows[key] = (canvas, out_rect, travel_line, lbl)
        base = 3 + len(self.rows)
        ttk.Label(main, text='green = controller output, blue = physical key travel',
                  foreground='#868e96').grid(row=base, column=2, sticky='w', padx=10)

        box = ttk.LabelFrame(main, text='Response', padding=8)
        box.grid(row=base + 1, column=0, columnspan=4, sticky='ew', pady=(10, 4))
        self.scales = {}
        specs = [('deadzone', 'Ignore first', 0.0, 0.30, '{:.0%} of travel'),
                 ('full_at', '100% output at', 0.50, 1.00, '{:.0%} of travel'),
                 ('curve', 'Curve', 0.3, 3.0, '{:.2f}  (1 = linear, >1 = finer start)'),
                 ('stick_min', 'Stick starts at', 0.0, 0.40, '{:.0%}  (beats the game\'s stick deadzone)')]
        for i, (name, text, lo, hi, fmt) in enumerate(specs):
            ttk.Label(box, text=text, width=14).grid(row=i, column=0, sticky='w')
            var = tk.DoubleVar(value=self.cfg['shape'][name])
            val = ttk.Label(box, width=34)
            s = ttk.Scale(box, from_=lo, to=hi, variable=var, length=260,
                          command=lambda _=None, n=name, v=var, l=val, f=fmt: self._set_shape(n, v, l, f))
            s.grid(row=i, column=1, padx=8, pady=2)
            val.grid(row=i, column=2, sticky='w')
            self._set_shape(name, var, val, fmt)

        opts = ttk.Frame(main)
        opts.grid(row=base + 2, column=0, columnspan=4, sticky='ew', pady=(6, 0))
        self.var_block = tk.BooleanVar(value=self.cfg['block_keys'])
        ttk.Checkbutton(opts, text='Stop these keys from typing letters while analog mode is ON',
                        variable=self.var_block, command=self._set_block).grid(row=0, column=0, sticky='w')
        ttk.Label(opts, text='   Toggle key:').grid(row=0, column=1)
        self.var_hotkey = tk.StringVar(value=self.cfg['hotkey'])
        hk = ttk.Combobox(opts, textvariable=self.var_hotkey, state='readonly', width=5,
                          values=[f'F{i}' for i in range(1, 13)])
        hk.grid(row=0, column=2)
        hk.bind('<<ComboboxSelected>>', lambda e: self._set_hotkey())

        btns = ttk.Frame(main)
        btns.grid(row=base + 3, column=0, columnspan=4, sticky='ew', pady=(12, 0))
        ttk.Button(btns, text='Calibrate...', command=self._calibrate).pack(side='left')
        ttk.Label(btns, text='Settings save automatically.', foreground='#868e96').pack(side='right')

    def _set_target(self, key, target):
        self.cfg['keys'][key] = target
        self._save()

    def _set_shape(self, name, var, label, fmt):
        v = round(var.get(), 2)
        if name == 'full_at':
            v = max(v, self.cfg['shape']['deadzone'] + 0.05)
        self.cfg['shape'][name] = v
        label.config(text=fmt.format(v))
        self._save_later()

    def _set_block(self):
        self.cfg['block_keys'] = self.var_block.get()
        self._save()

    def _set_hotkey(self):
        self.cfg['hotkey'] = self.var_hotkey.get()
        self.hook.hotkey_vk = VK[self.cfg['hotkey']]
        self._save()

    def _toggle_clicked(self):
        self.engine.active = not self.engine.active

    def _retry_pad(self):
        if self.engine.retry_pad():
            return
        msi = driver_installer_path()
        if msi and messagebox.askyesno(
                'Controller', self.engine.pad.error + '\n\nThe ViGEmBus driver is needed to create the virtual '
                'controller. Run its installer now? (Windows will ask for admin rights.)'):
            subprocess.Popen(['msiexec', '/i', msi])
            messagebox.showinfo('Controller', 'When the driver installer has finished, click Retry controller.')
        elif not msi:
            messagebox.showwarning('Controller', self.engine.pad.error + '\n\nInstall the ViGEmBus driver '
                                   'from github.com/nefarius/ViGEmBus/releases, then click Retry controller.')

    # ---- calibration wizard ------------------------------------------------------
    def _calibrate(self):
        if not self.engine.connected:
            messagebox.showwarning('Calibrate', 'Keyboard not connected over USB.')
            return
        if not messagebox.askokcancel('Calibrate - step 1 of 2',
                                      'Take your hands off the keyboard, then click OK.'):
            return
        self.engine.begin_capture()
        self.root.after(800, self._cal_rest_done)

    def _cal_rest_done(self):
        samples = self.engine.end_capture()
        if len(samples) < 10:
            messagebox.showerror('Calibrate', 'No data from the keyboard.')
            return
        self.engine.apply_rest(samples)
        keys = ', '.join(self.cfg['keys'])
        messagebox.showinfo('Calibrate - step 2 of 2',
                            f'After clicking OK you have 5 seconds:\n\npress {keys} all the way down '
                            'one at a time, then release.')
        self.engine.begin_capture()
        self.root.after(5000, self._cal_bottom_done)

    def _cal_bottom_done(self):
        drops = self.engine.apply_bottom(self.engine.end_capture())
        self.cfg['calibration'] = self.engine.calibration()
        self._save()
        lines = [f'{k}: {"OK" if d >= 60 else "not pressed - kept previous range"} (sensor range {d:.0f})'
                 for k, d in drops.items()]
        messagebox.showinfo('Calibrate', 'Done.\n\n' + '\n'.join(lines))

    # ---- refresh -----------------------------------------------------------------
    def _tick(self):
        e = self.engine
        kb_text = f'Keyboard: {e.status}'
        if e.connected:
            kb_text += f'   -   {e.rate:.0f} updates/s'
        self.lbl_kb.config(text=kb_text)
        if e.pad.pad is not None:
            self.lbl_pad.config(text=f'Controller: virtual {e.pad.kind} active', foreground='#2b8a3e')
            self.btn_retry.grid_remove()
        else:
            self.lbl_pad.config(text=f'Controller: {e.pad.error}', foreground='#c92a2a')
            self.btn_retry.grid()
        on = e.active
        self.btn_toggle.config(
            text=f'Analog mode {"ON" if on else "OFF"}   (click or press {self.cfg["hotkey"]})',
            bg='#2f9e44' if on else '#868e96', activebackground='#2b8a3e' if on else '#495057')
        for key, (canvas, out_rect, travel_line, lbl) in self.rows.items():
            raw, travel, out = e.view.get(key, (0, 0.0, 0.0))
            canvas.coords(out_rect, 0, 0, BAR_W * out, BAR_H)
            canvas.itemconfig(out_rect, fill=COL_OUT if on else COL_OFF)
            canvas.coords(travel_line, 0, BAR_H - 4, BAR_W * travel, BAR_H)
            lbl.config(text=f'{out:4.0%}  raw {raw:4d}' if key in e.view else '  --')
        self.root.after(33, self._tick)

    # ---- persistence -------------------------------------------------------------
    def _save_later(self):
        if getattr(self, '_save_job', None):
            self.root.after_cancel(self._save_job)
        self._save_job = self.root.after(600, self._save)

    def _save(self):
        self._save_job = None
        self.cfg['calibration'] = self.engine.calibration() if hasattr(self, 'engine') else {}
        try:
            with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
                json.dump(self.cfg, f, indent=2)
        except OSError:
            pass

    def close(self):
        self._save()
        self.hook.stop()
        self.engine.stop()
        self.root.destroy()


def main():
    try:
        ctypes_dpi()
    except Exception:
        pass
    root = tk.Tk()
    try:
        ttk.Style().theme_use('vista')
    except tk.TclError:
        pass
    icon = os.path.join(getattr(sys, '_MEIPASS', ROOT_DIR), 'app.ico')
    if os.path.exists(icon):
        root.iconbitmap(icon)
    App(root)
    root.mainloop()


def ctypes_dpi():
    import ctypes
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
