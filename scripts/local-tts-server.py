"""LAN TTS gateway: Windows offline voice or explicitly configured Doubao voice."""
import argparse
import json
import re
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import tts_credentials
import volcengine_tts
import minimax_tts
import minimax_translate

ROOT = Path(__file__).resolve().parent.parent
MAX_AUDIO = 384 * 1024
SYNTH_LOCK = threading.Lock()

def settings_read():
    path = ROOT / 'config/tts-voice.json'
    return json.loads(path.read_text(encoding='utf-8-sig')) if path.exists() else {}

def synthesize(text, cloud_only=False):
    # Read punctuation naturally instead of spelling Markdown delimiters.
    text = re.sub(r'[*#`_]+', '', text).strip()
    if not text or len(text.encode('utf-8')) > 4095:
        raise ValueError('text must contain 1..4095 UTF-8 bytes')
    settings = settings_read()
    if cloud_only or settings.get('provider') in ('volcengine', 'byteplus', 'minimax'):
        stage = 'credentials'
        try:
            client = minimax_tts if settings.get('cloud_service') == 'minimax' else volcengine_tts
            credentials = tts_credentials.load()
            stage = 'translation'
            spoken_text = (minimax_translate.translate(text, credentials)
                           if settings.get('translate_to') == 'Japanese' else text)
            stage = 'speech'
            raw = client.synthesize(spoken_text, settings, credentials)
            stage = 'audio_conversion'
            process = subprocess.run(['C:/ffmpeg/bin/ffmpeg.exe', '-v', 'error', '-i', 'pipe:0',
                                      '-ac', '1', '-ar', '24000', '-codec:a', 'libmp3lame', '-b:a', '24k',
                                      '-f', 'mp3', 'pipe:1'], input=raw, check=True, capture_output=True,
                                     timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
            if not 0 < len(process.stdout) <= MAX_AUDIO:
                raise ValueError('audio exceeds board limit')
            return process.stdout
        except (volcengine_tts.CloudTTSError, OSError, ValueError, subprocess.SubprocessError) as error:
            # Cloud error text is sanitized by the client. Never log vendor body or keys.
            reason = str(error) if isinstance(error, volcengine_tts.CloudTTSError) else type(error).__name__
            print(json.dumps({'provider': settings.get('cloud_service', 'volcengine'), 'ok': False, 'reason': reason,
                              'stage': stage, 'fallback': not cloud_only and settings.get('fallback_local', True)}), flush=True)
            if cloud_only or not settings.get('fallback_local', True):
                raise ValueError('cloud synthesis unavailable') from None
    with tempfile.TemporaryDirectory(prefix='muse-tts-') as folder:
        path = Path(folder)
        (path / 'text.txt').write_text(text, encoding='utf-8')
        common = dict(check=True, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW)
        subprocess.run([settings.get('powershell', 'powershell.exe'), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                        '-File', str(ROOT / 'scripts/synthesize-local.ps1'),
                        '-TextPath', str(path / 'text.txt'), '-WavePath', str(path / 'speech.wav'),
                        '-VoiceName', settings.get('voice', 'Microsoft Yaoyao')],
                       timeout=45, **common)
        subprocess.run(['C:/ffmpeg/bin/ffmpeg.exe', '-v', 'error', '-y', '-i', str(path / 'speech.wav'),
                        '-ac', '1', '-ar', '24000', '-codec:a', 'libmp3lame', '-b:a', '24k',
                        str(path / 'speech.mp3')], timeout=15, **common)
        data = (path / 'speech.mp3').read_bytes()
        if not data or len(data) > MAX_AUDIO:
            raise ValueError('audio exceeds board limit')
        return data

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass  # Never log response text, request bodies, or query strings.

    def reply(self, status, data, mime='application/json'):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def allowed(self):
        return self.client_address[0] in self.server.allowed_clients

    def do_GET(self):
        if not self.allowed() or self.path != '/health':
            self.reply(404, b'{"error":"not found"}')
            return
        settings = settings_read()
        cloud = settings.get('provider') in ('volcengine', 'byteplus', 'minimax')
        self.reply(200, json.dumps({'service': 'muse-local-tts', 'voice': 'zh-CN',
                                   'provider': settings.get('cloud_service', 'volcengine') if cloud else 'windows',
                                   'offline': not cloud, 'credentials_configured': tts_credentials.SECRET.exists()}).encode())

    def do_POST(self):
        if not self.allowed() or self.path != '/tts':
            self.reply(403, b'{"error":"not allowed"}')
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 16384:
                raise ValueError('bad length')
            self.connection.settimeout(10)
            body = json.loads(self.rfile.read(size).decode('utf-8'))
            text = body.get('text')
            if not isinstance(text, str) or not text.strip() or len(text.encode('utf-8')) > 4095:
                raise ValueError('text required')
        except (ValueError, AttributeError, UnicodeError, TimeoutError):
            self.reply(400, b'{"error":"invalid request"}')
            return
        if not SYNTH_LOCK.acquire(blocking=False):
            self.reply(503, b'{"error":"busy"}')
            return
        started = time.monotonic()
        try:
            data = synthesize(text)
            self.reply(200, data, 'audio/mpeg')
            print(json.dumps({'ok': True, 'text_bytes': len(text.encode('utf-8')),
                              'audio_bytes': len(data), 'seconds': round(time.monotonic()-started, 2)}), flush=True)
        except (ValueError, OSError, subprocess.SubprocessError):
            self.reply(502, b'{"error":"synthesis failed"}')
            print('{"ok":false,"reason":"synthesis failed"}', flush=True)
        finally:
            SYNTH_LOCK.release()

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--host', default='192.168.18.90')
    parser.add_argument('--port', default=8765, type=int)
    parser.add_argument('--board', default='192.168.18.109')
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--cloud-self-test', action='store_true')
    args = parser.parse_args()
    if args.self_test or args.cloud_self_test:
        data = synthesize('你好呀，很高兴和你聊天。今天也要开开心心哦。' if args.cloud_self_test else '你好，这是中文语音测试。',
                          cloud_only=args.cloud_self_test)
        names = {'minimax': 'minimax-api-test.mp3', 'byteplus': 'daisy-api-test.mp3', 'volcengine': 'yingtaowanzi-api-test.mp3'}
        name = names.get(settings_read().get('cloud_service'), 'cloud-api-test.mp3') if args.cloud_self_test else 'local-tts-test.mp3'
        (ROOT / 'output' / name).write_bytes(data)
        print('Mandarin synthesis OK:', len(data), 'bytes')
    else:
        server = ThreadingHTTPServer((args.host, args.port), Handler)
        server.allowed_clients = {args.host, args.board, '127.0.0.1'}
        print('Muse TTS gateway listening on', server.server_address, flush=True)
        server.serve_forever()
