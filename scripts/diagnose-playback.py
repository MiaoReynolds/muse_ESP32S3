"""Run the SDK's built-in MP3 playback test and read non-secret logs."""
import time
from pathlib import Path
import serial

root = Path(__file__).resolve().parent.parent
port = serial.Serial(port=None, baudrate=115200, timeout=0.2)
port.dtr = False
port.rts = False
port.port = 'COM3'
port.open()
with port, (root / 'logs' / 'playback-test.txt').open('w', encoding='utf-8') as log:
    port.reset_input_buffer()
    port.write(b'w')
    time.sleep(0.2)
    port.write(b'm')
    port.flush()
    deadline = time.monotonic() + 12
    while time.monotonic() < deadline:
        line = port.readline().decode('utf-8', 'replace').rstrip()
        if not line or any(word in line.lower() for word in ('token', 'authorization', 'password', 'credential')):
            continue
        log.write(line + '\n')
        print(line, flush=True)
