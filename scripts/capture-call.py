"""Read call diagnostics without resetting the board or logging credentials."""
import sys
import time
from pathlib import Path
import serial

duration = float(sys.argv[1]) if len(sys.argv) > 1 else 45
output = Path(__file__).resolve().parent.parent / 'logs' / 'call-realtime.txt'
connection = serial.Serial(port=None, baudrate=115200, timeout=0.2)
connection.dtr = False
connection.rts = False
connection.port = 'COM3'
connection.open()
with connection as port, output.open('a', encoding='utf-8') as log:
    deadline = time.monotonic() + duration
    pending = b''
    while time.monotonic() < deadline:
        pending += port.read(4096)
        while b'\n' in pending:
            raw, pending = pending.split(b'\n', 1)
            line = raw.decode('utf-8', 'replace').rstrip()
            lower = line.lower()
            if any(word in lower for word in ('token', 'authorization', 'password', 'credential')):
                continue
            if any(word in lower for word in ('call', 'voice', 'ptt', 'muse_chat', 'audio', 'panic', 'abort', 'error')):
                log.write(line + '\n')
                log.flush()
                print(line, flush=True)
