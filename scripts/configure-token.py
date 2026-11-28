"""Send an SDK token locally; never save or log the token."""
import json
import time
from pathlib import Path
import tkinter as tk
from tkinter import simpledialog, messagebox
import serial

root = tk.Tk()
root.withdraw()
root.attributes('-topmost', True)
result_path = Path(__file__).resolve().parent.parent / 'token-setup-result.json'
token = simpledialog.askstring('Muse SDK Token',
    'Paste your Muse SDK token here. It is sent only to COM3.\n'
    'It will not be saved to a file or chat.', show='*', parent=root)
result = {'ok': False}
try:
    if token is None:
        result['reason'] = 'cancelled'
    elif not token.startswith('mgst_') or any(c.isspace() for c in token):
        result['reason'] = 'invalid token format'
        messagebox.showerror('Muse', 'Expected a token starting with mgst_, without whitespace.')
    else:
        with serial.Serial('COM3', 115200, timeout=0.2, write_timeout=3) as port:
            port.dtr = False
            port.rts = False
            time.sleep(0.5)
            port.reset_input_buffer()
            port.write(('>sdk_token=' + token + '\n').encode())
            port.flush()
            data = b''
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                data += port.read(4096)
                if b'@sdk_token ok' in data:
                    result['ok'] = True
                    break
                if b'@sdk_token error' in data:
                    break
        if not result['ok']:
            result['reason'] = 'device did not acknowledge token'
        result_path.write_text(json.dumps(result), encoding='utf-8')
        messagebox.showinfo('Muse', 'Token saved on device. Continue pairing in the Muse phone app.'
                            if result['ok'] else 'Device did not acknowledge. Please retry.')
except Exception as exc:
    result['reason'] = type(exc).__name__
    messagebox.showerror('Muse', 'Could not configure token: ' + type(exc).__name__)
finally:
    token = None
    result_path.write_text(json.dumps(result), encoding='utf-8')
    root.destroy()
