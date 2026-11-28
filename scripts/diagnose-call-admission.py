"""Bounded real-call admission test using the SDK's documented serial keys."""
import time
from pathlib import Path
import serial

root = Path(__file__).resolve().parent.parent
port = serial.Serial(port=None, baudrate=115200, timeout=0.2)
port.dtr = False
port.rts = False
port.port = 'COM3'
port.open()
with port, (root / 'logs' / 'call-admission-test.txt').open('w', encoding='utf-8') as log:
    active = False
    def tap():
        port.write(b'd')
        port.flush()
        time.sleep(0.1)
        port.write(b'u')
        port.flush()
    def capture(seconds):
        global active
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            line = port.readline().decode('utf-8', 'replace').rstrip()
            if not line or any(word in line.lower() for word in ('token', 'authorization', 'password', 'credential')):
                continue
            if 'muse_call: calling:' in line:
                active = True
            if 'muse_call:' in line and ' ended:' in line:
                active = False
            log.write(line + '\n')
            log.flush()
            print(line, flush=True)
    port.reset_input_buffer()
    port.write(b'w')
    time.sleep(0.2)
    tap()
    try:
        capture(25)
    finally:
        if active:
            tap()
            capture(12)
