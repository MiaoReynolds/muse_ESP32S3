"""Encrypt speech credentials with Windows DPAPI for the current Windows user."""
import ctypes
from ctypes import wintypes
import json
from pathlib import Path

SECRET = Path(__file__).resolve().parent.parent / 'config/volcengine-tts.secret'

class Blob(ctypes.Structure):
    _fields_ = [('size', wintypes.DWORD), ('data', ctypes.POINTER(ctypes.c_ubyte))]

def transform(data, encrypt):
    buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    output = Blob()
    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    if encrypt:
        ok = crypt.CryptProtectData(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output))
    else:
        ok = crypt.CryptUnprotectData(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output))
    if not ok:
        raise OSError('Windows credential protection failed')
    try:
        return ctypes.string_at(output.data, output.size)
    finally:
        kernel.LocalFree(output.data)

def save(credentials):
    payload = transform(json.dumps(credentials).encode('utf-8'), True)
    temporary = SECRET.with_suffix('.secret.tmp')
    temporary.write_bytes(payload)
    temporary.replace(SECRET)

def load():
    if not SECRET.exists():
        return {}
    return json.loads(transform(SECRET.read_bytes(), False).decode('utf-8'))
