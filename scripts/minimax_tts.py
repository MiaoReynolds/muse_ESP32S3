"""MiniMax overseas synchronous speech client; bounded audio and sanitized errors."""
import http.client
import json
import urllib.error
import urllib.request
from volcengine_tts import CloudTTSError

ENDPOINT = 'https://api.minimax.io/v1/t2a_v2'
VOICES = {'Chinese (Mandarin)_Cute_Spirit', 'Chinese (Mandarin)_Soft_Girl',
          'Chinese (Mandarin)_Sweet_Lady', 'Japanese_DecisivePrincess',
          'Japanese_GracefulMaiden'}
MODELS = {'speech-2.8-hd', 'speech-2.8-turbo'}
MAX_AUDIO = 2 * 1024 * 1024

def build_request(text, settings, credentials):
    if credentials.get('service') != 'minimax' or not credentials.get('api_key'):
        raise CloudTTSError('MiniMax credentials missing or service mismatch')
    voice = settings.get('speaker_id', 'Chinese (Mandarin)_Cute_Spirit')
    model = settings.get('speech_model', 'speech-2.8-hd')
    if voice not in VOICES or model not in MODELS:
        raise CloudTTSError('unsupported MiniMax voice or model')
    language = 'Japanese' if voice.startswith('Japanese_') else 'Chinese'
    body = {'model': model, 'text': text, 'stream': False, 'language_boost': language,
            'output_format': 'hex',
            'voice_setting': {'voice_id': voice, 'speed': 1, 'vol': 1, 'pitch': 0},
            'audio_setting': {'sample_rate': 24000, 'bitrate': 64000, 'format': 'mp3', 'channel': 1}}
    return urllib.request.Request(ENDPOINT, data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
        headers={'Authorization': 'Bearer ' + credentials['api_key'], 'Content-Type': 'application/json'}, method='POST')

def decode_response(raw):
    if len(raw) > MAX_AUDIO * 2 + 65536:
        raise CloudTTSError('MiniMax response too large')
    try:
        response = json.loads(raw)
        status = response['base_resp']['status_code']
        if type(status) is not int:
            raise ValueError('invalid status')
        if status != 0:
            hint = ' (API 余额不足 / insufficient balance)' if status == 1008 else ''
            raise CloudTTSError('MiniMax service code ' + str(status) + hint)
        data = response['data']
        if data.get('status') != 2:
            raise CloudTTSError('MiniMax synthesis incomplete')
        encoded = data['audio']
        if not isinstance(encoded, str) or len(encoded) > MAX_AUDIO * 2:
            raise ValueError('invalid audio size')
        audio = bytes.fromhex(encoded)
        if not 0 < len(audio) <= MAX_AUDIO:
            raise ValueError('empty audio')
        return audio
    except (ValueError, TypeError, KeyError, AttributeError):
        raise CloudTTSError('invalid MiniMax audio response') from None

def synthesize(text, settings, credentials):
    request = build_request(text, settings, credentials)
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    try:
        opener = urllib.request.build_opener(NoRedirect())
        with opener.open(request, timeout=20) as response:
            return decode_response(response.read(MAX_AUDIO * 2 + 65537))
    except urllib.error.HTTPError as error:
        raise CloudTTSError('MiniMax HTTP ' + str(error.code)) from None
    except (urllib.error.URLError, OSError, TimeoutError, http.client.HTTPException):
        raise CloudTTSError('MiniMax network unavailable') from None
