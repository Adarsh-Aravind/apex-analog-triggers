"""Double-click to start APEX Analog Triggers (no console window)."""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from apex_triggers.gui import main
    main()
except Exception:
    here = os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(__file__))
    log = os.path.join(here, 'error.log')
    with open(log, 'w', encoding='utf-8') as f:
        traceback.print_exc(file=f)
    import ctypes
    ctypes.windll.user32.MessageBoxW(None, f'APEX Analog Triggers crashed.\nDetails: {log}', 'Error', 0x10)
