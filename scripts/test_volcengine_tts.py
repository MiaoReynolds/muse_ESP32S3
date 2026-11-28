import base64
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from unittest.mock import Mock
import urllib.error
import tts_credentials
import volcengine_tts as tts

def stream(events):
    return io.BytesIO(b''.join(b'event: 352\ndata: ' + json.dumps(e).encode() + b'\n\n' for e in events))

class CloudProtocolTests(unittest.TestCase):
    def test_http_diagnostics_never_echo_vendor_body(self):
        opener = Mock()
        opener.open.side_effect = urllib.error.HTTPError(tts.BYTEPLUS_ENDPOINT, 403, 'Forbidden', {},
            io.BytesIO(b'{"message":"project denied; synthetic-private-value"}'))
        with patch.object(tts.urllib.request, 'build_opener', return_value=opener):
            with self.assertRaises(tts.CloudTTSError) as caught:
                tts.synthesize('test', {'cloud_service': 'byteplus', 'resource_id': 'seed-tts-2.0'},
                               {'service': 'byteplus', 'api_key': 'test-placeholder'})
        self.assertEqual(str(caught.exception), 'HTTP 403 (project scope rejected)')

    def test_byteplus_endpoint_and_daisy(self):
        request = tts.build_request('中文', {'cloud_service': 'byteplus', 'resource_id': 'seed-tts-2.0'},
                                    {'service': 'byteplus', 'api_key': 'test-placeholder'})
        self.assertEqual(request.full_url, tts.BYTEPLUS_ENDPOINT)
        self.assertEqual(request.get_header('X-api-app-key'), 'aGjiRDfUWi')
        self.assertEqual(json.loads(request.data)['req_params']['speaker'], 'zh_female_yuanqi_uranus_bigtts')

    def test_credentials_cannot_cross_regions(self):
        with self.assertRaises(tts.CloudTTSError):
            tts.build_request('中文', {'cloud_service': 'byteplus', 'resource_id': 'seed-tts-2.0'},
                              {'service': 'volcengine', 'api_key': 'test-placeholder'})

    def test_json_objects_without_newlines(self):
        payload = b'{"code":0,"data":"SUQz"}{"code":20000000}'
        self.assertEqual(tts.read_audio(io.BytesIO(payload), 'json'), b'ID3')

    def test_json_split_inside_unicode_and_audio(self):
        class Fragments(io.BytesIO):
            def read1(self, size):
                return self.read(1)
        payload = json.dumps({'code': 0, 'message': '中文', 'data': 'SUQz'}, ensure_ascii=False).encode() + b'\n{"code":20000000}'
        self.assertEqual(tts.read_audio(Fragments(payload), 'json'), b'ID3')

    def test_incomplete_json_is_rejected(self):
        with self.assertRaises(tts.CloudTTSError):
            tts.read_audio(io.BytesIO(b'{"code":0,"data":'), 'json')

    def test_audio_chunks_and_completion(self):
        response = stream([{'code': 0, 'data': base64.b64encode(b'ID3one').decode()},
                           {'code': 0, 'data': None, 'sentence': {'text': '中文'}},
                           {'code': 0, 'data': base64.b64encode(b'two').decode()}, {'code': 20000000}])
        self.assertEqual(tts.read_audio(response), b'ID3onetwo')

    def test_truncated_stream_is_not_success(self):
        with self.assertRaises(tts.CloudTTSError):
            tts.read_audio(stream([{'code': 0, 'data': 'SUQz'}]))

    def test_service_error_does_not_expose_raw_message(self):
        with self.assertRaises(tts.CloudTTSError) as caught:
            tts.read_audio(stream([{'code': 45000000, 'message': 'sensitive-placeholder'}]))
        self.assertEqual(str(caught.exception), 'service code 45000000')

    def test_bad_base64_is_rejected(self):
        with self.assertRaises(tts.CloudTTSError):
            tts.read_audio(stream([{'code': 0, 'data': '!!??'}, {'code': 20000000}]))

    def test_empty_completed_audio_is_rejected(self):
        with self.assertRaises(tts.CloudTTSError):
            tts.read_audio(stream([{'code': 20000000}]))

    def test_bounded_audio(self):
        with patch.object(tts, 'MAX_CLOUD_AUDIO', 2), self.assertRaises(tts.CloudTTSError):
            tts.read_audio(stream([{'code': 0, 'data': 'SUQz'}, {'code': 20000000}]))

    def test_model_and_voice_are_paired(self):
        for resource, voice in tts.VOICES.items():
            request = tts.build_request('中文', {'resource_id': resource}, {'api_key': 'test-placeholder'})
            body = json.loads(request.data)
            self.assertEqual(body['req_params']['speaker'], voice)
            self.assertEqual(body['req_params']['audio_params']['sample_rate'], 24000)
            self.assertEqual(request.get_header('X-api-resource-id'), resource)

    def test_credentials_required_before_network(self):
        with self.assertRaises(tts.CloudTTSError):
            tts.build_request('中文', {}, {})

    def test_legacy_auth_pair(self):
        request = tts.build_request('中文', {}, {'app_id': 'test-app', 'access_token': 'test-token'})
        self.assertEqual(request.get_header('X-api-access-key'), 'test-token')
        self.assertIsNone(request.get_header('X-api-key'))

    def test_dpapi_roundtrip_and_no_plaintext_storage(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(tts_credentials, 'SECRET', Path(folder) / 'test.secret'):
            value = {'api_key': 'synthetic-test-not-a-real-key'}
            tts_credentials.save(value)
            self.assertEqual(tts_credentials.load(), value)
            self.assertNotIn(value['api_key'].encode(), tts_credentials.SECRET.read_bytes())

if __name__ == '__main__':
    unittest.main()
