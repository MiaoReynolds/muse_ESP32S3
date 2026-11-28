"""Speak a fixed test prompt on the PC, record it on the board, observe its reply."""
import subprocess
import time
from pathlib import Path
import serial

root = Path(__file__).resolve().parent.parent
prompt = root / 'output/roundtrip-prompt.txt'
wave = root / 'output/roundtrip-prompt.wav'
prompt.write_text('请用一句中文说你好。', encoding='utf-8')
subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(root / 'scripts/synthesize-local.ps1'),
                '-TextPath', str(prompt), '-WavePath', str(wave)], check=True, timeout=15)
port = serial.Serial(port=None, baudrate=115200, timeout=0.2)
port.dtr = False
port.rts = False
port.port = 'COM3'
port.open()
with port, (root / 'logs/local-tts-roundtrip.txt').open('w', encoding='utf-8') as log:
    port.reset_input_buffer()
    port.write(b'w')
    time.sleep(0.3)
    port.write(b'd')
    port.flush()
    time.sleep(1)
    try:
        subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File',
                        str(root / 'scripts/play-wave.ps1'), '-WavePath', str(wave)], check=True, timeout=10)
        time.sleep(0.3)
    finally:
        port.write(b'u')
        port.flush()
    until = time.monotonic() + 60
    while time.monotonic() < until:
        line = port.readline().decode('utf-8', 'replace').rstrip()
        if not line or any(word in line.lower() for word in ('token', 'authorization', 'password', 'credential')):
            continue
        log.write(line + '\n')
        log.flush()
        print(line, flush=True)
