"""Bounded Doubao V3 SSE TTS client. Never logs credentials or reply text."""
import base64
import binascii
import codecs
import http.client
import json
import time
import urllib.error
import urllib.request
import uuid

ENDPOINT = 'https://openspeech.bytedance.com/api/v3/tts/unidirectional/sse'
BYTEPLUS_ENDPOINT = 'https://voice.ap-southeast-1.bytepluses.com/api/v3/tts/unidirectional'
BYTEPLUS_VOICES = {'zh_female_yuanqi_uranus_bigtts', 'zh_female_mizai_uranus_bigtts'}
MAX_CLOUD_AUDIO = 2 * 1024 * 1024
VOICES = {
    'seed-tts-1.0': 'zh_female_yingtaowanzi_mars_bigtts',
    'seed-tts-2.0': 'zh_female_yingtaowanzi_uranus_bigtts',
}

class CloudTTSError(Exception):
    """Only fixed labels, HTTP statuses, or numeric service codes are exposed."""

def build_request(text, settings, credentials):
    service = settings.get('cloud_service', 'volcengine')
    if service not in ('volcengine', 'byteplus'):
        raise CloudTTSError('unsupported service')
    if credentials.get('service', 'volcengine') != service:
        raise CloudTTSError('credential service mismatch')
    resource = settings.get('resource_id', 'seed-tts-1.0')
    if resource not in VOICES:
        raise CloudTTSError('unsupported model')
    speaker = VOICES[resource]
    if service == 'byteplus':
        speaker = settings.get('speaker_id', 'zh_female_yuanqi_uranus_bigtts')
        if resource != 'seed-tts-2.0' or speaker not in BYTEPLUS_VOICES:
            raise CloudTTSError('unsupported BytePlus voice or model')
    headers = {'Content-Type': 'application/json', 'Accept': 'text/event-stream',
               'X-Api-Resource-Id': resource, 'X-Api-Request-Id': str(uuid.uuid4())}
    if credentials.get('api_key'):
        headers['X-Api-Key'] = credentials['api_key']
    elif credentials.get('app_id') and credentials.get('access_token'):
        headers['X-Api-App-Id'] = credentials['app_id']
        headers['X-Api-Access-Key'] = credentials['access_token']
    else:
        raise CloudTTSError('credentials missing')
    body = {'user': {'uid': 'muse-esp32-local-tts'}, 'req_params': {
        'text': text, 'speaker': speaker,
        'audio_params': {'format': 'mp3', 'sample_rate': 24000, 'bit_rate': 64000, 'speech_rate': 0},
        'additions': '{}',
    }}
    if service == 'byteplus':
        headers['Accept'] = 'application/json'
        # Public fixed value required by BytePlus HTTP TTS documentation.
        headers['X-Api-App-Key'] = 'aGjiRDfUWi'
    return urllib.request.Request(BYTEPLUS_ENDPOINT if service == 'byteplus' else ENDPOINT,
                                  data=json.dumps(body, ensure_ascii=False).encode('utf-8'),
                                  headers=headers, method='POST')

def json_events(response):
    """BytePlus streams JSON objects; tolerate arbitrary HTTP chunk boundaries."""
    buffer = ''
    decoder = json.JSONDecoder()
    utf8 = codecs.getincrementaldecoder('utf-8')()
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        chunk = response.read1(8192)
        try:
            buffer += utf8.decode(chunk, final=not chunk)
        except UnicodeError:
            raise CloudTTSError('invalid JSON encoding') from None
        if len(buffer) > 1024 * 1024:
            raise CloudTTSError('response object too large')
        buffer = buffer.lstrip()
        while buffer:
            try:
                event, end = decoder.raw_decode(buffer)
            except ValueError:
                break
            yield event
            buffer = buffer[end:].lstrip()
        if not chunk:
            if buffer:
                raise CloudTTSError('incomplete JSON response')
            return
    raise CloudTTSError('response timeout')

def sse_events(response):
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        line = response.readline(1024 * 1024)
        if not line:
            return
        if len(line) >= 1024 * 1024:
            raise CloudTTSError('response line too large')
        if line.startswith(b'data:'):
            try:
                yield json.loads(line[5:].strip())
            except ValueError:
                raise CloudTTSError('invalid audio response') from None

def read_audio(response, protocol='sse'):
    audio = bytearray()
    done = False
    for event in (json_events(response) if protocol == 'json' else sse_events(response)):
        try:
            if not isinstance(event, dict):
                raise ValueError('invalid event')
            code = event.get('code', 0)
            if code not in (0, 20000000):
                safe_code = str(code) if isinstance(code, int) else 'unknown'
                raise CloudTTSError('service code ' + safe_code)
            if event.get('data'):
                chunk = base64.b64decode(event['data'], validate=True)
                if len(audio) + len(chunk) > MAX_CLOUD_AUDIO:
                    raise CloudTTSError('audio too large')
                audio.extend(chunk)
            if code == 20000000:
                done = True
                break
        except (ValueError, TypeError, binascii.Error):
            raise CloudTTSError('invalid audio response') from None
    if not done or not audio:
        raise CloudTTSError('incomplete audio response')
    return bytes(audio)

def synthesize(text, settings, credentials):
    request = build_request(text, settings, credentials)
    try:
        # No redirects: never forward speech credentials to a different host.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None
        opener = urllib.request.build_opener(NoRedirect())
        with opener.open(request, timeout=12) as response:
            return read_audio(response, 'json' if settings.get('cloud_service') == 'byteplus' else 'sse')
    except urllib.error.HTTPError as error:
        detail = ''
        try:
            raw = error.read(8192).lower()
            categories = (
                ((b'invalid x-api-key', b'invalid api key', b'invalid_api_key'), 'invalid API key'),
                ((b'modelnotopen', b'model not open', b'not activated'), 'model not activated'),
                ((b'quota', b'insufficient balance'), 'quota unavailable'),
                ((b'app-key', b'app key'), 'app header rejected'),
                ((b'project',), 'project scope rejected'),
                ((b'permission', b'access denied'), 'service or voice permission denied'),
            )
            for terms, label in categories:
                if any(term in raw for term in terms):
                    detail = ' (' + label + ')'
                    break
        except Exception:
            pass
        raise CloudTTSError('HTTP ' + str(error.code) + detail) from None
    except (urllib.error.URLError, TimeoutError, OSError, http.client.HTTPException):
        raise CloudTTSError('network unavailable') from None
